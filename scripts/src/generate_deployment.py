"""Generate `deployment/` — fully self-contained, Docker-ready copies of every
PHTN.AI artifact (each sub-agent, super-agent, backend, frontend) so each one
can be built into its own image and deployed as an isolated container.

Every container listens on port 8080 internally. Service-to-service
addressing uses the container/service name with the same 8080 port
(e.g. ``http://reqdsgn-requirements-generator-agent:8080``).

Idempotent. Re-run any time: it wipes `deployment/` and rebuilds.

Produces (under `deployment/`):

    sub-agents/<product>/<agent>/
        ... copy of agents/<product>/sub-agents/<agent>/ ...
        shared/                  inlined copy of lib/agent_shared/
        src/run_agent.py         rewritten to point at local shared/ and
                                 force port 8080
        Dockerfile               multi-stage, non-root, HEALTHCHECK
        .dockerignore
        requirements.txt
        CONFIGMAP.md             DevOps reference for k8s ConfigMap + Secret

    super-agents/<product>/
        ... full copy of agents/<product>/super-agent/ ...
            phtnai/{PHTN-SCHEMA.json, PHTN-SUPER-AGENT.json}
            dashboard/ deploy/ docs/ langgraph/ mock-agents/
            scripts/ templates/ tests/
        super_agent.py           inlined from lib/super_agent_runtime/,
                                 reads phtnai/PHTN-SCHEMA.json and endpoints.json;
                                 BFF_URL defaults to http://oreilly-backend:8080;
                                 AGENT_URL_<NAME> env vars override endpoints
        endpoints.json           {agent_id|dir: "http://<svc>:8080"} map
        Dockerfile               multi-stage, non-root, HEALTHCHECK
        .dockerignore
        requirements.txt
        CONFIGMAP.md

    backend/
        ... copy of artifacts/api-server/ ...
        catalog/                 inlined per-product schemas + manifests
        Dockerfile               multi-stage, non-root, HEALTHCHECK
        .dockerignore
        CONFIGMAP.md

    frontend/
        ... copy of artifacts/web/ ...
        vendor/{api-client-react,api-spec,api-zod,db}/  inlined workspace libs
        Dockerfile               multi-stage pnpm build → nginx on :8080,
                                 USER nginx, HEALTHCHECK
        .dockerignore
        nginx.conf

    docker-compose.yml           bring up every container locally
    BRANCHING.md                 DevOps branch-push reference
    README.md                    build + run instructions
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DEPLOY = ROOT / "deployment"
AGENTS = ROOT / "agents"
LIB = ROOT / "lib"
ARTIFACTS = ROOT / "artifacts"

# Every container binds to this single internal port.
CONTAINER_PORT = 8080

# k8s Service name for the backend pod (used as BFF_URL default).
BACKEND_K8S_SVC = "oreilly-backend"

# Sub-agents that call OpenAI and therefore REQUIRE the key at boot.
LLM_SUB_AGENTS = {
    "a11y_reporter_agent",
    "requirements_generator_agent",
    "design_generator_agent",
    "testcase_generator_agent",
    "automation_generator_agent",
    "gap_analyzer_agent",
    "code_scanner_agent",
    "pr_diff_analyzer_agent",
    "feature_graph_builder_agent",
    "regression_selector_agent",
}

# Sub-agents in these products that call GitHub API (need GITHUB_TOKEN in prod).
GITHUB_PRODUCTS = {"prregression"}

# ---- Dockerfile templates ---------------------------------------------------

DOCKERIGNORE = """\
__pycache__/
*.pyc
*.pyo
*.egg-info/
.env
.env.*
tests/
.git/
docs/
*.md
"""

# Python multi-stage: builder installs deps under /install; runtime copies
# them and runs as non-root "app" user.  curl is added for HEALTHCHECK.
PY_DOCKERFILE = """\
# --- build stage ---
FROM python:3.12-slim AS builder
WORKDIR /build
RUN pip install --upgrade pip --no-cache-dir
COPY requirements.txt ./
RUN pip install --no-cache-dir --prefix=/install -r requirements.txt

