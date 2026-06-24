"""
FastAPI Application for PHTN.AI Sub-Agent Framework

Main application factory and configuration.
Implements OTEL-compatible logging with X-PHTN-Agent-ID support.
Includes real-time execution monitoring dashboard.

Production-grade features:
- FastAPI lifespan for proper startup/shutdown resource lifecycle
- Shared httpx connection pool (configurable via env vars)
- asyncio.Semaphore for request concurrency control
- Dedicated ThreadPoolExecutor for blocking I/O
- Graceful shutdown with drain + cleanup + timeouts
- Configurable via environment variables
"""

import asyncio
import os
import re
import signal
from concurrent.futures import ThreadPoolExecutor
from contextlib import asynccontextmanager
from typing import Optional, Dict, Any, List
from datetime import datetime
from pathlib import Path

import httpx
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, HTMLResponse, FileResponse, Response
from fastapi.staticfiles import StaticFiles

from .routes import router
from .jsonrpc import router as jsonrpc_router
from .execution_stream import router as execution_stream_router
from .middleware import TracingMiddleware, ErrorHandlerMiddleware, AuthenticationMiddleware, CostGovernanceMiddleware
from .health import HealthChecker, HealthCheckConfig
from ..observability.otel_logging import get_logger

logger = get_logger(__name__)

health_checker: Optional[HealthChecker] = None

# api/ → src/ → framework/
STATIC_DIR = Path(__file__).parent.parent.parent / "static"

# ─── Production concurrency defaults (override via env) ─────────────────────
MAX_CONCURRENT_REQUESTS = int(os.environ.get("MAX_CONCURRENT_REQUESTS", "50"))
HTTPX_MAX_CONNECTIONS = int(os.environ.get("HTTPX_MAX_CONNECTIONS", "100"))
HTTPX_MAX_KEEPALIVE = int(os.environ.get("HTTPX_MAX_KEEPALIVE_CONNECTIONS", "20"))
HTTPX_KEEPALIVE_EXPIRY = int(os.environ.get("HTTPX_KEEPALIVE_EXPIRY", "30"))
IO_THREAD_POOL_SIZE = int(os.environ.get("IO_THREAD_POOL_SIZE", "10"))
SHUTDOWN_TIMEOUT_SECONDS = int(os.environ.get("SHUTDOWN_TIMEOUT_SECONDS", "15"))


class _AppResources:
    """Shared production resources created once at startup, cleaned up at shutdown."""

    __slots__ = (
        "request_semaphore", "httpx_client", "io_thread_pool",
        "_shutting_down",
    )

    def __init__(self) -> None:
        self.request_semaphore: Optional[asyncio.Semaphore] = None
        self.httpx_client: Optional[httpx.AsyncClient] = None
        self.io_thread_pool: Optional[ThreadPoolExecutor] = None
        self._shutting_down = False

    async def start(self) -> None:
        self.request_semaphore = asyncio.Semaphore(MAX_CONCURRENT_REQUESTS)
        self.httpx_client = httpx.AsyncClient(
            limits=httpx.Limits(
                max_connections=HTTPX_MAX_CONNECTIONS,
                max_keepalive_connections=HTTPX_MAX_KEEPALIVE,
                keepalive_expiry=HTTPX_KEEPALIVE_EXPIRY,
            ),
            timeout=httpx.Timeout(60.0, connect=10.0),
            verify=False,
            follow_redirects=False,
        )
        self.io_thread_pool = ThreadPoolExecutor(
            max_workers=IO_THREAD_POOL_SIZE,
            thread_name_prefix="subagent-io",
        )
        logger.info(
            f"Production resources started: "
            f"semaphore={MAX_CONCURRENT_REQUESTS}, "
            f"httpx_pool={HTTPX_MAX_CONNECTIONS}/{HTTPX_MAX_KEEPALIVE}, "
            f"io_threads={IO_THREAD_POOL_SIZE}"
        )

    async def stop(self) -> None:
        self._shutting_down = True
        logger.info("Shutting down production resources...")

        if self.httpx_client:
            try:
                await asyncio.wait_for(self.httpx_client.aclose(), timeout=SHUTDOWN_TIMEOUT_SECONDS)
                logger.info("httpx client closed")
            except Exception as e:
                logger.warning(f"httpx close error: {e}")

        if self.io_thread_pool:
            self.io_thread_pool.shutdown(wait=True, cancel_futures=False)
            logger.info("I/O thread pool shut down")

    @property
    def is_shutting_down(self) -> bool:
        return self._shutting_down


