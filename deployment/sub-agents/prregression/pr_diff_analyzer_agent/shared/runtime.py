"""Standalone per-agent FastAPI runner.

Replaces the old `agents/_host/sub_agent_host.py` multiplexer with a runner
that serves ONE sub-agent. Each sub-agent's `src/run_agent.py` calls
``serve_agent(agent_dir)`` so every agent is independently launchable —
matching the Bitbucket "one process per agent" k8s deployment model.

Endpoints exposed per agent:
    POST  /rpc                              (JSON-RPC 2.0 dispatch to handler.py)
    GET   /healthz
    GET   /.well-known/agent-card.json      (A2A-compatible agent card)
"""
from __future__ import annotations

import asyncio
import importlib.util
import inspect
import json
import time
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlparse

import uvicorn
from fastapi import FastAPI, Request


def _port_from_endpoint(ep: str | None) -> int | None:
    if not ep:
        return None
    try:
        return urlparse(ep).port
    except Exception:  # noqa: BLE001
        return None


def _load_manifest(agent_dir: Path) -> dict[str, Any]:
    for cand in (
        agent_dir / "framework" / ".phtnai" / "PHTN-AGENT.json",
        agent_dir / ".phtnai" / "PHTN-AGENT.json",
        agent_dir / "PHTN-AGENT.json",
    ):
        if cand.exists():
            return json.loads(cand.read_text())
    raise SystemExit(f"no PHTN-AGENT.json found under {agent_dir}")


def _load_handler(agent_dir: Path) -> Callable | None:
    for cand in (agent_dir / "src" / "handler.py", agent_dir / "handler.py"):
        if not cand.exists():
            continue
        spec = importlib.util.spec_from_file_location(
            f"phtnai_handler_{agent_dir.name}", cand
        )
        if spec is None or spec.loader is None:
            continue
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        for name, obj in vars(mod).items():
            if name.startswith("handle_") and inspect.iscoroutinefunction(obj):
                return obj
    return None