# --- runtime stage ---
FROM python:3.12-slim
RUN apt-get update && apt-get install -y --no-install-recommends curl \\
    && rm -rf /var/lib/apt/lists/*
RUN addgroup --system app && adduser --system --ingroup app app
WORKDIR /app
COPY --from=builder /install /usr/local
COPY . .
ENV PYTHONUNBUFFERED=1
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 \\
    CMD curl -fsS http://localhost:8080/health || exit 1
USER app
CMD {cmd}
"""

SUB_AGENT_REQS = """\
fastapi==0.115.6
uvicorn[standard]==0.34.0
httpx==0.28.1
pydantic==2.10.3
openai==1.59.6
beautifulsoup4==4.12.3
playwright==1.49.1
"""

SUPER_REQS = """\
fastapi==0.115.6
uvicorn[standard]==0.34.0
httpx==0.28.1
pydantic==2.10.3
"""

# ---- helpers ----------------------------------------------------------------


def _k8s_svc_name(product: str, agent_dir_name: str) -> str:
    """Compute the oreilly-<product>-<agent> branch / k8s Service name.

    The task's branch naming convention strips the trailing ``_agent`` from the
    directory name so the branch stays readable:
        site_crawler_agent  →  oreilly-accessibility-site-crawler
        requirements_generator_agent  →  oreilly-reqdsgn-requirements-generator
    """
    short = agent_dir_name
    if short.endswith("_agent"):
        short = short[:-6]
    return f"oreilly-{product}-{short.replace('_', '-')}"


def wipe_and_mk(d: Path) -> None:
    if d.exists():
        shutil.rmtree(d)
    d.mkdir(parents=True)


def copy_tree(src: Path, dst: Path, ignore_pyc: bool = True) -> None:
    def _ig(_dirpath: str, names: list[str]) -> list[str]:
        out: list[str] = []
        for n in names:
            if n in ("__pycache__", "node_modules", ".pytest_cache", "test-reports", "tests", "dist", ".vite"):
                out.append(n)
            elif ignore_pyc and n.endswith((".pyc", ".pyo")):
                out.append(n)
        return out
    shutil.copytree(src, dst, ignore=_ig)


def write(p: Path, body: str) -> None:
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(body)


def write_env_file(unit_dir: Path, env: dict[str, str]) -> None:
    """Write a .env file the docker-compose stack and standalone `docker run`
    invocations can both consume."""
    lines = [f"{k}={v}" for k, v in env.items()]
    (unit_dir / ".env.example").write_text("\n".join(lines) + "\n")


# ---- CONFIGMAP.md generators -----------------------------------------------


def gen_configmap_sub_agent(out: Path, product: str, agent_name: str) -> None:
    is_llm = agent_name in LLM_SUB_AGENTS
    needs_github = product in GITHUB_PRODUCTS

    configmap_vars = [
        ("PHTNAI_OPENAI_MODEL", "gpt-4o-mini", "Default LLM model"),
        ("MAX_CONCURRENT_REQUESTS", "50", "Max in-flight HTTP requests"),
        ("HTTPX_MAX_CONNECTIONS", "100", "httpx connection pool size"),
        ("HTTPX_MAX_KEEPALIVE_CONNECTIONS", "20", "httpx keep-alive pool size"),
        ("HTTPX_KEEPALIVE_EXPIRY", "30", "httpx keep-alive expiry seconds"),
        ("IO_THREAD_POOL_SIZE", "10", "Thread pool size for sync I/O"),
        ("SHUTDOWN_TIMEOUT_SECONDS", "15", "Graceful shutdown timeout"),
        ("PHTN_MOCK_LLM_ENABLED", "false", "Set true to use mock LLM responses (testing only)"),
        ("PHTNAI_PUBLIC_HOST", "<cluster-ingress-hostname>", "Public hostname for agent card URLs"),
    ]
    secret_vars = []
    if is_llm:
        secret_vars.append(("OPENAI_API_KEY", "OpenAI API key for LLM calls"))
    if needs_github:
        secret_vars.append(("GITHUB_TOKEN", "GitHub personal access token for repo API calls"))

    svc_name = _k8s_svc_name(product, agent_name)

    # kubectl create configmap: all lines except last need trailing \
    cm_kv = [f"    {k}={v}" for k, v, _ in configmap_vars]
    cm_cmd_lines = " \\\n".join(cm_kv)
    cm_desc = "\n".join(f"| `{k}` | `{v}` | {d} |" for k, v, d in configmap_vars)

    if secret_vars:
        secret_kv = [f"    --from-literal={k}=REPLACE_ME" for k, _ in secret_vars]
        secret_cmd = (
            f"kubectl create secret generic {svc_name}-secret \\\n"
            + " \\\n".join(secret_kv)
        )
        secret_desc = "\n".join(f"| `{k}` | {d} |" for k, d in secret_vars)
    else:
        secret_cmd = f"# No secrets required for {svc_name}."
        secret_desc = "_None required._"

    content = f"""# CONFIGMAP.md — `{svc_name}`

DevOps reference for k8s ConfigMap and Secret objects for this pod.

> **Source of truth**: `agents/{product}/sub-agents/{agent_name}/`  
> **Re-generate**: `python3 scripts/src/generate_deployment.py`

---

## Section 1 — ConfigMap (non-sensitive, safe to commit)

```bash
kubectl create configmap {svc_name}-config \\
{cm_cmd_lines}
```

| Variable | Default | Description |
|---|---|---|
{cm_desc}

---

## Section 2 — Secret (sensitive — do NOT commit values)

```bash
{secret_cmd}
```

| Variable | Description |
|---|---|
{secret_desc}

---

## Health check

```
GET http://{svc_name}:8080/health
```

## Agent card

```
GET http://{svc_name}:8080/.well-known/agent-card.json
```
"""
    (out / "CONFIGMAP.md").write_text(content)


def gen_configmap_super_agent(out: Path, product: str, agent_names: list[str]) -> None:
    svc_name = f"oreilly-{product}-super-agent"

    agent_url_vars = []
    for a in agent_names:
        k8s = _k8s_svc_name(product, a)
        # env key uses the full dir name uppercased so it matches endpoints.json keys
        k = f"AGENT_URL_{a.upper()}"
        v = f"http://{k8s}:8080"
        agent_url_vars.append((k, v, f"k8s Service URL for {a}"))

    configmap_vars = [
        ("PHTNAI_PRODUCT", product, "Which product this super-agent orchestrates"),
        ("BFF_URL", f"http://{BACKEND_K8S_SVC}:8080", "Backend BFF URL for event streaming"),
    ] + agent_url_vars

    cm_kv = [f"    {k}={v}" for k, v, _ in configmap_vars]
    cm_cmd_lines = " \\\n".join(cm_kv)
    cm_desc = "\n".join(f"| `{k}` | `{v}` | {d} |" for k, v, d in configmap_vars)

    content = f"""# CONFIGMAP.md — `{svc_name}`

DevOps reference for k8s ConfigMap and Secret objects for this pod.

> **Source of truth**: `agents/{product}/super-agent/`  
> **Re-generate**: `python3 scripts/src/generate_deployment.py`

---

## Section 1 — ConfigMap (non-sensitive, safe to commit)

```bash
kubectl create configmap {svc_name}-config \\
{cm_cmd_lines}
```

| Variable | Default | Description |
|---|---|---|
{cm_desc}

---

## Section 2 — Secret (sensitive — do NOT commit values)

```bash
kubectl create secret generic {svc_name}-secret \\
    --from-literal=OPENAI_API_KEY=REPLACE_ME \\
    --from-literal=INTERNAL_TOKEN=REPLACE_ME
```

| Variable | Description |
|---|---|
| `OPENAI_API_KEY` | OpenAI API key passed through to LLM sub-agents |
| `INTERNAL_TOKEN` | Shared secret for BFF internal event endpoint (optional but recommended) |

---

## Health check

```
GET http://{svc_name}:8080/health
```
"""
    (out / "CONFIGMAP.md").write_text(content)


def gen_configmap_backend(out: Path) -> None:
    content = f"""# CONFIGMAP.md — `oreilly-backend`

DevOps reference for k8s ConfigMap and Secret objects for this pod.

> **Source of truth**: `artifacts/api-server/`  
> **Re-generate**: `python3 scripts/src/generate_deployment.py`

---

## Section 1 — ConfigMap (non-sensitive, safe to commit)

```bash
kubectl create configmap oreilly-backend-config \\
    SUPER_AGENT_URL_ACCESSIBILITY=http://oreilly-accessibility-super-agent:8080 \\
    SUPER_AGENT_URL_REQDSGN=http://oreilly-reqdsgn-super-agent:8080 \\
    SUPER_AGENT_URL_PRREGRESSION=http://oreilly-prregression-super-agent:8080 \\
    COOKIE_SECURE=1 \\
    INTERNAL_ALLOW_UNAUTH=0
```

| Variable | Default | Description |
|---|---|---|
| `SUPER_AGENT_URL_ACCESSIBILITY` | `http://oreilly-accessibility-super-agent:8080` | k8s Service URL for accessibility orchestrator |
| `SUPER_AGENT_URL_REQDSGN` | `http://oreilly-reqdsgn-super-agent:8080` | k8s Service URL for req→design orchestrator |
| `SUPER_AGENT_URL_PRREGRESSION` | `http://oreilly-prregression-super-agent:8080` | k8s Service URL for PR regression orchestrator |
| `COOKIE_SECURE` | `1` | Set to 1 in production to require HTTPS cookies |
| `INTERNAL_ALLOW_UNAUTH` | `0` | Set to 1 only in dev to skip INTERNAL_TOKEN checks |

---

## Section 2 — Secret (sensitive — do NOT commit values)

```bash
kubectl create secret generic oreilly-backend-secret \\
    --from-literal=DATABASE_URL=REPLACE_ME \\
    --from-literal=SESSION_SECRET=REPLACE_ME \\
    --from-literal=OPENAI_API_KEY=REPLACE_ME \\
    --from-literal=INTERNAL_TOKEN=REPLACE_ME
```

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string (e.g. `postgres://user:pass@host:5432/db`) |
| `SESSION_SECRET` | Secret for signing session cookies (min 32 random chars) |
| `OPENAI_API_KEY` | OpenAI API key (used for token validation helpers) |
| `INTERNAL_TOKEN` | Shared secret checked on `/api/internal/*` routes |

---

## Health check

```
GET http://oreilly-backend:8080/api/healthz
```
"""
    (out / "CONFIGMAP.md").write_text(content)


def gen_configmap_frontend(out: Path) -> None:
    content = """\
# CONFIGMAP.md — `oreilly-frontend`

DevOps reference for k8s ConfigMap and Secret objects for this pod.

> **Source of truth**: `artifacts/web/`  
> **Re-generate**: `python3 scripts/src/generate_deployment.py`

---

## Section 1 — ConfigMap (non-sensitive, safe to commit)

The frontend is a static SPA served by nginx. All runtime config is baked in
at build time. The nginx reverse-proxy config routes `/api/*` to the backend
via the `backend` hostname (set in `nginx.conf`).

No ConfigMap entries are required for the frontend pod itself.

---

## Section 2 — Secret

No secrets required for the frontend pod.

---

## Health check

```
GET http://oreilly-frontend:8080/
```

## Notes

- nginx proxies `/api/` → `http://oreilly-backend:8080`
- All other paths serve the React SPA (`/index.html` fallback)
"""
    (out / "CONFIGMAP.md").write_text(content)


# ---- per-unit generators ---------------------------------------------------


# Startup env-var validation snippet (injected into Python entrypoints).
def _startup_guard(required_vars: list[str]) -> str:
    if not required_vars:
        return ""
    var_list = ", ".join(f'"{v}"' for v in required_vars)
    return f"""\

# --- startup env-var validation ---
import sys as _sys
_REQUIRED_ENV = [{var_list}]
_missing = [v for v in _REQUIRED_ENV if not __import__('os').environ.get(v)]
if _missing:
    print(f"[FATAL] Missing required environment variables: {{', '.join(_missing)}}", flush=True)
    _sys.exit(1)
# --- end validation ---
"""


def gen_sub_agent(product: str, agent_dir: Path) -> tuple[str, int]:
    """Copy one sub-agent, inline lib/agent_shared, rewrite run_agent.py."""
    name = agent_dir.name
    unit_name = f"{product}-{name}".replace("_", "-")
    out = DEPLOY / "sub-agents" / product / name
    copy_tree(agent_dir, out)

    # Inline lib/agent_shared into `shared/` next to src/.
    shared_src = LIB / "agent_shared"
    shared_dst = out / "shared"
    copy_tree(shared_src, shared_dst)

    # Force the manifest port to 8080 so serve_agent binds correctly.
    manifest_p = out / ".phtnai" / "PHTN-AGENT.json"
    if manifest_p.exists():
        m = json.loads(manifest_p.read_text())
        net = m.get("network") or {}
        net["endpoint"] = f"http://0.0.0.0:{CONTAINER_PORT}"
        m["network"] = net
        mcp = m.get("mcp") or {}
        server = mcp.get("server") or {}
        if server:
            server["port"] = CONTAINER_PORT
            mcp["server"] = server
            m["mcp"] = mcp
        a2a = m.get("a2a_protocol") or {}
        card = a2a.get("agent_card") or {}
        if card:
            card["url"] = f"http://{unit_name}:{CONTAINER_PORT}"
            a2a["agent_card"] = card
            m["a2a_protocol"] = a2a
        manifest_p.write_text(json.dumps(m, indent=2))

    # Determine which env vars are required at startup.
    required_vars: list[str] = []
    if name in LLM_SUB_AGENTS:
        required_vars.append("OPENAI_API_KEY")
    guard = _startup_guard(required_vars)

    # Rewrite run_agent.py so it doesn't reach into a repo root anymore.
    run_agent_body = f'''\
"""Standalone runtime entrypoint (self-contained — no shared lib outside this pod)."""
from __future__ import annotations

import sys
from pathlib import Path

_AGENT_DIR = Path(__file__).resolve().parent.parent
_SHARED = str((_AGENT_DIR / "shared").resolve())
_AGENT_SRC = str((_AGENT_DIR / "src").resolve())

for p in (_AGENT_SRC, _SHARED):
    if p in sys.path:
        sys.path.remove(p)
sys.path.insert(0, _AGENT_SRC)
sys.path.insert(0, _SHARED)
{guard}
from runtime import serve_agent  # noqa: E402

if __name__ == "__main__":
    serve_agent(_AGENT_DIR)
'''
    (out / "src" / "run_agent.py").write_text(run_agent_body)

    (out / "requirements.txt").write_text(SUB_AGENT_REQS)
    (out / "Dockerfile").write_text(
        PY_DOCKERFILE.format(cmd='["python", "src/run_agent.py"]')
    )
    (out / ".dockerignore").write_text(DOCKERIGNORE)

    env: dict[str, str] = {
        "PHTNAI_PRODUCT": product,
        "BFF_URL": f"http://{BACKEND_K8S_SVC}:8080",
        "OPENAI_API_KEY": "",
    }
    write_env_file(out, env)

    gen_configmap_sub_agent(out, product, name)

    return unit_name, CONTAINER_PORT


def gen_super_agent(product: str) -> tuple[str, int]:
    name = f"{product}-super-agent"
    unit_name = name.replace("_", "-")
    out = DEPLOY / "super-agents" / product
    wipe_and_mk(out)

    # Step 1: copy the FULL super-agent framework verbatim.
    super_src = AGENTS / product / "super-agent"
    if super_src.exists():
        for child in super_src.iterdir():
            dst = out / child.name
            if child.is_dir():
                copy_tree(child, dst)
            else:
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(child, dst)

    # Step 2: build endpoints.json.
    # Keys are agent_id and dir name; values use the oreilly-<product>-<agent>
    # k8s Service naming (no trailing -agent per branch naming convention).
    endpoints: dict[str, str] = {}
    agent_names: list[str] = []
    sub_root_src = AGENTS / product / "sub-agents"
    if sub_root_src.exists():
        for agent_dir in sorted(p for p in sub_root_src.iterdir() if p.is_dir() and not p.name.startswith("_")):
            m_path = agent_dir / ".phtnai" / "PHTN-AGENT.json"
            if not m_path.exists():
                continue
            m = json.loads(m_path.read_text())
            k8s = _k8s_svc_name(product, agent_dir.name)
            url = f"http://{k8s}:{CONTAINER_PORT}"
            aid = m.get("agent_id") or agent_dir.name
            endpoints[aid] = url
            endpoints[agent_dir.name] = url
            agent_names.append(agent_dir.name)
    (out / "endpoints.json").write_text(json.dumps(endpoints, indent=2))

    # Step 3: inline super_agent.py, patched for deployment.
    src = (LIB / "super_agent_runtime" / "super_agent.py").read_text()

    # NOTE: path resolution is no longer patched here. lib/super_agent_runtime/
    # super_agent.py is now deployment-native: it defines _BUNDLE_SCHEMA /
    # _BUNDLE_ENDPOINTS (siblings of super_agent.py) and auto-selects them when
    # present, so the bundle reads .phtnai/PHTN-SCHEMA.json + endpoints.json with
    # no rewrite. Re-introducing the old string-patch silently no-ops against the
    # current source shape and used to leave ENDPOINTS_PATH undefined.

    # Fix BFF_URL default to point at the k8s backend Service. The runtime now
    # uses _DEFAULT_BFF_URL both when BFF_URL is unset and when it is a non-URL
    # placeholder, so patching this one constant covers both cases.
    _bff_needle = '_DEFAULT_BFF_URL = "http://127.0.0.1:8080"'
    if src.count(_bff_needle) != 1:
        raise RuntimeError(
            "generate_deployment: expected exactly one _DEFAULT_BFF_URL line to rewrite in "
            "super_agent.py, found %d. The source shape drifted — fix the needle so the k8s "
            "bundle keeps defaulting BFF_URL to the backend Service." % src.count(_bff_needle)
        )
    src = src.replace(
        _bff_needle,
        f'_DEFAULT_BFF_URL = "http://{BACKEND_K8S_SVC}:8080"',
    )

    # NOTE: _sub_agent_endpoints() is no longer patched. The lib version already
    # resolves endpoints from AGENT_URL_* env vars, then the endpoints.json
    # sibling (written below in Step 2), then a dev manifest scan — exactly what
    # the deployment needs. The old replacement injected a body that referenced
    # the (now-undefined) ENDPOINTS_PATH, which NameError'd at run start.

    # Drop the SUB_AGENTS_ROOT existence guard (no sub-agents/ dir in deployment).
    src = src.replace(
        'if not SUB_AGENTS_ROOT.exists():\n'
        '    raise RuntimeError(f"sub-agents/ not found for product {PRODUCT}: {SUB_AGENTS_ROOT}")\n',
        '',
    )

    # Inject startup env-var validation before the FastAPI app is created.
    guard = _startup_guard(["PHTNAI_PRODUCT", "BFF_URL", "OPENAI_API_KEY"])
    # Insert after the existing PRODUCT check block (which already exits if missing).
    src = src.replace(
        'if not SCHEMA_PATH.exists():\n'
        '    raise RuntimeError(f"PHTN-SCHEMA.json not found for product {PRODUCT}: {SCHEMA_PATH}")',
        f'{guard.strip()}\n\n'
        'if not SCHEMA_PATH.exists():\n'
        '    raise RuntimeError(f"PHTN-SCHEMA.json not found for product {PRODUCT}: {SCHEMA_PATH}")',
    )

    (out / "super_agent.py").write_text(src)

    # Add /healthz if missing.
    sa_text = (out / "super_agent.py").read_text()
    if "/healthz" not in sa_text:
        sa_text += '\n\n@app.get("/healthz")\ndef _healthz() -> dict:\n    return {"status": "ok", "product": PRODUCT}\n'
        (out / "super_agent.py").write_text(sa_text)

    # Also add /health alias so the HEALTHCHECK CMD works uniformly.
    sa_text = (out / "super_agent.py").read_text()
    if '"/health"' not in sa_text:
        sa_text += '\n\n@app.get("/health")\ndef _health() -> dict:\n    return {"status": "ok", "product": PRODUCT}\n'
        (out / "super_agent.py").write_text(sa_text)

    (out / "requirements.txt").write_text(SUPER_REQS)
    (out / "Dockerfile").write_text(
        PY_DOCKERFILE.format(
            cmd=f'["python", "-m", "uvicorn", "super_agent:app", "--host", "0.0.0.0", "--port", "{CONTAINER_PORT}"]',
        )
    )
    (out / ".dockerignore").write_text(DOCKERIGNORE)

    env = {
        "PHTNAI_PRODUCT": product,
        "BFF_URL": f"http://{BACKEND_K8S_SVC}:8080",
        "OPENAI_API_KEY": "",
        "INTERNAL_TOKEN": "",
    }
    write_env_file(out, env)

    gen_configmap_super_agent(out, product, agent_names)

    return unit_name, CONTAINER_PORT


def gen_backend() -> tuple[str, int]:
    name = "backend"
    out = DEPLOY / "backend"
    copy_tree(ARTIFACTS / "api-server", out)
    shutil.rmtree(out / ".replit-artifact", ignore_errors=True)

    # Inline catalog snapshot.
    catalog_dir = out / "catalog"
    catalog_dir.mkdir(exist_ok=True)
    for product_dir in sorted(p for p in AGENTS.iterdir() if p.is_dir()):
        product = product_dir.name
        super_src = product_dir / "super-agent" / ".phtnai" / "PHTN-SCHEMA.json"
        if super_src.exists():
            dst = catalog_dir / product / "super-agent" / ".phtnai" / "PHTN-SCHEMA.json"
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_text(super_src.read_text())
        sub_root = product_dir / "sub-agents"
        if sub_root.exists():
            for agent_dir in sorted(p for p in sub_root.iterdir() if p.is_dir() and not p.name.startswith("_")):
                m = agent_dir / ".phtnai" / "PHTN-AGENT.json"
                if m.exists():
                    dst = catalog_dir / product / "sub-agents" / agent_dir.name / ".phtnai" / "PHTN-AGENT.json"
                    dst.parent.mkdir(parents=True, exist_ok=True)
                    dst.write_text(m.read_text())

    # Patch main.py.
    main_py = out / "main.py"
    text = main_py.read_text()
    text = text.replace(
        'REPO_ROOT = Path(__file__).resolve().parents[2]\nAGENTS_ROOT = REPO_ROOT / "agents"',
        'AGENTS_ROOT = Path(__file__).resolve().parent / "catalog"',
    )
    text = text.replace(
        '"http://127.0.0.1:7100"',
        f'"http://oreilly-accessibility-super-agent:{CONTAINER_PORT}"',
    )
    text = text.replace(
        '"http://127.0.0.1:7200"',
        f'"http://oreilly-reqdsgn-super-agent:{CONTAINER_PORT}"',
    )
    text = text.replace(
        '"http://127.0.0.1:7300"',
        f'"http://oreilly-prregression-super-agent:{CONTAINER_PORT}"',
    )

    # Inject startup env-var validation at top of main.py (after imports).
    guard = _startup_guard(["DATABASE_URL", "SESSION_SECRET", "OPENAI_API_KEY"])
    # Insert after the first block of imports — find a stable anchor.
    if "# --- startup env-var validation ---" not in text:
        # Insert after the last top-level import line before app = FastAPI(...)
        insert_anchor = "app = FastAPI("
        if insert_anchor in text:
            text = text.replace(insert_anchor, guard + "\n" + insert_anchor, 1)
    main_py.write_text(text)

    (out / "Dockerfile").write_text(
        PY_DOCKERFILE.format(
            cmd=f'["python", "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", "{CONTAINER_PORT}"]',
        )
    )
    (out / ".dockerignore").write_text(DOCKERIGNORE)

    env = {
        "DATABASE_URL": "",
        "SESSION_SECRET": "",
        "INTERNAL_TOKEN": "",
        "OPENAI_API_KEY": "",
        "SUPER_AGENT_URL_ACCESSIBILITY": f"http://oreilly-accessibility-super-agent:{CONTAINER_PORT}",
        "SUPER_AGENT_URL_REQDSGN": f"http://oreilly-reqdsgn-super-agent:{CONTAINER_PORT}",
        "SUPER_AGENT_URL_PRREGRESSION": f"http://oreilly-prregression-super-agent:{CONTAINER_PORT}",
    }
    write_env_file(out, env)

    gen_configmap_backend(out)

    return name, CONTAINER_PORT


def _load_catalog() -> dict[str, str]:
    """Parse the `catalog:` block out of pnpm-workspace.yaml."""
    ws = (ROOT / "pnpm-workspace.yaml").read_text().splitlines()
    out: dict[str, str] = {}
    in_catalog = False
    for line in ws:
        if line.startswith("catalog:"):
            in_catalog = True
            continue
        if in_catalog:
            if line and not line.startswith((" ", "\t", "#")):
                break
            stripped = line.strip()
            if not stripped or stripped.startswith("#"):
                continue
            if ":" in stripped:
                k, v = stripped.split(":", 1)
                k = k.strip().strip("'\"")
                v = v.strip().strip("'\"")
                if k and v:
                    out[k] = v
    return out


def _resolve_catalog_specs(pkg: dict, catalog: dict[str, str]) -> None:
    for section in ("dependencies", "devDependencies", "peerDependencies"):
        deps = pkg.get(section) or {}
        for k, v in list(deps.items()):
            if isinstance(v, str) and v.startswith("catalog:"):
                deps[k] = catalog.get(k, "*")


def gen_frontend() -> tuple[str, int]:
    name = "frontend"
    out = DEPLOY / "frontend"
    copy_tree(ARTIFACTS / "web", out)
    shutil.rmtree(out / ".replit-artifact", ignore_errors=True)

    catalog = _load_catalog()

    # Inline workspace deps into vendor/.
    vendor = out / "vendor"
    vendor.mkdir(exist_ok=True)
    for lib_name in ("api-client-react", "api-spec", "api-zod", "db"):
        src = LIB / lib_name
        if src.exists():
            copy_tree(src, vendor / lib_name)
            vp = vendor / lib_name / "package.json"
            if vp.exists():
                vpkg = json.loads(vp.read_text())
                _resolve_catalog_specs(vpkg, catalog)
                for section in ("dependencies", "devDependencies", "peerDependencies"):
                    deps = vpkg.get(section) or {}
                    for k, v in list(deps.items()):
                        if isinstance(v, str) and v.startswith("workspace:") and k.startswith("@workspace/"):
                            dep_lib = k.split("/", 1)[1]
                            deps[k] = f"file:../{dep_lib}"
                vp.write_text(json.dumps(vpkg, indent=2))

    # Rewrite top-level package.json.
    pkg_path = out / "package.json"
    pkg = json.loads(pkg_path.read_text())
    for section in ("dependencies", "devDependencies"):
        deps = pkg.get(section) or {}
        for k, v in list(deps.items()):
            if isinstance(v, str) and v.startswith("workspace:") and k.startswith("@workspace/"):
                lib_name = k.split("/", 1)[1]
                deps[k] = f"file:./vendor/{lib_name}"
    _resolve_catalog_specs(pkg, catalog)
    pkg_path.write_text(json.dumps(pkg, indent=2))

    # nginx config.
    (out / "nginx.conf").write_text(
        f"""server {{
  listen {CONTAINER_PORT};
  server_name _;
  root /usr/share/nginx/html;
  index index.html;
  location /healthz {{ return 200 'ok'; add_header Content-Type text/plain; }}
  location /health {{ return 200 'ok'; add_header Content-Type text/plain; }}
  location /api/ {{
    proxy_pass http://{BACKEND_K8S_SVC}:{CONTAINER_PORT};
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
  }}
  location / {{ try_files $uri $uri/ /index.html; }}
}}
"""
    )

    # Hardened multi-stage frontend Dockerfile with USER nginx and HEALTHCHECK.
    (out / "Dockerfile").write_text(
        f"""# --- build stage ---
FROM node:20-alpine AS build
WORKDIR /app
RUN corepack enable && corepack prepare pnpm@9 --activate
COPY package.json ./
COPY vendor ./vendor
RUN pnpm install --ignore-workspace
COPY . .
RUN pnpm run build

# --- runtime stage ---
FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE {CONTAINER_PORT}
HEALTHCHECK --interval=30s --timeout=5s CMD curl -fsS http://localhost:{CONTAINER_PORT}/healthz || exit 1
USER nginx
"""
    )

    (out / ".dockerignore").write_text("""\
node_modules/
dist/
.env
.env.*
.git/
*.md
vendor/*/node_modules/
""")

    gen_configmap_frontend(out)

    env = {"BACKEND_URL": f"http://{BACKEND_K8S_SVC}:{CONTAINER_PORT}"}
    write_env_file(out, env)
    return name, CONTAINER_PORT


# ---- driver -----------------------------------------------------------------


def _write_branching_md(units: list[tuple[str, str, int]]) -> None:
    """Write deployment/BRANCHING.md — master DevOps reference."""
    rows = []
    for kind, n, _ in units:
        if kind == "sub-agent":
            product = next(
                (k for k in ("accessibility", "reqdsgn", "prregression") if n.startswith(k + "-")),
                None,
            )
            if not product:
                continue
            # n is docker-compose name like "accessibility-site-crawler-agent";
            # reconstruct the dir name and compute the oreilly-* branch name.
            agent_dirname = n[len(product) + 1:].replace("-", "_")
            src_dir = f"deployment/sub-agents/{product}/{agent_dirname}/"
            branch = _k8s_svc_name(product, agent_dirname)
        elif kind == "super-agent":
            product = n.replace("-super-agent", "")
            src_dir = f"deployment/super-agents/{product}/"
            branch = f"oreilly-{product}-super-agent"
        elif kind == "backend":
            src_dir = "deployment/backend/"
            branch = "oreilly-backend"
        elif kind == "frontend":
            src_dir = "deployment/frontend/"
            branch = "oreilly-frontend"
        else:
            continue
        rows.append(f"| `{branch}` | `{src_dir}` | `{src_dir}CONFIGMAP.md` |")

    rows_md = "\n".join(rows)

    # Collect all k8s service names expected by endpoints.json defaults.
    svc_lines = []
    for kind, n, _ in units:
        if kind == "sub-agent":
            product = next(
                (k for k in ("accessibility", "reqdsgn", "prregression") if n.startswith(k + "-")),
                None,
            )
            if not product:
                continue
            agent_dirname = n[len(product) + 1:].replace("-", "_")
            svc = _k8s_svc_name(product, agent_dirname)
            svc_lines.append(f"| `{svc}` | {product} sub-agent | `8080` |")
        elif kind == "super-agent":
            product = n.replace("-super-agent", "")
            svc_lines.append(f"| `oreilly-{product}-super-agent` | super-agent | `8080` |")
        elif kind == "backend":
            svc_lines.append(f"| `oreilly-backend` | BFF | `8080` |")
        elif kind == "frontend":
            svc_lines.append(f"| `oreilly-frontend` | SPA + nginx proxy | `8080` |")
    svc_md = "\n".join(svc_lines)

    content = f"""# BRANCHING.md — PHTN.AI k8s Microservice Branching