app_resources = _AppResources()


def generate_agent_card(app: FastAPI, request: Optional[Request] = None) -> Dict[str, Any]:
    """Generate the A2A v1.0 agent card.

    Card shape matches the PhotonAI reference layout exactly so the
    downstream database mapper + UI can ingest all agent cards
    with a single uniform schema:
      - supportedInterfaces: rpc / agent-card / health / status
      - provider, iconUrl, version, documentationUrl
      - capabilities (4 boolean flags)
      - securitySchemes: {} ALWAYS
      - security: [] ALWAYS
      - defaultInputModes / defaultOutputModes
      - skills[]: id, name, description, tags (snake_case),
        examples, inputModes, outputModes, inputSchema, outputSchema
      - signatures: []
    Per-skill input/output schemas are sourced from the agent's own
    prompt_config schemas in PHTN-AGENT.json.
    """
    config = getattr(app.state, "config", None)

    base_url = "http://localhost:8000"
    if request is not None:
        try:
            base_url = str(request.base_url).rstrip("/")
        except Exception:
            pass

    PUBLIC_HOST = os.getenv("PHTNAI_PUBLIC_HOST") or base_url
    public_base = PUBLIC_HOST

    if config is None:
        return {
            "name": app.title,
            "url": f"{base_url}/api/v2/",
            "description": "PHTN.AI Sub-Agent",
            "supportedInterfaces": [
                {"url": f"{base_url}/rpc", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0", "protocol": "JSON-RPC 2.0", "methods": ["agent.execute", "health.check", "a2a.describe"], "description": "Legacy JSON-RPC endpoint."},
                {"url": f"{base_url}/api/v2/", "protocolBinding": "HTTP+JSON", "protocolVersion": "2.0", "protocol": "A2A JSON-RPC 2.0", "methods": ["message/send", "message/stream", "tasks/get", "tasks/cancel", "tasks/list", "tasks/pushNotification/set", "tasks/pushNotification/get", "agent/card"], "description": "A2A v2 standard endpoint."},
                {"url": f"{base_url}/.well-known/agent-card.json", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"},
                {"url": f"{base_url}/health", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"},
                {"url": f"{base_url}/status", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"},
            ],
            "provider": {"organization": "PhotonAI", "url": "https://phtnai.com"},
            "iconUrl": f"{base_url}/icon.png",
            "version": app.version,
            "documentationUrl": f"{base_url}/docs",
            "capabilities": {
                "streaming": True,
                "pushNotifications": False,
                "stateTransitionHistory": True,
            },
            "authentication": {"schemes": ["none"]},
            "securitySchemes": {},
            "security": [],
            "defaultInputModes": ["application/json", "text/plain"],
            "defaultOutputModes": ["application/json", "text/plain"],
            "skills": [],
            "signatures": [],
        }

    pc_in = (getattr(config, "prompt_config", None).input_schema or {}) if (config.prompt_config and getattr(config.prompt_config, "input_schema", None)) else {}
    pc_out = (getattr(config, "prompt_config", None).output_schema or {}) if (config.prompt_config and getattr(config.prompt_config, "output_schema", None)) else {}

    in_validation = pc_in.get("validation", {}) if isinstance(pc_in, dict) else {}
    in_required = list(in_validation.get("requiredFields") or [])
    in_props = in_validation.get("properties") or {}
    out_props = (pc_out.get("properties") or {}) if isinstance(pc_out, dict) else {}

    agent_input_schema = {
        "type": "object",
        "required": in_required,
        "properties": in_props,
    }
    agent_output_schema = {
        "type": "object",
        "properties": out_props,
    }

    def _snake(s: str) -> str:
        return re.sub(r"[^a-z0-9_]+", "_", (s or "").lower()).strip("_")

    category_tag = _snake(config.category) if config.category else "general"
    skills_list: List[Dict[str, Any]] = []
    for skill in (config.skills or []):
        sid = skill.get("skill_id") or skill.get("id") or ""
        sname = skill.get("name") or sid or "Skill"
        sdesc = skill.get("description") or f"Skill: {sname}"

        sid_snake = _snake(sid)
        parts = [_snake(p) for p in re.split(r"[._\-]", sid) if p]
        tags = list(dict.fromkeys([t for t in ([sid_snake] + parts + [category_tag]) if t]))

        examples = [
            f"Run {sname} for the current request.",
            "{\"input\": \"" + f"Invoke {sid} with request payload" + "\", \"session_id\": \"" + sid + "-1\"}",
        ]

        scfg = skill.get("config") or {}
        skill_input_schema = scfg.get("input_schema") or agent_input_schema
        skill_output_schema = scfg.get("output_schema") or agent_output_schema

        skills_list.append({
            "id": sid,
            "name": sname,
            "description": sdesc,
            "tags": tags,
            "examples": examples,
            "inputModes": ["application/json", "text/plain"],
            "outputModes": ["application/json", "text/plain"],
            "inputSchema": skill_input_schema,
            "outputSchema": skill_output_schema,
        })

    for tool in (config.tools or []):
        tool_tags = list(dict.fromkeys([
            _snake(getattr(tool, "tool_id", "")),
            _snake(getattr(tool, "type", "") or "tool"),
            category_tag,
        ]))
        skills_list.append({
            "id": tool.tool_id,
            "name": tool.name,
            "description": tool.description or f"Tool: {tool.name}",
            "tags": [t for t in tool_tags if t],
            "examples": [],
            "inputModes": ["application/json"],
            "outputModes": ["application/json"],
            "inputSchema": agent_input_schema,
            "outputSchema": agent_output_schema,
        })

    if not skills_list:
        skills_list.append({
            "id": "default-skill",
            "name": "General Assistance",
            "description": config.description or "General agent assistance",
            "tags": ["general", "assistant", category_tag],
            "examples": ["How can you help me?"],
            "inputModes": ["text/plain"],
            "outputModes": ["text/plain"],
            "inputSchema": agent_input_schema,
            "outputSchema": agent_output_schema,
        })

    streaming_enabled = False
    try:
        streaming_enabled = bool(config.execution_config.enable_streaming) if config.execution_config else False
    except Exception:
        streaming_enabled = False

    return {
        "name": config.name,
        "url": f"{public_base}/api/v2/",
        "description": config.description or f"PHTN.AI Agent: {config.name}",
        "supportedInterfaces": [
            {"url": f"{public_base}/rpc", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0", "protocol": "JSON-RPC 2.0", "methods": ["agent.execute", "health.check", "a2a.describe"], "description": "Legacy JSON-RPC endpoint."},
            {"url": f"{public_base}/api/v2/", "protocolBinding": "HTTP+JSON", "protocolVersion": "2.0", "protocol": "A2A JSON-RPC 2.0", "methods": ["message/send", "message/stream", "tasks/get", "tasks/cancel", "tasks/list", "tasks/pushNotification/set", "tasks/pushNotification/get", "agent/card"], "description": "A2A v2 standard endpoint."},
            {"url": f"{public_base}/.well-known/agent-card.json", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"},
            {"url": f"{public_base}/health", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"},
            {"url": f"{public_base}/status", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"},
        ],
        "provider": {
            "organization": config.owner or "PhotonAI",
            "url": "https://phtnai.com",
        },
        "iconUrl": f"{public_base}/icon.png",
        "version": config.version,
        "documentationUrl": f"{public_base}/docs",
        "capabilities": {
            "streaming": streaming_enabled,
            "pushNotifications": False,
            "stateTransitionHistory": True,
        },
        "authentication": {"schemes": ["none"]},
        "securitySchemes": {},
        "security": [],
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json", "text/plain"],
        "skills": skills_list,
        "signatures": [],
    }



def create_app(
    title: str = "PHTN.AI Sub-Agent API",
    version: str = "2.0.0",
    debug: bool = False,
    cors_origins: Optional[list] = None,
) -> FastAPI:
    """
    Create FastAPI application with production-grade lifecycle.

    Args:
        title: API title
        version: API version
        debug: Enable debug mode
        cors_origins: CORS allowed origins

    Returns:
        FastAPI application
    """

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        """Production lifecycle: startup → yield → shutdown with full cleanup."""
        # ── STARTUP ─────────────────────────────────────────────────────
        logger.info(f"Starting {title} v{version}")
        await app_resources.start()
        app.state.resources = app_resources

        if health_checker:
            _wire_health_components(app, health_checker)
            health_checker.mark_startup_complete()

        logger.info(f"{title} v{version} ready for traffic")

        yield

        # ── SHUTDOWN ────────────────────────────────────────────────────
        logger.info(f"Shutting down {title} — draining in-flight requests...")

        await _cleanup_agent_resources(app)
        await app_resources.stop()

        _cancel_straggler_tasks()
        logger.info(f"{title} shutdown complete")

    app = FastAPI(
        title=title,
        version=version,
        description="Enterprise-grade Sub-Agent Framework API",
        debug=debug,
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/openapi.json",
        lifespan=lifespan,
    )

    if cors_origins:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=cors_origins,
            allow_credentials=True,
            allow_methods=["*"],
            allow_headers=["*"],
        )

    app.add_middleware(ErrorHandlerMiddleware)
    app.add_middleware(CostGovernanceMiddleware)
    app.add_middleware(AuthenticationMiddleware)
    app.add_middleware(TracingMiddleware)

    app.include_router(router, prefix="/api/v2")
    app.include_router(jsonrpc_router, prefix="/api/v2", tags=["jsonrpc"])
    app.include_router(execution_stream_router, prefix="/api/v2", tags=["execution"])

    global health_checker
    health_config = HealthCheckConfig(
        enabled=True,
        include_details=True,
        liveness_enabled=True,
        readiness_enabled=True,
        startup_enabled=True,
        check_llm=True,
        check_tools=True,
        check_memory=True,
        check_mcp=True,
    )
    health_checker = HealthChecker(config=health_config, version=version)
    app.state.health_checker = health_checker

    app.include_router(health_checker.create_router(), tags=["Health"])

    # ─── LLM cost telemetry (cumulative since pod start) ────────────────────
    @app.get("/api/llm-usage", tags=["Observability"])
    async def llm_usage():
        """Return cumulative LLM token usage + USD cost since pod start."""
        from ..llm.router import get_global_usage
        return get_global_usage()

    # ─── Runtime concurrency info ───────────────────────────────────────────
    @app.get("/api/concurrency", tags=["Observability"])
    async def concurrency_info():
        """Return current concurrency utilization snapshot."""
        res = app_resources
        sem = res.request_semaphore
        in_flight = MAX_CONCURRENT_REQUESTS - (sem._value if sem else MAX_CONCURRENT_REQUESTS)
        return {
            "max_concurrent_requests": MAX_CONCURRENT_REQUESTS,
            "in_flight_requests": in_flight,
            "available_slots": sem._value if sem else MAX_CONCURRENT_REQUESTS,
            "httpx_pool": {
                "max_connections": HTTPX_MAX_CONNECTIONS,
                "max_keepalive": HTTPX_MAX_KEEPALIVE,
            },
            "io_thread_pool_size": IO_THREAD_POOL_SIZE,
            "shutting_down": res.is_shutting_down,
        }

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
    
    @app.get("/dashboard", response_class=HTMLResponse)
    async def dashboard():
        """Serve the Sub-Agent Execution Monitor dashboard."""
        dashboard_path = STATIC_DIR / "dashboard.html"
        if dashboard_path.exists():
            return FileResponse(dashboard_path, media_type="text/html")
        return HTMLResponse(
            content="<h1>Dashboard not found</h1><p>Please ensure dashboard.html exists in the static folder.</p>",
            status_code=404
        )
    
    @app.get("/.well-known/agent-card.json")
    async def agent_card(request: Request):
        """Agent Card endpoint for A2A protocol discovery."""
        return JSONResponse(
            content=generate_agent_card(app, request),
            media_type="application/json"
        )
    
    @app.get("/.well-known/agent.json")
    async def agent_json(request: Request):
        """Alias for agent-card.json for compatibility."""
        return JSONResponse(
            content=generate_agent_card(app, request),
            media_type="application/json"
        )
    

    @app.get("/status")
    async def status_endpoint(request: Request):
        """Runtime status snapshot for the agent (A2A discovery aux endpoint)."""
        config = getattr(app.state, "config", None)
        hc = getattr(app.state, "health_checker", None)
        ready = True
        try:
            if hc is not None and hasattr(hc, "is_ready"):
                ready = bool(hc.is_ready())
        except Exception:
            ready = True
        return JSONResponse(
            content={
                "agent_id": getattr(config, "agent_id", None),
                "name": getattr(config, "name", app.title),
                "version": getattr(config, "version", app.version),
                "status": (config.status.value if (config and config.status) else "unknown"),
                "ready": ready,
                "category": getattr(config, "category", None),
                "tenant": getattr(config, "tenant", None),
                "timestamp": datetime.utcnow().isoformat() + "Z",
            },
            media_type="application/json",
        )


    @app.post("/process")
    async def process_endpoint(request: Request):
        """A2A reference '/process' endpoint.

        Accepts JSON ({input, session_id} or full A2A {message: {parts: [...]}})
        or plain text. Wraps the body in a JSON-RPC message/send envelope and
        delegates to the existing JSON-RPC handler.
        """
        from .jsonrpc import handle_message_send
        try:
            ctype = (request.headers.get("content-type") or "").lower()
            if "application/json" in ctype:
                body = await request.json()
            else:
                raw = (await request.body()).decode("utf-8", errors="replace")
                body = {"input": raw}
        except Exception as e:
            return JSONResponse(status_code=400, content={"error": "bad_request", "message": f"Could not parse body: {e}"})

        if isinstance(body, dict) and isinstance(body.get("message"), dict) and body["message"].get("parts"):
            params = {"message": body["message"], "contextId": body.get("contextId") or body.get("session_id")}
        else:
            text = body.get("input") if isinstance(body, dict) else str(body)
            if text is None and isinstance(body, dict):
                text = body.get("text") or body.get("message") or ""
            if not isinstance(text, str):
                import json as _json
                text = _json.dumps(text)
            params = {
                "message": {"parts": [{"kind": "text", "text": text}]},
                "contextId": (body.get("session_id") if isinstance(body, dict) else None),
            }
        try:
            result = await handle_message_send(params, app.state)
            return JSONResponse(status_code=200, content=result)
        except Exception as e:
            return JSONResponse(status_code=500, content={"error": "process_failed", "message": str(e)})

    @app.get("/icon.png")
    async def icon_endpoint():
        """Serve a 1x1 transparent PNG so the iconUrl in the card resolves."""
        import base64
        png = base64.b64decode(
            "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        )
        return Response(content=png, media_type="image/png")

    return app


# ─── Production lifecycle helpers ───────────────────────────────────────────

def _wire_health_components(app: FastAPI, hc: HealthChecker) -> None:
    """Wire runtime components into HealthChecker so readiness probes work."""
    llm_router = getattr(app.state, "llm_router", None)
    tool_registry = getattr(app.state, "tool_registry", None)
    memory_manager = getattr(app.state, "memory_manager", None)
    mcp_manager = getattr(app.state, "mcp_manager", None)
    hc.set_components(
        llm_router=llm_router,
        tool_registry=tool_registry,
        memory_manager=memory_manager,
        mcp_manager=mcp_manager,
    )
    wired = [n for n, v in [("llm", llm_router), ("tools", tool_registry),
                             ("memory", memory_manager), ("mcp", mcp_manager)] if v]
    if wired:
        logger.info(f"Health checker wired: {', '.join(wired)}")


async def _cleanup_agent_resources(app: FastAPI) -> None:
    """Close agent-level resources (LLM providers, MCP, etc.) with timeouts."""
    llm_router = getattr(app.state, "llm_router", None)
    if llm_router and hasattr(llm_router, "close"):
        try:
            await asyncio.wait_for(llm_router.close(), timeout=SHUTDOWN_TIMEOUT_SECONDS)
            logger.info("LLM router closed")
        except Exception as e:
            logger.warning(f"LLM router close error: {e}")

    mcp_manager = getattr(app.state, "mcp_manager", None)
    if mcp_manager and hasattr(mcp_manager, "disconnect_all"):
        try:
            await asyncio.wait_for(mcp_manager.disconnect_all(), timeout=SHUTDOWN_TIMEOUT_SECONDS)
            logger.info("MCP manager disconnected")
        except Exception as e:
            logger.warning(f"MCP disconnect error: {e}")

    agent = getattr(app.state, "agent", None)
    if agent and hasattr(agent, "close"):
        try:
            await asyncio.wait_for(agent.close(), timeout=SHUTDOWN_TIMEOUT_SECONDS)
            logger.info("Agent closed")
        except Exception as e:
            logger.warning(f"Agent close error: {e}")


def _cancel_straggler_tasks() -> None:
    """Cancel any leftover asyncio tasks after shutdown."""
    try:
        loop = asyncio.get_running_loop()
        pending = [t for t in asyncio.all_tasks(loop)
                    if not t.done() and t is not asyncio.current_task()]
        if pending:
            logger.info(f"Cancelling {len(pending)} straggler tasks")
            for task in pending:
                task.cancel()
    except Exception:
        pass
