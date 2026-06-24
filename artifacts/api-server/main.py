"""PHTN.AI BFF — FastAPI.

Endpoints (all under /api):
  POST /api/auth/register         (bootstrap: first user becomes admin)
  POST /api/auth/login
  POST /api/auth/logout
  GET  /api/auth/me
  GET  /api/products              -> 3 product configs from catalog
  GET  /api/runs?product=...
  POST /api/runs                  -> start a run via super-agent
  GET  /api/runs/{id}
  GET  /api/runs/{id}/events
  WS   /api/runs/{id}/stream      -> live SSE-style frames over WS
  GET  /health
"""
from __future__ import annotations

import json
import os
import re
import secrets
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional

import httpx
from fastapi import (
    Body,
    Depends,
    FastAPI,
    HTTPException,
    Query,
    Request,
    Response,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from auth import (
    SESSION_COOKIE,
    SESSION_TTL,
    create_session,
    current_user,
    destroy_session,
    hash_password,
    maybe_user_from_request,
    require_role,
    verify_password,
)
from db import conn, pool

# In the deployment bundle, an `agents/` catalog snapshot is inlined next to
# main.py as `catalog/`. In dev that snapshot doesn't exist, so fall back to the
# repo's real single-source-of-truth tree at `/agents`.
# Guard against shallow paths in containers (e.g. /app/main.py → only 2 parents).
_here = Path(__file__).resolve()
_CATALOG_LOCAL = _here.parent / "catalog"
_AGENTS_REPO = _here.parents[2] / "agents" if len(_here.parents) > 2 else _here.parent / "agents"
AGENTS_ROOT = _CATALOG_LOCAL if _CATALOG_LOCAL.exists() else _AGENTS_REPO

PRODUCTS = ("accessibility", "reqdsgn", "prregression")

# Per-product super-agent process URLs (one process per product).
SUPER_AGENT_URLS = {
    "accessibility": os.environ.get("SUPER_AGENT_URL_ACCESSIBILITY", "http://127.0.0.1:7100"),
    "reqdsgn":       os.environ.get("SUPER_AGENT_URL_REQDSGN",       "http://127.0.0.1:7200"),
    "prregression":  os.environ.get("SUPER_AGENT_URL_PRREGRESSION",  "http://127.0.0.1:7300"),
}

# ---------- stale-run reaper config ----------
# A run can only ever leave `running` when the super-agent emits a terminal
# event back to this BFF. If the super-agent dies mid-run, its emits to the BFF
# fail (wrong/unreachable BFF_URL in-cluster), or a sub-agent call blackholes,
# the run would otherwise hang in `running` forever. The reaper is the safety
# net: any run with no progress (no new event) within RUN_EVENT_STALE_SECONDS,
# or whose total age exceeds RUN_MAX_SECONDS, is force-failed with a clear
# reason so the UI stops spinning and the failure is visible.
def _env_int(name: str, default: int, floor: int) -> int:
    """Read a positive int env var, clamping to `floor`.

    Guards against a configmap typo (e.g. RUN_EVENT_STALE_SECONDS=0) silently
    turning the reaper into "fail every run immediately". Non-numeric or
    sub-floor values fall back to the floor, never below it.
    """
    raw = os.environ.get(name)
    if raw is None:
        return default
    try:
        val = int(raw)
    except (TypeError, ValueError):
        return default
    return max(val, floor)


# Floors: the super-agent's per-node RPC timeout is 120s, so a healthy run can
# legitimately go ~120s between events — never reap faster than that.
RUN_EVENT_STALE_SECONDS = _env_int("RUN_EVENT_STALE_SECONDS", 300, floor=150)
RUN_MAX_SECONDS = _env_int("RUN_MAX_SECONDS", 1800, floor=300)
RUN_REAPER_INTERVAL_SECONDS = _env_int("RUN_REAPER_INTERVAL_SECONDS", 30, floor=5)
RUN_REAPER_ENABLED = os.environ.get("RUN_REAPER_ENABLED", "1") == "1"


def _schema_path(product: str) -> Path:
    return AGENTS_ROOT / product / "super-agent" / ".phtnai" / "PHTN-SCHEMA.json"


def _sub_agents_dir(product: str) -> Path:
    return AGENTS_ROOT / product / "sub-agents"


# --- startup env-var validation ---
import sys as _sys
_REQUIRED_ENV = ["DATABASE_URL", "SESSION_SECRET", "OPENAI_API_KEY"]
_missing = [v for v in _REQUIRED_ENV if not __import__('os').environ.get(v)]
if _missing:
    print(f"[FATAL] Missing required environment variables: {', '.join(_missing)}", flush=True)
    _sys.exit(1)
# --- end validation ---

app = FastAPI(title="PHTN.AI BFF", version="0.1.0")


# ---------- bootstrap: ensure schema ----------
def _init_schema() -> None:
    sql = (Path(__file__).parent / "schema.sql").read_text()
    with conn() as c, c.cursor() as cur:
        cur.execute(sql)


def _seed_demo_user() -> None:
    """Ensure demo@phtn.ai / demo123 exists (operator role) for Try Demo login."""
    with conn() as c, c.cursor() as cur:
        cur.execute("SELECT id, role FROM users WHERE email='demo@phtn.ai'")
        row = cur.fetchone()
        if row is None:
            cur.execute(
                "INSERT INTO users(email,password_hash,role) VALUES (%s,%s,'operator')",
                ("demo@phtn.ai", hash_password("demo123")),
            )
        elif row["role"] == "viewer":
            cur.execute(
                "UPDATE users SET role='operator' WHERE email='demo@phtn.ai'",
            )


@app.on_event("startup")
def on_startup() -> None:  # pragma: no cover
    # Skip DB init during docker build-checks (PHTNAI_HEALTH_CHECK_MODE=1).
    # The /healthz endpoint does not touch the DB; only real request endpoints
    # will fail, which is the intended behaviour for the pre-push gate.
    if os.environ.get("PHTNAI_HEALTH_CHECK_MODE", "0") != "1":
        try:
            _init_schema()
            _seed_demo_user()
        except Exception as _e:  # pragma: no cover
            import logging as _log
            _log.getLogger(__name__).error(
                "DB schema init failed at startup (will retry on first DB request): %s", _e
            )


def _reap_stale_runs() -> list[str]:
    """Force-fail runs that have stalled with no terminal event.

    Returns the list of reaped run ids. Idempotent and safe to call repeatedly:
    it only touches rows still in ('queued','running'). A run is reaped when
    EITHER its most recent event is older than RUN_EVENT_STALE_SECONDS (no
    progress) OR its total age exceeds RUN_MAX_SECONDS (hard ceiling). The
    `COALESCE(last_ts, started_at)` means a run that never emitted a single
    event (super-agent never reached it / emits never landed) is still caught.
    """
    with conn() as c, c.cursor() as cur:
        cur.execute(
            """
            UPDATE runs SET
                status = 'failed',
                finished_at = NOW(),
                result = jsonb_build_object(
                    'error', 'reaped: run stalled with no terminal event '
                             '(super-agent unreachable, crashed, or its events '
                             'never reached the BFF)'
                )
            WHERE status IN ('queued', 'running')
              AND id IN (
                SELECT r.id FROM runs r
                LEFT JOIN (
                    SELECT run_id, MAX(ts) AS last_ts
                    FROM run_events GROUP BY run_id
                ) e ON e.run_id = r.id
                WHERE COALESCE(e.last_ts, r.started_at)
                        < NOW() - make_interval(secs => %s)
                   OR r.started_at < NOW() - make_interval(secs => %s)
              )
            RETURNING id
            """,
            (RUN_EVENT_STALE_SECONDS, RUN_MAX_SECONDS),
        )
        reaped = [row["id"] for row in cur.fetchall()]
        for rid in reaped:
            cur.execute(
                "INSERT INTO run_events(run_id,node,event_type,payload) "
                "VALUES (%s,'bff-reaper','failed',%s)",
                (rid, json.dumps({"error": "reaped: run stalled with no terminal event"})),
            )
    return reaped


async def _reaper_loop() -> None:  # pragma: no cover
    import asyncio
    import logging as _log

    log = _log.getLogger("reaper")
    while True:
        try:
            await asyncio.sleep(RUN_REAPER_INTERVAL_SECONDS)
            reaped = await asyncio.to_thread(_reap_stale_runs)
            if reaped:
                log.warning("reaped %d stale run(s): %s", len(reaped), reaped)
        except asyncio.CancelledError:
            raise
        except Exception as _e:
            log.error("reaper iteration failed (will retry): %s", _e)


@app.on_event("startup")
async def _start_reaper() -> None:  # pragma: no cover
    if not RUN_REAPER_ENABLED:
        return
    if os.environ.get("PHTNAI_HEALTH_CHECK_MODE", "0") == "1":
        return
    import asyncio

    app.state.reaper_task = asyncio.create_task(_reaper_loop())


@app.on_event("shutdown")
async def _stop_reaper() -> None:  # pragma: no cover
    task = getattr(app.state, "reaper_task", None)
    if task is not None:
        task.cancel()


# ---------- models ----------
EMAIL_RE = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


class RegisterIn(BaseModel):
    email: str = Field(pattern=EMAIL_RE)
    password: str = Field(min_length=8)
    role: Optional[str] = Field(default=None, pattern=r"^(admin|operator|viewer)$")


class LoginIn(BaseModel):
    email: str = Field(pattern=EMAIL_RE)
    password: str


class RunIn(BaseModel):
    product: str = Field(pattern=r"^(accessibility|reqdsgn|prregression)$")
    input: dict[str, Any] = Field(default_factory=dict)


# ---------- helpers ----------
_COOKIE_SECURE = os.environ.get("COOKIE_SECURE", "0") == "1"


def _set_session_cookie(resp: Response, token: str) -> None:
    resp.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_TTL.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=_COOKIE_SECURE,
        path="/",
    )