> **Generated** by `scripts/src/generate_deployment.py`. Do not edit by hand.

This document is the master DevOps reference for the 19 Bitbucket branches that
correspond to the 19 independent k8s pod images for the PHTN.AI platform.

---

## 1. Branch → source directory mapping

Each branch contains the **contents** of its deployment directory (not a
subfolder — `Dockerfile` is at the branch root). No code from `agents/`,
`lib/`, or `scripts/` is present in any branch.

| Branch | Source directory | Env var reference |
|---|---|---|
{rows_md}

---

## 2. Required k8s Service names

`endpoints.json` in each super-agent pod defaults to these service names.
DevOps must create k8s `Service` objects with exactly these names (or override
them with `AGENT_URL_<NAME>` env vars — see Section 3).

| Service name | Role | Port |
|---|---|---|
{svc_md}

---

## 3. Env-var overrides for agent URLs

Each super-agent's `endpoints.json` values can be overridden at runtime with:

```
AGENT_URL_<AGENT_NAME_UPPERCASED>=http://<custom-service>:8080
```

Examples:
```
AGENT_URL_SITE_CRAWLER_AGENT=http://my-crawler-svc:8080
AGENT_URL_REQUIREMENTS_GENERATOR_AGENT=http://my-req-gen-svc:8080
```

