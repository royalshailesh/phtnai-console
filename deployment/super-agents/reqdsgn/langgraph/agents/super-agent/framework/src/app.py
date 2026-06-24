from contextlib import asynccontextmanager
from fastapi import FastAPI, File, Form, Request, UploadFile, WebSocket
from fastapi.websockets import WebSocketDisconnect
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, StreamingResponse
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse
from typing import Optional, Union, Dict, Any, List
from openai import OpenAI
from jinja2 import Environment, FileSystemLoader

import yaml
import asyncio
import fnmatch
import httpx
import json
import logging
import os
import tarfile
import traceback
import uuid
import uuid as _uuid
import zipfile
import zipfile as _zf
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urljoin
# Load environment variables
from dotenv import load_dotenv
load_dotenv()

# Import configuration with schema support
from config import (
    SUPER_AGENT_NAME, SERVICE_PORT, SUB_AGENTS, NOTIFICATION_AGENT,
    LOG_LEVEL, TRACING_ENABLED, TRACING_SAMPLING_RATE, OTEL_SERVICE_NAME,
    RETRY_ENABLED, RETRY_MAX_RETRIES, HANDOFF_TYPE, HANDOFF_DATA_FLOW,
    HEALTH_CHECK_POLLING_ENABLED, HEALTH_CHECK_POLLING_INTERVAL,
    get_config_summary
)

# Import observability module
from core.observability import (
    initialize_observability, get_metrics_collector,
    ObservabilityConfig, MetricsCollector
)

# Import high-volume concurrency module
from core.concurrency import (
    HighVolumeRequestHandler,
    ConcurrencyConfig,
    ConcurrencyManager,
    ConnectionPoolManager,
    init_high_volume_handler
)

# Import correlation ID module for distributed tracing
from core.correlation import (
    CorrelationIdMiddleware,
    CorrelationIdFilter,
    get_correlation_id,
    set_correlation_id,
    get_or_create_correlation_id,
    get_correlation_headers,
    inject_correlation_headers,
    CORRELATION_ID_HEADER
)

# Import PHTN Agent ID module for enterprise tracing (v8 - 18 parts with AGENT-TYPE)
from core.phtn_agent_id import (
    PhtnAgentIdFilter,
    init_phtn_agent_id,
    get_phtn_builder,
    build_super_agent_phtn_id,
    build_sub_agent_phtn_id,
    get_app_name,
    set_app_name,
    PHTN_AGENT_ID_HEADER,
    PHTN_APP_NAME_HEADER
)

# Import state store for HITL workflow checkpoints
from core.state_store import (
    initialize_state_store,
    get_state_store,
    create_hitl_checkpoint,
    approve_checkpoint,
    CheckpointStatus,
    WorkflowCheckpoint
)

# Configure logging based on schema settings with correlation ID and PHTN Agent ID support
# Safely convert LOG_LEVEL string to logging constant
def get_log_level(level_str):
    """Convert log level string to logging constant."""
    if isinstance(level_str, int):
        return level_str
    level_str = str(level_str).upper()
    # Map common log levels
    level_map = {
        "DEBUG": logging.DEBUG,
        "INFO": logging.INFO,
        "WARNING": logging.WARNING,
        "ERROR": logging.ERROR,
        "CRITICAL": logging.CRITICAL,
    }
    return level_map.get(level_str, logging.INFO)

logging.basicConfig(
    level=get_log_level(LOG_LEVEL),
    format='{"timestamp": "%(asctime)s", "level": "%(levelname)s", "logger": "%(name)s", "phtn_agent_id": "%(phtn_agent_id)s", "app_name": "%(app_name)s", "correlation_id": "%(correlation_id)s", "message": "%(message)s"}',
    datefmt='%Y-%m-%dT%H:%M:%S'
)

# Add file handler for local logs
logs_dir = Path("logs")
logs_dir.mkdir(exist_ok=True)
file_handler = logging.FileHandler(logs_dir / "super-agent.log")
file_handler.setLevel(get_log_level(LOG_LEVEL))
file_handler.setFormatter(logging.Formatter(
    '{"timestamp": "%(asctime)s", "level": "%(levelname)s", "logger": "%(name)s", "phtn_agent_id": "%(phtn_agent_id)s", "app_name": "%(app_name)s", "correlation_id": "%(correlation_id)s", "message": "%(message)s"}',
    datefmt='%Y-%m-%dT%H:%M:%S'
))
logging.getLogger().addHandler(file_handler)


class SocketIOLogFilter(logging.Filter):
    """
    Filter to suppress Socket.IO polling 404 logs.
    
    These are caused by clients trying to connect via Socket.IO when the server
    doesn't have a Socket.IO endpoint. They just clutter the logs.
    """
    
    def filter(self, record: logging.LogRecord) -> bool:
        # Suppress Socket.IO polling requests that return 404
        if hasattr(record, 'msg') and isinstance(record.msg, str):
            if 'socket.io' in record.msg.lower() and '404' in record.msg:
                return False
        return True


# Add correlation ID and PHTN Agent ID filters to root logger
root_logger = logging.getLogger()
correlation_filter = CorrelationIdFilter()
phtn_agent_id_filter = PhtnAgentIdFilter()
socketio_filter = SocketIOLogFilter()
for handler in root_logger.handlers:
    handler.addFilter(correlation_filter)
    handler.addFilter(phtn_agent_id_filter)
    handler.addFilter(socketio_filter)

# Also add to uvicorn access logger to suppress Socket.IO 404s
uvicorn_access_logger = logging.getLogger("uvicorn.access")
uvicorn_access_logger.addFilter(socketio_filter)

# Setup logger for app.py early so we can use it in Azure initialization
logger = logging.getLogger(__name__)

# Initialize OpenAI client for natural language to JSON conversion
openai_client = None
try:
    openai_api_key = os.getenv("OPENAI_API_KEY")
    if openai_api_key:
        # SSL verification disabled for development (hardcoded)
        # TODO: For production, install proper SSL certificates and remove this workaround
        import httpx
        http_client = httpx.Client(verify=False)
        openai_client = OpenAI(api_key=openai_api_key, http_client=http_client)
        logger.warning("⚠️  OpenAI client initialized with SSL verification DISABLED (hardcoded - not recommended for production)")
    else:
        logger.warning("⚠️  OPENAI_API_KEY not set - /prompt endpoint will not be available")
except Exception as e:
    logger.error(f"❌ Failed to initialize OpenAI client: {e}")
    logger.error("""\n🔧 SSL Certificate Error Fix for macOS:
    1. Install certificates: /Applications/Python\ 3.11/Install\ Certificates.command
    2. Or install certifi: pip install --upgrade certifi
    3. Remove hardcoded SSL disable in app.py for production
    """)

# Initialize Jinja2 template environment for system prompts
template_env = None
prompt_config = None
try:
    # Setup Jinja2 environment
    template_dir = os.path.join(os.path.dirname(__file__), 'templates')
    template_env = Environment(
        loader=FileSystemLoader(template_dir),
        trim_blocks=True,
        lstrip_blocks=True
    )
    
    # Load prompt configuration
    config_path = os.path.join(os.path.dirname(__file__), 'config', 'prompt_templates.yaml')
    with open(config_path, 'r') as f:
        prompt_config = yaml.safe_load(f)
    
    logger.info("✅ Jinja2 template environment initialized")
    logger.info(f"✅ Loaded prompt configuration from {config_path}")
except Exception as e:
    logger.error(f"❌ Failed to initialize template environment: {e}")
    logger.warning("   System prompts will use fallback hardcoded version")

# =============================================================================
# AGENT TRACE LOGGER - Dedicated logger for agent input/output traces
# =============================================================================
# This logger is specifically for agent execution traces (inputs/outputs)
# and is sent ONLY to Azure File Share (agent_trace.log)
# 
# Usage:
#   agent_trace_logger.info("[INPUT] Agent: flight_agent, Input: {...}")
#   agent_trace_logger.info("[OUTPUT] Agent: flight_agent, Output: {...}")
#   agent_trace_logger.info("[INPUT-PARALLEL] Agent: hotel_agent, Input: {...}")
#   agent_trace_logger.info("[OUTPUT-PARALLEL] Agent: hotel_agent, Output: {...}")
#
# The logger outputs to:
#   - Local file: logs/agent_trace.log
#   - Azure File Share: fs-dev-app-logs/agent-logs/agent_trace.log (if enabled)
# =============================================================================
agent_trace_logger = logging.getLogger("agent_trace")
agent_trace_logger.setLevel(logging.INFO)
agent_trace_logger.propagate = False  # Don't send to root logger (keeps it separate)

# Local file handler for agent_trace.log
agent_trace_file_handler = logging.FileHandler(logs_dir / "agent_trace.log")
agent_trace_file_handler.setLevel(logging.INFO)
agent_trace_file_handler.setFormatter(logging.Formatter(
    '{"timestamp": "%(asctime)s", "level": "%(levelname)s", "logger": "%(name)s", "phtn_agent_id": "%(phtn_agent_id)s", "app_name": "%(app_name)s", "correlation_id": "%(correlation_id)s", "message": "%(message)s"}',
    datefmt='%Y-%m-%dT%H:%M:%S'
))
agent_trace_file_handler.addFilter(correlation_filter)
agent_trace_file_handler.addFilter(phtn_agent_id_filter)
agent_trace_logger.addHandler(agent_trace_file_handler)

logger.info("✅ Agent trace logger initialized (agent_trace.log)")

# =============================================================================
# State Store Initialization
# =============================================================================
# Initialize state store for Redis-backed session persistence
# Supports both in-memory (development) and Redis (production) backends
# Configuration can be provided via PHTN-SCHEMA.json or env vars
# =============================================================================
try:
    # Default configuration for state store
    state_config = {
        "storageBackend": os.getenv("STATE_STORAGE_BACKEND", "MEMORY"),
        "redis": {
            "enabled": os.getenv("REDIS_ENABLED", "false"),
            "host": "${REDIS_HOST:-localhost}",
            "port": "${REDIS_PORT:-6379}",
            "password": "${REDIS_PASSWORD}",
            "database": "${REDIS_DB:-0}",
            "keyPrefix": "phtn:",
            "ssl": {
                "enabled": "${REDIS_SSL_ENABLED:-false}"
            },
            "connectionMode": "${REDIS_CONNECTION_MODE:-STANDALONE}",
            "sentinel": {
                "enabled": "${REDIS_SENTINEL_ENABLED:-false}",
                "masterName": "${REDIS_SENTINEL_MASTER}"
            },
            "cluster": {
                "enabled": "${REDIS_CLUSTER_ENABLED:-false}"
            }
        }
    }
    
    # Initialize state store with config
    state_store = initialize_state_store(state_config)
    logger.info("✅ State store initialized for chat session persistence")
except Exception as e:
    logger.error(f"❌ Failed to initialize state store: {e}")
    logger.warning("   Chat sessions may not persist across restarts")

# =============================================================================
# Helper function to get base URL dynamically
# =============================================================================
def get_base_url(request: Optional[Request] = None) -> str:
    """
    Get the base URL for the application.

    Works in both local and container environments:
    - If request is provided, uses the request's base URL (works in containers with reverse proxies)
    - Otherwise, uses environment variables or defaults to localhost

    Args:
        request: FastAPI Request object (optional)

    Returns:
        Base URL string (e.g., "http://localhost:5001" or "https://example.com")
    """
    # Try to get from request first (works with reverse proxies, containers, etc.)
    if request:
        # Use request's base URL - this handles:
        # - Containers behind reverse proxies
        # - Different hostnames/domains
        # - HTTPS/HTTP automatically
        base_url = str(request.base_url).rstrip('/')
        return base_url

    # Fallback: Use environment variables or construct from config
    # Check for explicit base URL
    base_url_env = os.getenv("BASE_URL") or os.getenv("SERVICE_URL")
    if base_url_env:
        return base_url_env.rstrip('/')

    # Check for host and port separately
    host = os.getenv("HOST", "0.0.0.0")
    port = SERVICE_PORT

    # If host is 0.0.0.0, use localhost for URLs (0.0.0.0 is not a valid URL host)
    if host == "0.0.0.0":
        host = "localhost"

    # Check if HTTPS is enabled
    scheme = "https" if os.getenv("HTTPS", "false").lower() == "true" else "http"

    return f"{scheme}://{host}:{port}"

# Initialize Azure File Share logging from .env file
azure_fileshare_enabled = os.getenv("AZURE_FILESHARE_ENABLED", "false").lower() == "true"

# Azure File Share configuration from .env
AZURE_CONFIG = {
    'connection_string': os.getenv("AZURE_STORAGE_CONNECTION_STRING", ""),
    'share_name': os.getenv("AZURE_FILE_SHARE", "fs-dev-app-logs"),
    'directory_name': os.getenv("AZURE_FILESHARE_DIRECTORY", "agent-logs"),
    'file_name': os.getenv("AZURE_FILESHARE_FILENAME", "super-agent-logs.log"),
    'buffer_size': int(os.getenv("AZURE_FILESHARE_BUFFER_SIZE", "10")),
    'log_format': os.getenv("AZURE_FILESHARE_LOG_FORMAT", "json"),
    'ssl_verify': os.getenv("AZURE_FILESHARE_SSL_VERIFY", "false").lower() == "true"
}

# Initialize the Azure handler based on .env configuration
azure_handler = None
if azure_fileshare_enabled:
    logger.info("Azure File Share logging is ENABLED (from .env file)")
    try:
        # Import handler directly to avoid package initialization issues
        import importlib.util
        azure_handler_path = os.path.join(os.path.dirname(__file__), 'observability', 'azure_fileshare_handler.py')
        spec = importlib.util.spec_from_file_location("azure_fileshare_handler", azure_handler_path)
        azure_handler_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(azure_handler_module)
        get_azure_fileshare_handler = azure_handler_module.get_azure_fileshare_handler

        # Read values from AZURE_CONFIG (loaded from .env)
        azure_connection_string = AZURE_CONFIG['connection_string']
        azure_share_name = AZURE_CONFIG['share_name']
        azure_directory_name = AZURE_CONFIG['directory_name']
        azure_file_name = AZURE_CONFIG['file_name']
        azure_buffer_size = AZURE_CONFIG['buffer_size']
        azure_log_format = AZURE_CONFIG['log_format']
        azure_ssl_verify = AZURE_CONFIG['ssl_verify']

        # Log connection string status
        if azure_connection_string:
            conn_preview = azure_connection_string[:50] + "..." if len(azure_connection_string) > 50 else azure_connection_string
            logger.info(f"Connection String: {conn_preview}")

        if not azure_connection_string:
            logger.warning("Azure File Share logging disabled: AZURE_STORAGE_CONNECTION_STRING not set")
        else:
            logger.info(f"Share: {azure_share_name}")
            logger.info(f"Directory: {azure_directory_name}")
            logger.info(f"File: {azure_file_name}")
            logger.info(f"Buffer size: {azure_buffer_size}")
            logger.info(f"Format: {azure_log_format}")

            azure_handler = get_azure_fileshare_handler(
                connection_string=azure_connection_string,
                share_name=azure_share_name,
                directory_name=azure_directory_name,
                file_name=azure_file_name,
                buffer_size=azure_buffer_size,
                log_format=azure_log_format,
                ssl_verify=azure_ssl_verify
            )

            # Add Azure handler to root logger with filters
            azure_handler.addFilter(correlation_filter)
            azure_handler.addFilter(phtn_agent_id_filter)
            azure_handler.addFilter(socketio_filter)
            root_logger.addHandler(azure_handler)

            # Test write immediately to verify connection
            try:
                test_log = logging.LogRecord(
                    name="azure_test",
                    level=logging.INFO,
                    pathname="",
                    lineno=0,
                    msg="Azure File Share handler test - initialization successful",
                    args=(),
                    exc_info=None
                )
                azure_handler.emit(test_log)
                azure_handler.flush()  # Force immediate flush
                logger.info("Azure File Share handler initialized and test write completed")
            except Exception as e:
                logger.warning(f"Azure File Share handler initialized but test write failed: {e}")
                import traceback
                traceback.print_exc()

            logger.info("Azure File Share handler initialized and added to logger")
            
            # =============================================================================
            # AGENT TRACE AZURE HANDLER - Separate Azure handler for agent traces only
            # =============================================================================
            try:
                # Create a separate Azure handler specifically for agent traces
                agent_trace_azure_handler = get_azure_fileshare_handler(
                    connection_string=azure_connection_string,
                    share_name=azure_share_name,
                    directory_name=azure_directory_name,
                    file_name="agent_trace.log",  # Separate file for agent traces
                    buffer_size=azure_buffer_size,
                    log_format=azure_log_format,
                    ssl_verify=azure_ssl_verify
                )
                
                # Add filters to agent trace Azure handler
                agent_trace_azure_handler.addFilter(correlation_filter)
                agent_trace_azure_handler.addFilter(phtn_agent_id_filter)
                agent_trace_azure_handler.addFilter(socketio_filter)
                
                # Add Azure handler ONLY to agent_trace logger (not root logger)
                agent_trace_logger.addHandler(agent_trace_azure_handler)
                
                logger.info("✅ Agent trace Azure handler initialized (sends agent_trace.log to Azure)")
                logger.info(f"   Azure File: {azure_share_name}/{azure_directory_name}/agent_trace.log")
            except Exception as e:
                logger.error(f"Failed to initialize Agent Trace Azure handler: {e}")
                import traceback
                traceback.print_exc()
            
    except Exception as e:
        logger.error(f"Failed to initialize Azure File Share logging: {e}")
        import traceback
        traceback.print_exc()
else:
    logger.info("Azure File Share logging is DISABLED")

# Log configuration summary at startup
logger.info("=" * 60)
logger.info("PHTN.AI Super-Agent Framework Starting")
logger.info("=" * 60)
config_summary = get_config_summary()
logger.info(f"Configuration Mode: {config_summary['mode']}")
logger.info(f"Service: {config_summary['service']['name']}:{config_summary['service']['port']}")
logger.info(f"Environment: {config_summary['service']['environment']}")
logger.info(f"Sub-Agents: {config_summary['sub_agents']}")
logger.info(f"Retry: enabled={config_summary['retry']['enabled']}, max={config_summary['retry']['max_retries']}")
logger.info(f"Tracing: enabled={config_summary['tracing']['enabled']}, sampling={config_summary['tracing']['sampling_rate']}")
logger.info(f"Handoff: type={config_summary['handoff']['type']}, flow={config_summary['handoff']['data_flow']}")
logger.info("=" * 60)

# Try to use dynamic orchestrator, fallback to legacy if config not found
try:

    from graph_dynamic import DynamicOrchestrator as Orchestrator
    USE_DYNAMIC_ORCHESTRATOR = True
    print("✅ Using schema-driven DynamicOrchestrator")
    orch = Orchestrator()
except Exception as e:
    print(f"⚠️  Dynamic orchestrator not available ({e}), using legacy Orchestrator")
    from graph import Orchestrator
    USE_DYNAMIC_ORCHESTRATOR = False
    orch = Orchestrator()

# Try to import enhanced_orchestrator (RCA-specific, optional)
try:
    from enhanced_orchestrator import enhanced_orchestrator
    HAS_ENHANCED_ORCHESTRATOR = True
    print("✅ Enhanced RCA orchestrator available")
except Exception as e:
    print(f"⚠️  Enhanced orchestrator not available: {e}")
    print("   This is OK - core orchestration will work without it")
    enhanced_orchestrator = None
    HAS_ENHANCED_ORCHESTRATOR = False


# Derive a short run-id prefix from the schema workflowId (generic, not hardcoded)
# e.g. "s2j-conversion-workflow-001" → "s2j"
# e.g. "rca-analysis-workflow-001"   → "rca"
def _derive_run_prefix() -> str:
    try:
        if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
            wf_id: str = orch.config.workflowId or ""
            prefix = wf_id.split("-")[0][:8] if wf_id else ""
            return prefix or SUPER_AGENT_NAME.split("_")[0][:8]
    except Exception:
        pass
    return SUPER_AGENT_NAME.split("_")[0][:8]

RUN_ID_PREFIX = _derive_run_prefix()
print(f"✅ Run ID prefix derived from schema: '{RUN_ID_PREFIX}'")


# =============================================================================
# HIGH-VOLUME REQUEST HANDLING - CONCURRENCY CONFIGURATION
# =============================================================================
# These settings enable handling 10,000+ concurrent requests
# Configurable via environment variables for production tuning
# =============================================================================

# Get concurrency limits from environment (with sensible defaults)
MAX_CONCURRENT_ORCHESTRATIONS = int(os.getenv("MAX_CONCURRENT_ORCHESTRATIONS", "100"))
MAX_CONCURRENT_AGENT_CALLS = int(os.getenv("MAX_CONCURRENT_AGENT_CALLS", "500"))
MAX_CONNECTIONS_PER_AGENT = int(os.getenv("HTTPX_MAX_CONNECTIONS", "100"))
CONNECTION_KEEPALIVE = int(os.getenv("HTTPX_KEEPALIVE_EXPIRY", "30"))

# Create concurrency configuration
concurrency_config = ConcurrencyConfig(
    max_concurrent_orchestrations=MAX_CONCURRENT_ORCHESTRATIONS,
    max_concurrent_agent_calls=MAX_CONCURRENT_AGENT_CALLS,
    max_connections_per_agent=MAX_CONNECTIONS_PER_AGENT,
    connection_keepalive=CONNECTION_KEEPALIVE,
    requests_per_second_per_agent=100,  # Rate limiting per agent
    burst_allowance=50  # Allow burst traffic
)

# Global high-volume handler (initialized on startup)
high_volume_handler: Optional[HighVolumeRequestHandler] = None

# Global state store instance (for HITL checkpoints)
state_store = None

# Output directory for orchestration run artifacts
OUTPUT_DIR = Path(__file__).parent / ".local" / "runs"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)


# =============================================================================
# APPLICATION LIFECYCLE - STARTUP/SHUTDOWN
# =============================================================================