def _user_count() -> int:
    with conn() as c, c.cursor() as cur:
        cur.execute("SELECT COUNT(*)::int AS n FROM users")
        return cur.fetchone()["n"]


def _load_product_summary(product: str) -> dict:
    schema_path = _schema_path(product)
    if not schema_path.exists():
        raise HTTPException(404, f"product {product!r} not found in catalog")
    schema = json.loads(schema_path.read_text())
    sub_agents = []
    sub_dir = _sub_agents_dir(product)
    if sub_dir.exists():
        # Primary layout: <agent>/.phtnai/PHTN-AGENT.json
        manifests = list(sub_dir.glob("*/.phtnai/PHTN-AGENT.json"))
        # Framework layout: <agent>/framework/.phtnai/PHTN-AGENT.json
        manifests += list(sub_dir.glob("*/framework/.phtnai/PHTN-AGENT.json"))
        # Legacy fallback (pre-rename): <agent>/framework/phtnai/ or <agent>/phtnai/
        manifests += list(sub_dir.glob("*/framework/phtnai/PHTN-AGENT.json"))
        manifests += list(sub_dir.glob("*/phtnai/PHTN-AGENT.json"))
        manifests += list(sub_dir.glob("*/PHTN-AGENT.json"))
        for p in sorted(set(manifests)):
            # Resolve the agent directory:
            #   .../<agent>/framework/{phtnai,.phtnai}/PHTN-AGENT.json -> parents[2]
            #   .../<agent>/{phtnai,.phtnai}/PHTN-AGENT.json           -> parents[1]
            #   .../<agent>/PHTN-AGENT.json                            -> parent
            if p.parent.name in ("phtnai", ".phtnai") and p.parents[1].name == "framework":
                agent_dir = p.parents[2]
            elif p.parent.name in ("phtnai", ".phtnai"):
                agent_dir = p.parents[1]
            else:
                agent_dir = p.parent
            try:
                m = json.loads(p.read_text())
                sub_agents.append(
                    {
                        "id": m.get("agent_id") or m.get("id") or agent_dir.name,
                        "node_key": agent_dir.name,
                        "name": m.get("name") or agent_dir.name,
                        "description": m.get("description", ""),
                        "endpoint": m.get("endpoint")
                        or m.get("network", {}).get("endpoint")
                        or "",
                    }
                )
            except Exception:
                sub_agents.append({"id": agent_dir.name, "node_key": agent_dir.name, "name": agent_dir.name, "description": "", "endpoint": ""})
    sa = schema.get("superAgent", {}) if isinstance(schema.get("superAgent"), dict) else {}
    return {
        "product": product,
        "schema_version": schema.get("schemaVersion") or schema.get("schema_version") or schema.get("version"),
        "name": sa.get("name") or schema.get("name") or product,
        "description": sa.get("description") or schema.get("description", ""),
        "sub_agents": sub_agents,
    }


# ---------- ingress ROOT_PATH normalisation ----------
_ROOT_PATH = os.environ.get("ROOT_PATH", "").rstrip("/")


class _RootPathStripMiddleware:
    """Strip the ingress ROOT_PATH prefix (e.g. ``/oreilly-backend``) from every
    inbound request path so ALL routes resolve regardless of whether the caller
    included the prefix.

    The ingress forwards ``/oreilly-backend/*`` to this service WITHOUT rewriting
    the path, so internal callers (super-agent / sub-agents using
    ``BFF_URL=https://host/oreilly-backend``) hit
    ``/oreilly-backend/api/internal/...`` while browser traffic arrives at the
    bare ``/api/...``. Without this, every prefixed request 404s — which is why
    run events from the super-agent never landed and runs hung in RUNNING.
    """

    def __init__(self, app, root_path: str) -> None:
        self.app = app
        self.root_path = root_path

    async def __call__(self, scope, receive, send):
        if scope.get("type") in ("http", "websocket") and self.root_path:
            path = scope.get("path", "")
            new_path = path
            # Strip one or more leading copies of the prefix (the double-prefix
            # case ``/oreilly-backend/oreilly-backend/...`` is possible when an
            # upstream also prepends ROOT_PATH).
            while new_path == self.root_path or new_path.startswith(self.root_path + "/"):
                new_path = new_path[len(self.root_path):] or "/"
            if new_path != path:
                scope = dict(scope)
                scope["path"] = new_path
                if scope.get("raw_path") is not None:
                    scope["raw_path"] = new_path.encode("latin-1")
        await self.app(scope, receive, send)


if _ROOT_PATH:
    app.add_middleware(_RootPathStripMiddleware, root_path=_ROOT_PATH)


# ---------- health ----------
# Register health/liveness routes at bare paths AND all ROOT_PATH-prefixed
# variants so k8s probes succeed regardless of how the Helm chart constructs
# the probe path (e.g. /oreilly-backend/health OR /oreilly-backend/oreilly-backend/health).
# (The strip middleware above already normalises these, but the explicit routes
# remain as defence-in-depth.)
_health_routes = ["/health", "/healthz", "/api/healthz"]
if _ROOT_PATH:
    _health_routes += [
        f"{_ROOT_PATH}/health",
        f"{_ROOT_PATH}/healthz",
        # Double-prefix workaround: when --root-path was set in uvicorn AND the
        # probe path already included ROOT_PATH the ASGI middleware prepended it
        # a second time, producing /oreilly-backend/oreilly-backend/health.
        f"{_ROOT_PATH}{_ROOT_PATH}/health",
        f"{_ROOT_PATH}{_ROOT_PATH}/healthz",
    ]