This lets DevOps remap without editing files or rebuilding images.

---

## 4. Per-service ConfigMap + Secret reference

Each deployment directory contains a `CONFIGMAP.md` with:
- A ready-to-run `kubectl create configmap` command
- A ready-to-run `kubectl create secret generic` command
- A table of all env vars with defaults and descriptions

See the `CONFIGMAP.md` in each service's deployment directory.

---

## 5. How to re-generate

```bash
python3 scripts/src/generate_deployment.py
```

This wipes and rebuilds all 19 deployment directories. Idempotent.

---

## 6. How to re-push branches

```bash
# Verify isolation first (exits 0 if clean):
python3 scripts/src/verify_deployment_isolation.py

# Dry run (prints what would be pushed, no network calls):
bash scripts/src/push_to_bitbucket.sh --dry-run

# Live push to Bitbucket:
bash scripts/src/push_to_bitbucket.sh
```

---

## 7. Source of truth

- **`agents/`** is the single source of truth for agent business logic and brains.
- **`deployment/`** is generated — never edit a branch directly.
- Edit the source in `agents/<product>/sub-agents/<agent>/` or
  `agents/<product>/super-agent/`, re-run the generator, then re-push.

---

## 8. Local smoke test (per branch)

```bash
git clone <bitbucket-repo> -b oreilly-<branch> myservice
cd myservice
cp .env.example .env   # fill in secrets
docker build -t test .
docker run --env-file .env -p 8080:8080 test
curl http://localhost:8080/health
```
"""
    (DEPLOY / "BRANCHING.md").write_text(content)


def main() -> int:
    if DEPLOY.exists():
        shutil.rmtree(DEPLOY)
    DEPLOY.mkdir()

    units: list[tuple[str, str, int]] = []  # (kind, name, port)

    # Sub-agents
    for product in sorted(p.name for p in AGENTS.iterdir() if p.is_dir()):
        sub_root = AGENTS / product / "sub-agents"
        if not sub_root.exists():
            continue
        for agent_dir in sorted(p for p in sub_root.iterdir() if p.is_dir() and not p.name.startswith("_")):
            if not (agent_dir / "src" / "run_agent.py").exists():
                continue
            unit_name, port = gen_sub_agent(product, agent_dir)
            units.append(("sub-agent", unit_name, port))

    # Super-agents
    for product in sorted(p.name for p in AGENTS.iterdir() if p.is_dir()):
        if not (AGENTS / product / "super-agent" / ".phtnai").exists():
            continue
        unit_name, port = gen_super_agent(product)
        units.append(("super-agent", unit_name, port))

    # Backend + frontend
    units.append(("backend", *gen_backend()))
    units.append(("frontend", *gen_frontend()))

    # docker-compose.yml
    services = []
    for kind, n, _p in units:
        if kind == "sub-agent":
            product = next(
                (k for k in ("accessibility", "reqdsgn", "prregression") if n.startswith(k + "-")),
                None,
            )
            if not product:
                continue
            agent_dirname = n[len(product) + 1:].replace("-", "_")
            ctx = f"./sub-agents/{product}/{agent_dirname}"
        elif kind == "super-agent":
            product = n.replace("-super-agent", "")
            ctx = f"./super-agents/{product}"
        elif kind == "backend":
            ctx = "./backend"
        elif kind == "frontend":
            ctx = "./frontend"
        else:
            continue
        block = [
            f"  {n}:",
            f"    build: {ctx}",
            f"    image: phtnai/{n}:latest",
            f"    env_file: [{ctx}/.env.example]",
            f"    restart: unless-stopped",
            f"    networks: [phtnai]",
        ]
        if kind == "backend":
            block += [
                f"    environment:",
                f"      DATABASE_URL: ${{DATABASE_URL}}",
                f"      SESSION_SECRET: ${{SESSION_SECRET}}",
                f"      OPENAI_API_KEY: ${{OPENAI_API_KEY}}",
                f"      INTERNAL_TOKEN: ${{INTERNAL_TOKEN:-}}",
            ]
        elif kind == "sub-agent":
            block += [
                f"    environment:",
                f"      OPENAI_API_KEY: ${{OPENAI_API_KEY:-}}",
                f"      INTERNAL_TOKEN: ${{INTERNAL_TOKEN:-}}",
            ]
        elif kind == "super-agent":
            block += [
                f"    environment:",
                f"      OPENAI_API_KEY: ${{OPENAI_API_KEY}}",
                f"      INTERNAL_TOKEN: ${{INTERNAL_TOKEN:-}}",
            ]
        elif kind == "frontend":
            block += [
                f"    ports: ['8080:{CONTAINER_PORT}']",
            ]
        services.append("\n".join(block))

    (DEPLOY / "docker-compose.yml").write_text(
        "version: '3.9'\n\nnetworks:\n  phtnai: {}\n\nservices:\n"
        + "\n\n".join(services) + "\n"
    )

    # BRANCHING.md
    _write_branching_md(units)

    # README
    rows = "\n".join(f"| {k} | `{n}` |" for k, n, _p in units)
    (DEPLOY / "README.md").write_text(
        f"""# PHTN.AI deployment bundles