def _build_app(agent_dir: Path, manifest: dict[str, Any], handler: Callable | None) -> FastAPI:
    agent_id = manifest.get("agent_id") or agent_dir.name
    app = FastAPI(
        title=manifest.get("name", agent_id),
        version=manifest.get("version", "1.0.0"),
    )

    import os as _os
    _root = _os.environ.get("ROOT_PATH", "").rstrip("/")
    if _root and not _root.startswith("/"):
        _root = "/" + _root

    # Middleware: strip repeated ROOT_PATH prefixes injected by Azure ingress.
    # The ingress both sets root_path AND rewrites the request path, so a request
    # for /rpc arrives at the pod as /{ROOT_PATH}/rpc or /{ROOT_PATH}/{ROOT_PATH}/rpc.
    # Strip until the path no longer starts with ROOT_PATH so all routes resolve.
    if _root:
        @app.middleware("http")
        async def _strip_root_path_middleware(request: Request, call_next):  # type: ignore[type-arg]
            scope = request.scope
            path: str = scope.get("path", "")
            changed = False
            while _root and (path.startswith(_root + "/") or path == _root):
                path = path[len(_root):] or "/"
                changed = True
            if changed:
                scope["path"] = path
                scope["raw_path"] = path.encode()
            return await call_next(request)

    def _health_response():
        return {"status": "ok", "agent_id": agent_id}

    for _p in (["/healthz", "/health"] +
               ([f"{_root}/healthz", f"{_root}/health"] if _root else [])):
        app.add_api_route(_p, _health_response, methods=["GET"])

    @app.get("/.well-known/agent-card.json")
    def agent_card(request: Request) -> dict:
        try:
            base_url = str(request.base_url).rstrip("/")
        except Exception:
            base_url = f"http://localhost"
        return {
            "name": manifest.get("name", agent_id),
            "agent_id": agent_id,
            "description": manifest.get("description", ""),
            "version": manifest.get("version", "1.0.0"),
            "url": f"{base_url}/rpc",
            "supportedInterfaces": [
                {
                    "url": f"{base_url}/rpc",
                    "protocol": "JSON-RPC 2.0",
                    "protocolVersion": "2.0",
                    "protocolBinding": "HTTP+JSON",
                    "methods": ["invoke", "health.check", "agent.execute"],
                    "description": "JSON-RPC 2.0 dispatch endpoint.",
                },
                {
                    "url": f"{base_url}/.well-known/agent-card.json",
                    "protocolBinding": "HTTP+JSON",
                    "protocolVersion": "1.0",
                },
                {
                    "url": f"{base_url}/health",
                    "protocolBinding": "HTTP+JSON",
                    "protocolVersion": "1.0",
                },
            ],
            "capabilities": {
                "streaming": False,
                "pushNotifications": False,
                "stateTransitionHistory": False,
            },
            "authentication": {"schemes": ["none"]},
            "securitySchemes": {},
            "security": [],
            "defaultInputModes": manifest.get("content_types_config", {}).get("supported_input_types", ["application/json"]),
            "defaultOutputModes": manifest.get("content_types_config", {}).get("supported_output_types", ["application/json"]),
            "skills": [
                {
                    "id": s.get("skill_id") or s.get("id") or s.get("name", "default"),
                    "name": s.get("name") or s.get("skill_id") or "Skill",
                    "description": s.get("description") or "",
                    "tags": s.get("tags") or [],
                    "inputModes": ["application/json"],
                    "outputModes": ["application/json"],
                }
                for s in (manifest.get("skills") or [])
            ],
            "provider": {"organization": "PhotonAI", "url": "https://phtnai.com"},
            "signatures": [],
        }

    @app.post("/rpc")
    async def rpc(request: Request) -> dict:
        body = await request.json()
        method = body.get("method", "invoke")
        params = body.get("params", {}) or {}
        rpc_id = body.get("id")
        t0 = time.time()
        try:
            if handler is None:
                await asyncio.sleep(0.05)
                result = {"ok": True, "agent_id": agent_id, "stub": True, "echo": params}
            else:
                try:
                    sig = inspect.signature(handler)
                    n_params = sum(
                        1 for p in sig.parameters.values()
                        if p.kind in (
                            inspect.Parameter.POSITIONAL_ONLY,
                            inspect.Parameter.POSITIONAL_OR_KEYWORD,
                        )
                    )
                except (TypeError, ValueError):
                    n_params = 3
                if n_params >= 3:
                    result = await handler(method, params, manifest=manifest)
                elif n_params == 2:
                    result = await handler(method, params)
                else:
                    payload = (
                        params.get("input", params)
                        if isinstance(params.get("input"), dict)
                        else params
                    )
                    result = await handler(payload)
            latency_ms = int((time.time() - t0) * 1000)
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "result": {**result, "latency_ms": latency_ms, "agent_id": agent_id},
            }
        except Exception as e:  # noqa: BLE001
            return {
                "jsonrpc": "2.0",
                "id": rpc_id,
                "error": {"code": -32000, "message": str(e), "agent_id": agent_id},
            }

    return app


def serve_agent(agent_dir: Path) -> None:
    """Boot a single sub-agent. Called from each agent's src/run_agent.py."""
    agent_dir = Path(agent_dir).resolve()
    manifest = _load_manifest(agent_dir)
    port = (
        _port_from_endpoint(manifest.get("network", {}).get("endpoint"))
        or _port_from_endpoint(manifest.get("endpoint"))
        or manifest.get("port")
    )
    if not port:
        raise SystemExit(f"no port in manifest for {agent_dir}")
    handler = _load_handler(agent_dir)
    app = _build_app(agent_dir, manifest, handler)
    name = manifest.get("agent_id") or agent_dir.name
    print(f"[agent] {name} -> :{port}", flush=True)
    root_path = __import__("os").environ.get("ROOT_PATH", "")
    uvicorn.run(app, host="0.0.0.0", port=int(port), log_level="warning", access_log=False, root_path=root_path)