def _healthz() -> dict:
    return {"status": "ok"}

for _hp in _health_routes:
    app.add_api_route(_hp, _healthz, methods=["GET"], include_in_schema=False)


# ---------- auth ----------
@app.post("/api/auth/register")
def register(body: RegisterIn, response: Response) -> dict:
    # First user only — bootstrap admin. After that, admins use POST /api/users.
    if _user_count() != 0:
        raise HTTPException(403, "registration disabled; ask an admin to invite you")
    with conn() as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO users(email,password_hash,role) VALUES (%s,%s,'admin') RETURNING id,email,role",
            (body.email.lower(), hash_password(body.password)),
        )
        u = cur.fetchone()
    token = create_session(u["id"])
    _set_session_cookie(response, token)
    return {"id": u["id"], "email": u["email"], "role": u["role"]}


@app.post("/api/users")
def create_user(body: RegisterIn, admin: dict = Depends(require_role("admin"))) -> dict:
    role = body.role or "viewer"
    with conn() as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO users(email,password_hash,role) VALUES (%s,%s,%s) RETURNING id,email,role",
            (body.email.lower(), hash_password(body.password), role),
        )
        u = cur.fetchone()
    return {"id": u["id"], "email": u["email"], "role": u["role"]}


@app.get("/api/users")
def list_users(admin: dict = Depends(require_role("admin"))) -> list[dict]:
    with conn() as c, c.cursor() as cur:
        cur.execute("SELECT id,email,role,created_at FROM users ORDER BY id")
        return [dict(r) for r in cur.fetchall()]


@app.post("/api/auth/login")
def login(body: LoginIn, response: Response) -> dict:
    with conn() as c, c.cursor() as cur:
        cur.execute(
            "SELECT id,email,role,password_hash FROM users WHERE email=%s",
            (body.email.lower(),),
        )
        u = cur.fetchone()
    if not u or not verify_password(body.password, u["password_hash"]):
        raise HTTPException(401, "invalid credentials")
    token = create_session(u["id"])
    _set_session_cookie(response, token)
    return {"id": u["id"], "email": u["email"], "role": u["role"]}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response) -> dict:
    cookie = request.cookies.get(SESSION_COOKIE)
    if cookie:
        destroy_session(cookie)
    response.delete_cookie(SESSION_COOKIE, path="/")
    return {"ok": True}


@app.get("/api/auth/me")
def me(user: dict = Depends(current_user)) -> dict:
    return user


# ---------- products ----------
@app.get("/api/products")
def list_products() -> list[dict]:
    return [_load_product_summary(p) for p in PRODUCTS]


@app.get("/api/products/{product}")
def get_product(product: str) -> dict:
    return _load_product_summary(product)


# ---------- runs ----------
@app.get("/api/runs")
def list_runs(
    product: Optional[str] = Query(default=None, pattern=r"^(accessibility|reqdsgn|prregression)$"),
    limit: int = Query(default=50, ge=1, le=200),
    user: dict = Depends(current_user),
) -> list[dict]:
    with conn() as c, c.cursor() as cur:
        if product:
            cur.execute(
                "SELECT id,product,status,started_at,finished_at FROM runs WHERE product=%s ORDER BY started_at DESC LIMIT %s",
                (product, limit),
            )
        else:
            cur.execute(
                "SELECT id,product,status,started_at,finished_at FROM runs ORDER BY started_at DESC LIMIT %s",
                (limit,),
            )
        return [dict(r) for r in cur.fetchall()]


_GH_URL_RE = re.compile(r"^https?://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/?$", re.I)


def _validate_run_input(product: str, inp: dict) -> None:
    """Reject obviously-bad input before dispatching to a super-agent so the
    user gets an immediate 400 instead of a run that fails downstream."""
    mode = str(inp.get("mode") or "").lower()
    if product == "reqdsgn" and mode == "codebase":
        repo_url = str(inp.get("repo_url") or "").strip()
        if not repo_url:
            raise HTTPException(400, "codebase mode requires a 'repo_url'")
        if not _GH_URL_RE.match(repo_url.rstrip("/")):
            raise HTTPException(
                400,
                "repo_url must be a public GitHub repository URL like "
                "https://github.com/<owner>/<repo>",
            )


@app.post("/api/runs", status_code=201)
def start_run(body: RunIn, user: dict = Depends(require_role("admin", "operator"))) -> dict:
    _validate_run_input(body.product, body.input or {})
    run_id = f"run_{int(time.time()*1000)}_{secrets.token_hex(4)}"
    with conn() as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO runs(id,product,status,input,started_by) VALUES (%s,%s,'queued',%s,%s)",
            (run_id, body.product, json.dumps(body.input), user["id"]),
        )
        cur.execute(
            "INSERT INTO run_events(run_id,node,event_type,payload) VALUES (%s,'bff','queued',%s)",
            (run_id, json.dumps({"input": body.input})),
        )

    status = "queued"
    super_agent_url = SUPER_AGENT_URLS.get(body.product)
    if not super_agent_url:
        raise HTTPException(500, f"no super-agent configured for product {body.product!r}")
    try:
        with httpx.Client(timeout=5.0) as http:
            r = http.post(
                f"{super_agent_url}/runs",
                json={"run_id": run_id, "product": body.product, "input": body.input},
            )
        r.raise_for_status()
        body_json = r.json() if r.content else {}
        if not isinstance(body_json, dict) or not body_json.get("accepted"):
            raise RuntimeError(f"super-agent did not accept run: {body_json!r}")
        with conn() as c, c.cursor() as cur:
            cur.execute("UPDATE runs SET status='running' WHERE id=%s AND status='queued'", (run_id,))
        status = "running"
    except Exception as e:  # noqa: BLE001
        with conn() as c, c.cursor() as cur:
            cur.execute(
                "UPDATE runs SET status='failed', finished_at=NOW(), result=%s WHERE id=%s",
                (json.dumps({"error": f"dispatch_failed: {e}"}), run_id),
            )
            cur.execute(
                "INSERT INTO run_events(run_id,node,event_type,payload) VALUES (%s,'bff','dispatch_failed',%s)",
                (run_id, json.dumps({"error": str(e)})),
            )
        status = "failed"

    return {"id": run_id, "product": body.product, "status": status}


@app.get("/api/runs/{run_id}")
def get_run(run_id: str, user: dict = Depends(current_user)) -> dict:
    with conn() as c, c.cursor() as cur:
        cur.execute("SELECT * FROM runs WHERE id=%s", (run_id,))
        r = cur.fetchone()
    if not r:
        raise HTTPException(404, "run not found")
    return dict(r)