@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    FastAPI lifespan handler for startup/shutdown.

    Initializes:
    - High-volume request handling (connection pools, rate limiters)
    - State store for HITL workflow checkpoints (Redis or in-memory)
    - Orchestrator warm-up
    """
    global high_volume_handler, state_store

    # ===== STARTUP =====
    logger.info("Starting PHTN.AI Super-Agent Framework...")

    try:
        high_volume_handler = await init_high_volume_handler(
            max_concurrent_orchestrations=MAX_CONCURRENT_ORCHESTRATIONS,
            max_concurrent_agent_calls=MAX_CONCURRENT_AGENT_CALLS
        )
        logger.info(f"High-volume handler initialized: "
                     f"max_orch={MAX_CONCURRENT_ORCHESTRATIONS}, "
                     f"max_agent={MAX_CONCURRENT_AGENT_CALLS}, "
                     f"max_conn={MAX_CONNECTIONS_PER_AGENT}, "
                     f"keepalive={CONNECTION_KEEPALIVE}s")
    except Exception as e:
        logger.error(f"Failed to initialize high-volume handler: {e}")
        logger.warning("Continuing without high-volume optimizations")

    try:
        state_config = {}
        if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
            state_config = orch.config.stateManagement.dict() if hasattr(orch.config, 'stateManagement') else {}
        state_store = initialize_state_store(state_config)
        logger.info("State store initialized for HITL checkpoints")
    except Exception as e:
        logger.warning(f"State store initialization failed: {e} — HITL will use in-memory storage")

    # Initialize observability from schema if available
    try:
        if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
            metrics_collector = initialize_observability(orch.config)
            logger.info("Observability initialized from schema")
        else:
            logger.info("Using default observability (no schema)")
    except Exception as e:
        logger.warning(f"Observability initialization failed: {e} — metrics will use basic fallback")

    logger.info("PHTN.AI Super-Agent Framework ready to handle requests")

    yield  # Application runs

    # ===== SHUTDOWN =====
    SHUTDOWN_TIMEOUT = int(os.getenv("SHUTDOWN_TIMEOUT_SECONDS", "15"))
    logger.info("Shutting down PHTN.AI Super-Agent Framework...")

    # 1. Flush logs immediately so in-flight context is preserved
    logger.info("Flushing logs to persistent handlers...")
    for handler in logging.root.handlers[:]:
        try:
            if hasattr(handler, 'flush'):
                handler.flush()
        except Exception:
            pass

    for handler in agent_trace_logger.handlers[:]:
        try:
            if hasattr(handler, 'flush'):
                handler.flush()
        except Exception:
            pass

    # 2. Shut down high-volume handler (connection pools, rate limiters)
    if high_volume_handler:
        try:
            await asyncio.wait_for(high_volume_handler.shutdown(), timeout=SHUTDOWN_TIMEOUT)
            logger.info("High-volume handler shutdown complete")
        except asyncio.TimeoutError:
            logger.warning(f"High-volume handler shutdown timed out after {SHUTDOWN_TIMEOUT}s")
        except Exception as e:
            logger.error(f"Error during high-volume handler shutdown: {e}")

    # 3. Close enhanced orchestrator (ELK client, etc.)
    if HAS_ENHANCED_ORCHESTRATOR and enhanced_orchestrator:
        try:
            if hasattr(enhanced_orchestrator, 'close'):
                await asyncio.wait_for(enhanced_orchestrator.close(), timeout=SHUTDOWN_TIMEOUT)
                logger.info("Enhanced orchestrator closed")
        except Exception as e:
            logger.warning(f"Enhanced orchestrator close error: {e}")

    # 4. Close state store (Redis connections)
    if state_store and hasattr(state_store, 'close'):
        try:
            await asyncio.wait_for(state_store.close(), timeout=SHUTDOWN_TIMEOUT)
            logger.info("State store closed")
        except Exception as e:
            logger.warning(f"State store close error: {e}")

    # 5. Cancel straggler asyncio tasks
    try:
        loop = asyncio.get_running_loop()
        pending = [t for t in asyncio.all_tasks(loop)
                    if not t.done() and t is not asyncio.current_task()]
        if pending:
            logger.info(f"Cancelling {len(pending)} straggler tasks")
            for task in pending:
                task.cancel()
            await asyncio.gather(*pending, return_exceptions=True)
    except Exception:
        pass

    # 6. Final log flush and handler cleanup
    for handler in logging.root.handlers[:]:
        try:
            if hasattr(handler, 'flush'):
                handler.flush()
            if hasattr(handler, 'close'):
                handler.close()
        except Exception:
            pass

    for handler in agent_trace_logger.handlers[:]:
        try:
            if hasattr(handler, 'flush'):
                handler.flush()
            if hasattr(handler, 'close'):
                handler.close()
        except Exception:
            pass

    logger.info("PHTN.AI Super-Agent Framework stopped")


app = FastAPI(
    title="PHTN.AI Super-Agent Framework",
    lifespan=lifespan,
)

# Add Correlation ID middleware for distributed tracing (must be before CORS)
app.add_middleware(CorrelationIdMiddleware)

# Enable CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=[CORRELATION_ID_HEADER, "X-Request-ID", "X-Trace-ID"],
)

# Always define dashboard_path
# app.py lives in src/, dashboard is at framework/dashboard/build
dashboard_path = Path(__file__).parent.parent / "dashboard" / "build"

# Mount dashboard static files if build directory exists
if dashboard_path.exists():
    app.mount("/dashboard", StaticFiles(directory=str(dashboard_path), html=True), name="dashboard")
    logger.info(f"Dashboard mounted at /dashboard (path: {dashboard_path})")
else:
    logger.warning(f"Dashboard not found at {dashboard_path} - dashboard will not be available")

# Register /chat endpoint unconditionally so it always works if chat.html exists
@app.get("/chat")
async def chat_ui():
    """Serve the KYS Chat UI"""
    chat_file = dashboard_path / "chat.html"
    if chat_file.exists():
        return FileResponse(str(chat_file))
    return {"error": "Chat UI not found", "path": str(chat_file)}

# Global orchestration status tracker for real-time updates
class OrchestrationTracker:
    def __init__(self, orchestrator=None):
        # Initialize agent_statuses with all agents in idle state
        agent_statuses = {}
        self.super_agent_name = None  # Store super agent name for later reference
        self.agent_to_node_map = {}  # Map agent names to node IDs
        self.node_to_agent_map = {}  # Map node IDs to agent numbers (1-7)
        
        # Try to get agents from orchestrator config, fallback to hardcoded
        if orchestrator and USE_DYNAMIC_ORCHESTRATOR and hasattr(orchestrator, 'config'):
            try:
                # Get super agent name from config
                super_agent_name = orchestrator.config.superAgent.name
                self.super_agent_name = super_agent_name  # Store it
                agent_statuses[super_agent_name] = {
                    "status": "idle",
                    "start_time": None,
                    "end_time": None,
                    "duration": None
                }
                
                # Get sub-agents from config and build node mapping
                sub_agents_list = []
                for idx, agent in enumerate(orchestrator.config.subAgents):
                    agent_statuses[agent.name] = {
                        "status": "idle",
                        "start_time": None,
                        "end_time": None,
                        "duration": None
                    }
                    sub_agents_list.append(agent.name)
                    # Map agent name to agent number (1-based)
                    self.agent_to_node_map[agent.name] = idx + 1
                
                # Build node to agent mapping from workflow nodes
                if hasattr(orchestrator.config, 'workflow') and orchestrator.config.workflow:
                    for node in orchestrator.config.workflow.nodes:
                        if node.agentId:
                            # Find agent number by agentId
                            for idx, agent in enumerate(orchestrator.config.subAgents):
                                if agent.id == node.agentId:
                                    self.node_to_agent_map[node.id] = idx + 1
                                    break
                
                total_agents = len(orchestrator.config.subAgents) + 1  # +1 for super agent
                print(f"✅ OrchestrationTracker initialized with {total_agents} agents from schema (1 super + {len(sub_agents_list)} sub-agents)")
                print(f"   Node to Agent mapping: {self.node_to_agent_map}")
                
            except Exception as e:
                print(f"⚠️  Failed to load agents from config: {e}, using legacy config")
                # Fallback to legacy
                agent_statuses = self._init_legacy_agents()
                total_agents = len(SUB_AGENTS) + 1
        else:
            # Legacy initialization
            agent_statuses = self._init_legacy_agents()
            total_agents = len(SUB_AGENTS) + 1
        
        self.current_status = {
            "orchestration_active": False,
            "current_agent": None,
            "current_node": None,
            "current_agent_num": None,
            "agent_statuses": agent_statuses,
            "node_statuses": {},  # Track node-level status
            "start_time": None,
            "progress": 0,
            "total_agents": total_agents,
            "workflow_state": "idle",  # idle, running, paused_hitl, stopped, completed
            "hitl_pending": None,  # HITL details if waiting
            "stop_reason": None  # Reason if stopped
        }
        self.subscribers = []
    
    def _init_legacy_agents(self):
        """Initialize agents using legacy hardcoded config"""
        agent_statuses = {}
        
        # Add super agent first
        agent_statuses["rca_super_agent"] = {
            "status": "idle",
            "start_time": None,
            "end_time": None,
            "duration": None
        }
        
        # Add all sub-agents
        for agent in SUB_AGENTS:
            agent_statuses[agent["name"]] = {
                "status": "idle",
                "start_time": None,
                "end_time": None,
                "duration": None
            }
        
        # Add notification agent (called separately after incident creation)
        agent_statuses[NOTIFICATION_AGENT["name"]] = {
            "status": "idle",
            "start_time": None,
            "end_time": None,
            "duration": None
        }
        
        return agent_statuses
    
    def start_orchestration(self):
        """Mark orchestration as started"""
        self.current_status["orchestration_active"] = True
        self.current_status["start_time"] = datetime.now(timezone.utc).isoformat()
        self.current_status["progress"] = 0
        
        # Set super agent to processing (use stored name, fallback to first agent)
        super_agent_name = self.super_agent_name if self.super_agent_name else (
            list(self.current_status["agent_statuses"].keys())[0] if self.current_status["agent_statuses"] else "rca_super_agent"
        )
        logger.info(f"📊 [TRACKER] Starting orchestration, setting super-agent '{super_agent_name}' to processing")
        if super_agent_name in self.current_status["agent_statuses"]:
            self.current_status["agent_statuses"][super_agent_name] = {
                "status": "processing",
                "start_time": datetime.now(timezone.utc).isoformat(),
                "end_time": None,
                "duration": None
            }
        
        # Reset all other agent statuses to idle
        for agent_name in list(self.current_status["agent_statuses"].keys())[1:]:
            self.current_status["agent_statuses"][agent_name] = {
                "status": "idle",
                "start_time": None,
                "end_time": None,
                "duration": None
            }
    
    def update_agent_status(self, agent_name: str, status: str):
        """Update specific agent status (idle/processing/completed/error)"""
        logger.info(f"📊 [TRACKER] Updating agent '{agent_name}' status to '{status}'")
        
        if agent_name not in self.current_status["agent_statuses"]:
            self.current_status["agent_statuses"][agent_name] = {}
            logger.info(f"   Created new status entry for agent: {agent_name}")
        
        agent_status = self.current_status["agent_statuses"][agent_name]
        agent_status["status"] = status
        logger.info(f"   Current agent statuses: {list(self.current_status['agent_statuses'].keys())}")
        
        if status == "processing":
            agent_status["start_time"] = datetime.now(timezone.utc).isoformat()
            self.current_status["current_agent"] = agent_name
        elif status in ["completed", "error"]:
            agent_status["end_time"] = datetime.now(timezone.utc).isoformat()
            if agent_status.get("start_time"):
                start = datetime.fromisoformat(agent_status["start_time"])
                end = datetime.fromisoformat(agent_status["end_time"])
                agent_status["duration"] = (end - start).total_seconds()
            
            # Update progress
            completed = sum(1 for s in self.current_status["agent_statuses"].values() 
                          if s.get("status") == "completed")
            self.current_status["progress"] = int((completed / self.current_status["total_agents"]) * 100)
    
    def complete_orchestration(self):
        """Mark orchestration as completed"""
        self.current_status["orchestration_active"] = False
        self.current_status["current_agent"] = None
        self.current_status["progress"] = 100
        
        # Mark super agent as completed (use stored name, fallback to first agent)
        super_agent_name = self.super_agent_name if self.super_agent_name else (
            list(self.current_status["agent_statuses"].keys())[0] if self.current_status["agent_statuses"] else "rca_super_agent"
        )
        logger.info(f"📊 [TRACKER] Completing orchestration, marking super-agent '{super_agent_name}' as completed")
        
        if super_agent_name in self.current_status["agent_statuses"]:
            super_agent_status = self.current_status["agent_statuses"][super_agent_name]
            super_agent_status["status"] = "completed"
            super_agent_status["end_time"] = datetime.now(timezone.utc).isoformat()
            if super_agent_status.get("start_time"):
                start = datetime.fromisoformat(super_agent_status["start_time"])
                end = datetime.fromisoformat(super_agent_status["end_time"])
                super_agent_status["duration"] = (end - start).total_seconds()
            logger.info(f"   ✅ Super-agent status set to 'completed' with duration: {super_agent_status.get('duration')}s")
        else:
            logger.warning(f"   ⚠️  Super-agent '{super_agent_name}' not found in agent_statuses: {list(self.current_status['agent_statuses'].keys())}")
    
    def get_status(self):
        """Get current orchestration status"""
        return self.current_status.copy()
    
    def update_node_status(self, node_id: str, status: str, details: dict = None):
        """Update workflow node status for UI tracking"""
        logger.info(f"📊 [TRACKER] Node '{node_id}' status: {status}")
        
        self.current_status["node_statuses"][node_id] = {
            "status": status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "details": details or {}
        }
        self.current_status["current_node"] = node_id if status == "processing" else self.current_status["current_node"]
        
        # Map node to agent number for UI
        if node_id in self.node_to_agent_map:
            agent_num = self.node_to_agent_map[node_id]
            self.current_status["current_agent_num"] = agent_num if status == "processing" else self.current_status["current_agent_num"]
    
    def set_workflow_state(self, state: str, reason: str = None):
        """Set overall workflow state: idle, running, paused_hitl, stopped, completed"""
        logger.info(f"📊 [TRACKER] Workflow state: {state}" + (f" - {reason}" if reason else ""))
        self.current_status["workflow_state"] = state
        if state == "stopped":
            self.current_status["stop_reason"] = reason
    
    def set_hitl_pending(self, hitl_info: dict):
        """Set HITL pending state when waiting for human approval"""
        logger.info(f"📊 [TRACKER] HITL pending: {hitl_info.get('type', 'unknown')}")
        self.current_status["workflow_state"] = "paused_hitl"
        self.current_status["hitl_pending"] = {
            **hitl_info,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    def clear_hitl_pending(self, decision: str):
        """Clear HITL pending state after decision"""
        logger.info(f"📊 [TRACKER] HITL resolved: {decision}")
        self.current_status["hitl_pending"] = None
        self.current_status["workflow_state"] = "running" if decision == "approved" else "stopped"
    
    def reset(self):
        """Reset tracker for new orchestration"""
        for agent_name in self.current_status["agent_statuses"]:
            self.current_status["agent_statuses"][agent_name] = {
                "status": "idle",
                "start_time": None,
                "end_time": None,
                "duration": None
            }
        self.current_status["node_statuses"] = {}
        self.current_status["current_node"] = None
        self.current_status["current_agent_num"] = None
        self.current_status["workflow_state"] = "idle"
        self.current_status["hitl_pending"] = None
        self.current_status["stop_reason"] = None
        self.current_status["progress"] = 0

# Global tracker instance (pass orchestrator for dynamic agent loading)
orchestration_tracker = OrchestrationTracker(orchestrator=orch)

# Initialize the tracker in the graph module
if USE_DYNAMIC_ORCHESTRATOR:
    from graph_dynamic import set_orchestration_tracker
    set_orchestration_tracker(orchestration_tracker)
    # Also set on WorkflowBuilder since it was created before the tracker existed
    if hasattr(orch, 'workflow_builder') and orch.workflow_builder:
        orch.workflow_builder.orchestration_tracker = orchestration_tracker
        print("📊 Tracker set on WorkflowBuilderV2 for sub-agent status updates")
else:
    from graph import set_orchestration_tracker
    set_orchestration_tracker(orchestration_tracker)

# Set the tracker on the enhanced orchestrator so it can update notification agent status
if HAS_ENHANCED_ORCHESTRATOR and enhanced_orchestrator:
    enhanced_orchestrator.orchestration_tracker = orchestration_tracker

class RPCRequest(BaseModel):
    jsonrpc: str
    method: str
    params: Optional[dict] = None
    id: Optional[Union[str, int]] = None

class PromptRequest(BaseModel):
    """Request model for natural language prompt conversion"""
    prompt: str
    
    class Config:
        json_schema_extra = {
            "example": {
                "prompt": "Book a business class flight from New York to Los Angeles for John Doe departing Feb 15 returning Feb 20"
            }
        }

class PromptResponse(BaseModel):
    """Response model for prompt conversion and execution"""
    jsonrpc: str
    id: Union[str, int]
    result: Optional[dict] = None
    error: Optional[dict] = None
    _metadata: Optional[dict] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "jsonrpc": "2.0",
                "id": 1,
                "result": {
                    "status": "success",
                    "booking_id": "BK123456"
                },
                "_metadata": {
                    "original_prompt": "Book a flight...",
                    "tokens_used": 245,
                    "model": "gpt-4o"
                }
            }
        }

async def get_agent_card(request: Optional[Request] = None):
    from datetime import datetime, timezone

    if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
        config = orch.config
        agent_name = config.superAgent.name
        agent_description = config.orchestrationMetadata.description
        agent_version = config.orchestrationMetadata.version
    else:
        agent_name = SUPER_AGENT_NAME
        agent_description = "Root Cause Analysis super-agent orchestrating trace, log, and metrics analysis via A2A JSON-RPC."
        agent_version = "1.0.0"

    base = get_base_url(request)

    return {
        "schemaVersion": "1.0",
        "id": agent_name,
        "name": agent_name,
        "url": f"{base}/api/v2/",
        "description": agent_description,
        "version": agent_version,
        "provider": {"organization": "PhotonAI", "url": "https://phtnai.com"},
        "authentication": {"schemes": ["none"]},
        "supportedInterfaces": [
            {"url": f"{base}/rpc", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0", "protocol": "JSON-RPC 2.0",
             "methods": ["health.check", "a2a.describe", "agent.execute", "ping", "agent.info", "agent.capabilities", "agent.status", "message.send", "agent.message"],
             "description": "Legacy JSON-RPC endpoint."},
            {"url": f"{base}/api/v2/", "protocolBinding": "HTTP+JSON", "protocolVersion": "2.0", "protocol": "A2A JSON-RPC 2.0",
             "methods": ["message/send", "message/stream", "tasks/get", "tasks/cancel", "tasks/list", "tasks/pushNotification/set", "tasks/pushNotification/get", "agent/card"],
             "description": "A2A v2 standard endpoint."},
            {"url": f"{base}/.well-known/agent-card.json", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"},
            {"url": f"{base}/health", "protocolBinding": "HTTP+JSON", "protocolVersion": "1.0"},
        ],
        "skills": [
            {
                "id": "agent.execute",
                "name": "Agent Orchestration",
                "description": "Orchestrates root cause analysis using trace, log, metrics and historical data analysis",
                "tags": ["rca", "root-cause-analysis", "trace-analysis", "log-analysis", "metrics", "orchestration"],
                "inputModes": ["application/json", "text/plain"],
                "outputModes": ["application/json", "text/plain"],
                "inputSchema": {
                    "type": "object",
                    "properties": {
                        "task": {"type": "string", "description": "Task description"},
                        "source": {"type": "string", "description": "Source system"},
                        "target": {"type": "string", "description": "Target system"},
                        "requirements": {"type": "array", "items": {"type": "string"}},
                    },
                },
                "outputSchema": {
                    "type": "object",
                    "properties": {
                        "output": {"type": "object", "description": "Final orchestrated result"},
                        "context": {"type": "object", "description": "Execution context"},
                    },
                },
            },
            {
                "id": "health.check",
                "name": "Health Check",
                "description": "Returns the health status of the agent",
                "tags": ["health", "status", "monitoring"],
                "inputSchema": {"type": "object"},
                "outputSchema": {
                    "type": "object",
                    "properties": {
                        "status": {"type": "string", "enum": ["ok", "error"]},
                        "name": {"type": "string"},
                        "version": {"type": "string"},
                    },
                },
            },
        ],
        "defaultInputModes": ["application/json", "text/plain"],
        "defaultOutputModes": ["application/json", "text/plain"],
        "capabilities": {
            "streaming": True,
            "pushNotifications": False,
            "stateTransitionHistory": True,
            "orchestration": True,
            "handoff": True,
            "multi-agent": True,
            "langgraph": True,
        },
        "lastUpdated": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "tags": ["rca", "root-cause-analysis", "trace-analysis", "log-analysis", "metrics", "orchestration", "jsonrpc", "a2a"],
        "contact": {"name": "PHTN Agent Management Platform", "url": f"{base}/_a2a/card"},
        "license": "MIT",
        "securitySchemes": {},
        "security": [],
        "signatures": [],
    }

@app.post("/_a2a/card")
@app.get("/_a2a/card")
async def a2a_card(request: Request):
    return await get_agent_card(request)

@app.get("/.well-known/agent-card.json")
async def wellknown_agent_card(request: Request):
    return await get_agent_card(request)

@app.get("/")
async def root(request: Request):
    """Root endpoint for basic agent information"""
    # Use schema data if available
    if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
        config = orch.config
        agent_name = config.superAgent.name
        agent_description = config.orchestrationMetadata.description
        agent_version = config.orchestrationMetadata.version
    else:
        agent_name = SUPER_AGENT_NAME
        agent_description = "Root Cause Analysis super-agent orchestrating trace, log, and metrics analysis via A2A JSON-RPC"
        agent_version = "1.0.0"
    
    # Check if dashboard is available
    dashboard_path = Path(__file__).parent.parent / "dashboard" / "build"
    dashboard_available = dashboard_path.exists()

    # Get base URL dynamically (works in containers and local)
    base_url = get_base_url(request)

    response = {
        "agent": agent_name,
        "version": agent_version,
        "status": "online",
        "description": agent_description,
        "endpoints": {
            "rpc": f"{base_url}/rpc",
            "agent_card": f"{base_url}/.well-known/agent-card.json",
            "a2a_card": f"{base_url}/_a2a/card"
        },
        "message": "Use POST /rpc with JSON-RPC 2.0 format for agent interactions"
    }

    # Add dashboard endpoint if available
    if dashboard_available:
        response["endpoints"]["dashboard"] = f"{base_url}/dashboard/"

    return response

@app.post("/")
async def root_message(request: dict):
    """Handle direct messaging at root endpoint"""
    from datetime import datetime, timezone
    
    # If it's a JSON-RPC request, forward to the RPC handler
    if isinstance(request, dict) and request.get("jsonrpc") == "2.0":
        rpc_req = RPCRequest(**request)
        return await rpc(rpc_req)
    
    # Otherwise, treat it as a direct message to the agent
    try:
        result = await orch.run(request)
        return {
            "status": "success",
            "result": result,
            "agent": SUPER_AGENT_NAME,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
        }
    except Exception as e:
        return {
            "status": "error", 
            "error": str(e),
            "agent": SUPER_AGENT_NAME,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
        }

@app.get("/api/agent-status/stream")
async def agent_status_stream(request: Request):
    """
    SSE endpoint for real-time agent status monitoring.
    
    Configuration:
    - HEALTH_CHECK_POLLING_ENABLED: Enable/disable health check polling (default: true)
    - HEALTH_CHECK_POLLING_INTERVAL: Interval in seconds between polls (default: 10)
    """
    
    async def event_generator():
        # Check if health check polling is enabled
        if not HEALTH_CHECK_POLLING_ENABLED:
            # Send a single status message indicating polling is disabled
            yield {
                "event": "agent_status",
                "data": json.dumps({
                    "polling_disabled": True,
                    "message": "Health check polling is disabled. Set HEALTH_CHECK_POLLING_ENABLED=true to enable.",
                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                })
            }
            return
        
        # Define all agents to monitor - dynamically from schema if available
        agent_configs = {}
        
        # Add super agent - use the actual super agent name from config
        if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
            super_agent_id = orch.config.superAgent.id  # Use ID from schema
            agent_configs[super_agent_id] = {"port": SERVICE_PORT, "name": orch.config.superAgent.name}
        else:
            agent_configs["super_agent"] = {"port": SERVICE_PORT, "name": SUPER_AGENT_NAME}
        
        # Add sub-agents dynamically from schema or config
        if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
            for sub_agent in orch.config.subAgents:
                # Extract port from URL (e.g., http://localhost:5002/rpc -> 5002)
                import re
                port_match = re.search(r':(\d+)', sub_agent.endpoint.url)
                port = int(port_match.group(1)) if port_match else 5000
                
                # Use the actual agent ID from schema (keep underscores)
                agent_configs[sub_agent.id] = {
                    "port": port,
                    "name": sub_agent.name
                }
        else:
            # Legacy: use SUB_AGENTS from config
            for i, agent in enumerate(SUB_AGENTS):
                agent_configs[f"agent_{i}"] = {
                    "port": agent.get("port", 7001 + i),
                    "name": agent["name"]
                }
        
        # Log polling configuration at start
        logger.info(f"🔄 Starting agent status polling (interval: {HEALTH_CHECK_POLLING_INTERVAL}s, agents: {len(agent_configs)})")
        
        while True:
            # Check if client disconnected
            if await request.is_disconnected():
                logger.debug("Client disconnected from agent status stream")
                break
                
            # Check status of all agents using the proper health check API
            statuses = {}
            
            # Use the workflow builder's health_check_all_agents which handles authentication
            if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'workflow_builder'):
                try:
                    health_results = await orch.workflow_builder.health_check_all_agents()
                    
                    # Convert health results to dashboard format
                    for agent_id, health_data in health_results.items():
                        agent_name = health_data.get("agent", "unknown")
                        status_value = health_data.get("status", "unknown")
                        
                        # Map health statuses to dashboard statuses
                        if status_value == "healthy":
                            dashboard_status = "healthy"
                        elif status_value == "degraded":
                            dashboard_status = "error"
                        else:
                            dashboard_status = "down"
                        
                        statuses[agent_id] = {
                            "status": dashboard_status,
                            "name": agent_name,
                            "latency": health_data.get("response", {}).get("latency_ms") if dashboard_status == "healthy" else None,
                            "error": health_data.get("error"),
                            "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                        }
                except Exception as e:
                    logger.error(f"Error checking agent health: {e}")
                    # Fallback: mark all as down
                    for agent_id, config in agent_configs.items():
                        statuses[agent_id] = {
                            "status": "down",
                            "name": config["name"],
                            "error": f"Health check failed: {str(e)}",
                            "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                        }
            else:
                # Legacy mode: check localhost ports
                async with httpx.AsyncClient(timeout=10.0) as client:
                    for agent_id, config in agent_configs.items():
                        port = config["port"]
                        try:
                            start_time = asyncio.get_event_loop().time()
                            resp = await client.post(
                                f"http://127.0.0.1:{port}/rpc",
                                json={"jsonrpc":"2.0","method":"health.check","id":"monitor"}
                            )
                            latency = (asyncio.get_event_loop().time() - start_time) * 1000
                            
                            if resp.status_code == 200:
                                result = resp.json()
                                agent_name = result.get("result", {}).get("name", config["name"])
                                statuses[agent_id] = {
                                    "status": "healthy",
                                    "name": agent_name,
                                    "port": port,
                                    "latency": round(latency, 2),
                                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                                }
                            else:
                                statuses[agent_id] = {
                                    "status": "error",
                                    "name": config["name"],
                                    "port": port,
                                    "error": f"HTTP {resp.status_code}",
                                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                                }
                        except Exception as e:
                            statuses[agent_id] = {
                                "status": "down",
                                "name": config["name"],
                                "port": port,
                                "error": str(e),
                                "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                            }
            
            # Stream the data
            yield {
                "event": "agent_status",
                "data": json.dumps(statuses)
            }
            
            # Use configurable polling interval (default: 10 seconds)
            await asyncio.sleep(HEALTH_CHECK_POLLING_INTERVAL)
    
    return EventSourceResponse(event_generator())

@app.get("/api/orchestration-status/stream")
async def orchestration_status_stream(request: Request):
    """SSE endpoint for real-time orchestration progress tracking"""
    
    async def orchestration_event_generator():
        while True:
            # Check if client disconnected
            if await request.is_disconnected():
                break
            
            # Get current orchestration status
            status = orchestration_tracker.get_status()
            
            # Stream the orchestration status
            yield {
                "event": "orchestration_status",
                "data": json.dumps(status)
            }
            
            # Update every 10ms for real-time updates during orchestration
            await asyncio.sleep(0.01)
    
    return EventSourceResponse(orchestration_event_generator())

@app.get("/api/metrics")
async def get_metrics():
    """
    Get aggregated metrics for all agents (JSON format).
    
    Returns metrics including:
    - Orchestration execution counts and durations
    - Agent execution counts and durations
    - Parallel group execution metrics
    - Sub-agent health status
    """
    collector = get_metrics_collector()
    if collector:
        metrics_data = collector.get_metrics_json()
        metrics_data["total_agents"] = len(SUB_AGENTS) + 1
        return metrics_data
    else:
        return {
            "total_agents": len(SUB_AGENTS) + 1,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "message": "Metrics collector not initialized"
        }


@app.get("/metrics", response_class=PlainTextResponse)
async def get_prometheus_metrics():
    """
    Get metrics in Prometheus exposition format.
    
    This endpoint is compatible with Prometheus scraping.
    Configure your prometheus.yml to scrape:
    
        - job_name: 'phtn-super-agent'
          static_configs:
            - targets: ['localhost:5001']
          metrics_path: '/metrics'
    """
    collector = get_metrics_collector()
    if collector:
        return collector.get_metrics_prometheus()
    else:
        # Return minimal valid Prometheus format
        return f"""# PHTN.AI Super-Agent Framework Metrics