This directory is **generated** by `scripts/src/generate_deployment.py`. Do
NOT edit by hand — re-run the generator and commit.

Every subdirectory is a fully self-contained Docker build context: its own
source, its own dependencies, its own Dockerfile. **Every container listens
on port 8080 internally** and is reachable by other containers via its
service name (e.g. `http://reqdsgn-requirements-generator-agent:8080`).

Nothing is shared at runtime between containers — `lib/agent_shared` is
inlined into every sub-agent (as `shared/`), `lib/super_agent_runtime` is
inlined into every super-agent, the per-product catalog is inlined into
the backend, and the workspace TS libs are inlined into the frontend (as
`vendor/`).

## Units ({len(units)})

All containers listen on internal port **8080**.

| Kind | Service name |
|---|---|
{rows}

## Quick start (Docker Compose)

```bash
cd deployment
export DATABASE_URL=postgres://...   # required
export SESSION_SECRET=...            # required
export OPENAI_API_KEY=...            # required for reqdsgn + prregression
export INTERNAL_TOKEN=...            # optional but recommended
docker compose up --build
# Then open http://localhost:8080
```

## Build all images manually

```bash
for d in deployment/sub-agents/*/* deployment/super-agents/* deployment/backend deployment/frontend; do
  name="$(basename "$d")"
  parent="$(basename "$(dirname "$d")")"
  if [[ "$d" == */sub-agents/* ]]; then tag="phtnai/${{parent}}-${{name}}:latest"
  elif [[ "$d" == */super-agents/* ]]; then tag="phtnai/${{name}}-super-agent:latest"
  else tag="phtnai/${{name}}:latest"; fi
  docker build -t "$tag" "$d"
done
```

## Regenerate

```bash
python3 scripts/src/generate_deployment.py
```
"""
    )

    print(f"generated {len(units)} deploy units under {DEPLOY}")
    for k, n, p in units:
        print(f"  {k:11s}  {n:52s}  :{p}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