@app.get("/api/runs/{run_id}/download.zip")
def download_bundle(run_id: str, user: dict = Depends(current_user)):
    """Stream a zip of all file-like artifacts from this run's events."""
    import io
    import zipfile
    from fastapi.responses import StreamingResponse

    with conn() as c, c.cursor() as cur:
        cur.execute("SELECT product, status FROM runs WHERE id=%s", (run_id,))
        r = cur.fetchone()
        if not r:
            raise HTTPException(404, "run not found")
        cur.execute(
            "SELECT node,event_type,payload FROM run_events WHERE run_id=%s ORDER BY id",
            (run_id,),
        )
        events = cur.fetchall()

    buf = io.BytesIO()
    seen: set[str] = set()
    written = 0

    def _safe_arcname(name: str) -> str | None:
        """Normalize an archive path and reject absolute/traversal entries.

        Filenames in codebase mode (per_file_testcases, playwright_specs) are
        LLM-produced, so guard against zip-slip ('../', leading '/', drive-like
        absolute paths). Returns a clean relative POSIX path, or None if unsafe.
        """
        if not isinstance(name, str):
            return None
        n = name.replace("\\", "/").strip()
        if not n:
            return None
        parts: list[str] = []
        for seg in n.split("/"):
            if seg in ("", "."):
                continue
            if seg == "..":
                return None
            parts.append(seg)
        if not parts:
            return None
        return "/".join(parts)

    def add(z: "zipfile.ZipFile", name: str, content: str) -> None:
        nonlocal written
        safe = _safe_arcname(name)
        if not content or safe is None or safe in seen:
            return
        seen.add(safe)
        z.writestr(safe, content)
        written += 1

    with zipfile.ZipFile(buf, "w", compression=zipfile.ZIP_DEFLATED) as z:
        for ev in events:
            p = ev["payload"] or {}
            if not isinstance(p, dict):
                continue
            if isinstance(p.get("requirements_md"), str): add(z, "requirements.md", p["requirements_md"])
            if isinstance(p.get("design_md"), str):       add(z, "design.md",       p["design_md"])
            oa = p.get("openapi_json")
            if isinstance(oa, dict):                       add(z, "openapi.json",    json.dumps(oa, indent=2))
            if isinstance(p.get("testcases_md"), str):    add(z, "test-cases.md",   p["testcases_md"])
            if isinstance(p.get("jmx"), str):             add(z, "plan.jmx",        p["jmx"])
            if isinstance(p.get("mock_api"), str):        add(z, "mock-api.xml",    p["mock_api"])
            td = p.get("test_data")
            if isinstance(td, dict):
                for fname, body in td.items():
                    if isinstance(body, str):
                        add(z, f"test_data/{fname}", body)
            if isinstance(p.get("code_scan_md"), str):    add(z, "code_scan.md",    p["code_scan_md"])
            if isinstance(p.get("gap_analysis_md"), str): add(z, "gap_analysis.md", p["gap_analysis_md"])
            if isinstance(p.get("report_md"), str):       add(z, "report.md",       p["report_md"])
            # --- reqdsgn codebase mode artifacts ---
            pft = p.get("per_file_testcases")
            if isinstance(pft, list):
                for item in pft:
                    if not isinstance(item, dict):
                        continue
                    fname = item.get("filename")
                    content = item.get("content")
                    if isinstance(fname, str) and isinstance(content, str):
                        add(z, f"test-cases/{fname}", content)
            specs = p.get("playwright_specs")
            if isinstance(specs, list):
                for item in specs:
                    if not isinstance(item, dict):
                        continue
                    fname = item.get("filename")
                    content = item.get("content")
                    if isinstance(fname, str) and isinstance(content, str):
                        # filenames already carry their relative path (tests/e2e/...).
                        add(z, fname.lstrip("/"), content)
            if isinstance(p.get("playwright_config"), str):
                add(z, "playwright.config.ts", p["playwright_config"])
        manifest = {
            "run_id": run_id,
            "product": r["product"],
            "status": r["status"],
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "files": sorted(seen),
        }
        z.writestr("manifest.json", json.dumps(manifest, indent=2))

    buf.seek(0)
    if written == 0:
        raise HTTPException(404, "no downloadable artifacts produced for this run")
    return StreamingResponse(
        buf,
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="{run_id}.zip"'},
    )


@app.get("/api/runs/{run_id}/report.html")
def download_html_report(run_id: str, print: int = 0, download: int = 0, user: dict = Depends(current_user)):
    """Render a standalone, printable HTML accessibility report.

    Passing ?print=1 makes the page auto-invoke window.print() on load so the
    browser's native "Save as PDF" flow can be used (no server-side PDF deps).
    Passing ?download=1 returns Content-Disposition: attachment so clicking the
    link triggers a real file download instead of opening inline.
    """
    from fastapi.responses import HTMLResponse, Response
    from html import escape as h
    import os, urllib.parse

    # Inline the logo as a data URI so the exported HTML is fully self-contained
    # (no /logo_photon.svg dependency once the file leaves the server).
    _logo_path = os.path.join(os.path.dirname(__file__), "..", "web", "public", "logo_photon.svg")
    try:
        with open(_logo_path, "r", encoding="utf-8") as _lf:
            _logo_svg = _lf.read()
        LOGO_DATA_URI = "data:image/svg+xml;utf8," + urllib.parse.quote(_logo_svg)
    except Exception:
        LOGO_DATA_URI = ""

    with conn() as c, c.cursor() as cur:
        cur.execute("SELECT product, status, started_at FROM runs WHERE id=%s", (run_id,))
        run = cur.fetchone()
        if not run:
            raise HTTPException(404, "run not found")
        cur.execute(
            "SELECT node,event_type,payload FROM run_events WHERE run_id=%s ORDER BY id",
            (run_id,),
        )
        events = cur.fetchall()

    audit_pages: list[dict] = []
    overall: dict = {}
    base_url = ""
    report_md = ""
    for ev in events:
        p = ev["payload"] or {}
        if not isinstance(p, dict):
            continue
        if isinstance(p.get("audit_pages"), list) and p["audit_pages"]:
            audit_pages = p["audit_pages"]
        if isinstance(p.get("overall"), dict):
            overall = p["overall"]
        if isinstance(p.get("base_url"), str) and p["base_url"]:
            base_url = p["base_url"]
        if isinstance(p.get("report_md"), str):
            report_md = p["report_md"]

    if not audit_pages and not report_md:
        raise HTTPException(404, "no accessibility report data on this run")

    wcag = overall.get("wcag") or {"A": 0, "AA": 0, "AAA": 0}
    by_sev = overall.get("by_severity") or {}
    by_level = overall.get("by_level") or {}
    avg = overall.get("avg_score", 0)
    total_findings = overall.get("findings_total", 0)

    def _bar(pct: int) -> str:
        color = "#10b981" if pct >= 90 else "#64748b" if pct >= 70 else "#ef4444"
        return (
            f'<div class="bar"><div class="fill" style="width:{max(0,min(100,pct))}%;background:{color}"></div></div>'
        )

    def _sev_class(sev: str) -> str:
        s = (sev or "low").lower()
        return {"critical": "sev-crit", "high": "sev-high", "medium": "sev-med", "low": "sev-low"}.get(s, "sev-low")

    # Build TOC + page sections together so the anchor IDs line up.
    toc_rows: list[str] = []
    pages_html = []
    for idx, p in enumerate(audit_pages, 1):
        page_id = f"page-{idx}"
        url = h(str(p.get("url", "")))
        title = h(str(p.get("title", "") or url))
        score = p.get("score", 0)
        findings = p.get("findings") or []
        n_findings = len(findings)
        score_color = "#16a34a" if score >= 90 else "#a16207" if score >= 70 else "#b91c1c"
        toc_rows.append(
            f'<a class="toc-row" href="#{page_id}">'
            f'<span class="toc-num">{idx:02d}</span>'
            f'<span class="toc-title">{title}</span>'
            f'<span class="toc-dots"></span>'
            f'<span class="toc-meta"><span class="toc-score" style="color:{score_color}">{score}</span>'
            f' · {n_findings} finding{"s" if n_findings != 1 else ""}</span>'
            f'</a>'
        )
        groups: dict[str, list[dict]] = {"A": [], "AA": [], "AAA": []}
        for f in findings:
            lv = f.get("wcag_level", "A")
            groups.setdefault(lv, []).append(f)
        groups_html = []
        for lv in ("A", "AA", "AAA"):
            lv_f = groups.get(lv, [])
            if not lv_f:
                continue
            items = []
            for i, f in enumerate(lv_f, 1):
                sev = h(str(f.get("severity", "Info")))
                sev_cls = _sev_class(f.get("severity", "Low"))
                sel = h(str(f.get("selector", "") or ""))
                line = f.get("line", 0)
                snip = h(str(f.get("snippet", "") or ""))
                problem = h(str(f.get("problem", "") or ""))
                fix_raw = f.get("fix")
                if isinstance(fix_raw, dict):
                    fix_summary = h(str(fix_raw.get("summary", "") or ""))
                    fix_how = h(str(fix_raw.get("how_to_fix", "") or ""))
                    fix_after = h(str(fix_raw.get("after", "") or ""))
                else:
                    fix_summary = ""
                    fix_how = h(str(fix_raw or ""))
                    fix_after = ""
                loc = f' <code class="sel">{sel}</code>' if sel else ""
                if line:
                    loc += f' <span class="line">line {line}</span>'
                after_block = (
                    f'<div class="lab" style="margin-top:8px">After (suggested)</div><pre>{fix_after}</pre>'
                    if fix_after else ""
                )
                summary_block = f'<div class="fixsum"><strong>{fix_summary}</strong></div>' if fix_summary else ""
                items.append(
                    f'<div class="finding"><div class="fhead"><span class="sev {sev_cls}">{sev}</span> '
                    f'<span class="fnum">#{i}</span> <span class="fproblem">{problem}</span>{loc}</div>'
                    f'<div class="fbody"><div class="code"><div class="lab">Offending code (before)</div>'
                    f'<pre>{snip or "<em>page-level check</em>"}</pre></div>'
                    f'<div class="fix">{summary_block}<div class="lab">How to fix</div><p>{fix_how}</p>{after_block}</div></div></div>'
                )
            groups_html.append(
                f'<h4>Level {lv} <span class="cnt">({len(lv_f)})</span></h4>'
                + "\n".join(items)
            )
        pages_html.append(
            f'<section class="page" id="{page_id}">'
            f'<div class="page-head"><span class="page-num">Page {idx:02d}</span>'
            f'<span class="page-score" style="color:{score_color}">{score}<small>/100</small></span></div>'
            f'<h3>{title}</h3>'
            f'<div class="meta"><a href="{url}">{url}</a> · '
            f'{len(findings)} finding{"s" if len(findings) != 1 else ""}</div>'
            + ("".join(groups_html) if groups_html else '<p class="ok">No failed checks on this page.</p>')
            + "</section>"
        )

    print_js = "<script>window.addEventListener('load',()=>setTimeout(()=>window.print(),400));</script>" if print else ""

    avg_score_color = "#16a34a" if avg >= 90 else "#a16207" if avg >= 70 else "#b91c1c"
    cover_grade = "EXCELLENT" if avg >= 90 else "NEEDS WORK" if avg >= 70 else "AT RISK"
    generated_date = datetime.now(timezone.utc).strftime("%B %d, %Y")
    generated_iso = datetime.now(timezone.utc).isoformat(timespec="seconds")

    html_doc = f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8" />