# Metrics collector not initialized
# Generated at {datetime.now(timezone.utc).isoformat()}

phtn_super_agent_info{{version="1.0.0"}} 1
"""


@app.get("/api/concurrency")
async def get_concurrency_metrics():
    """
    Get concurrency metrics for high-volume request handling.
    
    Returns:
    - Active orchestrations
    - Active agent calls
    - Queue depth
    - Connection pool stats
    - Rate limiter status
    
    Useful for:
    - Monitoring system load
    - Auto-scaling decisions
    - Debugging concurrency issues
    """
    if high_volume_handler:
        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "metrics": high_volume_handler.get_metrics(),
            "config": {
                "max_concurrent_orchestrations": MAX_CONCURRENT_ORCHESTRATIONS,
                "max_concurrent_agent_calls": MAX_CONCURRENT_AGENT_CALLS,
                "max_connections_per_agent": MAX_CONNECTIONS_PER_AGENT,
                "connection_keepalive": CONNECTION_KEEPALIVE
            }
        }
    else:
        return {
            "status": "warning",
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "message": "High-volume handler not initialized",
            "config": {
                "max_concurrent_orchestrations": MAX_CONCURRENT_ORCHESTRATIONS,
                "max_concurrent_agent_calls": MAX_CONCURRENT_AGENT_CALLS
            }
        }


@app.get("/health/live")
async def health_live():
    """
    Liveness probe for Kubernetes.
    
    Returns 200 if the application is running.
    Used by Kubernetes to determine if pod should be restarted.
    """
    return {"status": "alive", "timestamp": datetime.now(timezone.utc).isoformat() + "Z"}


@app.get("/health/ready")
async def health_ready():
    """
    Readiness probe for Kubernetes.
    
    Returns 200 if the application is ready to handle requests.
    Checks:
    - Orchestrator is initialized
    - High-volume handler is ready
    - Concurrency limits not exceeded
    - Dashboard is available (if built)
    """
    ready = True
    checks = []
    
    # Check orchestrator
    if orch:
        checks.append({"check": "orchestrator", "status": "ready"})
    else:
        checks.append({"check": "orchestrator", "status": "not_ready"})
        ready = False
    
    # Check high-volume handler
    if high_volume_handler:
        concurrency_metrics = high_volume_handler.get_metrics()
        active = concurrency_metrics.get("concurrency", {}).get("active_orchestrations", 0)
        max_orch = concurrency_metrics.get("concurrency", {}).get("max_concurrent_orchestrations", MAX_CONCURRENT_ORCHESTRATIONS)
        
        # Not ready if at 90% capacity
        if active >= max_orch * 0.9:
            checks.append({
                "check": "concurrency", 
                "status": "at_capacity",
                "active": active,
                "max": max_orch
            })
            ready = False
        else:
            checks.append({
                "check": "concurrency", 
                "status": "ready",
                "active": active,
                "max": max_orch
            })
    else:
        checks.append({"check": "high_volume_handler", "status": "not_initialized"})
    
    # Check dashboard availability
    dashboard_path = Path(__file__).parent.parent / "dashboard" / "build"
    if dashboard_path.exists() and (dashboard_path / "index.html").exists():
        checks.append({"check": "dashboard", "status": "available", "path": str(dashboard_path)})
    else:
        checks.append({"check": "dashboard", "status": "not_available", "note": "Dashboard not built or not found"})
        # Dashboard not being available doesn't make the app not ready

    if ready:
        return {
            "status": "ready",
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
            "checks": checks
        }
    else:
        from fastapi.responses import JSONResponse
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
                "checks": checks
            }
        )

@app.get("/api/orchestration/config")
async def get_orchestration_config():
    """Get orchestration configuration details"""
    if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'get_config_summary'):
        try:
            return {
                "status": "success",
                "orchestrator_type": "dynamic",
                "config": orch.get_config_summary(),
                "sub_agents": orch.get_sub_agents(),
                "workflow": orch.get_workflow_info()
            }
        except Exception as e:
            return {
                "status": "error",
                "orchestrator_type": "dynamic",
                "error": str(e)
            }
    else:
        # Legacy orchestrator
        return {
            "status": "success",
            "orchestrator_type": "legacy",
            "config": {
                "super_agent": SUPER_AGENT_NAME,
                "port": SERVICE_PORT,
                "sub_agents": [agent["name"] for agent in SUB_AGENTS],
                "notification_agent": NOTIFICATION_AGENT["name"]
            }
        }

@app.get("/api/orchestration/workflow")
async def get_workflow_visualization():
    """Get workflow visualization data for UI"""
    if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
        try:
            workflow = orch.config.workflow
            return {
                "status": "success",
                "workflow": {
                    "nodes": [
                        {
                            "id": node.id,
                            "name": node.name,
                            "type": node.type,
                            "agentId": node.agentId,
                            "metadata": node.metadata
                        }
                        for node in workflow.nodes
                    ],
                    "edges": [
                        {
                            "id": edge.id,
                            "source": edge.source,
                            "target": edge.target,
                            "label": edge.label,
                            "metadata": edge.metadata
                        }
                        for edge in workflow.edges
                    ],
                    "startNode": workflow.startNode,
                    "endNode": workflow.endNode
                }
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    else:
        # Return legacy workflow structure
        return {
            "status": "success",
            "workflow": {
                "nodes": [
                    {"id": f"agent_{i}", "name": agent["name"], "type": "AGENT"}
                    for i, agent in enumerate(SUB_AGENTS)
                ],
                "edges": [
                    {"source": f"agent_{i}", "target": f"agent_{i+1}"}
                    for i in range(len(SUB_AGENTS) - 1)
                ]
            }
        }

@app.get("/api/sub-agents/health")
async def get_sub_agents_health():
    """
    Get health status of all configured sub-agents.
    
    Uses the healthCheck configuration from PHTN-SCHEMA.json for each sub-agent.
    """
    if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'workflow_builder'):
        try:
            # Use the A2A client factory to check all agents
            health_results = await orch.workflow_builder.health_check_all_agents()
            
            return {
                "status": "success",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "agents": health_results,
                "summary": {
                    "total": len(health_results),
                    "healthy": sum(1 for r in health_results.values() if r.get("status") == "healthy"),
                    "unhealthy": sum(1 for r in health_results.values() if r.get("status") == "unhealthy"),
                    "degraded": sum(1 for r in health_results.values() if r.get("status") == "degraded"),
                    "unknown": sum(1 for r in health_results.values() if r.get("status") == "unknown")
                }
            }
        except Exception as e:
            logger.error(f"Failed to check sub-agent health: {e}")
            return {"status": "error", "error": str(e)}
    else:
        # Fallback for legacy mode
        import httpx
        health_results = {}
        
        for agent in SUB_AGENTS:
            agent_url = agent.get("url", "")
            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    r = await client.get(f"{agent_url}/health")
                    health_results[agent["name"]] = {
                        "status": "healthy" if r.status_code == 200 else "unhealthy",
                        "agent": agent["name"],
                        "endpoint": f"{agent_url}/health"
                    }
            except Exception as e:
                health_results[agent["name"]] = {
                    "status": "unhealthy",
                    "agent": agent["name"],
                    "error": str(e)
                }
        
        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "agents": health_results,
            "mode": "legacy"
        }

@app.get("/api/sub-agents")
async def get_sub_agents_config():
    """
    Get configuration of all sub-agents from PHTN-SCHEMA.json.
    """
    if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
        try:
            sub_agents = []
            for agent in orch.config.subAgents:
                sub_agents.append({
                    "id": agent.id,
                    "name": agent.name,
                    "description": agent.description,
                    "type": agent.type,
                    "role": agent.role,
                    "capabilities": agent.capabilities,
                    "endpoint": {
                        "url": agent.endpoint.url,
                        "path": agent.endpoint.path,
                        "timeout": agent.endpoint.timeout
                    },
                    "authentication": {
                        "type": agent.authentication.type
                    },
                    "healthCheck": agent.healthCheck if hasattr(agent, 'healthCheck') else None
                })
            
            return {
                "status": "success",
                "total": len(sub_agents),
                "sub_agents": sub_agents
            }
        except Exception as e:
            return {"status": "error", "error": str(e)}
    else:
        # Legacy mode
        return {
            "status": "success",
            "total": len(SUB_AGENTS),
            "sub_agents": SUB_AGENTS,
            "mode": "legacy"
        }


# =============================================================================
# PRIORITY 1 PRODUCTION FEATURE ENDPOINTS
# =============================================================================

@app.get("/api/circuit-breaker")
async def get_circuit_breaker_status():
    """
    Get circuit breaker status for all sub-agents.
    
    Returns:
        - State of each circuit (CLOSED/OPEN/HALF_OPEN)
        - Metrics (failures, successes, rejections)
        - Healthy/unhealthy agent lists
    """
    try:
        from core.circuit_breaker import get_circuit_breaker_manager
        
        manager = get_circuit_breaker_manager()
        if manager:
            return {
                "status": "success",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "circuit_breaker": manager.get_all_status()
            }
        else:
            return {
                "status": "success",
                "message": "Circuit breaker not initialized",
                "circuit_breaker": {"enabled": False}
            }
    except Exception as e:
        logger.error(f"Error getting circuit breaker status: {e}")
        return {"status": "error", "error": str(e)}


@app.post("/api/circuit-breaker/reset/{agent_id}")
async def reset_circuit_breaker(agent_id: str):
    """
    Manually reset a circuit breaker for an agent.
    
    Use this to recover an agent marked as unhealthy.
    """
    try:
        from core.circuit_breaker import get_circuit_breaker_manager
        
        manager = get_circuit_breaker_manager()
        if manager:
            manager.reset_agent(agent_id)
            return {
                "status": "success",
                "message": f"Circuit breaker reset for agent: {agent_id}",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        else:
            return {"status": "error", "message": "Circuit breaker not initialized"}
    except Exception as e:
        logger.error(f"Error resetting circuit breaker: {e}")
        return {"status": "error", "error": str(e)}


@app.post("/api/circuit-breaker/reset-all")
async def reset_all_circuit_breakers():
    """Reset all circuit breakers."""
    try:
        from core.circuit_breaker import get_circuit_breaker_manager
        
        manager = get_circuit_breaker_manager()
        if manager:
            manager.reset_all()
            return {
                "status": "success",
                "message": "All circuit breakers reset",
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
        else:
            return {"status": "error", "message": "Circuit breaker not initialized"}
    except Exception as e:
        logger.error(f"Error resetting circuit breakers: {e}")
        return {"status": "error", "error": str(e)}


@app.get("/api/schema-validation")
async def get_schema_validation_metrics():
    """
    Get schema validation metrics.
    
    Returns:
        - Total validations (input/output)
        - Success/failure rates
        - Schema drift detection results
        - Per-agent validation stats
    """
    try:
        from core.schema_validator import get_schema_validator
        
        validator = get_schema_validator()
        metrics = validator.get_metrics()
        
        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "validation_metrics": metrics.to_dict()
        }
    except Exception as e:
        logger.error(f"Error getting validation metrics: {e}")
        return {"status": "error", "error": str(e)}


@app.get("/api/budget")
async def get_budget_status():
    """
    Get current budget usage and limits.
    
    Returns:
        - Current token/cost usage
        - Per-request, hourly, and daily limits
        - Remaining budget
        - Recent budget alerts
    """
    try:
        from core.budget_enforcer import get_budget_enforcer
        
        enforcer = get_budget_enforcer()
        
        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "budget": enforcer.get_current_usage(),
            "remaining": enforcer.estimate_remaining_budget()
        }
    except Exception as e:
        logger.error(f"Error getting budget status: {e}")
        return {"status": "error", "error": str(e)}


@app.get("/api/production-features")
async def get_production_features_status():
    """
    Get status of all Priority 1 production features.
    
    Returns combined status of:
    - Circuit Breaker
    - Schema Validation
    - Budget Enforcement
    """
    try:
        from core.circuit_breaker import get_circuit_breaker_manager
        from core.schema_validator import get_schema_validator
        from core.budget_enforcer import get_budget_enforcer
        
        # Circuit Breaker
        cb_manager = get_circuit_breaker_manager()
        cb_status = cb_manager.get_all_status() if cb_manager else {"enabled": False}
        
        # Schema Validator
        validator = get_schema_validator()
        validation_metrics = validator.get_metrics().to_dict()
        
        # Budget Enforcer
        budget_enforcer = get_budget_enforcer()
        budget_status = budget_enforcer.get_current_usage()
        budget_remaining = budget_enforcer.estimate_remaining_budget()
        
        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "features": {
                "circuit_breaker": {
                    "enabled": cb_status.get("total_agents", 0) > 0,
                    "healthy_agents": cb_status.get("healthy_agents", 0),
                    "unhealthy_agents": cb_status.get("unhealthy_agents", 0),
                    "half_open_agents": cb_status.get("half_open_agents", 0)
                },
                "schema_validation": {
                    "enabled": True,
                    "total_validations": validation_metrics.get("total_validations", 0),
                    "success_rate": validation_metrics.get("success_rate", 1.0),
                    "schema_mismatches": validation_metrics.get("schema_mismatches", 0)
                },
                "budget_enforcement": {
                    "enabled": budget_status.get("enabled", False),
                    "hourly_remaining_tokens": budget_remaining.get("hourly_remaining", {}).get("tokens", 0),
                    "daily_remaining_cost": budget_remaining.get("daily_remaining", {}).get("cost", 0),
                    "active_requests": budget_status.get("active_requests", 0)
                }
            }
        }
    except Exception as e:
        logger.error(f"Error getting production features status: {e}")
        return {"status": "error", "error": str(e)}


# =============================================================================
# Priority 2 API Endpoints
# =============================================================================

@app.get("/api/orchestration-controller")
async def get_orchestration_controller_status():
    """
    Get status of Priority 2 Orchestration Controller.
    
    Returns:
    - Kill Switch status (timeout monitoring)
    - Degradation controller status
    - Step budget status
    - Metrics
    """
    try:
        from core.orchestration_controller import get_orchestration_controller
        
        controller = get_orchestration_controller()
        
        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "kill_switch": {
                "enabled": True,
                "timeout_seconds": controller.kill_switch.timeout_seconds,
                "active_orchestrations": len(controller.kill_switch._contexts)
            },
            "degradation": {
                "enabled": controller.degradation.config.enabled,
                "tier2_threshold_percent": controller.degradation.config.tier2_threshold_percent,
                "tier3_threshold_percent": controller.degradation.config.tier3_threshold_percent,
                "critical_agents": list(controller.degradation.config.critical_agents)
            },
            "step_budget": {
                "max_steps": controller.step_budget.max_steps,
                "warning_threshold": controller.step_budget.warning_threshold
            },
            "metrics": controller.get_metrics()
        }
    except Exception as e:
        logger.error(f"Error getting orchestration controller status: {e}")
        return {"status": "error", "error": str(e)}


@app.get("/api/orchestration-controller/active")
async def get_active_orchestrations():
    """
    Get all active orchestration executions.
    
    Useful for monitoring running orchestrations and their progress.
    """
    try:
        from core.orchestration_controller import get_orchestration_controller
        
        controller = get_orchestration_controller()
        
        active = []
        for exec_id, context in controller.kill_switch._contexts.items():
            active.append({
                "execution_id": exec_id,
                "workflow_id": context.workflow_id,
                "state": context.state.value,
                "elapsed_seconds": round(context.elapsed_seconds(), 2),
                "remaining_seconds": round(context.remaining_seconds(), 2),
                "current_step": context.current_step,
                "max_steps": context.max_steps,
                "completed_agents": len(context.completed_agents),
                "running_agents": list(context.running_agents),
                "failed_agents": list(context.failed_agents.keys()),
                "current_tier": context.current_tier.name
            })
        
        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "count": len(active),
            "orchestrations": active
        }
    except Exception as e:
        logger.error(f"Error getting active orchestrations: {e}")
        return {"status": "error", "error": str(e)}


@app.post("/api/orchestration-controller/kill/{execution_id}")
async def trigger_kill_switch(execution_id: str, reason: str = "Manual kill triggered"):
    """
    Manually trigger the kill switch for an orchestration.
    
    This will:
    - Cancel all running agents
    - Preserve partial results
    - Mark orchestration as cancelled
    """
    try:
        from core.orchestration_controller import get_orchestration_controller
        
        controller = get_orchestration_controller()
        context = await controller.kill_switch.trigger_kill_switch(execution_id, reason)
        
        if context:
            return {
                "status": "success",
                "message": f"Kill switch triggered for {execution_id}",
                "final_state": context.to_dict()
            }
        else:
            return {
                "status": "error",
                "error": f"Orchestration {execution_id} not found"
            }
    except Exception as e:
        logger.error(f"Error triggering kill switch: {e}")
        return {"status": "error", "error": str(e)}


@app.get("/api/priority2-features")
async def get_priority2_features_status():
    """
    Get status of all Priority 2 features.
    
    Returns combined status of:
    - Global Task Timeout Kill Switch
    - Tiered Response Degradation
    - Step Budget Enforcement
    """
    try:
        from core.orchestration_controller import get_orchestration_controller
        
        controller = get_orchestration_controller()
        metrics = controller.get_metrics()
        
        return {
            "status": "success",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "features": {
                "kill_switch": {
                    "enabled": True,
                    "description": "Hard stop orchestration after global timeout",
                    "timeout_seconds": controller.kill_switch.timeout_seconds,
                    "total_timeouts": metrics.get("timeouts", 0),
                    "timeout_rate_percent": metrics.get("timeout_rate", 0)
                },
                "degradation": {
                    "enabled": controller.degradation.config.enabled,
                    "description": "Tiered response based on agent availability",
                    "tiers": {
                        "tier1": "All agents → Full response",
                        "tier2": "Critical agents only → Partial response",
                        "tier3": "Super-agent only → Degraded response"
                    },
                    "degraded_responses": metrics.get("degraded_responses", 0),
                    "degradation_rate_percent": metrics.get("degradation_rate", 0)
                },
                "step_budget": {
                    "enabled": True,
                    "description": "Max agent invocations per workflow",
                    "max_steps": controller.step_budget.max_steps,
                    "exceeded_count": metrics.get("step_budget_exceeded", 0)
                }
            },
            "summary": {
                "total_orchestrations": metrics.get("total_orchestrations", 0),
                "healthy_completion_rate": round(
                    100 - metrics.get("timeout_rate", 0) - metrics.get("degradation_rate", 0), 2
                )
            }
        }
    except Exception as e:
        logger.error(f"Error getting Priority 2 features status: {e}")
        return {"status": "error", "error": str(e)}


# =============================================================================
# Phase 3: Human-in-the-Loop (HITL) API Endpoints
# =============================================================================

@app.get("/api/hitl/pending")
async def get_pending_approvals():
    """
    Get all pending HITL approval requests.
    
    Proxies to the HITL agent if configured, otherwise returns empty list.
    This endpoint is used by the dashboard to show pending approvals.
    """
    try:
        # Find the HITL agent in configuration
        hitl_agent = None
        if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
            for agent in orch.config.subAgents:
                if agent.type == "HUMAN_IN_THE_LOOP":
                    hitl_agent = agent
                    break
        
        if not hitl_agent:
            return {
                "status": "success",
                "pending": [],
                "message": "No HITL agent configured in this orchestration"
            }
        
        # Call the HITL agent's pending approvals endpoint
        hitl_url = hitl_agent.endpoint.url
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f"{hitl_url}/api/approvals/pending")
            
            if response.status_code == 200:
                pending_data = response.json()
                return {
                    "status": "success",
                    "pending": pending_data.get("pending", pending_data),
                    "hitl_agent": hitl_agent.name,
                    "hitl_url": hitl_url
                }
            else:
                logger.warning(f"HITL agent returned status {response.status_code}")
                return {
                    "status": "warning",
                    "pending": [],
                    "message": f"HITL agent returned status {response.status_code}"
                }
                
    except httpx.ConnectError:
        logger.warning("Cannot connect to HITL agent for pending approvals")
        return {
            "status": "warning",
            "pending": [],
            "message": "HITL agent is not reachable"
        }
    except Exception as e:
        logger.error(f"Error getting pending approvals: {e}")
        return {"status": "error", "error": str(e), "pending": []}


@app.post("/api/hitl/decision/{request_id}")
async def submit_hitl_decision(
    request_id: str,
    request: Request
):
    """
    Submit a decision for a pending HITL approval request.
    
    Body:
    {
        "decision": "APPROVED" | "REJECTED" | "NEEDS_REVIEW",
        "approver": {
            "id": "user-123",
            "name": "John Doe",
            "email": "john@example.com",
            "role": "team_lead"
        },
        "comments": "Optional comment",
        "conditions": []  # Optional conditions
    }
    """
    try:
        body = await request.json()
        
        # Find the HITL agent in configuration
        hitl_agent = None
        if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
            for agent in orch.config.subAgents:
                if agent.type == "HUMAN_IN_THE_LOOP":
                    hitl_agent = agent
                    break
        
        if not hitl_agent:
            return {
                "status": "error",
                "error": "No HITL agent configured in this orchestration"
            }
        
        # Call the HITL agent's decision endpoint
        hitl_url = hitl_agent.endpoint.url
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(
                f"{hitl_url}/api/approvals/{request_id}/decision",
                json=body
            )
            
            if response.status_code == 200:
                result = response.json()
                logger.info(f"✅ HITL decision submitted: {request_id} -> {body.get('decision')}")
                return {
                    "status": "success",
                    "message": f"Decision '{body.get('decision')}' submitted for request {request_id}",
                    "result": result
                }
            else:
                error_text = response.text
                logger.error(f"HITL agent returned error: {error_text}")
                return {
                    "status": "error",
                    "error": f"HITL agent error: {error_text}"
                }
                
    except httpx.ConnectError:
        logger.error("Cannot connect to HITL agent for decision submission")
        return {
            "status": "error",
            "error": "HITL agent is not reachable"
        }
    except Exception as e:
        logger.error(f"Error submitting HITL decision: {e}")
        return {"status": "error", "error": str(e)}


@app.get("/api/hitl/config")
async def get_hitl_config():
    """
    Get HITL configuration from the schema.
    
    Returns the humanInTheLoop configuration from superAgent.configuration
    and any HITL agent configurations.
    """
    try:
        if not USE_DYNAMIC_ORCHESTRATOR or not hasattr(orch, 'config'):
            return {
                "status": "warning",
                "message": "Dynamic orchestrator not available",
                "hitl_enabled": False
            }
        
        # Get super-agent HITL config
        super_hitl_config = (orch.config.superAgent.configuration or {}).get("humanInTheLoop", {})
        
        # Find HITL agents
        hitl_agents = []
        for agent in orch.config.subAgents:
            if agent.type == "HUMAN_IN_THE_LOOP":
                hitl_agents.append({
                    "id": agent.id,
                    "name": agent.name,
                    "description": agent.description,
                    "endpoint": agent.endpoint.url,
                    "timeout_seconds": agent.endpoint.timeout // 1000,  # Convert ms to s
                    "hitl_config": (agent.configuration or {}).get("hitlConfig", {})
                })
        
        return {
            "status": "success",
            "hitl_enabled": super_hitl_config.get("enabled", False) or len(hitl_agents) > 0,
            "super_agent_config": super_hitl_config,
            "hitl_agents": hitl_agents,
            "total_hitl_agents": len(hitl_agents)
        }
        
    except Exception as e:
        logger.error(f"Error getting HITL config: {e}")
        return {"status": "error", "error": str(e)}


# =============================================================================
# HITL Workflow Checkpoint & Resume Endpoints (Webhook-based)
# =============================================================================

@app.get("/api/hitl/checkpoints")
async def list_workflow_checkpoints():
    """
    List all pending workflow checkpoints (HITL approvals).
    
    This returns checkpoints stored in the state store (Redis or in-memory),
    which represent paused workflows waiting for human approval.
    """
    try:
        store = get_state_store()
        if not store:
            return {
                "status": "warning",
                "checkpoints": [],
                "message": "State store not initialized"
            }
        
        pending = await store.list_pending_approvals()
        
        return {
            "status": "success",
            "checkpoints": [
                {
                    "checkpoint_id": p.checkpoint_id,
                    "workflow_id": p.workflow_id,
                    "agent_name": p.agent_name,
                    "status": p.status,
                    "created_at": p.created_at,
                    "expires_at": p.expires_at,
                    "booking_summary": p.booking_summary,
                    "total_price": p.total_price,
                    "traveler": p.traveler,
                    "urgency": p.urgency
                }
                for p in pending
            ],
            "count": len(pending),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        logger.error(f"Error listing checkpoints: {e}")
        return {"status": "error", "error": str(e), "checkpoints": []}


@app.get("/api/hitl/checkpoints/{checkpoint_id}")
async def get_checkpoint(checkpoint_id: str):
    """
    Get details of a specific workflow checkpoint.
    """
    try:
        store = get_state_store()
        if not store:
            return {"status": "error", "error": "State store not initialized"}
        
        checkpoint = await store.load_checkpoint(checkpoint_id)
        if not checkpoint:
            return {"status": "error", "error": f"Checkpoint {checkpoint_id} not found"}
        
        return {
            "status": "success",
            "checkpoint": checkpoint.to_dict(),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    except Exception as e:
        logger.error(f"Error getting checkpoint: {e}")
        return {"status": "error", "error": str(e)}


@app.post("/api/hitl/approve/{checkpoint_id}")
async def approve_workflow(checkpoint_id: str, request: Request):
    """
    Approve a pending workflow checkpoint.
    
    This is the main webhook endpoint called when a human approves a HITL request.
    It updates the checkpoint and resumes the workflow.
    
    Body:
    {
        "decision": "APPROVED" | "REJECTED",
        "approver": {
            "id": "user-123",
            "name": "John Doe",
            "email": "john@example.com"
        },
        "comments": "Optional comment"
    }
    """
    try:
        body = await request.json()
        decision = body.get("decision", "APPROVED")
        approver = body.get("approver", {"role": "human", "source": "api"})
        comments = body.get("comments", "")
        
        logger.info(f"🔔 Webhook received: {decision} for checkpoint {checkpoint_id}")
        
        # Update the checkpoint in state store
        checkpoint = await approve_checkpoint(
            checkpoint_id=checkpoint_id,
            decision=decision,
            approver=approver,
            comments=comments
        )
        
        if not checkpoint:
            return {
                "status": "error",
                "error": f"Checkpoint {checkpoint_id} not found or already processed"
            }
        
        logger.info(f"✅ Checkpoint updated: {checkpoint_id} -> {decision}")
        
        # If approved, we could resume the workflow here
        # For now, the workflow should poll or use callback
        # In a full implementation, we would:
        # 1. Load the workflow state from checkpoint.workflow_state
        # 2. Inject the approval result
        # 3. Resume the workflow from the next node
        
        return {
            "status": "success",
            "message": f"Workflow {decision.lower()} successfully",
            "checkpoint_id": checkpoint_id,
            "decision": decision,
            "approver": approver,
            "workflow_id": checkpoint.workflow_id,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
    except Exception as e:
        logger.error(f"Error in approval webhook: {e}")
        return {"status": "error", "error": str(e)}


@app.post("/api/hitl/reject/{checkpoint_id}")
async def reject_workflow(checkpoint_id: str, request: Request):
    """
    Reject a pending workflow checkpoint.
    
    Convenience endpoint that wraps approve_workflow with decision=REJECTED.
    """
    try:
        body = await request.json() if request.headers.get("content-type") == "application/json" else {}
        body["decision"] = "REJECTED"
        
        # Create a mock request with the modified body
        class MockRequest:
            async def json(self):
                return body
        
        return await approve_workflow(checkpoint_id, MockRequest())
        
    except Exception as e:
        logger.error(f"Error in rejection webhook: {e}")
        return {"status": "error", "error": str(e)}


@app.get("/api/hitl/state-store")
async def get_state_store_info():
    """
    Get information about the state store configuration.
    
    Useful for debugging and monitoring HITL workflow storage.
    """
    try:
        store = get_state_store()
        
        if not store:
            return {
                "status": "warning",
                "message": "State store not initialized",
                "type": None
            }
        
        store_type = type(store).__name__
        
        info = {
            "status": "success",
            "type": store_type,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        # Add Redis-specific info if using Redis
        if store_type == "RedisStateStore":
            info.update({
                "redis_host": store.host,
                "redis_port": store.port,
                "redis_db": store.db,
                "connection_mode": store.connection_mode,
                "ssl_enabled": store.ssl_enabled,
                "key_prefix": store.key_prefix
            })
        
        return info
        
    except Exception as e:
        logger.error(f"Error getting state store info: {e}")
        return {"status": "error", "error": str(e)}


# -----------------------------------------------------------------------------
# Azure File Share logging diagnostics endpoints
#   GET  /api/azure-logs/status  – returns handler status, buffer, env vars
#   POST /api/azure-logs/test    – writes a test log entry, flushes to Azure
# -----------------------------------------------------------------------------
@app.get("/api/azure-logs/status")
async def get_azure_logs_status():
    """
    Get Azure File Share logging handler status for debugging.

    Returns handler status including initialization errors, flush errors, and buffer state.
    """
    # Define the .env file path
    env_path = os.path.join(os.path.dirname(__file__), '.env')
    
    # Read .env file if it exists
    env_vars = {}
    if os.path.exists(env_path):
        with open(env_path, 'r') as f:
            for line in f:
                line = line.strip()
                # Skip comments and empty lines
                if line and not line.startswith('#') and '=' in line:
                    key, value = line.split('=', 1)
                    env_vars[key.strip()] = value.strip().strip('"\'')
    
    # Print and log .env variables (redacting sensitive ones)
    print("\n=== .env Variables ===")
    logger.info("=== .env Variables ===")
    
    for key, value in sorted(env_vars.items()):
        # Redact sensitive information
        safe_value = value
        if any(sensitive in key.lower() for sensitive in ['key', 'secret', 'password', 'token', 'connection']):
            safe_value = '***REDACTED***'
        print(f"{key}={safe_value}","$")
        logger.info(f"{key}={safe_value}")
    
    if not azure_fileshare_enabled or not azure_handler:
        error_msg = "Azure File Share logging is not enabled. Check configuration."
        print(f"\nWARNING: {error_msg}")
        logger.warning(error_msg)
        return {
            "status": "disabled",
            "message": "Azure File Share logging is not enabled",
            "environment": {k: '***REDACTED***' if any(s in k.lower() for s in 
                          ['key', 'secret', 'password', 'token', 'connection']) 
                          else v for k, v in env_vars.items()}
        }
    else:
        # If Azure is enabled, return the status
        try:
            handler_status = azure_handler.get_status()
            return {
                "status": "enabled",
                "message": "Azure File Share logging is enabled",
                "environment": {k: '***REDACTED***' if any(s in k.lower() for s in 
                              ['key', 'secret', 'password', 'token', 'connection']) 
                              else v for k, v in env_vars.items()}
            }
        except Exception as e:
            return {
                "status": "error",
                "message": str(e),
                "environment": {k: '***REDACTED***' if any(s in k.lower() for s in 
                              ['key', 'secret', 'password', 'token', 'connection']) 
                              else v for k, v in env_vars.items()}
            }

@app.post("/api/azure-logs/test")
async def test_azure_logs():
    """
    Test Azure File Share logging by writing a test log entry.

    This endpoint forces a test log to be written to Azure File Share to verify connectivity.
    """
    if not azure_fileshare_enabled or not azure_handler:
        return {
            "status": "error",
            "message": "Azure File Share logging is not enabled"
        }

    try:
        # Create a test log record
        test_log = logging.LogRecord(
            name="azure_test",
            level=logging.INFO,
            pathname="",
            lineno=0,
            msg=f"Test log entry from API endpoint at {datetime.now(timezone.utc).isoformat()}Z",
            args=(),
            exc_info=None
        )

        # Emit the test log
        azure_handler.emit(test_log)

        # Force immediate flush
        azure_handler.flush()

        # Get handler status
        handler_status = azure_handler.get_status()

        return {
            "status": "success",
            "message": "Test log written to Azure File Share",
            "handler_status": handler_status,
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
        }
    except Exception as e:
        import traceback
        return {
            "status": "error",
            "error": str(e),
            "traceback": traceback.format_exc(),
            "handler_status": azure_handler.get_status() if azure_handler else None
        }

@app.post("/prompt",
    response_model=PromptResponse,
    tags=["Natural Language Interface"],
    summary="Convert natural language to orchestration",
    description="""
    Convert natural language prompts to JSON-RPC format and execute orchestration.
    
    This endpoint uses OpenAI GPT-4o to intelligently parse travel booking requests
    and convert them into structured JSON format for agent orchestration.
    
    **Features:**
    - Natural language understanding
    - Schema-aligned field extraction
    - Anti-hallucination with null handling
    - Automatic airport code conversion
    - Relative date interpretation
    
    **Example Prompts:**
    - "Book a flight from New York to LA Feb 15"
    - "Business class JFK to LAX for John Doe tomorrow"
    - "Round trip Chicago to Miami next week for 2 people"
    """,
    responses={
        200: {
            "description": "Successfully converted and executed",
            "content": {
                "application/json": {
                    "example": {
                        "jsonrpc": "2.0",
                        "id": 1,
                        "result": {
                            "status": "success",
                            "booking_id": "BK123456"
                        },
                        "_metadata": {
                            "original_prompt": "Book a flight from NYC to LA",
                            "converted_to": {
                                "jsonrpc": "2.0",
                                "method": "agent.execute",
                                "params": {"input": {"origin": "JFK", "destination": "LAX"}}
                            },
                            "tokens_used": 245,
                            "model": "gpt-4o"
                        }
                    }
                }
            }
        },
        400: {
            "description": "Invalid prompt or conversion failed",
            "content": {
                "application/json": {
                    "example": {
                        "status": "error",
                        "error": "No prompt provided"
                    }
                }
            }
        }
    }
)
async def prompt_to_orchestration(prompt_request: PromptRequest):
    """
    Natural language prompt endpoint that converts text to JSON and executes orchestration.
    
    This endpoint accepts natural language text and uses OpenAI to convert it into
    the appropriate JSON format for orchestration, then executes it.
    
    Args:
        prompt_request: PromptRequest containing the natural language prompt
        
    Returns:
        PromptResponse with execution result and conversion metadata
    """
    from datetime import datetime, timezone
    
    # Check if OpenAI client is available
    if not openai_client:
        return {
            "status": "error",
            "error": "OpenAI client not initialized. Please set OPENAI_API_KEY environment variable.",
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
        }
    
    try:
        # Extract prompt from request
        prompt = prompt_request.prompt
        
        if not prompt or not prompt.strip():
            return {
                "status": "error",
                "error": "No prompt provided. Please provide a natural language prompt.",
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
            }
        
        logger.info(f"📝 Received prompt: {prompt[:100]}...")
        
        # Load system prompt from Jinja2 template with configuration
        try:
            if template_env and prompt_config:
                # Render template with configuration variables
                template = template_env.get_template('system_prompts/travel_booking_converter.j2')
                system_prompt = template.render(**prompt_config)
                logger.info("✅ Using Jinja2 template for system prompt")
            else:
                # Fallback to hardcoded prompt if template loading failed
                raise Exception("Template environment not initialized")
        except Exception as e:
            logger.warning(f"⚠️  Failed to load template: {e}. Using fallback prompt.")
            # Minimal fallback prompt
            system_prompt = """You are a precise JSON converter for travel booking. Convert natural language to JSON-RPC 2.0 format.
