"""PHTN.AI per-product super-agent runtime.

One process per product. Each process is configured via PHTNAI_PRODUCT and
serves the workflow defined in `agents/<product>/super-agent/.phtnai/PHTN-SCHEMA.json`.
It discovers sub-agent endpoints from `agents/<product>/sub-agents/<agent>/...`.

Streams structured run_events back to the BFF at
`/api/internal/runs/{run_id}/events`.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
from fastapi import BackgroundTasks, FastAPI, Request
from pydantic import BaseModel, Field

PRODUCT = os.environ.get("PHTNAI_PRODUCT")
if not PRODUCT:
    raise RuntimeError(
        "PHTNAI_PRODUCT must be set (accessibility | reqdsgn | prregression)"
    )

# Path resolution — two layouts:
#   Deployment bundle  /app/super_agent.py → siblings: .phtnai/PHTN-SCHEMA.json, endpoints.json
#   Dev                lib/super_agent_runtime/super_agent.py → walk up to repo root
_here = Path(__file__).resolve()
_parents = _here.parents  # guard: containers may have a shallow path (e.g. /app/super_agent.py)

_BUNDLE_SCHEMA    = _here.parent / ".phtnai" / "PHTN-SCHEMA.json"
_BUNDLE_ENDPOINTS = _here.parent / "endpoints.json"

_REPO_ROOT = _parents[2] if len(_parents) > 2 else _here.parent
PRODUCT_ROOT   = _REPO_ROOT / "agents" / PRODUCT
_DEV_SCHEMA    = PRODUCT_ROOT / "super-agent" / ".phtnai" / "PHTN-SCHEMA.json"
_DEV_SUB_AGENTS = PRODUCT_ROOT / "sub-agents"

SCHEMA_PATH    = _BUNDLE_SCHEMA if _BUNDLE_SCHEMA.exists() else _DEV_SCHEMA
SUB_AGENTS_ROOT: Path | None = _DEV_SUB_AGENTS if _DEV_SUB_AGENTS.exists() else None

_DEFAULT_BFF_URL = "http://127.0.0.1:8080"
_bff_env = os.environ.get("BFF_URL", "").strip().rstrip("/")
# A misconfigured/placeholder BFF_URL (e.g. "FILL_BY_DEVOPS") would make every
# event POST fail, so the UI would never see progress and the run would hang in
# RUNNING. Fall back to the (deployment-patched) default when it isn't a URL.
BFF_URL = _bff_env if _bff_env.startswith(("http://", "https://")) else _DEFAULT_BFF_URL
INTERNAL_TOKEN = os.environ.get("INTERNAL_TOKEN", "")

# ROOT_PATH is set by the container (uvicorn --root-path) and by k8s probes.
# We register health at bare paths AND at the prefixed/doubled paths so probes
# always get 200 regardless of how many layers of ingress prefix them.
ROOT_PATH = os.environ.get("ROOT_PATH", "").rstrip("/")

if not SCHEMA_PATH.exists():
    raise RuntimeError(f"PHTN-SCHEMA.json not found for product {PRODUCT}: {SCHEMA_PATH}")

app = FastAPI(title=f"PHTN.AI Super-Agent ({PRODUCT})", version="0.2.0")


# Middleware: strip repeated ROOT_PATH prefixes injected by the Azure ingress.
# The ingress both sets root_path AND rewrites the request path, so a probe
# configured as /{ROOT_PATH}/runs arrives at the pod as
# /{ROOT_PATH}/{ROOT_PATH}/runs.  Strip until the path no longer starts with
# ROOT_PATH so all routes (/health, /runs, /.well-known/…) resolve correctly.
@app.middleware("http")
async def strip_root_path_middleware(request: Request, call_next):  # type: ignore[type-arg]
    if ROOT_PATH:
        path = request.scope.get("path", request.url.path)
        changed = False
        while path.startswith(ROOT_PATH + "/") or path == ROOT_PATH:
            path = path[len(ROOT_PATH):]
            if not path.startswith("/"):
                path = "/" + path
            changed = True
        if changed:
            request.scope["path"] = path
            request.scope["raw_path"] = path.encode()
    return await call_next(request)


class RunRequest(BaseModel):
    run_id: str
    product: str = Field(default=PRODUCT)
    input: dict[str, Any] = {}


def _load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text())


# Authoritative per-product pipeline order. The bundled PHTN-SCHEMA.json keeps
# the canonical Bitbucket template's workflow.nodes (start/parallel_group/
# fetcher_node/... over placeholder agents like data_fetcher_agent), which never
# match the real product agent_ids. Without this map the super-agent fell back to
# dict/env iteration order and walked the agents in the WRONG order (e.g.
# accessibility ran reporter→auditor→crawler, so the reporter executed before the
# crawler ever produced data). These orders mirror the documented pipelines.
_PIPELINE_ORDER: dict[str, list[str]] = {
    "accessibility": [
        "site_crawler_agent",
        "site_auditor_agent",
        "a11y_reporter_agent",
    ],
    "reqdsgn": [
        "code_scanner_agent",
        "requirements_generator_agent",
        "design_generator_agent",
        "testcase_generator_agent",
        "automation_generator_agent",
        "gap_analyzer_agent",
    ],
    "prregression": [
        "pr_diff_analyzer_agent",
        "code_graph_builder_agent",
        "feature_graph_builder_agent",
        "test_bank_builder_agent",
        "regression_selector_agent",
    ],
}

# reqdsgn "Test an existing codebase" mode walks a reduced order: deep scan →
# per-file test cases → Playwright. Requirements/design/gap stages are skipped
# (they are feature-brief driven and have nothing to act on for a raw codebase).
_CODEBASE_PIPELINE_ORDER: dict[str, list[str]] = {
    "reqdsgn": [
        "code_scanner_agent",
        "testcase_generator_agent",
        "automation_generator_agent",
    ],
}


def _pipeline_order(product: str, run_input: dict[str, Any]) -> list[str]:
    """Pick the authoritative agent order for this product + run mode."""
    mode = str((run_input or {}).get("mode") or "feature").lower()
    if mode == "codebase" and product in _CODEBASE_PIPELINE_ORDER:
        return _CODEBASE_PIPELINE_ORDER[product]
    return _PIPELINE_ORDER.get(product, [])


def _sub_agent_endpoints() -> dict[str, str]:
    """agent_id -> base URL, merged so misconfigured env never breaks routing.

    Sources (a later source overrides an earlier one for the same key, but ONLY
    with a valid http(s) URL):
      1. endpoints.json sibling — deployment bundle, correct k8s DNS by construction.
      2. AGENT_URL_<AGENT_ID_UPPER> env vars — k8s ConfigMap. A placeholder like
         "FILL_BY_DEVOPS" or an empty value is ignored so the bundled endpoint
         from (1) still wins. Otherwise the super-agent would POST to a garbage
         URL and the sub-agents would never actually be triggered (the run then
         hangs in RUNNING).
      3. Sub-agent PHTN-AGENT.json manifests — dev fallback when 1 & 2 are empty.
    """
    merged: dict[str, str] = {}

    # 1. Deployment bundle endpoints.json (base — correct DNS by construction).
    if _BUNDLE_ENDPOINTS.exists():
        try:
            data = json.loads(_BUNDLE_ENDPOINTS.read_text())
            if isinstance(data, dict):
                for k, v in data.items():
                    s = str(v).strip().rstrip("/")
                    if s:
                        merged[k] = s
        except Exception:
            pass

    # 2. AGENT_URL_* env overrides — valid http(s) URLs only.
    for key, val in os.environ.items():
        if not key.startswith("AGENT_URL_"):
            continue
        v = (val or "").strip().rstrip("/")
        if not v.startswith(("http://", "https://")):
            if v:
                print(f"[super-agent:{PRODUCT}] ignoring non-URL {key}={val!r}; "
                      f"keeping bundled endpoint", flush=True)
            continue
        # AGENT_URL_SITE_CRAWLER_AGENT → site_crawler_agent
        merged[key[len("AGENT_URL_"):].lower()] = v

    if merged:
        print(f"[super-agent:{PRODUCT}] sub-agent endpoints: {sorted(merged)}", flush=True)
        return merged

    # 3. Dev fallback: scan sub-agent manifests
    out: dict[str, str] = {}
    if SUB_AGENTS_ROOT is None or not SUB_AGENTS_ROOT.exists():
        return out
    for d in sorted(p for p in SUB_AGENTS_ROOT.iterdir() if p.is_dir() and not p.name.startswith("_")):
        m_path = d / "framework" / ".phtnai" / "PHTN-AGENT.json"
        if not m_path.exists():
            m_path = d / ".phtnai" / "PHTN-AGENT.json"
        if not m_path.exists():
            m_path = d / "PHTN-AGENT.json"
        if not m_path.exists():
            continue
        m = json.loads(m_path.read_text())
        aid = m.get("agent_id") or d.name
        ep = m.get("network", {}).get("endpoint") or m.get("endpoint")
        if not ep:
            continue
        try:
            u = urlparse(ep)
            host = u.hostname or "127.0.0.1"
            if host in ("0.0.0.0", "::"):
                host = "127.0.0.1"
            port = u.port
            if port:
                base_url = f"http://{host}:{port}"
                out[aid] = base_url
                out[d.name] = base_url
        except Exception:
            continue
    return out


async def _emit(client: httpx.AsyncClient, run_id: str, node: str, event_type: str, payload: dict[str, Any]) -> None:
    url = f"{BFF_URL}/api/internal/runs/{run_id}/events"
    try:
        r = await client.post(
            url,
            headers={"x-internal-token": INTERNAL_TOKEN} if INTERNAL_TOKEN else {},
            json={"node": node, "event_type": event_type, "payload": payload},
            timeout=5.0,
        )
        if r.status_code >= 400:
            print(f"[super-agent:{PRODUCT}] emit {event_type} → HTTP {r.status_code} from {url}: {r.text[:200]}", flush=True)
    except Exception as e:  # noqa: BLE001
        print(f"[super-agent:{PRODUCT}] emit {event_type} FAILED (url={url}): {e}", flush=True)


async def _call_agent(client: httpx.AsyncClient, base_url: str, params: dict[str, Any]) -> dict[str, Any]:
    print(f"[super-agent:{PRODUCT}] calling {base_url}/rpc …", flush=True)
    r = await client.post(
        f"{base_url}/rpc",
        json={"jsonrpc": "2.0", "id": 1, "method": "invoke", "params": params},
        timeout=120.0,
    )
    r.raise_for_status()
    return r.json()


async def _execute(req: RunRequest) -> None:
    """Top-level guard: guarantees a terminal event is always emitted.

    `_execute` runs as a FastAPI background task. If `_execute_inner` raises
    before (or after) the node loop — e.g. `_load_schema()` or
    `_sub_agent_endpoints()` throws, or the httpx client fails to construct —
    the task would otherwise die silently and the BFF would leave the run
    stuck in RUNNING forever. This wrapper catches any unhandled exception and
    emits a terminal `failed` event so the run always reaches a final state.
    """
    try:
        await _execute_inner(req)
    except Exception as e:  # noqa: BLE001
        import traceback
        print(f"[super-agent:{PRODUCT}] _execute FATAL run={req.run_id}: {e}", flush=True)
        traceback.print_exc()
        try:
            async with httpx.AsyncClient() as client:
                await _emit(client, req.run_id, "super-agent", "failed",
                            {"error": f"super_agent_fatal: {e}"})
        except Exception as e2:  # noqa: BLE001
            print(f"[super-agent:{PRODUCT}] could not emit terminal failed event: {e2}", flush=True)


async def _execute_inner(req: RunRequest) -> None:
    print(f"[super-agent:{PRODUCT}] _execute start run={req.run_id} bff={BFF_URL}", flush=True)
    schema = _load_schema()
    endpoints = _sub_agent_endpoints()
    print(f"[super-agent:{PRODUCT}] endpoints={list(endpoints.keys())}", flush=True)

    workflow = schema.get("workflow", {})
    nodes = workflow.get("nodes", []) or workflow.get("steps", [])
    edges = workflow.get("edges", [])

    def _node_agent(n: dict[str, Any]) -> str | None:
        return n.get("agent_id") or n.get("id") or n.get("name")

    matched = sum(1 for n in nodes if (_node_agent(n) or "") in endpoints)
    if matched == 0 and endpoints:
        ordered_ids: list[str] = []
        # 1. Authoritative pipeline order — the schema nodes are template
        #    placeholders, so order the REAL agents ourselves. The order is
        #    mode-aware (e.g. reqdsgn codebase mode walks a reduced pipeline).
        for aid in _pipeline_order(PRODUCT, req.input):
            if aid in endpoints and aid not in ordered_ids:
                ordered_ids.append(aid)
        # 2. Append anything the canonical map didn't cover (unknown product,
        #    extra agent, or partial map drift) so an endpoint is never silently
        #    skipped. Stable order; skip aliased "product-agent-001" keys when a
        #    short agent_id is already available.
        #
        #    EXCEPTION: when a run mode defines its own reduced pipeline (e.g.
        #    reqdsgn codebase mode), that order is AUTHORITATIVE and intentionally
        #    omits agents — so we must NOT re-append the omitted ones here, or the
        #    skipped requirements/design/gap stages would run anyway and fail.
        _mode = str((req.input or {}).get("mode") or "feature").lower()
        _reduced = _mode == "codebase" and PRODUCT in _CODEBASE_PIPELINE_ORDER
        if not _reduced:
            if SUB_AGENTS_ROOT is not None and SUB_AGENTS_ROOT.exists():
                for d in sorted(p for p in SUB_AGENTS_ROOT.iterdir() if p.is_dir() and not p.name.startswith("_")):
                    if d.name in endpoints and d.name not in ordered_ids:
                        ordered_ids.append(d.name)
            else:
                for k in endpoints:
                    if k.count("-") >= 2:  # skip aliased product-agentname-001 keys
                        continue
                    if k not in ordered_ids:
                        ordered_ids.append(k)
        print(f"[super-agent:{PRODUCT}] schema nodes did not match endpoints; "
              f"walking canonical pipeline order: {ordered_ids}", flush=True)
        nodes = [{"agent_id": aid, "name": aid, "id": aid} for aid in ordered_ids]

    # Mode-aware reduction — applies REGARDLESS of how `nodes` was sourced
    # (schema match OR canonical fallback). When a run mode defines a reduced
    # pipeline (e.g. reqdsgn codebase mode), restrict the walk to exactly that
    # set, in that order. Otherwise the schema's full 6-node reqdsgn pipeline
    # runs requirements/design/gap stages that have no feature_brief and fail.
    _mode = str((req.input or {}).get("mode") or "feature").lower()
    if _mode == "codebase" and PRODUCT in _CODEBASE_PIPELINE_ORDER:
        allowed = _CODEBASE_PIPELINE_ORDER[PRODUCT]
        reduced = [{"agent_id": aid, "name": aid, "id": aid} for aid in allowed if aid in endpoints]
        if reduced:
            print(f"[super-agent:{PRODUCT}] codebase mode — reducing pipeline to "
                  f"{[n['agent_id'] for n in reduced]}", flush=True)
            nodes = reduced

    async with httpx.AsyncClient() as client:
        await _emit(client, req.run_id, "super-agent", "started", {
            "product": PRODUCT,
            "schema_version": schema.get("schemaVersion") or schema.get("schema_version"),
            "node_count": len(nodes),
            "edge_count": len(edges),
        })

        state: dict[str, Any] = {"input": req.input, **req.input}
        for idx, node in enumerate(nodes):
            agent_id = node.get("agent_id") or node.get("id") or node.get("name")
            base = endpoints.get(agent_id) or endpoints.get(node.get("name", ""))
            print(f"[super-agent:{PRODUCT}] node {idx} agent_id={agent_id} base={base}", flush=True)
            await _emit(client, req.run_id, agent_id or f"node_{idx}", "node_started", {"index": idx})
            if not base:
                print(f"[super-agent:{PRODUCT}] node {idx} SKIPPED (no endpoint)", flush=True)
                await _emit(client, req.run_id, agent_id or f"node_{idx}", "node_skipped",
                            {"reason": "no endpoint resolved for agent_id"})
                continue
            try:
                resp = await _call_agent(client, base, state)
                if "error" in resp:
                    print(f"[super-agent:{PRODUCT}] node {idx} {agent_id} RPC error: {resp['error']}", flush=True)
                    await _emit(client, req.run_id, agent_id, "node_failed", resp["error"])
                    await _emit(client, req.run_id, "super-agent", "failed", {"agent_id": agent_id})
                    return
                result = resp.get("result", {})
                if isinstance(result, dict) and result.get("ok") is False:
                    print(f"[super-agent:{PRODUCT}] node {idx} {agent_id} returned ok=False", flush=True)
                    await _emit(client, req.run_id, agent_id, "node_failed", result)
                    await _emit(client, req.run_id, "super-agent", "failed", {"agent_id": agent_id})
                    return
                for k, v in result.items():
                    if k not in ("latency_ms", "agent_id", "ok"):
                        state[k] = v
                print(f"[super-agent:{PRODUCT}] node {idx} {agent_id} SUCCEEDED", flush=True)
                await _emit(client, req.run_id, agent_id, "node_succeeded", result)
            except Exception as e:  # noqa: BLE001
                print(f"[super-agent:{PRODUCT}] node {idx} {agent_id} EXCEPTION: {e}", flush=True)
                await _emit(client, req.run_id, agent_id, "node_failed", {"error": str(e)})
                await _emit(client, req.run_id, "super-agent", "failed", {"agent_id": agent_id})
                return

        await _emit(client, req.run_id, "super-agent", "succeeded", {"state": _safe(state)})


def _safe(obj: Any, depth: int = 3) -> Any:
    if depth <= 0:
        return "..."
    if isinstance(obj, dict):
        return {k: _safe(v, depth - 1) for k, v in obj.items() if not k.startswith("_")}
    if isinstance(obj, list):
        return [_safe(x, depth - 1) for x in obj[:20]]
    if isinstance(obj, str) and len(obj) > 4000:
        return obj[:4000] + f"...[{len(obj)-4000} chars truncated]"
    return obj


def _health_response() -> dict:
    return {"status": "ok", "product": PRODUCT}


@app.get("/healthz")
def healthz() -> dict:
    return _health_response()


@app.get("/health")
def health() -> dict:
    return _health_response()


# Register health at every plausible prefixed path so k8s probes succeed
# regardless of how many ingress layers prefix the request path.
# The ROOT_PATH env var matches the value passed to uvicorn --root-path.
def _register_prefixed_health(prefix: str) -> None:
    """Add /health and /healthz routes under `prefix` (e.g. /super-oreilly-access)."""
    p = prefix.rstrip("/")
    if not p:
        return
    for path in (f"{p}/health", f"{p}/healthz", f"{p}{p}/health", f"{p}{p}/healthz"):
        app.add_api_route(path, _health_response, methods=["GET"], include_in_schema=False)


_register_prefixed_health(ROOT_PATH)


@app.get("/.well-known/agent-card.json")
def agent_card() -> dict:
    """A2A-compatible super-agent card derived from PHTN-SCHEMA.json."""
    try:
        schema = _load_schema()
    except Exception:
        schema = {}

    identity = schema.get("identity", {})
    workflow = schema.get("workflow", {})
    nodes = workflow.get("nodes", [])
    sub_agents = schema.get("subAgents", [])

    agent_id = identity.get("agentId") or f"super-agent-{PRODUCT}"
    name = identity.get("name") or f"PHTN.AI Super-Agent ({PRODUCT})"
    description = identity.get("description") or f"Orchestrator for the {PRODUCT} product pipeline."
    version = schema.get("schemaVersion") or schema.get("schema_version") or "20"

    skills = [
        {
            "id": n.get("agent_id") or n.get("id") or n.get("name") or f"node_{i}",
            "name": n.get("name") or n.get("agent_id") or f"Node {i}",
            "description": n.get("description") or "",
            "tags": [PRODUCT, "orchestration"],
            "inputModes": ["application/json"],
            "outputModes": ["application/json"],
        }
        for i, n in enumerate(nodes)
        if n.get("agent_id") or n.get("name")
    ]
    if not skills:
        skills = [
            {
                "id": (s.get("agentId") or s.get("agent_id") or f"sub-{i}"),
                "name": s.get("name") or s.get("agentId") or f"Sub-agent {i}",
                "description": s.get("description") or "",
                "tags": [PRODUCT],
                "inputModes": ["application/json"],
                "outputModes": ["application/json"],
            }
            for i, s in enumerate(sub_agents)
        ]

    return {
        "name": name,
        "agent_id": agent_id,
        "description": description,
        "version": str(version),
        "product": PRODUCT,
        "url": "http://localhost/runs",
        "supportedInterfaces": [
            {
                "url": "/runs",
                "protocol": "REST",
                "protocolVersion": "1.0",
                "protocolBinding": "HTTP+JSON",
                "methods": ["POST"],
                "description": "Start an orchestrated product run.",
            },
            {
                "url": "/rpc",
                "protocol": "JSON-RPC 2.0",
                "protocolVersion": "2.0",
                "protocolBinding": "HTTP+JSON",
                "methods": ["agent.execute"],
                "description": "JSON-RPC 2.0 run trigger (wraps /runs).",
            },
            {
                "url": "/.well-known/agent-card.json",
                "protocolBinding": "HTTP+JSON",
                "protocolVersion": "1.0",
            },
            {
                "url": "/health",
                "protocolBinding": "HTTP+JSON",
                "protocolVersion": "1.0",
            },
        ],
        "capabilities": {
            "streaming": True,
            "pushNotifications": False,
            "stateTransitionHistory": True,
        },
        "authentication": {"schemes": ["none"]},
        "securitySchemes": {},
        "security": [],
        "defaultInputModes": ["application/json"],
        "defaultOutputModes": ["application/json"],
        "skills": skills,
        "provider": {"organization": "PhotonAI", "url": "https://phtnai.com"},
        "signatures": [],
    }


@app.post("/rpc")
async def rpc(request: Request, background: BackgroundTasks) -> dict:
    """JSON-RPC 2.0 entry point for the super-agent.

    Accepts ``agent.execute`` (and ``invoke`` as alias).  Params must include
    ``run_id``; ``input`` and ``product`` are optional.  The run is executed as
    a background task identical to POST /runs, so callers get an immediate
    ``accepted: true`` response and receive results via the BFF event stream.
    """
    body = await request.json()
    method = body.get("method", "")
    params = body.get("params") or {}
    rpc_id = body.get("id")

    if method not in ("agent.execute", "invoke", "run", "execute"):
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "error": {
                "code": -32601,
                "message": f"Method not found: {method!r}. Use 'agent.execute'.",
            },
        }

    run_id = params.get("run_id") or params.get("runId")
    if not run_id:
        return {
            "jsonrpc": "2.0",
            "id": rpc_id,
            "error": {"code": -32602, "message": "params.run_id is required"},
        }

    run_req = RunRequest(
        run_id=run_id,
        product=params.get("product") or PRODUCT,
        input=params.get("input") or {},
    )
    background.add_task(_execute, run_req)
    return {
        "jsonrpc": "2.0",
        "id": rpc_id,
        "result": {"accepted": True, "run_id": run_id, "product": PRODUCT},
    }


@app.post("/runs")
async def start_run(req: RunRequest, background: BackgroundTasks) -> dict:
    background.add_task(_execute, req)
    return {"accepted": True, "run_id": req.run_id, "product": PRODUCT}