<title>Accessibility Report — {h(base_url or run_id)}</title>
<style>
  *,*::before,*::after{{box-sizing:border-box}}
  :root{{--ink:#0f172a;--mute:#64748b;--line:#e2e8f0;--gold:#0f172a;--bg:#fff}}
  html,body{{background:#f1f5f9}}
  body{{font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;color:var(--ink);margin:0;padding:0;line-height:1.5;-webkit-print-color-adjust:exact;print-color-adjust:exact}}
  .sheet{{background:#fff;max-width:210mm;margin:24px auto;padding:22mm 18mm;box-shadow:0 1px 4px rgba(15,23,42,.08);position:relative}}
  .sheet + .sheet{{margin-top:18px}}
  h1{{font-size:28px;margin:0 0 4px;letter-spacing:-0.02em}}
  h2{{font-size:13px;text-transform:uppercase;letter-spacing:.18em;color:var(--gold);margin:24px 0 12px;border-bottom:1px solid var(--line);padding-bottom:6px}}
  h3{{font-size:15px;margin:6px 0 4px;word-break:break-word}}
  h4{{font-size:12px;text-transform:uppercase;letter-spacing:.18em;color:#475569;margin:14px 0 6px}}
  .kicker{{text-transform:uppercase;letter-spacing:.22em;color:var(--gold);font-size:11px;font-weight:600;margin-bottom:6px}}
  .meta{{font-size:11px;color:var(--mute);margin-bottom:6px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;word-break:break-all}}
  .meta a{{color:#475569;text-decoration:none}}
  .stats{{display:grid;grid-template-columns:repeat(4,1fr);gap:12px;margin:12px 0 8px}}
  .stat{{border:1px solid var(--line);border-radius:4px;padding:10px 12px;background:#fafafa}}
  .stat .l{{font-size:10px;text-transform:uppercase;letter-spacing:.18em;color:var(--mute);font-weight:600}}
  .stat .v{{font-size:24px;font-weight:700;font-variant-numeric:tabular-nums;margin-top:2px}}
  .bar{{height:6px;background:var(--line);border-radius:3px;overflow:hidden;margin-top:4px}}
  .bar .fill{{height:100%}}
  .wcag-row{{display:flex;gap:12px;align-items:center;margin:8px 0;font-size:12px}}
  .wcag-row .lbl{{width:80px;font-weight:600;color:#475569;text-transform:uppercase;letter-spacing:.18em;font-size:10px}}
  .wcag-row .pct{{width:50px;text-align:right;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-weight:600}}
  .wcag-row .bar{{flex:1}}
  .page{{margin:18px 0;padding:14px 16px;border:1px solid var(--line);border-radius:4px;break-inside:avoid;page-break-inside:avoid}}
  .page-head{{display:flex;justify-content:space-between;align-items:baseline;margin-bottom:4px}}
  .page-num{{font-size:10px;text-transform:uppercase;letter-spacing:.22em;color:var(--mute);font-weight:600}}
  .page-score{{font-size:22px;font-weight:700;font-variant-numeric:tabular-nums}}
  .page-score small{{font-size:11px;color:var(--mute);font-weight:500}}
  .finding{{margin:6px 0;border:1px solid var(--line);border-radius:4px;overflow:hidden;break-inside:avoid;page-break-inside:avoid}}
  .fhead{{padding:8px 10px;background:#fafafa;display:flex;gap:8px;align-items:baseline;flex-wrap:wrap;font-size:12px}}
  .fhead .sev{{font-size:10px;text-transform:uppercase;letter-spacing:.18em;font-weight:700;padding:2px 6px;border-radius:3px}}
  .sev-crit{{background:#fee2e2;color:#b91c1c}}
  .sev-high{{background:#ffedd5;color:#c2410c}}
  .sev-med{{background:rgba(236,187,104,.18);color:#a16207}}
  .sev-low{{background:#e0f2fe;color:#0369a1}}
  .fnum{{color:var(--mute);font-size:10px;font-weight:600}}
  .fproblem{{font-weight:500;color:var(--ink);flex:1;min-width:200px}}
  .sel{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;color:#475569;font-size:11px}}
  .line{{color:#94a3b8;font-size:10px;font-family:ui-monospace,SFMono-Regular,Menlo,monospace}}
  .fbody{{display:grid;grid-template-columns:1fr 1fr;gap:0;border-top:1px solid var(--line)}}
  .fbody .code{{padding:10px 12px;background:#f8fafc;border-right:1px solid var(--line)}}
  .fbody .fix{{padding:10px 12px;background:#f0fdf4}}
  .lab{{font-size:10px;text-transform:uppercase;letter-spacing:.18em;color:var(--mute);font-weight:600;margin-bottom:6px}}
  pre{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px;color:#1e293b;background:#fff;border:1px solid var(--line);padding:8px;border-radius:3px;white-space:pre-wrap;word-break:break-all;margin:0;line-height:1.45}}
  .fbody p{{margin:0;font-size:12px;color:#1e293b}}
  .ok{{color:#16a34a;font-size:12px}}
  .cnt{{color:#94a3b8;font-weight:400}}
  code{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;font-size:11px}}

  /* Cover page */
  .cover{{min-height:calc(297mm - 44mm);display:flex;flex-direction:column;justify-content:space-between;padding:18mm 12mm}}
  .cover-top{{display:flex;justify-content:space-between;align-items:flex-start}}
  .cover-brand{{display:flex;align-items:center;gap:10px}}
  .cover-brand img{{height:32px;width:auto}}
  .cover-brand .wm{{font-weight:700;letter-spacing:-0.01em;font-size:18px;color:var(--ink)}}
  .cover-stamp{{font-size:10px;text-transform:uppercase;letter-spacing:.22em;color:var(--mute);text-align:right}}
  .cover-stamp strong{{display:block;color:var(--gold);font-size:11px;margin-bottom:2px}}
  .cover-middle{{padding:40px 0}}
  .cover-eyebrow{{font-size:11px;text-transform:uppercase;letter-spacing:.28em;color:var(--gold);font-weight:600;margin-bottom:14px}}
  .cover-title{{font-size:48px;font-weight:700;letter-spacing:-0.025em;line-height:1.05;margin:0 0 18px;color:var(--ink)}}
  .cover-site{{font-size:18px;color:#334155;word-break:break-all;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;background:#f8fafc;border:1px solid var(--line);border-left:3px solid var(--gold);padding:12px 14px;border-radius:3px}}
  .cover-hero{{display:grid;grid-template-columns:1.2fr 1fr;gap:24px;margin-top:32px;align-items:end}}
  .cover-score{{border:1px solid var(--line);border-radius:6px;padding:20px;background:linear-gradient(180deg,#fff 0%,#f8fafc 100%)}}
  .cover-score .l{{font-size:10px;text-transform:uppercase;letter-spacing:.22em;color:var(--mute);font-weight:600;margin-bottom:8px}}
  .cover-score .v{{font-size:72px;font-weight:700;line-height:1;font-variant-numeric:tabular-nums;color:{avg_score_color}}}
  .cover-score .v small{{font-size:18px;color:var(--mute);font-weight:500}}
  .cover-score .grade{{font-size:11px;text-transform:uppercase;letter-spacing:.22em;font-weight:700;color:{avg_score_color};margin-top:6px}}
  .cover-facts{{display:flex;flex-direction:column;gap:10px}}
  .cover-fact{{display:flex;justify-content:space-between;border-bottom:1px solid var(--line);padding-bottom:6px;font-size:12px}}
  .cover-fact .k{{color:var(--mute);text-transform:uppercase;letter-spacing:.18em;font-size:10px;font-weight:600}}
  .cover-fact .v{{font-weight:600;color:var(--ink);font-variant-numeric:tabular-nums}}
  .cover-bottom{{display:flex;justify-content:space-between;align-items:flex-end;font-size:10px;color:var(--mute);text-transform:uppercase;letter-spacing:.18em;padding-top:18px;border-top:1px solid var(--line)}}

  /* Table of contents */
  .toc{{padding-top:8px}}
  .toc-row{{display:flex;align-items:baseline;gap:8px;text-decoration:none;color:var(--ink);padding:8px 0;border-bottom:1px dotted #cbd5e1;break-inside:avoid}}
  .toc-row:hover{{background:#fafafa}}
  .toc-num{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;color:var(--gold);font-weight:700;font-size:11px;min-width:28px}}
  .toc-title{{font-size:13px;color:var(--ink);font-weight:500;flex:0 1 auto;max-width:60%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
  .toc-dots{{flex:1;border-bottom:1px dotted #cbd5e1;margin:0 6px;transform:translateY(-3px);min-width:20px}}
  .toc-meta{{font-size:11px;color:var(--mute);font-family:ui-monospace,SFMono-Regular,Menlo,monospace;white-space:nowrap}}
  .toc-score{{font-weight:700}}

  /* Repeating print header/footer (Chromium repeats position:fixed on every page) */
  .print-header,.print-footer{{display:none}}

  @media print{{
    html,body{{background:#fff}}
    .sheet{{box-shadow:none;margin:0;padding:0;max-width:none}}
    .sheet + .sheet{{margin-top:0}}
    .page,.finding,.toc-row,.wcag-row,.stat{{break-inside:avoid;page-break-inside:avoid}}
    h2,h3{{break-after:avoid;page-break-after:avoid}}
    a{{color:var(--ink);text-decoration:none}}
    .cover{{page-break-after:always;break-after:page;min-height:0;padding:0}}
    .toc{{page-break-after:always;break-after:page}}
    .page-break{{page-break-before:always;break-before:page}}

    @page{{size:A4;margin:22mm 14mm 18mm 14mm}}
    @page:first{{margin:16mm 14mm}}

    .print-header,.print-footer{{display:block;position:fixed;left:14mm;right:14mm;font-size:9px;text-transform:uppercase;letter-spacing:.18em;color:var(--mute)}}
    .print-header{{top:8mm;border-bottom:1px solid var(--line);padding-bottom:4mm;display:flex;justify-content:space-between;align-items:center}}
    .print-header .brand{{display:flex;align-items:center;gap:6px;font-weight:700;color:var(--ink);letter-spacing:0;text-transform:none;font-size:11px}}
    .print-header .brand img{{height:14px;width:auto}}
    .print-header .site{{font-family:ui-monospace,SFMono-Regular,Menlo,monospace;color:#475569;font-size:9px;text-transform:none;letter-spacing:0;max-width:55%;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}}
    .print-footer{{bottom:8mm;border-top:1px solid var(--line);padding-top:3mm;display:flex;justify-content:space-between}}
    .print-footer .confidential{{color:var(--gold);font-weight:700}}
    /* Hide repeating header on the cover page */
    .cover-host .print-header,.cover-host .print-footer{{display:none}}

    /* CSS page-counter footer (supported in Chromium when printing via PDF) */
    @page{{
      @bottom-right{{content:"Page " counter(page) " of " counter(pages);font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;font-size:9px;color:#64748b}}
      @bottom-left{{content:"PHTN.AI · Accessibility Audit";font-family:-apple-system,BlinkMacSystemFont,"Segoe UI",Roboto,sans-serif;font-size:9px;color:#64748b}}
    }}
    @page:first{{@bottom-right{{content:""}} @bottom-left{{content:""}}}}
  }}
</style>
</head><body>
<div class="print-header" aria-hidden="true">
  <span class="brand"><img src="{LOGO_DATA_URI}" alt="" />PHTN.AI</span>
  <span class="site">{h(base_url or run_id)}</span>
</div>
<div class="print-footer" aria-hidden="true">
  <span>PHTN.AI Accessibility Audit</span>
  <span class="confidential">Confidential — {generated_date}</span>
</div>

<!-- COVER -->
<section class="sheet cover cover-host">
  <div class="cover-top">
    <div class="cover-brand">
      <img src="{LOGO_DATA_URI}" alt="PHTN.AI" />
    </div>
    <div class="cover-stamp"><strong>Confidential</strong>Accessibility Audit · {generated_date}</div>
  </div>
  <div class="cover-middle">
    <div class="cover-eyebrow">WCAG 2.2 Conformance Report</div>
    <h1 class="cover-title">Accessibility<br/>Audit</h1>
    <div class="cover-site">{h(base_url or "—")}</div>
    <div class="cover-hero">
      <div class="cover-score">
        <div class="l">Average Score</div>
        <div class="v">{avg}<small>/100</small></div>
        <div class="grade">{cover_grade}</div>
      </div>
      <div class="cover-facts">
        <div class="cover-fact"><span class="k">Pages audited</span><span class="v">{overall.get('pages_count', len(audit_pages))}</span></div>
        <div class="cover-fact"><span class="k">Total findings</span><span class="v">{total_findings}</span></div>
        <div class="cover-fact"><span class="k">WCAG A</span><span class="v">{wcag.get('A', 0)}%</span></div>
        <div class="cover-fact"><span class="k">WCAG AA</span><span class="v">{wcag.get('AA', 0)}%</span></div>
        <div class="cover-fact"><span class="k">WCAG AAA</span><span class="v">{wcag.get('AAA', 0)}%</span></div>
      </div>
    </div>
  </div>
  <div class="cover-bottom">
    <span>Run {h(run_id)}</span>
    <span>Generated {generated_iso}</span>
  </div>
</section>

<!-- TABLE OF CONTENTS -->
<section class="sheet">
  <div class="kicker">PHTN.AI Accessibility Audit</div>
  <h1 style="font-size:22px;margin-bottom:6px">Table of contents</h1>
  <div class="meta">{len(audit_pages)} audited page{"s" if len(audit_pages) != 1 else ""} · click any row to jump</div>
  <h2>Site overview</h2>
  <a class="toc-row" href="#overview"><span class="toc-num">·</span><span class="toc-title">Site overview &amp; WCAG conformance</span><span class="toc-dots"></span><span class="toc-meta">overview</span></a>
  <a class="toc-row" href="#severity"><span class="toc-num">·</span><span class="toc-title">Findings by severity</span><span class="toc-dots"></span><span class="toc-meta">summary</span></a>
  <h2>Per-page details</h2>
  <div class="toc">
    {"".join(toc_rows) if toc_rows else '<p class="meta">No audited pages.</p>'}
  </div>
</section>

<!-- BODY -->
<section class="sheet">
  <div class="kicker">PHTN.AI Accessibility Audit</div>
  <h1 style="font-size:22px">Site overview</h1>
  <div class="meta">Run <code>{h(run_id)}</code> · Site <a href="{h(base_url)}">{h(base_url or "—")}</a> · Status {h(run['status'])}</div>

  <h2 id="overview">Site Overview</h2>
  <div class="stats">
    <div class="stat"><div class="l">Pages audited</div><div class="v">{overall.get('pages_count', len(audit_pages))}</div></div>
    <div class="stat"><div class="l">Average score</div><div class="v" style="color:{avg_score_color}">{avg}</div></div>
    <div class="stat"><div class="l">Total findings</div><div class="v">{total_findings}</div></div>
    <div class="stat"><div class="l">Status</div><div class="v" style="font-size:14px;text-transform:uppercase;letter-spacing:.18em">{h(run['status'])}</div></div>
  </div>
  <h2>WCAG 2.2 Conformance</h2>
  <div class="wcag-row"><div class="lbl">Level A</div>{_bar(wcag.get('A', 0))}<div class="pct">{wcag.get('A', 0)}%</div></div>
  <div class="wcag-row"><div class="lbl">Level AA</div>{_bar(wcag.get('AA', 0))}<div class="pct">{wcag.get('AA', 0)}%</div></div>
  <div class="wcag-row"><div class="lbl">Level AAA</div>{_bar(wcag.get('AAA', 0))}<div class="pct">{wcag.get('AAA', 0)}%</div></div>

  <h2 id="severity">Findings by severity</h2>
  <div class="stats">
    <div class="stat"><div class="l">Critical</div><div class="v" style="color:#b91c1c">{by_sev.get('Critical', 0)}</div></div>
    <div class="stat"><div class="l">High</div><div class="v" style="color:#c2410c">{by_sev.get('High', 0)}</div></div>
    <div class="stat"><div class="l">Medium</div><div class="v" style="color:#a16207">{by_sev.get('Medium', 0)}</div></div>
    <div class="stat"><div class="l">Low</div><div class="v" style="color:#0369a1">{by_sev.get('Low', 0)}</div></div>
  </div>
</section>

<section class="sheet page-break">
  <div class="kicker">PHTN.AI Accessibility Audit</div>
  <h1 style="font-size:22px">Per-page details</h1>
  <div class="meta">{len(audit_pages)} page{"s" if len(audit_pages) != 1 else ""} audited against WCAG 2.2 levels A / AA / AAA</div>
  {"".join(pages_html) if pages_html else "<p>No audited pages.</p>"}
</section>
{print_js}
</body></html>"""
    headers = {}
    if download:
        headers["Content-Disposition"] = f'attachment; filename="{run_id}-accessibility.html"'
    elif not print:
        headers["Content-Disposition"] = f'inline; filename="{run_id}-accessibility.html"'
    return HTMLResponse(content=html_doc, headers=headers)


@app.get("/api/runs/{run_id}/report.pdf")
def download_pdf_report(run_id: str, user: dict = Depends(current_user)):
    """Generate a real PDF (server-side, via fpdf2) of the accessibility report."""
    from fpdf import FPDF

    with conn() as c, c.cursor() as cur:
        cur.execute("SELECT product, status, started_at FROM runs WHERE id=%s", (run_id,))
        run = cur.fetchone()
        if not run:
            raise HTTPException(404, "run not found")
        cur.execute(
            "SELECT payload FROM run_events WHERE run_id=%s ORDER BY id",
            (run_id,),
        )
        events = cur.fetchall()

    audit_pages: list[dict] = []
    overall: dict = {}
    base_url = ""
    for ev in events:
        p = ev["payload"] or {}
        if not isinstance(p, dict):
            continue
        if isinstance(p.get("audit_pages"), list) and p["audit_pages"]:
            audit_pages = p["audit_pages"]
        if isinstance(p.get("overall"), dict):
            overall = p["overall"]
        if isinstance(p.get("base_url"), str) and p["base_url"]:
            base_url = p["base_url"]

    if not audit_pages:
        raise HTTPException(404, "no accessibility report data on this run")

    def _safe(s: str, max_token: int = 60) -> str:
        # fpdf2 default Helvetica is latin-1 only; substitute non-encodable chars.
        s = (s or "").encode("latin-1", "replace").decode("latin-1")
        # Break long unbreakable tokens so multi_cell can wrap them (otherwise
        # fpdf2 raises "Not enough horizontal space to render a single character").
        out = []
        for tok in s.split(" "):
            while len(tok) > max_token:
                out.append(tok[:max_token])
                tok = tok[max_token:]
            out.append(tok)
        return " ".join(out)

    pdf = FPDF(format="A4", unit="mm")
    pdf.set_auto_page_break(auto=True, margin=18)
    pdf.add_page()

    # ---- Cover header
    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(15, 23, 42)
    pdf.cell(0, 12, _safe("Accessibility Report"), ln=1)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(100, 116, 139)
    pdf.cell(0, 6, _safe(f"Run {run_id}"), ln=1)
    pdf.cell(0, 6, _safe(f"Site: {base_url or '—'}"), ln=1)
    pdf.cell(0, 6, _safe(f"Generated: {datetime.now(timezone.utc).isoformat()}"), ln=1)
    pdf.ln(4)

    # ---- Site overview
    pdf.set_font("Helvetica", "B", 13)
    pdf.set_text_color(236, 187, 104)
    pdf.cell(0, 8, _safe("Site Overview"), ln=1)
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(15, 23, 42)
    wcag = overall.get("wcag") or {"A": 0, "AA": 0, "AAA": 0}
    sev = overall.get("by_severity") or {}
    pdf.cell(0, 5, _safe(f"Pages audited: {overall.get('pages_count', len(audit_pages))}"), ln=1)
    pdf.cell(0, 5, _safe(f"Average score: {overall.get('avg_score', 0)} / 100"), ln=1)
    pdf.cell(0, 5, _safe(f"Findings total: {overall.get('findings_total', 0)}"), ln=1)
    pdf.cell(0, 5, _safe(f"WCAG pass rate — A: {wcag.get('A',0)}%  AA: {wcag.get('AA',0)}%  AAA: {wcag.get('AAA',0)}%"), ln=1)
    pdf.cell(0, 5, _safe(
        f"Severity — Critical: {sev.get('Critical',0)}  High: {sev.get('High',0)}  "
        f"Medium: {sev.get('Medium',0)}  Low: {sev.get('Low',0)}"
    ), ln=1)
    pdf.ln(4)

    # ---- Per-page sections
    for pg in audit_pages:
        pdf.set_font("Helvetica", "B", 12)
        pdf.set_text_color(15, 23, 42)
        title = pg.get("title") or pg.get("url", "")
        pdf.multi_cell(0, 6, _safe(title), new_x="LMARGIN", new_y="NEXT")
        pdf.set_font("Helvetica", "", 9)
        pdf.set_text_color(100, 116, 139)
        pdf.multi_cell(0, 4.5, _safe(pg.get("url", "")), new_x="LMARGIN", new_y="NEXT")
        score = pg.get("score", 0)
        n_findings = len(pg.get("findings") or [])
        pdf.cell(0, 5, _safe(f"Score: {score}/100   ·   Findings: {n_findings}"), ln=1)
        pdf.ln(1)

        findings = pg.get("findings") or []
        groups: dict[str, list[dict]] = {"A": [], "AA": [], "AAA": []}
        for f in findings:
            groups.setdefault(f.get("wcag_level", "A"), []).append(f)

        for lv in ("A", "AA", "AAA"):
            lv_f = groups.get(lv, [])
            if not lv_f:
                continue
            pdf.set_font("Helvetica", "B", 10)
            pdf.set_text_color(71, 85, 105)
            pdf.cell(0, 6, _safe(f"Level {lv}  ({len(lv_f)} finding{'s' if len(lv_f) != 1 else ''})"), ln=1)
            for i, f in enumerate(lv_f, 1):
                pdf.set_font("Helvetica", "B", 9)
                pdf.set_text_color(15, 23, 42)
                sev_lbl = f.get("severity", "Info")
                problem = f.get("problem", "")
                pdf.multi_cell(0, 5, _safe(f"  {i}. [{sev_lbl}] {problem}"), new_x="LMARGIN", new_y="NEXT")
                pdf.set_font("Helvetica", "", 8)
                pdf.set_text_color(100, 116, 139)
                sel = f.get("selector") or ""
                line = f.get("line") or 0
                if sel or line:
                    pdf.multi_cell(0, 4, _safe(f"     selector: {sel}   line: {line}"), new_x="LMARGIN", new_y="NEXT")
                snip = (f.get("snippet") or "").strip()
                if snip:
                    pdf.set_font("Courier", "", 8)
                    pdf.set_text_color(30, 41, 59)
                    pdf.multi_cell(0, 4, _safe("     before: " + snip[:300]), new_x="LMARGIN", new_y="NEXT")
                fix = f.get("fix")
                pdf.set_font("Helvetica", "", 8)
                pdf.set_text_color(22, 101, 52)
                if isinstance(fix, dict):
                    pdf.multi_cell(0, 4, _safe(f"     fix: {fix.get('summary','')} — {fix.get('how_to_fix','')}"), new_x="LMARGIN", new_y="NEXT")
                    after = (fix.get("after") or "").strip()
                    if after:
                        pdf.set_font("Courier", "", 8)
                        pdf.set_text_color(22, 101, 52)
                        pdf.multi_cell(0, 4, _safe("     after:  " + after[:300]), new_x="LMARGIN", new_y="NEXT")
                elif fix:
                    pdf.multi_cell(0, 4, _safe(f"     fix: {fix}"), new_x="LMARGIN", new_y="NEXT")
                pdf.ln(1)
        pdf.ln(3)

    raw = pdf.output(dest="S")
    pdf_bytes = bytes(raw) if isinstance(raw, (bytes, bytearray)) else raw.encode("latin-1")
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{run_id}-accessibility.pdf"'},
    )


@app.get("/api/runs/{run_id}/events")
def list_events(run_id: str, user: dict = Depends(current_user)) -> list[dict]:
    with conn() as c, c.cursor() as cur:
        cur.execute(
            "SELECT id,ts,node,event_type,payload FROM run_events WHERE run_id=%s ORDER BY id",
            (run_id,),
        )
        return [dict(r) for r in cur.fetchall()]


# Endpoint used by super-agent / sub-agents to append run events.
@app.post("/api/internal/runs/{run_id}/events")
def append_event(request: Request, run_id: str, body: dict = Body(...)) -> dict:
    # Internal endpoint — gated by INTERNAL_TOKEN header (X-Internal-Token).
    # Fail-closed in production: if INTERNAL_TOKEN is set, the header must match.
    # If unset, only allow in dev mode (INTERNAL_ALLOW_UNAUTH=1) to keep local loop working.
    token = os.environ.get("INTERNAL_TOKEN", "")
    if token:
        if request.headers.get("x-internal-token") != token:
            raise HTTPException(401, "internal token mismatch")
    elif os.environ.get("INTERNAL_ALLOW_UNAUTH", "1") != "1":
        raise HTTPException(401, "internal endpoint unauthenticated and INTERNAL_TOKEN not set")
    node = body.get("node", "unknown")
    event_type = body.get("event_type", "log")
    payload = body.get("payload", {})
    with conn() as c, c.cursor() as cur:
        cur.execute(
            "INSERT INTO run_events(run_id,node,event_type,payload) VALUES (%s,%s,%s,%s) RETURNING id,ts",
            (run_id, node, event_type, json.dumps(payload)),
        )
        ev = cur.fetchone()
        if event_type in ("succeeded", "failed"):
            cur.execute(
                "UPDATE runs SET status=%s, finished_at=NOW(), result=%s WHERE id=%s",
                (event_type, json.dumps(payload), run_id),
            )
    return {"id": ev["id"], "ts": ev["ts"].isoformat()}


@app.websocket("/api/runs/{run_id}/stream")
async def stream_run(websocket: WebSocket, run_id: str) -> None:
    await websocket.accept()
    # Auth: read cookie from headers
    cookie_header = websocket.headers.get("cookie", "")
    cookies = dict(
        (kv.split("=", 1) + [""])[:2] for kv in (c.strip() for c in cookie_header.split(";")) if "=" in kv
    )
    from auth import _resolve_user, default_user  # type: ignore

    user = _resolve_user(cookies.get(SESSION_COOKIE)) or default_user()

    # Confirm the run exists before streaming, otherwise the loop would spin forever.
    with conn() as c, c.cursor() as cur:
        cur.execute("SELECT 1 FROM runs WHERE id=%s", (run_id,))
        if not cur.fetchone():
            await websocket.close(code=4404)
            return

    last_id = 0
    try:
        while True:
            with conn() as c, c.cursor() as cur:
                cur.execute(
                    "SELECT id,ts,node,event_type,payload FROM run_events WHERE run_id=%s AND id>%s ORDER BY id",
                    (run_id, last_id),
                )
                rows = cur.fetchall()
                cur.execute("SELECT status FROM runs WHERE id=%s", (run_id,))
                status_row = cur.fetchone()
            for r in rows:
                last_id = r["id"]
                await websocket.send_json(
                    {
                        "id": r["id"],
                        "ts": r["ts"].isoformat(),
                        "node": r["node"],
                        "event_type": r["event_type"],
                        "payload": r["payload"],
                    }
                )
            if status_row and status_row["status"] in ("succeeded", "failed", "cancelled"):
                await websocket.send_json({"event_type": "terminal", "status": status_row["status"]})
                break
            import asyncio

            await asyncio.sleep(0.5)
    except WebSocketDisconnect:
        return