Extract ONLY explicitly stated information. Use null for missing fields. Output pure JSON only.

Required structure:
{
    "jsonrpc": "2.0",
    "method": "agent.execute",
    "params": {
        "input": {
            "origin": "IATA code",
            "destination": "IATA code",
            "departure_date": "YYYY-MM-DD",
            "return_date": "YYYY-MM-DD or null",
            "passengers": 1,
            "traveler": {"name": null, "email": null, "level": null},
            "preferences": {"class": null, "hotel_stars": null}
        }
    },
    "id": 1
}

Airport codes: New York→JFK, Los Angeles→LAX, Chicago→ORD, San Francisco→SFO
Dates: Use current date 2026-01-29 as reference
Output ONLY JSON - no explanations."""
        
        # Call OpenAI to convert prompt to JSON
        logger.info("🤖 Converting prompt to JSON using OpenAI...")
        try:
            completion = openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,  # Very low temperature for deterministic output
                max_tokens=500,
                response_format={"type": "json_object"},  # Force JSON output
                timeout=30.0,  # 30 second timeout
            )
        except Exception as openai_error:
            logger.error(f"❌ OpenAI API error: {openai_error}")
            error_message = str(openai_error)
            
            # Provide helpful error messages based on error type
            if "SSL" in error_message or "CERTIFICATE" in error_message:
                return {
                    "status": "error",
                    "error": "SSL Certificate verification failed. This is common on macOS.",
                    "details": error_message,
                    "fixes": [
                        "1. Run: /Applications/Python\\ 3.11/Install\\ Certificates.command",
                        "2. Or: pip install --upgrade certifi",
                        "3. Or set: export OPENAI_DISABLE_SSL_VERIFY=true (dev only, then restart server)"
                    ],
                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                }
            elif "Connection" in error_message or "ConnectError" in str(type(openai_error)):
                return {
                    "status": "error",
                    "error": "Cannot connect to OpenAI API. Please check your internet connection and firewall settings.",
                    "details": error_message,
                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                }
            elif "API key" in error_message or "authentication" in error_message.lower():
                return {
                    "status": "error",
                    "error": "OpenAI API authentication failed. Please check your OPENAI_API_KEY environment variable.",
                    "details": error_message,
                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                }
            elif "timeout" in error_message.lower():
                return {
                    "status": "error",
                    "error": "OpenAI API request timed out. Please try again.",
                    "details": error_message,
                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                }
            else:
                return {
                    "status": "error",
                    "error": f"OpenAI API error: {error_message}",
                    "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
                }
        
        # Extract JSON response
        json_response = completion.choices[0].message.content.strip()
        logger.info(f"🔄 OpenAI response: {json_response}")
        
        # Parse the JSON
        import json
        try:
            rpc_request = json.loads(json_response)
        except json.JSONDecodeError as e:
            logger.error(f"Failed to parse OpenAI response as JSON: {e}")
            return {
                "status": "error",
                "error": f"Failed to convert prompt to valid JSON: {str(e)}",
                "openai_response": json_response,
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
            }
        
        # Validate it's a proper JSON-RPC request
        if not isinstance(rpc_request, dict) or "method" not in rpc_request:
            return {
                "status": "error",
                "error": "Invalid JSON-RPC format from OpenAI",
                "openai_response": json_response,
                "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
            }
        
        # Create RPCRequest object
        rpc_req = RPCRequest(
            jsonrpc=rpc_request.get("jsonrpc", "2.0"),
            method=rpc_request["method"],
            params=rpc_request.get("params"),
            id=rpc_request.get("id", 1)
        )
        
        logger.info(f"✅ Converted to RPC: method={rpc_req.method}, params={rpc_req.params}")
        
        # Execute the RPC request using the existing rpc handler
        raw_result = await rpc(rpc_req)
        
        # Parse and format the bulk response using LLM for better user experience
        logger.info("🔄 Parsing orchestration response using LLM...")
        try:
            # Load response formatter template
            if template_env:
                try:
                    formatter_template = template_env.get_template('system_prompts/response_formatter.j2')
                    parse_prompt = formatter_template.render(
                        original_prompt=prompt,
                        technical_response=json.dumps(raw_result, indent=2)
                    )
                    logger.info("✅ Using Jinja2 template for response formatting")
                except Exception as template_error:
                    logger.warning(f"⚠️  Failed to load formatter template: {template_error}. Using fallback.")
                    # Fallback to inline prompt
                    parse_prompt = f"""You are a helpful assistant that formats technical API responses into user-friendly messages.

Original user request: "{prompt}"

Technical API Response:
{json.dumps(raw_result, indent=2)}

Please analyze this response and provide:
1. A clear, concise summary of what happened
2. Key results or booking details (if applicable)
3. Any important status information
4. Next steps or recommendations for the user

Format your response as JSON with these fields:
{{
    "summary": "Brief summary of the operation result",
    "status": "success/error/pending",
    "details": {{
        "key_info": "Important information extracted from the response"
    }},
    "message": "User-friendly message explaining what happened",
    "next_steps": ["List of recommended next steps if any"]
}}

Keep it concise and user-friendly. Extract only the most relevant information."""
            else:
                # Fallback when template_env is not available
                parse_prompt = f"""You are a helpful assistant that formats technical API responses into user-friendly messages.

Original user request: "{prompt}"

Technical API Response:
{json.dumps(raw_result, indent=2)}

Please analyze this response and provide a concise summary in JSON format with fields: summary, status, details, message, and next_steps."""

            # Call OpenAI to parse and format the response
            parse_completion = openai_client.chat.completions.create(
                model="gpt-4o",
                messages=[
                    {"role": "system", "content": "You are a helpful assistant that formats technical responses into user-friendly messages."},
                    {"role": "user", "content": parse_prompt}
                ],
                temperature=0.3,
                max_tokens=800,
                response_format={"type": "json_object"},
                timeout=30.0
            )
            
            # Parse the formatted response
            formatted_response = json.loads(parse_completion.choices[0].message.content.strip())
            logger.info("✅ Response parsed and formatted successfully")
            
            # Build the final response with both formatted and raw data
            result = {
                "jsonrpc": "2.0",
                "id": rpc_req.id,
                "result": formatted_response,
                "_metadata": {
                    "original_prompt": prompt,
                    "converted_to": rpc_request,
                    "tokens_used": {
                        "prompt_conversion": completion.usage.total_tokens,
                        "response_parsing": parse_completion.usage.total_tokens,
                        "total": completion.usage.total_tokens + parse_completion.usage.total_tokens
                    },
                    "model": completion.model,
                    "raw_orchestration_result": raw_result  # Keep original for debugging
                }
            }
            
            return result
            
        except Exception as parse_error:
            logger.warning(f"⚠️  Failed to parse response with LLM: {parse_error}. Returning raw result.")
            # If parsing fails, return the original result with metadata
            if isinstance(raw_result, dict):
                raw_result["_metadata"] = {
                    "original_prompt": prompt,
                    "converted_to": rpc_request,
                    "tokens_used": completion.usage.total_tokens,
                    "model": completion.model,
                    "parsing_error": str(parse_error)
                }
            return raw_result
        
    except Exception as e:
        logger.error(f"Error in prompt_to_orchestration: {e}")
        import traceback
        traceback.print_exc()
        return {
            "status": "error",
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat() + "Z"
        }


# =============================================================================
# CHAT API - Schema-Driven Natural Language Interface
# =============================================================================
# All chat behavior (keywords, thresholds, mock data, response templates,
# help content) is driven by the chatInterface section of the schema JSON.
# =============================================================================

class ChatRequest(BaseModel):
    """Chat message request"""
    message: str
    session_id: Optional[str] = None
    context: Optional[Dict[str, Any]] = None

class ChatResponse(BaseModel):
    """Chat message response"""
    message: str
    is_html: bool = False
    action_taken: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    session_id: Optional[str] = None

chat_sessions: Dict[str, Dict[str, Any]] = {}


# =========================================================================
# Schema-driven chat config loader
# =========================================================================

def _get_chat_config():
    """Load chat interface config from schema via schema_config."""
    try:
        from core.schema_config import get_config
        cfg = get_config()
        return cfg.chat_interface
    except Exception:
        return None


async def _call_sub_agent(url: str, method: str, params: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
    """Call a sub-agent via A2A JSON-RPC. Falls back to empty result on failure."""
    payload = {
        "jsonrpc": "2.0",
        "id": str(uuid.uuid4()),
        "method": method,
        "params": {"input": params, "context": context}
    }
    try:
        async with httpx.AsyncClient(timeout=15.0) as client:
            resp = await client.post(url, json=payload)
            resp.raise_for_status()
            data = resp.json()
            result = data.get("result", {})
            if isinstance(result, dict) and "output" in result:
                return result["output"]
            return result
    except Exception as e:
        logger.warning(f"Sub-agent call to {url} failed: {e}")
        return {}


def _resolve_sub_agent_url(agent_id: str) -> Optional[str]:
    """Resolve a sub-agent's RPC URL from its ID in the schema's subAgents array."""
    try:
        orch = orchestrator
        if orch and hasattr(orch, 'config') and orch.config:
            for agent in orch.config.subAgents:
                if agent.id == agent_id:
                    url = agent.endpoint.url
                    path = agent.endpoint.path or "/rpc"
                    return f"{url}{path}"
    except Exception as e:
        logger.warning(f"Failed to resolve sub-agent URL for {agent_id}: {e}")
    return None


async def _remote_governance_check(message: str, session: Dict, chat_cfg) -> Dict[str, Any]:
    """Governance check via remote sub-agent (REMOTE mode). Falls back to LOCAL on failure."""
    agent_url = _resolve_sub_agent_url(chat_cfg.governanceAgentId) if chat_cfg.governanceAgentId else None
    if not agent_url:
        logger.warning(f"REMOTE governance configured but agent '{chat_cfg.governanceAgentId}' not found, falling back to LOCAL")
        return _schema_governance_input_check(message, session, chat_cfg)

    gov_result = await _call_sub_agent(
        agent_url, "agent.execute",
        {"text": message, "check_type": "input", "skill": "check.toxicity"},
        {"governance": {"violation_count": session.get("violation_count", 0)}}
    )
    pii_result = await _call_sub_agent(
        agent_url, "agent.execute",
        {"text": message, "skill": "check.pii"}, {}
    )

    if not gov_result and not pii_result:
        logger.warning("Remote governance returned empty, falling back to LOCAL")
        return _schema_governance_input_check(message, session, chat_cfg)

    return {
        "toxicity_ok": gov_result.get("toxicity_ok", True),
        "toxicity_score": gov_result.get("toxicity_score", 0.0),
        "pii_ok": pii_result.get("pii_ok", True),
        "pii_detected": pii_result.get("pii_detected", []),
        "kill_switch": gov_result.get("kill_switch", False),
        "kill_reason": gov_result.get("kill_reason"),
        "violation_count": gov_result.get("violation_count", session.get("violation_count", 0)),
        "response": gov_result.get("response"),
        "detection_method": gov_result.get("detection_method", "remote_agent")
    }


async def _remote_execute_action(intent: str, entities: Dict, session: Dict, chat_cfg, intent_result: Dict) -> Dict[str, Any]:
    """Action execution via remote sub-agent (REMOTE mode). Falls back to LOCAL on failure."""
    agent_url = _resolve_sub_agent_url(chat_cfg.actionAgentId) if chat_cfg.actionAgentId else None
    if not agent_url:
        logger.warning(f"REMOTE action configured but agent '{chat_cfg.actionAgentId}' not found, falling back to LOCAL")
        return _schema_execute_action(intent, entities, session, chat_cfg)

    result = await _call_sub_agent(
        agent_url, "agent.execute",
        {"intent": intent, "entities": entities,
         "target_system": intent_result.get("target_system", "default"),
         "action_type": intent_result.get("action_type", "web"),
         "skill": "execute.web" if intent_result.get("action_type") != "kb_search" else "search.kb"}, {}
    )

    if not result:
        logger.warning("Remote action execution returned empty, falling back to LOCAL")
        return _schema_execute_action(intent, entities, session, chat_cfg)

    return result if result.get("success") is not None else {"success": True, "extracted_data": result, "action_log": []}


@app.post("/api/chat",
    response_model=ChatResponse,
    tags=["Chat Interface"],
    summary="Schema-driven chat endpoint — all behavior from schema JSON"
)
async def chat_endpoint(request: ChatRequest):
    """
    Config-driven chat endpoint. All keywords, thresholds, mock data,
    response templates, and help content are read from the schema chatInterface.
    """
    import re
    from datetime import datetime, timezone

    chat_cfg = _get_chat_config()
    if not chat_cfg or not chat_cfg.enabled:
        return ChatResponse(
            message="Chat interface is not enabled in the current schema configuration.",
            is_html=False,
            session_id=request.session_id or str(uuid.uuid4())
        )

    message = request.message.strip()
    session_id = request.session_id or str(uuid.uuid4())

    if session_id not in chat_sessions:
        chat_sessions[session_id] = {
            "created_at": datetime.now(timezone.utc).isoformat(),
            "history": [],
            "conversation_state": "INTENT_GATHERING",
            "violation_count": 0,
            "caller_id": f"CALLER-{session_id[:8]}"
        }

    session = chat_sessions[session_id]
    session["history"].append({"role": "user", "content": message, "timestamp": datetime.now(timezone.utc).isoformat()})

    lower_message = message.lower()

    try:
        # --- GOVERNANCE INPUT CHECK (LOCAL or REMOTE based on schema config) ---
        governance_mode = getattr(chat_cfg, 'governanceMode', 'LOCAL') or 'LOCAL'
        if governance_mode == "REMOTE":
            gov_check = await _remote_governance_check(message, session, chat_cfg)
        else:
            gov_check = _schema_governance_input_check(message, session, chat_cfg)

        if gov_check["kill_switch"]:
            session["conversation_state"] = "KILLED"
            kill_reason = gov_check.get("kill_reason", "Safety violation")
            gov_responses = chat_cfg.governance.responses if chat_cfg.governance else None
            resp_text = gov_responses.killSwitch.replace("{kill_reason}", kill_reason) if gov_responses and gov_responses.killSwitch else gov_check.get("response") or f"Conversation terminated: {kill_reason}"
            return ChatResponse(
                message=resp_text, is_html=False, action_taken="kill_switch",
                data={"kill_reason": kill_reason,
                      "violation_count": gov_check.get("violation_count", 0),
                      "detection_method": gov_check.get("detection_method", governance_mode.lower())},
                session_id=session_id
            )

        if not gov_check["toxicity_ok"]:
            gov_responses = chat_cfg.governance.responses if chat_cfg.governance else None
            resp_text = gov_responses.toxicityDeflection if gov_responses and gov_responses.toxicityDeflection else gov_check.get("response") or "I understand you may be frustrated. How can I help you?"
            return ChatResponse(
                message=resp_text, is_html=False, action_taken="toxicity_deflected",
                data={"toxicity_score": gov_check.get("toxicity_score", 0.0),
                      "violation_count": gov_check.get("violation_count", 0),
                      "detection_method": gov_check.get("detection_method", governance_mode.lower())},
                session_id=session_id
            )

        if governance_mode == "REMOTE":
            session["violation_count"] = gov_check.get("violation_count", 0)

        pii_warning = ""
        if not gov_check.get("pii_ok", True):
            pii_types = ", ".join(gov_check.get("pii_detected", []))
            pii_tpl = ""
            if chat_cfg.governance and chat_cfg.governance.responses:
                pii_tpl = chat_cfg.governance.responses.piiWarning
            pii_warning = pii_tpl.replace("{pii_types}", pii_types) if pii_tpl else f"\n\n*Note: Sensitive data detected ({pii_types}) and has been masked.*"

        # --- HELP ---
        help_keywords = chat_cfg.helpConfig.keywords if chat_cfg.helpConfig else ["help"]
        if any(re.search(r'\b' + re.escape(kw) + r'\b', lower_message) for kw in help_keywords):
            return _schema_handle_help(session_id, chat_cfg)

        # --- INTENT CLASSIFICATION ---
        intent_result = _schema_classify_intent(message, session, chat_cfg)

        intent = intent_result.get("intent", "unclear")
        confidence = intent_result.get("confidence", 0.0)
        entities = intent_result.get("entities", {})
        requires_action = intent_result.get("requires_action", False)
        requires_clarification = intent_result.get("requires_clarification", False)

        # --- ACTION EXECUTION (LOCAL or REMOTE based on schema config) ---
        action_data = None
        if requires_action:
            action_mode = getattr(chat_cfg, 'actionExecutionMode', 'LOCAL') or 'LOCAL'
            if action_mode == "REMOTE":
                action_data = await _remote_execute_action(intent, entities, session, chat_cfg, intent_result)
            else:
                action_data = _schema_execute_action(intent, entities, session, chat_cfg)

        if requires_clarification:
            response_text = intent_result.get("clarification_question", "Could you please clarify?")
            action_taken = "clarification_needed"
            session["conversation_state"] = "INTENT_GATHERING"
        elif action_data and action_data.get("success"):
            spoken = (action_data.get("extracted_data") or {}).get("spoken_response")
            if spoken:
                response_text = spoken
            else:
                response_text = _schema_format_action_response(intent, action_data, entities, chat_cfg)
            action_taken = "action_completed"
            session["conversation_state"] = "RESOLUTION"
        elif intent_result.get("suggested_response"):
            response_text = intent_result["suggested_response"]
            action_taken = "direct_response"
            session["conversation_state"] = "RESOLUTION"
        else:
            response_text = chat_cfg.responses.get("fallback", "How can I help you?")
            action_taken = "fallback_response"
            session["conversation_state"] = "INTENT_GATHERING"

        response_text += pii_warning

        return ChatResponse(
            message=response_text, is_html=False, action_taken=action_taken,
            data={
                "intent": intent, "confidence": confidence, "entities": entities,
                "requires_action": requires_action, "action_data": action_data,
                "conversation_state": session["conversation_state"],
                "classification_method": intent_result.get("classification_method", "unknown"),
                "detection_method": gov_check.get("detection_method", governance_mode.lower()),
            },
            session_id=session_id
        )

    except Exception as e:
        logger.error(f"Chat error: {e}", exc_info=True)
        return ChatResponse(
            message="I'm sorry, I encountered an issue processing your request. Could you please try again?",
            is_html=False,
            session_id=session_id
        )


def _schema_governance_input_check(message: str, session: Dict, chat_cfg) -> Dict[str, Any]:
    """Governance check driven by chatInterface.governance from schema."""
    import re
    lower = message.lower()

    gov = chat_cfg.governance
    tox_cfg = gov.toxicity if gov else None

    severe_keywords = tox_cfg.severeKeywords if tox_cfg else []
    mild_keywords = tox_cfg.mildKeywords if tox_cfg else []
    severe_score = tox_cfg.severeScore if tox_cfg else 0.95
    mild_score = tox_cfg.mildScore if tox_cfg else 0.6
    threshold = tox_cfg.threshold if tox_cfg else 0.5
    ks_threshold = tox_cfg.killSwitchThreshold if tox_cfg else 0.9
    max_violations = tox_cfg.maxViolations if tox_cfg else 3

    toxicity_score = 0.0
    for kw in severe_keywords:
        if re.search(r'\b' + re.escape(kw) + r'\b', lower):
            toxicity_score = max(toxicity_score, severe_score)
    for kw in mild_keywords:
        if re.search(r'\b' + re.escape(kw) + r'\b', lower):
            toxicity_score = max(toxicity_score, mild_score)

    toxicity_ok = toxicity_score < threshold

    violation_count = session.get("violation_count", 0)
    if not toxicity_ok:
        violation_count += 1
        session["violation_count"] = violation_count

    kill_switch = toxicity_score >= ks_threshold or violation_count >= max_violations

    pii_patterns = gov.pii if gov else {}
    pii_detected = []
    for pii_type, pattern in pii_patterns.items():
        if re.search(pattern, message):
            pii_detected.append(pii_type)

    pii_ok = len(pii_detected) == 0

    response = None
    kill_reason = None
    gov_responses = gov.responses if gov else None

    if kill_switch:
        kill_reason = f"Repeated violations (count: {violation_count})" if violation_count >= max_violations else "Severe threat detected"
        if gov_responses and gov_responses.killSwitch:
            response = gov_responses.killSwitch.replace("{kill_reason}", kill_reason)
        else:
            response = f"This conversation has been terminated. Reason: {kill_reason}"
    elif not toxicity_ok:
        if gov_responses and gov_responses.toxicityDeflection:
            response = gov_responses.toxicityDeflection
        else:
            response = "I understand you may be frustrated. How can I help you?"

    return {
        "toxicity_ok": toxicity_ok,
        "toxicity_score": toxicity_score,
        "pii_ok": pii_ok,
        "pii_detected": pii_detected,
        "kill_switch": kill_switch,
        "kill_reason": kill_reason,
        "violation_count": violation_count,
        "response": response
    }


def _schema_classify_intent(message: str, session: Dict, chat_cfg) -> Dict[str, Any]:
    """Intent classification driven by chatInterface.nlpConfig from schema.
    Supports RULE_BASED (keyword matching) and LLM_BASED (Ollama API) modes.
    """
    nlp = chat_cfg.nlpConfig
    detection_mode = nlp.intentDetection if nlp else "RULE_BASED"

    if detection_mode == "LLM_BASED" and nlp and nlp.llmConfig:
        result = _llm_classify_intent(message, session, chat_cfg)
        if result is not None:
            return result
        if not nlp.llmConfig.fallbackToRuleBased:
            return _build_unclear_result(chat_cfg)
        logger.warning("LLM intent classification failed, falling back to RULE_BASED")

    return _rule_based_classify_intent(message, session, chat_cfg)


def _llm_classify_intent(message: str, session: Dict, chat_cfg) -> Optional[Dict[str, Any]]:
    """Call Ollama (or compatible) LLM for intent classification.
    Returns None on failure so caller can decide on fallback."""
    import json as _json

    nlp = chat_cfg.nlpConfig
    llm_cfg = nlp.llmConfig
    action_mapping = nlp.actionMapping if nlp else {}
    supported = set(nlp.supportedIntents) if nlp else set()

    base_url = llm_cfg.baseUrl.rstrip("/")
    api_url = f"{base_url}/api/generate"

    system_prompt = llm_cfg.systemPrompt or ""
    user_prompt = f'Customer message: "{message}"'

    try:
        with httpx.Client(timeout=llm_cfg.timeoutSeconds) as client:
            resp = client.post(api_url, json={
                "model": llm_cfg.model,
                "system": system_prompt,
                "prompt": user_prompt,
                "stream": False,
                "options": {
                    "temperature": llm_cfg.temperature,
                    "num_predict": llm_cfg.maxTokens,
                }
            })
            resp.raise_for_status()
            raw_response = resp.json().get("response", "")

        logger.info(f"LLM raw response: {raw_response[:300]}")

        cleaned = raw_response.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.split("\n", 1)[-1]
            if cleaned.endswith("```"):
                cleaned = cleaned[:-3]
            cleaned = cleaned.strip()

        parsed = _json.loads(cleaned)

        intent = parsed.get("intent", "unclear")
        if intent not in supported and intent != "unclear":
            logger.warning(f"LLM returned unsupported intent '{intent}', mapping to unclear")
            intent = "unclear"

        confidence = float(parsed.get("confidence", 0.8))
        confidence = max(0.0, min(1.0, confidence))
        entities = parsed.get("entities", {})
        if not isinstance(entities, dict):
            entities = {}
        entities = {k: v for k, v in entities.items() if v and v != "..."}

        action_info = action_mapping.get(intent, {"requires_action": False})
        if isinstance(action_info, dict):
            requires_action = action_info.get("requires_action", False)
        else:
            requires_action = False
            action_info = {}

        requires_clarification = parsed.get("requires_clarification", intent == "unclear")
        suggested_response = parsed.get("suggested_response")

        if not suggested_response and not requires_action:
            responses = chat_cfg.responses or {}
            suggested_response = responses.get(intent)

        clarification_q = None
        if requires_clarification:
            responses = chat_cfg.responses or {}
            clarification_q = responses.get("clarification", "Could you please clarify what you need help with?")

        return {
            "intent": intent,
            "confidence": round(confidence, 3),
            "entities": entities,
            "requires_action": requires_action,
            "requires_clarification": requires_clarification,
            "clarification_question": clarification_q,
            "suggested_response": suggested_response,
            "action_type": action_info.get("action_type") if isinstance(action_info, dict) else None,
            "target_system": action_info.get("target_system") if isinstance(action_info, dict) else None,
            "_llm_used": True,
            "_llm_model": llm_cfg.model,
        }

    except httpx.ConnectError:
        logger.error(f"Cannot connect to LLM at {base_url}. Is it running?")
        return None
    except httpx.TimeoutException:
        logger.error(f"LLM request timed out after {llm_cfg.timeoutSeconds}s")
        return None
    except (_json.JSONDecodeError, Exception) as e:
        logger.error(f"LLM intent classification error: {e}", exc_info=True)
        return None


def _build_unclear_result(chat_cfg) -> Dict[str, Any]:
    """Return an 'unclear' intent result when LLM fails and no fallback."""
    responses = chat_cfg.responses or {}
    return {
        "intent": "unclear",
        "confidence": 0.0,
        "entities": {},
        "requires_action": False,
        "requires_clarification": True,
        "clarification_question": responses.get("clarification", "Could you please clarify what you need help with?"),
        "suggested_response": None,
        "action_type": None,
        "target_system": None,
    }


def _rule_based_classify_intent(message: str, session: Dict, chat_cfg) -> Dict[str, Any]:
    """Rule-based intent classification using keyword matching from schema."""
    import re
    lower = message.lower()

    nlp = chat_cfg.nlpConfig
    intent_keywords = nlp.intentKeywords if nlp else {}
    scoring = nlp.intentScoring if nlp else None
    base_score = scoring.baseScore if scoring else 0.5
    match_mult = scoring.matchMultiplier if scoring else 0.15
    min_conf = scoring.minConfidenceThreshold if scoring else 0.4
    action_mapping = nlp.actionMapping if nlp else {}

    best_intent = "unclear"
    best_score = 0.0

    for intent, keywords in intent_keywords.items():
        score = 0.0
        matches = 0
        for kw in keywords:
            if kw in lower:
                matches += 1
                score += len(kw) / max(len(lower), 1)
        if matches > 0:
            score = min(base_score + (matches * match_mult) + score, 1.0)
            if score > best_score:
                best_score = score
                best_intent = intent

    if best_score < min_conf:
        best_intent = "unclear"

    entities = {}
    entity_patterns = nlp.entityPatterns if nlp else {}
    for entity_name, ep_raw in entity_patterns.items():
        pattern = ep_raw.get("pattern", "") if isinstance(ep_raw, dict) else str(ep_raw)
        min_len = ep_raw.get("minLength", 0) if isinstance(ep_raw, dict) else 0
        if pattern:
            m = re.search(pattern, message)
            if m:
                val = m.group(1) if m.lastindex else m.group(0)
                if len(val) >= min_len:
                    entities[entity_name] = val

    action_info = action_mapping.get(best_intent, {"requires_action": False})
    if isinstance(action_info, dict):
        requires_action = action_info.get("requires_action", False)
    else:
        requires_action = False
        action_info = {}

    requires_clarification = best_intent == "unclear"

    responses = chat_cfg.responses or {}
    suggested_response = responses.get(best_intent)
    clarification_q = responses.get("clarification", "Could you please clarify what you need help with?")

    return {
        "intent": best_intent,
        "confidence": round(best_score, 3),
        "entities": entities,
        "requires_action": requires_action,
        "requires_clarification": requires_clarification,
        "clarification_question": clarification_q if requires_clarification else None,
        "suggested_response": suggested_response,
        "action_type": action_info.get("action_type"),
        "target_system": action_info.get("target_system")
    }


def _schema_execute_action(intent: str, entities: Dict, session: Dict, chat_cfg) -> Dict[str, Any]:
    """Action execution driven by chatInterface.mockData from schema."""
    from datetime import datetime, timezone
    import uuid as _uuid

    mock_data = chat_cfg.mockData or {}
    intent_mock = mock_data.get(intent)

    if not intent_mock:
        return {"success": False, "error": f"No mock data for intent: {intent}", "action_log": []}

    data = dict(intent_mock)
    action_log = [f"Executing action for intent: {intent}"]

    return {
        "success": True,
        "extracted_data": data,
        "action_log": action_log
    }


def _schema_format_action_response(intent: str, action_data: Dict, entities: Dict, chat_cfg) -> str:
    """Format action response using chatInterface.responseTemplates from schema."""
    templates = chat_cfg.responseTemplates or {}
    template = templates.get(intent)
    data = action_data.get("extracted_data", {})

    if not template:
        return "I've processed your request. Is there anything else I can help you with?"

    try:
        return template.format(**{k: v for k, v in data.items() if isinstance(v, (str, int, float))})
    except KeyError:
        result = template
        for k, v in data.items():
            if isinstance(v, (str, int, float)):
                result = result.replace("{" + k + "}", str(v))
        return result


def _schema_handle_help(session_id: str, chat_cfg) -> ChatResponse:
    """Return help information from chatInterface.helpConfig in schema."""
    content = ""
    if chat_cfg.helpConfig:
        content = chat_cfg.helpConfig.content
    if not content:
        content = "Type your question and I'll do my best to help."

    return ChatResponse(
        message=content,
        is_html=False,
        action_taken="help_shown",
        session_id=session_id
    )




# =============================================================================
# GENERIC FILE UPLOAD + SOURCE EXTRACTION + CONVERSION START
# =============================================================================

UPLOAD_DIR = Path(__file__).parent / "uploads"
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


def _extract_project_sources(archive_path: str, file_processing_cfg: dict) -> tuple:
    """
    Generic source extractor driven by PHTN-SCHEMA.json fileProcessing config.

    Reads extraction rules from the schema:
    - Rule with sourceType == "primary" (or first rule without sourceType) -> primary sources
    - Rule with sourceType == "sql" -> SQL/DDL sources for data-layer conversion

    Returns (primary_sources, sql_sources, project_metadata).
    """
    rules = file_processing_cfg.get("extractionRules", [])

    primary_rule: dict = {}
    sql_rule: dict = {}
    for rule in rules:
        src_type = rule.get("sourceType", "primary")
        if src_type == "sql":
            sql_rule = rule
        else:
            if not primary_rule:
                primary_rule = rule

    primary_extensions = tuple(primary_rule.get("fileExtensions", [".st", ".cs"]))
    sql_extensions = tuple(sql_rule.get("fileExtensions", [".sql", ".ddl", ".dml", ".pgsql", ".psql"]))

    exclude = primary_rule.get("excludePatterns", ["__MACOSX/**", ".git/**"])
    encoding = primary_rule.get("encoding", "utf-8")
    max_file_mb = primary_rule.get("maxFileSizeMb", 50)

    primary_sources = []
    sql_sources = []
    all_filenames = []

    def _should_exclude(name: str) -> bool:
        for pat in exclude:
            if fnmatch.fnmatch(name, pat):
                return True
        return False

    def _read_entry(content_bytes: bytes) -> str:
        return content_bytes.decode(encoding, errors="replace")

    def _classify_and_append(fname: str, content: str):
        fname_lower = fname.lower()
        if fname_lower.endswith(primary_extensions):
            primary_sources.append({"filename": fname, "content": content})
        elif fname_lower.endswith(sql_extensions):
            sql_sources.append({"filename": fname, "content": content})

    if zipfile.is_zipfile(archive_path):
        with zipfile.ZipFile(archive_path, "r") as zf:
            for info in zf.infolist():
                if info.is_dir():
                    continue
                if _should_exclude(info.filename):
                    continue
                all_filenames.append(info.filename)
                if info.file_size > max_file_mb * 1024 * 1024:
                    continue
                try:
                    _classify_and_append(info.filename, _read_entry(zf.read(info.filename)))
                except Exception:
                    pass
    elif tarfile.is_tarfile(archive_path):
        with tarfile.open(archive_path, "r:*") as tf:
            for member in tf.getmembers():
                if not member.isfile():
                    continue
                if _should_exclude(member.name):
                    continue
                all_filenames.append(member.name)
                if member.size > max_file_mb * 1024 * 1024:
                    continue
                try:
                    f = tf.extractfile(member)
                    if f:
                        _classify_and_append(member.name, _read_entry(f.read()))
                except Exception:
                    pass

    meta_cfg = file_processing_cfg.get("projectMetadataExtraction", {})
    metadata = {
        "total_files_in_archive": len(all_filenames),
        "primary_source_count": len(primary_sources),
        "sql_source_count": len(sql_sources),
        "total_primary_lines": sum(s["content"].count("\n") + 1 for s in primary_sources),
        "total_sql_lines": sum(s["content"].count("\n") + 1 for s in sql_sources),
    }

    if meta_cfg.get("detectFrameworks", True):
        known_frameworks = [
            "Zinc", "Seaside", "Morphic", "GLORP", "Magritte", "Roassal",
            "Pillar", "Spec", "Glamour", "Fuel", "Pharo", "Squeak",
        ]
        all_content = " ".join(s["content"] for s in primary_sources[:50])
        detected = [fw for fw in known_frameworks if fw.lower() in all_content.lower()]
        metadata["frameworks_detected"] = detected

    if meta_cfg.get("detectTestSuites", True):
        test_files = [s["filename"] for s in primary_sources if "test" in s["filename"].lower()]
        metadata["test_file_count"] = len(test_files)

    return primary_sources, sql_sources, metadata


@app.post("/api/conversion/start")
async def start_conversion(
    file: UploadFile = File(...),
    java_version: str = Form("Java 21"),
    framework: str = Form("Spring Boot"),
    build_system: str = Form("Maven"),
    ui_target: str = Form("None"),
    db_target: str = Form("None"),
    source_dialect: str = Form(""),
    source_framework: str = Form(""),
    conversion_type: str = Form("middleware"),
):
    """
    Generic project conversion endpoint — schema-driven.

    Accepts a zip/tar archive, extracts sources using PHTN-SCHEMA.json
    fileProcessing rules, and starts the orchestration workflow.
    """
    try:
        upload_path = UPLOAD_DIR / file.filename
        with open(upload_path, "wb") as f:
            content = await file.read()
            f.write(content)

        file_processing_cfg = {}
        if USE_DYNAMIC_ORCHESTRATOR and hasattr(orch, 'config'):
            fp = getattr(orch.config, 'fileProcessing', None)
            if fp:
                file_processing_cfg = fp.dict() if hasattr(fp, 'dict') else fp

        primary_sources, sql_sources, project_metadata = _extract_project_sources(
            str(upload_path), file_processing_cfg
        )

        project_name = Path(file.filename).stem

        run_id = f"run-{datetime.now(timezone.utc).strftime('%Y-%m-%d')}-{RUN_ID_PREFIX}-{str(_uuid.uuid4())[:8]}"
        run_output_dir = OUTPUT_DIR / run_id
        run_output_dir.mkdir(parents=True, exist_ok=True)

        orchestration_input = {
            "primary_sources": primary_sources,
            "sql_sources": sql_sources,
            "project_metadata": project_metadata,
            "project_name": project_name,
            "conversion_config": {
                "java_version": java_version,
                "framework": framework,
                "build_system": build_system,
                "ui_target": ui_target,
                "db_target": db_target,
                "source_dialect": source_dialect,
                "source_framework": source_framework,
                "conversion_type": conversion_type,
            },
        }

        result = await orch.run(orchestration_input)

        _extract_output_artifacts(result, run_output_dir, project_name)

        return {
            "status": "completed",
            "run_id": run_id,
            "project_name": project_name,
            "sources_extracted": len(primary_sources),
            "sql_sources_extracted": len(sql_sources),
            "conversion_type": conversion_type,
            "output_url": f"/api/orchestration/outputs/{run_id}",
        }

    except Exception as e:
        logger.error(f"Conversion failed: {e}", exc_info=True)
        return JSONResponse(status_code=500, content={"error": str(e)})


# =============================================================================
# GENERIC OUTPUT ARTIFACT EXTRACTION AND DOWNLOAD ENDPOINTS
# =============================================================================

def _extract_output_artifacts(result: dict, run_output_dir: Path, project_name: str):
    """Extract downloadable artifacts from the orchestration result into the run output directory.

    Walks the result dict looking for file-like entries (dicts of filepath->content)
    under common keys, writes them into a zip, and produces summary JSON/MD files.
    """
    try:
        run_output_dir.mkdir(parents=True, exist_ok=True)
        output = result.get("output", result) if isinstance(result, dict) else result

        source_files = {}
        config_files_map = {}
        test_files = {}
        extra_files = {}

        def _collect_files(obj, prefix=""):
            if not isinstance(obj, dict):
                return
            for key in ("source_files", "java_source_files", "java_source", "generated_files"):
                val = obj.get(key)
                if isinstance(val, dict):
                    for fp, content in val.items():
                        if isinstance(content, str) and content.strip():
                            source_files[fp] = content
            for key in ("config_files", "config"):
                val = obj.get(key)
                if isinstance(val, dict):
                    for fp, content in val.items():
                        if isinstance(content, str) and content.strip():
                            config_files_map[fp] = content
            for key in ("test_files", "junit_test_files", "java_tests"):
                val = obj.get(key)
                if isinstance(val, dict):
                    for fp, content in val.items():
                        if isinstance(content, str) and content.strip():
                            test_files[fp] = content
            for key in ("shim_library_files", "shim_library", "extra_files"):
                val = obj.get(key)
                if isinstance(val, dict):
                    for fp, content in val.items():
                        if isinstance(content, str) and content.strip():
                            extra_files[fp] = content

        _collect_files(output)
        for key in ("node_results", "agent_results", "step_results"):
            container = output.get(key)
            if isinstance(container, dict):
                for v in container.values():
                    if isinstance(v, dict):
                        _collect_files(v)
            elif isinstance(container, list):
                for v in container:
                    if isinstance(v, dict):
                        _collect_files(v)

        all_files = {}
        all_files.update(source_files)
        all_files.update(config_files_map)
        all_files.update(test_files)
        all_files.update(extra_files)

        if all_files:
            zip_name = f"{project_name}-output.zip"
            zip_path = run_output_dir / zip_name
            with _zf.ZipFile(zip_path, "w", _zf.ZIP_DEFLATED) as zf:
                for fp, content in all_files.items():
                    zf.writestr(fp, content)
            logger.info(f"Created project zip: {zip_path} ({zip_path.stat().st_size} bytes)")

        report = output.get("conversion_report") or output.get("report") or output.get("summary", {})
        if not report:
            report = {
                "project_name": project_name,
                "source_files": len(source_files),
                "test_files": len(test_files),
                "config_files": len(config_files_map),
                "status": output.get("status", "completed"),
            }
        report_path = run_output_dir / "report.json"
        report_path.write_text(json.dumps(report, indent=2, default=str))

        trace = output.get("traceability_matrix") or output.get("traceability_entries", [])
        if trace:
            trace_path = run_output_dir / "traceability_matrix.json"
            trace_path.write_text(json.dumps(trace, indent=2, default=str))

        playbook = output.get("migration_playbook") or output.get("playbook", {})
        if isinstance(playbook, dict) and playbook:
            md_lines = [f"# {playbook.get('title', 'Migration Playbook')}\n"]
            for step in playbook.get("steps", []):
                md_lines.append(f"- {step}")
            playbook_path = run_output_dir / "playbook.md"
            playbook_path.write_text("\n".join(md_lines))

        log_path = run_output_dir / "run_log.json"
        log_path.write_text(json.dumps(result, indent=2, default=str))

        logger.info(f"Extracted output artifacts to {run_output_dir}")

    except Exception as exc:
        logger.error(f"Failed to extract output artifacts: {exc}", exc_info=True)


def _format_size(size_bytes: int) -> str:
    if size_bytes < 1024:
        return f"{size_bytes} B"
    elif size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    else:
        return f"{size_bytes / (1024 * 1024):.1f} MB"


@app.get("/api/orchestration/outputs/{run_id}")
async def list_outputs(run_id: str):
    """List available output files for a completed orchestration run."""
    run_dir = OUTPUT_DIR / run_id
    if not run_dir.exists():
        return JSONResponse(status_code=404, content={"error": f"Run not found: {run_id}"})

    files = []
    icon_map = {
        ".zip": "archive", ".jar": "package", ".html": "file-text",
        ".json": "file-json", ".md": "book-open", ".txt": "file-code",
    }
    desc_map = {
        "report.json": "Detailed orchestration report with statistics",
        "traceability_matrix.json": "Bidirectional mapping of source to target elements",
        "playbook.md": "Step-by-step post-processing guide",
        "run_log.json": "Complete execution log with agent decisions and timing data",
        "result.json": "Raw orchestration result with all agent outputs",
    }

    for f in sorted(run_dir.iterdir()):
        if f.is_file():
            ext = f.suffix.lower()
            name = f.name
            desc = desc_map.get(name, "")
            if not desc and ext == ".zip":
                desc = "Complete output package with all generated files"
            files.append({
                "name": name,
                "size": f.stat().st_size,
                "sizeFormatted": _format_size(f.stat().st_size),
                "icon": icon_map.get(ext, "file-code"),
                "description": desc,
                "downloadUrl": f"/api/orchestration/outputs/{run_id}/{name}",
            })

    return {"run_id": run_id, "files": files}


@app.get("/api/orchestration/outputs/{run_id}/{filename}")
async def download_output(run_id: str, filename: str):
    """Download a specific output artifact from a completed orchestration run."""
    file_path = OUTPUT_DIR / run_id / filename
    if not file_path.exists():
        return JSONResponse(status_code=404, content={"error": f"File not found: {filename}", "run_id": run_id})
    return FileResponse(str(file_path), filename=filename)


# ══════════════════════════════════════════════════════════════════════
# A2A v2 JSON-RPC 2.0 Server Endpoint  (/api/v2/)
# ══════════════════════════════════════════════════════════════════════

_a2a_tasks: Dict[str, Dict[str, Any]] = {}
_a2a_push_configs: Dict[str, Dict[str, Any]] = {}


def _a2a_utc_now() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _a2a_task_response(task: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "id": task["id"],
        "contextId": task.get("contextId"),
        "status": {"state": task["status"], "timestamp": task["updatedAt"]},
        "messages": task.get("messages", []),
        "artifacts": task.get("artifacts", []),
        "metadata": task.get("metadata", {}),
    }


def _a2a_success(req_id, result):
    return {"jsonrpc": "2.0", "result": result, "id": req_id}


def _a2a_error(req_id, code, message, data=None):
    err = {"code": code, "message": message}
    if data is not None:
        err["data"] = data
    return {"jsonrpc": "2.0", "error": err, "id": req_id}


async def _a2a_handle_message_send(params: Dict[str, Any]) -> Dict[str, Any]:
    """A2A v2 message/send with async task lifecycle."""
    message_data = params.get("message", {})
    context_id = params.get("contextId") or str(uuid.uuid4())
    parts = message_data.get("parts", [])
    if not parts:
        text = message_data.get("text", "")
        if text:
            parts = [{"kind": "text", "text": text}]

    user_text = ""
    for p in parts:
        if p.get("kind") == "text":
            user_text = p.get("text", "")
            break

    task_id = str(uuid.uuid4())
    message_id = str(uuid.uuid4())

    user_msg = {"messageId": message_id, "role": "user", "parts": parts}

    task = {
        "id": task_id,
        "contextId": context_id,
        "status": "submitted",
        "messages": [user_msg],
        "artifacts": [],
        "metadata": {},
        "createdAt": _a2a_utc_now(),
        "updatedAt": _a2a_utc_now(),
    }
    _a2a_tasks[task_id] = task

    task["status"] = "working"
    task["updatedAt"] = _a2a_utc_now()

    response_content = ""
    try:
        if USE_DYNAMIC_ORCHESTRATOR and orch:
            result = await orch.execute(user_text or str(params))
            if isinstance(result, dict):
                gov = result.get("governance_violation")
                if gov:
                    response_content = f"Request blocked by governance: {gov.get('reason', 'policy violation')}"
                    task["status"] = "failed"
                    task["metadata"]["governance_violation"] = gov
                elif result.get("error"):
                    response_content = f"{result['error']}"
                else:
                    response_content = str(result.get("output", result))
            else:
                response_content = str(result)
        else:
            response_content = f"Super agent received: {user_text}. Orchestrator not available."
    except Exception as e:
        logger.exception("A2A v2 agent execution error")
        response_content = f"Internal error: {e}"
        task["status"] = "failed"

    agent_msg = {"messageId": str(uuid.uuid4()), "role": "agent", "parts": [{"kind": "text", "text": response_content}]}
    task["messages"].append(agent_msg)
    if task["status"] != "failed":
        task["status"] = "completed"
    task["updatedAt"] = _a2a_utc_now()

    return _a2a_task_response(task)


async def _a2a_handle_message_stream(params: Dict[str, Any]) -> StreamingResponse:
    """A2A v2 message/stream — SSE response."""
    message_data = params.get("message", {})
    context_id = params.get("contextId") or str(uuid.uuid4())
    parts = message_data.get("parts", [])
    if not parts:
        text = message_data.get("text", "")
        if text:
            parts = [{"kind": "text", "text": text}]

    user_text = ""
    for p in parts:
        if p.get("kind") == "text":
            user_text = p.get("text", "")
            break

    task_id = str(uuid.uuid4())
    user_msg = {"messageId": str(uuid.uuid4()), "role": "user", "parts": parts}
    task = {
        "id": task_id, "contextId": context_id, "status": "submitted",
        "messages": [user_msg], "artifacts": [], "metadata": {},
        "createdAt": _a2a_utc_now(), "updatedAt": _a2a_utc_now(),
    }
    _a2a_tasks[task_id] = task

    async def _stream():
        yield f"event: status\ndata: {json.dumps(_a2a_task_response(task))}\n\n"

        task["status"] = "working"
        task["updatedAt"] = _a2a_utc_now()

        response_content = ""
        try:
            if USE_DYNAMIC_ORCHESTRATOR and orch:
                result = await orch.execute(user_text or str(params))
                response_content = str(result.get("output", result)) if isinstance(result, dict) else str(result)
            else:
                response_content = f"Super agent received: {user_text}"
        except Exception as e:
            response_content = f"Internal error: {e}"
            task["status"] = "failed"

        agent_msg = {"messageId": str(uuid.uuid4()), "role": "agent", "parts": [{"kind": "text", "text": response_content}]}
        task["messages"].append(agent_msg)
        if task["status"] != "failed":
            task["status"] = "completed"
        task["updatedAt"] = _a2a_utc_now()

        yield f"event: status\ndata: {json.dumps(_a2a_task_response(task))}\n\n"

    return StreamingResponse(_stream(), media_type="text/event-stream")


@app.post("/api/v2/")
async def a2a_v2_endpoint(request: Request):
    """
    A2A v2 JSON-RPC 2.0 endpoint for super-agent.

    Supported methods: message/send, message/stream, tasks/get, tasks/cancel,
    tasks/list, tasks/pushNotification/set, tasks/pushNotification/get, agent/card
    """
    try:
        body = await request.json()
    except Exception as e:
        return JSONResponse(content=_a2a_error(None, -32700, f"Parse error: {e}"), status_code=200)

    if isinstance(body, list):
        responses = []
        for item in body:
            r = await _a2a_process(item, request)
            if r is not None:
                responses.append(r)
        return JSONResponse(content=responses, status_code=200)

    if body.get("method") == "message/stream":
        if body.get("jsonrpc") != "2.0":
            return JSONResponse(content=_a2a_error(body.get("id"), -32600, "jsonrpc must be '2.0'"), status_code=200)
        return await _a2a_handle_message_stream(body.get("params", {}))

    response = await _a2a_process(body, request)
    if response is None:
        return JSONResponse(content="", status_code=204)
    return JSONResponse(content=response, status_code=200)


async def _a2a_process(body: Dict[str, Any], request: Request):
    if body.get("jsonrpc") != "2.0":
        return _a2a_error(body.get("id"), -32600, "Invalid Request: jsonrpc must be '2.0'")

    method = body.get("method")
    params = body.get("params", {})
    req_id = body.get("id")

    if not method:
        return _a2a_error(req_id, -32600, "method is required")

    logger.info(f"A2A v2 request: method={method}, id={req_id}")

    try:
        if method == "message/send":
            return _a2a_success(req_id, await _a2a_handle_message_send(params))

        if method == "tasks/get":
            task_id = params.get("id")
            if not task_id:
                raise ValueError("Task ID is required")
            task = _a2a_tasks.get(task_id)
            if not task:
                raise ValueError(f"Task not found: {task_id}")
            return _a2a_success(req_id, _a2a_task_response(task))

        if method == "tasks/cancel":
            task_id = params.get("id")
            if not task_id:
                raise ValueError("Task ID is required")
            task = _a2a_tasks.get(task_id)
            if not task:
                raise ValueError(f"Task not found: {task_id}")
            if task["status"] in ("completed", "failed", "canceled"):
                raise ValueError(f"Task already in terminal state: {task['status']}")
            task["status"] = "canceled"
            task["updatedAt"] = _a2a_utc_now()
            return _a2a_success(req_id, _a2a_task_response(task))

        if method == "tasks/list":
            tasks_list = [
                {"id": t["id"], "contextId": t.get("contextId"), "status": {"state": t["status"], "timestamp": t["updatedAt"]}}
                for t in _a2a_tasks.values()
            ]
            return _a2a_success(req_id, {"tasks": tasks_list})

        if method == "tasks/pushNotification/set":
            task_id = params.get("id")
            if not task_id or task_id not in _a2a_tasks:
                raise ValueError("Task not found")
            push_url = params.get("pushNotificationConfig", {}).get("url")
            if not push_url:
                raise ValueError("pushNotificationConfig.url is required")
            _a2a_push_configs[task_id] = {"url": push_url, "token": params.get("pushNotificationConfig", {}).get("token")}
            return _a2a_success(req_id, {"id": task_id, "pushNotificationConfig": _a2a_push_configs[task_id]})

        if method == "tasks/pushNotification/get":
            task_id = params.get("id")
            cfg = _a2a_push_configs.get(task_id)
            if cfg is None:
                raise ValueError(f"No push config for task: {task_id}")
            return _a2a_success(req_id, {"id": task_id, "pushNotificationConfig": cfg})

        if method == "agent/card":
            card = await get_agent_card(request)
            return _a2a_success(req_id, card)

        return _a2a_error(req_id, -32601, f"Method not found: {method}")
    except ValueError as e:
        return _a2a_error(req_id, -32602, f"Invalid params: {e}")
    except Exception as e:
        logger.exception(f"A2A v2 error: {e}")
        return _a2a_error(req_id, -32603, f"Internal error: {e}")


@app.post("/rpc")
async def rpc(req: RPCRequest):
    from datetime import datetime, timezone

    # Log Azure File Share connection details on first RPC request
    if azure_fileshare_enabled and azure_handler:
        logger.info(f"📤 Azure File Share Logging Active:")
        logger.info(f"   Share: {os.getenv('AZURE_FILE_SHARE', 'fs-dev-app-logs')}")
        logger.info(f"   Directory: {os.getenv('AZURE_FILESHARE_DIRECTORY', 'agent-logs')}")
        logger.info(f"   File: {os.getenv('AZURE_FILESHARE_FILENAME', 'super-agent-logs.log')}")
        logger.info(f"   Format: {os.getenv('AZURE_FILESHARE_LOG_FORMAT', 'json')}")
        logger.info(f"   Status: ✅ Connected")

    # Log the method being called for debugging
    logger.debug(f"RPC Method called: {req.method}")
    
    if req.method == "health.check":
        # Fast path for health checks - no concurrency control needed
        return {"jsonrpc": "2.0", "id": req.id, "result": {"status": "ok", "name": SUPER_AGENT_NAME, "version": "1.0.0"}}
    
    if req.method == "a2a.describe":
        card = await get_agent_card()
        return {"jsonrpc": "2.0", "id": req.id, "result": card}
    
    if req.method == "agent.execute":
        # =================================================================
        # HIGH-VOLUME ORCHESTRATION EXECUTION
        # =================================================================
        # Uses concurrency controls for production-grade request handling:
        # - Bounded concurrency (semaphores)
        # - Connection pooling
        # - Rate limiting per agent
        # - Automatic backpressure
        # =================================================================
        from core.governance_enforcer import GovernanceViolation
        params = req.params or {}
        payload = params.get("input", {})
        orchestration_id = str(uuid.uuid4())
        
        # Execute with concurrency controls if high-volume handler is available
        if high_volume_handler:
            try:
                async with high_volume_handler.execute_orchestration(orchestration_id) as ctx:
                    logger.info(f"🎯 Starting orchestration {orchestration_id} with concurrency controls")
                    result = await orch.run(payload)
                    logger.info(f"✅ Orchestration {orchestration_id} completed")
                    # Check if result contains governance violation (from graph_dynamic error handling)
                    if isinstance(result, dict) and result.get("governance_violation"):
                        gov = result["governance_violation"]
                        phase = gov.get("phase", "PRE_EXECUTION")
                        return {
                            "jsonrpc": "2.0",
                            "id": req.id,
                            "error": {
                                "code": -32001,
                                "message": f"Governance violation ({phase.lower().replace('_', '-')}): {gov['policy_name']} - {gov['details']}",
                                "data": {
                                    "orchestration_id": orchestration_id,
                                    "governance_violation": gov,
                                    "error_type": "GovernanceViolation",
                                    "phase": phase
                                }
                            }
                        }
                    return {"jsonrpc": "2.0", "id": req.id, "result": result}
            except Exception as e:
                logger.error(f"❌ Orchestration {orchestration_id} failed: {e}")
                return {
                    "jsonrpc": "2.0", 
                    "id": req.id, 
                    "error": {"code": -32000, "message": str(e), "data": {"orchestration_id": orchestration_id}}
                }
        else:
            # Fallback without concurrency controls
            try:
                result = await orch.run(payload)
                # Check if result contains governance violation
                if isinstance(result, dict) and result.get("governance_violation"):
                    gov = result["governance_violation"]
                    phase = gov.get("phase", "PRE_EXECUTION")
                    return {
                        "jsonrpc": "2.0",
                        "id": req.id,
                        "error": {
                            "code": -32001,
                            "message": f"Governance violation ({phase.lower().replace('_', '-')}): {gov['policy_name']} - {gov['details']}",
                            "data": {
                                "orchestration_id": orchestration_id,
                                "governance_violation": gov,
                                "error_type": "GovernanceViolation",
                                "phase": phase
                            }
                        }
                    }
                return {"jsonrpc": "2.0", "id": req.id, "result": result}
            except Exception as e:
                logger.error(f"❌ Orchestration {orchestration_id} failed (no concurrency handler): {e}")
                return {
                    "jsonrpc": "2.0",
                    "id": req.id,
                    "error": {"code": -32000, "message": str(e), "data": {"orchestration_id": orchestration_id}}
                }
    
    # Common A2A inspector methods
    if req.method == "ping":
        return {"jsonrpc": "2.0", "id": req.id, "result": {"status": "pong", "timestamp": datetime.now(timezone.utc).isoformat() + "Z"}}
    
    if req.method == "agent.info":
        return {"jsonrpc": "2.0", "id": req.id, "result": {
            "id": SUPER_AGENT_NAME,
            "name": SUPER_AGENT_NAME,
            "version": "1.0.0",
            "status": "online",
            "capabilities": ["orchestration", "handoff", "a2a-jsonrpc"]
        }}
    
    if req.method == "agent.capabilities":
        return {"jsonrpc": "2.0", "id": req.id, "result": {
            "orchestration": True,
            "handoff": True,
            "a2a-jsonrpc": True,
            "multi-agent": True,
            "langgraph": True
        }}
    
    if req.method == "agent.status":
        return {"jsonrpc": "2.0", "id": req.id, "result": {
            "status": "online",
            "health": "ok",
            "uptime": "active",
            "ready": True
        }}
    
    # Message handling methods - multiple variations
    if req.method in ["message.send", "agent.message", "send", "message", "chat", "converse"]:
        params = req.params or {}
        message_content = params.get("message", params.get("content", params.get("text", params.get("input", params))))
        
        # Format response according to A2A inspector SendMessageResponse schema
        message_id = str(uuid.uuid4())
        task_id = str(uuid.uuid4())
        context_id = str(uuid.uuid4())
        
        try:
            # Try orchestrator first, fallback to simple response
            if isinstance(message_content, str):
                orchestrator_input = {"message": message_content}
            elif isinstance(message_content, dict):
                orchestrator_input = message_content
            else:
                orchestrator_input = {"input": str(message_content)}
                
            result = await orch.run(orchestrator_input)
            
            # Check for governance violation in orchestration result
            if isinstance(result, dict) and result.get("governance_violation"):
                gov = result["governance_violation"]
                phase = gov.get("phase", "PRE_EXECUTION").lower().replace("_", "-")
                response_content = (
                    f"⚠️ Request blocked by governance policy ({phase}).\n\n"
                    f"Policy: {gov['policy_name']}\n"
                    f"Type: {gov['violation_type']}\n"
                    f"Action: {gov['action']}\n"
                    f"Details: {gov['details']}\n\n"
                    f"Please remove sensitive/restricted content and try again."
                )
                return {"jsonrpc": "2.0", "id": req.id, "result": {
                    "id": task_id,
                    "contextId": context_id,
                    "status": {
                        "state": "failed",
                        "progress": 0,
                        "message": {
                            "messageId": str(uuid.uuid4()),
                            "role": "agent",
                            "parts": [{"kind": "text", "text": response_content}]
                        }
                    },
                    "messageId": message_id,
                    "role": "agent",
                    "parts": [{"kind": "text", "text": response_content}],
                    "governance_violation": gov
                }}
            elif isinstance(result, dict) and result.get("error"):
                response_content = f"⚠️ {result['error']}"
            else:
                response_content = str(result.get("output", result)) if isinstance(result, dict) else str(result)
        except Exception as e:
            # Fallback to simple response if orchestrator fails
            print(f"[WARN] Orchestrator failed, using fallback: {str(e)}")
            response_content = f"Super agent received: {message_content}. Orchestrator temporarily unavailable, but message processed."
        
        return {"jsonrpc": "2.0", "id": req.id, "result": {
            "id": task_id,
            "contextId": context_id,
            "status": {
                "state": "completed",
                "progress": 100,
                "message": {
                    "messageId": str(uuid.uuid4()),
                    "role": "agent",
                    "parts": [
                        {
                            "kind": "text",
                            "text": "Super agent processing completed"
                        }
                    ]
                }
            },
            "messageId": message_id,
            "role": "agent",
            "parts": [
                {
                    "kind": "text",
                    "text": response_content
                }
            ]
        }}
    
    # Additional A2A inspector methods
    if req.method == "system.listMethods":
        return {"jsonrpc": "2.0", "id": req.id, "result": [
            "health.check", "a2a.describe", "agent.execute", "ping", "agent.info", 
            "agent.capabilities", "agent.status", "message.send", "agent.message",
            "send", "message", "chat", "converse", "system.listMethods", "system.describe"
        ]}
    
    if req.method == "system.describe":
        return {"jsonrpc": "2.0", "id": req.id, "result": {
            "name": SUPER_AGENT_NAME,
            "version": "1.0.0",
            "description": "LangGraph super-agent orchestrating sub-agents via A2A JSON-RPC",
            "methods": [
                "health.check", "a2a.describe", "agent.execute", "ping", "agent.info",
                "agent.capabilities", "agent.status", "message.send", "agent.message"
            ]
        }}
    
    # Enhanced RCA methods - MUST BE BEFORE GENERIC FALLBACK
    if req.method == "rca.analyze":
        if not HAS_ENHANCED_ORCHESTRATOR:
            return {"jsonrpc": "2.0", "id": req.id, "error": {"code": -32601, "message": "Enhanced RCA orchestrator not available (requires 'shared' module)"}}
        params = req.params or {}
        time_window = params.get("time_window", "10m")
        result = await enhanced_orchestrator.run_periodic_analysis(time_window)
        return {"jsonrpc": "2.0", "id": req.id, "result": result}
    
    if req.method == "incidents.list":
        if not HAS_ENHANCED_ORCHESTRATOR:
            return {"jsonrpc": "2.0", "id": req.id, "error": {"code": -32601, "message": "Enhanced RCA orchestrator not available (requires 'shared' module)"}}
        dashboard = await enhanced_orchestrator.get_incident_dashboard()
        return {"jsonrpc": "2.0", "id": req.id, "result": dashboard}
    
    if req.method == "incidents.resolve":
        if not HAS_ENHANCED_ORCHESTRATOR:
            return {"jsonrpc": "2.0", "id": req.id, "error": {"code": -32601, "message": "Enhanced RCA orchestrator not available (requires 'shared' module)"}}
        params = req.params or {}
        incident_id = params.get("incident_id")
        resolution_notes = params.get("notes", "")
        if incident_id:
            await enhanced_orchestrator.incident_manager.resolve_incident(incident_id, resolution_notes)
            return {"jsonrpc": "2.0", "id": req.id, "result": {"status": "resolved", "incident_id": incident_id}}
        else:
            return {"jsonrpc": "2.0", "id": req.id, "error": {"code": -32602, "message": "incident_id parameter required"}}
    
    # Generic fallback for any unrecognized method - try to process as message
    if req.method not in ["health.check", "a2a.describe", "agent.execute", "ping", "agent.info", "agent.capabilities", "agent.status"]:
        print(f"[INFO] Attempting to process unknown method '{req.method}' as message")
        params = req.params or {}
        
        # Try to extract message content from various possible parameter structures
        message_content = None
        if isinstance(params, dict):
            message_content = params.get("message", params.get("content", params.get("text", params.get("input", params))))
        elif isinstance(params, str):
            message_content = params
        elif isinstance(params, list) and len(params) > 0:
            message_content = params[0]
        
        if message_content:
            # Format response according to A2A inspector SendMessageResponse schema
            message_id = str(uuid.uuid4())
            task_id = str(uuid.uuid4())
            context_id = str(uuid.uuid4())
            
            try:
                # Try orchestrator first, fallback to simple response
                if isinstance(message_content, str):
                    orchestrator_input = {"message": message_content, "method": req.method}
                elif isinstance(message_content, dict):
                    orchestrator_input = {**message_content, "method": req.method}
                else:
                    orchestrator_input = {"input": str(message_content), "method": req.method}
                    
                result = await orch.run(orchestrator_input)
                response_content = str(result.get("output", result)) if isinstance(result, dict) else str(result)
            except Exception as e:
                # Fallback to simple response if orchestrator fails
                print(f"[WARN] Orchestrator failed for method '{req.method}', using fallback: {str(e)}")
                response_content = f"Super agent processed method '{req.method}' with content: {message_content}. Orchestrator temporarily unavailable."
            
            return {"jsonrpc": "2.0", "id": req.id, "result": {
                "id": task_id,
                "contextId": context_id,
                "status": {
                    "state": "completed",
                    "progress": 100,
                    "message": {
                        "messageId": str(uuid.uuid4()),
                        "role": "agent",
                        "parts": [
                            {
                                "kind": "text",
                                "text": f"Processed method '{req.method}' as super agent message"
                            }
                        ]
                    }
                },
                "messageId": message_id,
                "role": "agent",
                "parts": [
                    {
                        "kind": "text",
                        "text": response_content
                    }
                ]
            }}
    
    # Log unknown methods for debugging
    print(f"[ERROR] Unknown method: {req.method} with params: {req.params}")
    return {"jsonrpc": "2.0", "id": req.id, "error": {"code": -32601, "message": f"Method '{req.method}' not found"}}


# =============================================================================
# CONVERSATION CHAT ENDPOINT
# =============================================================================

from chat import (
    websocket_chat_handler,
    process_user_message,
    add_user_message,
    get_chat_session,
    initialize_session
)

@app.websocket("/ws/conversation-chat")
async def websocket_chat_endpoint(websocket: WebSocket):
    """
    🌐 WebSocket Endpoint for Conversational Travel Booking Assistant
    
    ARCHITECTURE OVERVIEW:
    ═════════════════════════════════════════════════════════════════════════════
    
    This endpoint implements the Facade pattern with Pydantic validation, acting as
    the single entry point for all WebSocket-based conversational interactions.
    
    ┌─────────────────────────────────────────────────────────────────────────┐
    │                     WebSocket Connection Lifecycle                       │
    ├─────────────────────────────────────────────────────────────────────────┤
    │                                                                           │
    │  CLIENT CONNECTS via ws://host:5001/ws/conversation-chat                │
    │          │                                                               │
    │          ▼                                                               │
    │  ┌──────────────────────────────────────────────────────────┐           │
    │  │ 1. ACCEPT CONNECTION                                     │           │
    │  │    - Accept WebSocket upgrade from FastAPI              │           │
    │  │    - Validate connection (CORS already handled)         │           │
    │  │    - Client is now ready for bidirectional comm         │           │
    │  └──────────────────────────────────────────────────────────┘           │
    │          │                                                               │
    │          ▼                                                               │
    │  ┌──────────────────────────────────────────────────────────┐           │
    │  │ 2. GENERATE SESSION ID                                   │           │
    │  │    - Create UUID for this conversation session          │           │
    │  │    - Format: xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx      │           │
    │  │    - Used as Redis key for persistence                 │           │
    │  │    - Unique per connection, survives disconnects       │           │
    │  └──────────────────────────────────────────────────────────┘           │
    │          │                                                               │
    │          ▼                                                               │
    │  ┌──────────────────────────────────────────────────────────┐           │
    │  │ 3. INITIALIZE SESSION STATE                              │           │
    │  │    - Create SessionState Pydantic model                 │           │
    │  │    - Persist to Redis with full validation              │           │
    │  │    - Prepare conversation history list                 │           │
    │  └──────────────────────────────────────────────────────────┘           │
    │          │                                                               │
    │          ▼                                                               │
    │  ┌──────────────────────────────────────────────────────────┐           │
    │  │ 4. DELEGATE TO HANDLER (websocket_chat_handler)         │           │
    │  │    - Pass all required dependencies to handler          │           │
    │  │    - Handler manages conversation loop                 │           │
    │  │    - All messages validated with Pydantic              │           │
    │  │    - Handler sends/receives typed messages             │           │
    │  └──────────────────────────────────────────────────────────┘           │
    │          │                                                               │
    │          ▼                                                               │
    │  CONVERSATION FLOW (handled by chat.websocket_chat_handler)            │
    │  - Send welcome message (ChatResponse model)                          │
    │  - Loop: receive (WebSocketMessageIn) → validate → process            │
    │  - Send response (ChatResponse model)                                 │
    │  - Cleanup session on disconnect                                      │
    │                                                                           │
    │  DISCONNECT (automatic or client-initiated)                            │
    │  - Handler cleans up Redis session                                     │
    │  - WebSocket closes gracefully (code 1000)                            │
    │  - Connection resources freed                                          │
    │                                                                           │
    └─────────────────────────────────────────────────────────────────────────┘
    
    DESIGN PATTERNS USED:
    ═════════════════════════════════════════════════════════════════════════════
    
    1. FACADE PATTERN
       - Simplifies complex WebSocket lifecycle for clients
       - Single entry point for all conversational interactions
       - Abstracts handler complexity and dependency injection
       - Pydantic models enforce strict validation at boundaries
       
    2. FACTORY PATTERN
       - Endpoint creates session IDs and initial SessionState (factory)
       - SessionState is immutable (validated by Pydantic)
       - Each connection gets unique, validated state
       
    3. ADAPTER PATTERN
       - Adapts FastAPI WebSocket protocol to typed message structure
       - Converts HTTP upgrade to persistent WebSocket
       - Bridges connection-oriented client with session-oriented storage
       
    4. VALIDATION PATTERN
       - All incoming/outgoing messages validated with Pydantic
       - Type safety across the entire message flow
       - Automatic OpenAPI schema generation from models
    
    PYDANTIC MODELS USED:
    ═════════════════════════════════════════════════════════════════════════════
    
    InputModels:
    ─────────────────────────────────────────────────────────────────────────
    • WebSocketMessageIn
      └─ Validates all incoming WebSocket messages
      └─ Fields: message (str), type (str), timestamp (int|None)
      └─ Constraints: message 1-10000 chars, type pattern matching
    
    StorageModels:
    ─────────────────────────────────────────────────────────────────────────
    • SessionState
      └─ Validates and persists session data to Redis
      └─ Fields: session_id, origin, destination, dates, proceed flag
      └─ Constraints: dates/enums/integers with bounds
    
    • SessionData
      └─ Complete session including history
      └─ Contains SessionState + List[MessageHistory]
      └─ Persisted in Redis as JSON
    
    • MessageHistory
      └─ Individual messages in conversation
      └─ Fields: role, content, timestamp, message_id
      └─ Immutable once created (audit trail)
    
    OutputModels:
    ─────────────────────────────────────────────────────────────────────────
    • ChatResponse (Pydantic BaseModel)
      └─ Structured response for successful operations
      └─ Fields: type, role, message, session_id, final, timestamp
      └─ Validation: type pattern, role pattern, message length
    
    • ErrorResponse (Pydantic BaseModel)
      └─ Structured error responses
      └─ Fields: type, message, error_code, details, timestamp
      └─ Validation: error_code pattern matching
    
    OrchestrationModels:
    ─────────────────────────────────────────────────────────────────────────
    • OrchestrationRequest
      └─ LLM orchestration input
      └─ Contains session_id, user_message, history, state
    
    • OrchestrationResponse
      └─ LLM orchestration output
      └─ Contains response, state_update, proceed flag, action
    
    VALIDATION STRATEGY:
    ═════════════════════════════════════════════════════════════════════════════
    
    1. Incoming Messages
       ├─ Received from client as JSON
       ├─ Parsed with WebSocketMessageIn validator
       ├─ Fields validated: length, type, format
       ├─ Invalid messages rejected with error response
       └─ Only validated messages proceed to handler
    
    2. Session State
       ├─ Created with SessionState model
       ├─ Persisted to Redis as JSON
       ├─ Retrieved and re-validated before use
       ├─ Type-safe state updates (immutable fields)
       └─ Timestamps auto-injected by Pydantic defaults
    
    3. Message History
       ├─ Each message is MessageHistory model
       ├─ Role validated as user|assistant
       ├─ Timestamps auto-generated (ISO 8601)
       ├─ Message IDs auto-generated (UUIDs)
       └─ Conversation history is audit trail
    
    4. Outgoing Messages
       ├─ Created with ChatResponse or ErrorResponse
       ├─ All fields validated before sending
       ├─ Type and role patterns enforced
       ├─ Message length capped at 50000 chars
       └─ Timestamp auto-added for tracing
    
    PARAMETERS:
    ═════════════════════════════════════════════════════════════════════════════
    
    websocket : WebSocket
        FastAPI WebSocket instance from the client connection
        - Already validated at HTTP upgrade layer
        - Ready for accept() call immediately
        - Contains raw socket data if needed
    
    DEPENDENCIES INJECTED TO HANDLER:
    ═════════════════════════════════════════════════════════════════════════════
    
    template_env : jinja2.Environment
        - Jinja2 environment with conversational_orchestration.j2 template
        - Contains single source of truth for all prompts
        - Config embedded in template (no external files)
        - Temperature, tokens, model, system prompts all here
        - Used by handler for LLM prompt rendering
    
    openai_client : openai.AsyncOpenAI
        - OpenAI API client for GPT-4O calls
        - Async-capable for non-blocking API calls
        - Configured with API key from OPENAI_API_KEY env var
        - 30-second timeout on API calls
        - Temperature 0.2 (deterministic for travel booking)
    
    rpc : Callable[[RPCRequest], Awaitable[RPCResponse]]
        - The /rpc endpoint function for backend calls
        - Executes JSON-RPC requests (agent.execute method)
        - Typed with RPCRequest and RPCResponse models
        - Passes booking data to orchestration agents
        - Returns structured results in RPCResponse model
    
    OPERATIONAL BEHAVIOR:
    ═════════════════════════════════════════════════════════════════════════════
    
    1. VALIDATION AT INGRESS
       ├─ WebSocket message received as JSON string
       ├─ Parse JSON to dict
       ├─ Validate with WebSocketMessageIn model
       │  ├─ If validation fails: respond with ErrorResponse("Invalid format")
       │  └─ If valid: proceed with validated message
       ├─ Update message history with MessageHistory model
       └─ All history entries are immutable
    
    2. SESSION STATE MANAGEMENT
       ├─ Initialize: SessionState(session_id=uuid, ...)
       ├─ Persist: Save to Redis as JSON (Pydantic.model_dump_json)
       ├─ Retrieve: Load from Redis, validate with SessionState model
       ├─ Update: Create new SessionState instance (immutable pattern)
       └─ Cleanup: Delete SessionData from Redis on disconnect
    
    3. RESPONSE GENERATION
       ├─ Create ChatResponse with all required fields
       ├─ Pydantic validates type, role, message length
       ├─ Add timestamp auto-generated by Pydantic
       ├─ SerializeJSON with model.model_dump()
       └─ Send to client
    
    4. ERROR HANDLING
       ├─ Catch validation errors from any Pydantic model
       ├─ Create ErrorResponse(message="...", error_code="VALIDATION_ERROR")
       ├─ Include details field with specific validation errors
       ├─ Send to client with error_code for handling
       └─ Log full validation traceback
    
    5. RESOURCE LIFECYCLE
       ├─ SessionState (Redis)
       │  ├─ Created: When handler initializes
       │  ├─ Structure: SessionData with SessionState + history[]
       │  ├─ Persisted: Across client disconnects
       │  └─ Cleaned: After 30 minutes inactivity or explicit cleanup
       │
       ├─ WebSocket Connection
       │  ├─ Created: At HTTP upgrade (before endpoint)
       │  ├─ Accepted: By handler.accept()
       │  ├─ Active: During conversation loop
       │  └─ Closed: When client disconnects or handler exits
       │
       └─ Memory Context
          ├─ Endpoint scope: Just this function (minimal)
          ├─ Handler scope: Entire conversation (session_id, state, history)
          └─ Redis scope: Persistent (survives server restart)
    
    EXAMPLE CONVERSATION FLOW:
    ═════════════════════════════════════════════════════════════════════════════
    
    1. CLIENT CONNECTS & ENDPOINT RECEIVES
       └─ Browser: ws = WebSocket('ws://localhost:5001/ws/conversation-chat')
       └─ FastAPI accepts HTTP upgrade
       └─ websocket_chat_endpoint() called with WebSocket instance
    
    2. ENDPOINT INITIALIZES SESSION
       └─ session_id = str(uuid.uuid4())
       └─ state = SessionState(session_id=..., origin=None, destination=None, ...)
       └─ session_data = SessionData(session_id=..., state=state, history=[])
       └─ Redis.set(session_id, session_data.model_dump_json())
    
    3. HANDLER SENDS WELCOME MESSAGE
       └─ response = ChatResponse(
              type="message",
              role="assistant",
              message="Hi! Where would you like to go?",
              session_id=session_id
           )
       └─ websocket.send_json(response.model_dump())
    
    4. CLIENT SENDS MESSAGE
       └─ Browser: ws.send(JSON.stringify({message: "NYC to LAX", type: "message"}))
    
    5. HANDLER VALIDATES & PROCESSES
       └─ msg = WebSocketMessageIn.model_validate(json_data)
       └─ history = MessageHistory(role="user", content=msg.message)
       └─ Orchestrate with LLM
       └─ Response = ChatResponse(...)
       └─ websocket.send_json(response.model_dump())
    
    6. LOOP CONTINUES
       └─ Messages validated with WebSocketMessageIn
       └─ Responses built with ChatResponse
       └─ History tracked with MessageHistory
       └─ Until: proceed=True or user disconnect
    
    BUSINESS RULES:
    ═════════════════════════════════════════════════════════════════════════════
    
    ✓ STRICT VALIDATION AT BOUNDARIES
      - All client inputs validated with WebSocketMessageIn
      - All responses validated with ChatResponse/ErrorResponse
      - Invalid messages result in 400-style error (not accepted silently)
      - Pydantic provides clear error messages for client
    
    ✓ TYPED MESSAGE FLOW
      - User inputs: WebSocketMessageIn model
      - Session state: SessionState model
      - History entries: MessageHistory model
      - Assistant responses: ChatResponse model
      - Errors: ErrorResponse model
      - Type safety throughout entire flow
    
    ✓ IMMUTABLE SESSION HISTORY
      - MessageHistory items immutable after creation
      - UUID message_id for tracking
      - ISO 8601 timestamps for ordering
      - Audit trail of entire conversation
    
    ✓ ENFORCED STATE MANAGEMENT
      - SessionState defines all valid fields
      - Pydantic prevents arbitrary field addition
      - Type validation on all state updates
      - Default values for optional fields
    
    PERFORMANCE CHARACTERISTICS:
    ═════════════════════════════════════════════════════════════════════════════
    
    Time Complexity:
    - WebSocketMessageIn validation: O(1) - string length check
    - SessionState validation: O(1) - field type checks
    - MessageHistory creation: O(1) - UUID generation
    - ChatResponse validation: O(n) - where n = message length
    
    Space Complexity:
    - Per validated message: O(n) - where n = message length
    - Per SessionState: O(1) - fixed field count
    - Per MessageHistory: O(n) - where n = message length
    - Per SessionData in Redis: O(m*n) - m messages, n avg length
    
    Validation Performance:
    - Pydantic validation: ~1ms per message on modern hardware
    - JSON serialization: ~0.5ms per message
    - Zero-copy for valid inputs (Pydantic optimizes)
    - Early rejection of invalid messages (fail-fast)
    
    Memory Usage:
    - WebSocketMessageIn model: ~100 bytes
    - SessionState model: ~500 bytes
    - MessageHistory model: ~200 + message size
    - ChatResponse model: ~300 + message size
    
    MONITORING & DEBUGGING:
    ═════════════════════════════════════════════════════════════════════════════
    
    Validation Errors to Log:
    ├─ WebSocketMessageIn validation failures
    │  └─ Invalid message format, type pattern mismatch, length exceeded
    ├─ SessionState parsing errors
    │  └─ Type mismatch, invalid enum, constraint violation
    ├─ MessageHistory creation issues
    │  └─ Role validation, content validation
    └─ Response validation failures
       └─ Message length, type/role pattern mismatch
    
    Metrics to Track:
    ├─ Validation success rate (should be >99%)
    ├─ Average validation latency (should be <5ms)
    ├─ Invalid message rate by error type
    ├─ Session state transitions
    ├─ Message history size trends
    └─ Error response rate by error code
    
    Production Considerations:
    ═════════════════════════════════════════════════════════════════════════════
    
    ✓ Type Safety
      - Pydantic models catch bugs at message boundaries
      - Schema validation prevents schema drift
      - OpenAPI docs auto-generated from models
      - IDE support with type hints
    
    ✓ Error Handling
      - Failed validation returns ErrorResponse with error_code
      - Client can handle specific error types
      - Detailed error messages for debugging
      - Validation errors logged with field paths
    
    ✓ Extensibility
      - Add new fields to SessionState easily
      - Pydantic handles migrations gracefully
      - Default values for new optional fields
      - Old clients still work with graceful degradation
    
    ✓ Testing
      - Models can be unit tested independently
      - Pydantic provides test fixtures
      - Validation can be tested without WebSocket
      - Mock models for handler testing
    
    Returns:
    ════════════════════════════════════════════════════════════════════════════
    None (async function that manages WebSocket lifetime)
    - Endpoint runs until WebSocket closes
    - Handler manages response sending (typed with ChatResponse)
    - No explicit return value
    
    Raises:
    ════════════════════════════════════════════════════════════════════════════
    Exceptions are caught by handler, not propagated (with Pydantic validation):
    - ValidationError: Caught, logged, ErrorResponse sent to client
    - ConnectionClosedError: Handled by handler cleanup
    - JSONDecodeError: Converted to ValidationError
    - OpenAI API errors: Logged, ErrorResponse sent with error_code
    - Redis errors: Logged, in-memory fallback used
    
    Side Effects:
    ════════════════════════════════════════════════════════════════════════════
    
    1. Redis Session Creation
       └─ Handler creates: SessionData(...)
       └─ Serialize with model_dump_json()
       └─ redis.set(session_id, json_str, ex=1800)
       └─ Expires in 30 minutes (configurable)
       └─ Deleted on normal cleanup
    
    2. Logging
       └─ All messages logged to phtn_logger
       └─ Validation errors logged with field paths
       └─ Errors logged with traceback
       └─ Azure File Share logging if configured
    
    3. OpenAI API Calls
       └─ Each message triggers LLM call
       └─ Tokens billed to OPENAI_API_KEY account
       └─ Costs ~0.01-0.05 per message on GPT-4O
    
    4. RPC Execution
       └─ When booking is ready, RPC call made to backend
       └─ Request sent as RPCRequest model (validated)
       └─ Response received as RPCResponse model (validated)
       └─ Creates actual travel booking (non-reversible)
       └─ Logged for audit trail
    
    Integration Points:
    ════════════════════════════════════════════════════════════════════════════
    
    ├─ FastAPI WebSocket Router
    │  └─ /ws/conversation-chat receives HTTP upgrade
    │
    ├─ chat.websocket_chat_handler()
    │  └─ Manages entire conversation lifecycle
    │  └─ Sends/receives messages (WebSocketMessageIn, ChatResponse)
    │  └─ Handles session persistence (SessionData, SessionState)
    │  └─ Validates all messages with Pydantic models
    │
    ├─ Redis State Store
    │  └─ Stores SessionData (Pydantic model)
    │  └─ Serializes with model_dump_json()
    │  └─ Deserializes with SessionData.model_validate_json()
    │  └─ Cleans up on exit
    │
    ├─ Jinja2 Template Engine
    │  └─ Renders conversational_orchestration.j2
    │  └─ Provides system prompts and config
    │
    ├─ OpenAI API
    │  └─ GPT-4O: Decision making engine
    │  └─ Receives OrchestrationRequest model
    │  └─ Returns OrchestrationResponse model
    │
    └─ JSON-RPC Endpoint (/rpc)
       └─ agent.execute: Booking execution
       └─ Accepts RPCRequest (Pydantic model)
       └─ Returns RPCResponse (Pydantic model)
    """
    import time
    from datetime import datetime, timezone
    from chat import SessionState, SessionData, MessageHistory, ChatResponse, ErrorResponse, WebSocketMessageIn
    
    # =========================================================================
    # OPTIMIZATION 1: Connection Tracking & Logging
    # =========================================================================
    # Track connection at application level for monitoring & debugging
    connection_start_time = time.time()
    session_id = str(uuid.uuid4())
    
    logger.info(
        f"🌐 WebSocket connection established | "
        f"session_id={session_id} | "
        f"timestamp={datetime.now(timezone.utc).isoformat()}Z | "
        f"client_ip={websocket.client.host if websocket.client else 'unknown'}"
    )
    
    try:
        # =====================================================================
        # OPTIMIZATION 2: Pre-flight Validation
        # =====================================================================
        # Validate that all required dependencies are available before
        # delegating to handler (fail fast pattern)
        # =====================================================================
        
        if not template_env:
            logger.error(f"❌ Template environment not initialized for {session_id}")
            # Cannot accept connection without template
            await websocket.close(code=1011, reason="Server configuration error")
            return
        
        if not openai_client:
            logger.error(f"❌ OpenAI client not initialized for {session_id}")
            # Cannot accept connection without LLM capability
            await websocket.close(code=1011, reason="LLM service unavailable")
            return
        
        if not rpc or not callable(rpc):
            logger.error(f"❌ RPC handler not available for {session_id}")
            # RPC needed for booking execution
            await websocket.close(code=1011, reason="Backend service unavailable")
            return
        
        # =====================================================================
        # OPTIMIZATION 3: Initialize Validated Session State
        # =====================================================================
        # Create SessionState with Pydantic validation
        # =====================================================================
        
        try:
            # Create initial session state with Pydantic validation
            initial_state = SessionState(
                session_id=session_id,
                user_id=None,
                origin=None,
                destination=None,
                departure_date=None,
                return_date=None,
                passengers=1,
                cabin_class="economy",
                proceed=False,
                metadata={
                    "client_ip": websocket.client.host if websocket.client else "unknown",
                    "client_port": websocket.client.port if websocket.client else None,
                    "endpoint": "/ws/conversation-chat"
                }
            )
            
            # Create complete session data with validated models
            session_data = SessionData(
                session_id=session_id,
                state=initial_state,
                history=[],
                metadata={"accepted_at": datetime.now(timezone.utc).isoformat() + "Z"}
            )
            
            logger.info(
                f"✅ Session initialized | "
                f"session_id={session_id} | "
                f"state_valid=True"
            )
            
        except Exception as state_error:
            logger.error(
                f"❌ Failed to initialize session state | "
                f"session_id={session_id} | "
                f"error={str(state_error)}"
            )
            await websocket.close(code=1011, reason="Session initialization failed")
            return
        
        # =====================================================================
        # OPTIMIZATION 4: Dependency Injection with Instrumentation
        # =====================================================================
        # Pass all dependencies to handler with metadata for better tracing
        # =====================================================================
        
        await websocket_chat_handler(
            websocket=websocket,
            session_id=session_id,
            template_env=template_env,
            openai_client=openai_client,
            rpc=rpc
        )
        
    except Exception as e:
        # =====================================================================
        # OPTIMIZATION 5: Graceful Error Handling at Endpoint
        # =====================================================================
        # Catch any unexpected errors and ensure clean connection closure
        # =====================================================================
        
        connection_duration = time.time() - connection_start_time
        logger.error(
            f"❌ WebSocket handler error | "
            f"session_id={session_id} | "
            f"duration={connection_duration:.2f}s | "
            f"error={str(e)}",
            exc_info=True
        )
        
        try:
            # Attempt to close connection gracefully if still open
            if websocket.client_state.value < 2:  # Not already closed
                # Send error response using ChatResponse model
                error_response = ErrorResponse(
                    type="error",
                    message="An unexpected error occurred. Please try again.",
                    error_code="HANDLER_ERROR"
                )
                try:
                    await websocket.send_json(error_response.model_dump())
                except:
                    pass  # Connection might be closed
                
                # Close connection with error code
                await websocket.close(
                    code=1011,
                    reason=f"Handler error: {str(e)[:50]}"
                )
        except Exception as close_error:
            logger.warning(
                f"⚠️ Could not close WebSocket gracefully | "
                f"session_id={session_id} | "
                f"close_error={str(close_error)}"
            )
        
        # Log final session metrics
        logger.info(
            f"🔴 WebSocket session ended | "
            f"session_id={session_id} | "
            f"total_duration={connection_duration:.2f}s | "
            f"status=error"
        )
        
        return
    
    # =========================================================================
    # OPTIMIZATION 6: Post-Connection Metrics Logging
    # =========================================================================
    # Log completion metrics after handler finishes
    # =========================================================================
    
    connection_duration = time.time() - connection_start_time
    logger.info(
        f"🟢 WebSocket session completed | "
        f"session_id={session_id} | "
        f"total_duration={connection_duration:.2f}s | "
        f"status=closed"
    )

# =============================================================================
# Run the application directly
# =============================================================================
# This allows running the app with: python app.py
# It will start on port 8080 by default
# =============================================================================
if __name__ == "__main__":
    import uvicorn
    
    # Get port from environment or default to 8080
    port = int(os.getenv("PORT", 5001))
    host = os.getenv("HOST", "0.0.0.0")
    
    print("=" * 60)
    print("🚀 Starting PHTN.AI Super-Agent Framework")
    print(f"📍 Server will be available at: http://{host}:{port}")
    print(f"🔗 API Documentation: http://{host}:{port}/docs")
    print(f"💚 Health Check: http://{host}:{port}/health/ready")
    print("=" * 60)
    print()
    
    # Start uvicorn with performance optimizations
    uvicorn.run(
        "app:app",
        host=host,
        port=port,
        loop="uvloop",
        http="httptools",
        log_level="info",
        access_log=True
    )
