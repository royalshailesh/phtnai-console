"""
PHTN.AI Super-Agent Configuration

BACKWARD COMPATIBILITY MODULE
=============================
This file re-exports from src/config/settings.py for backward compatibility.
New code should import from src.config instead.

CONFIGURATION PHILOSOPHY:
========================
PHTN-SCHEMA.json is the SINGLE SOURCE OF TRUTH for all orchestration configuration.

Environment variables (.env files) should ONLY contain:
1. SECRETS - API keys, passwords, tokens (NEVER in schema for security)
2. ENVIRONMENT-SPECIFIC OVERRIDES - Values that differ between dev/stg/prod
3. INFRASTRUCTURE ENDPOINTS - OTEL endpoints (may vary by environment)
"""

# Re-export everything from the new location for backward compatibility
import os
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional

logger = logging.getLogger(__name__)

# =============================================================================
# Schema Detection
# =============================================================================

def _schema_exists() -> bool:
    """Check if PHTN-SCHEMA.json exists"""
    # config.py lives in src/, .phtnai is at framework/ level
    schema_path = Path(__file__).parent.parent / ".phtnai" / "PHTN-SCHEMA.json"
    return schema_path.exists()


def _load_schema_config():
    """Load configuration from schema if available"""
    try:
        from core.schema_config import get_config
        return get_config()
    except Exception as e:
        logger.warning(f"Failed to load schema config: {e}. Using legacy config.")
        return None


# =============================================================================
# Configuration Loading
# =============================================================================

# Try to load schema-driven configuration
_schema_config = None
if _schema_exists():
    _schema_config = _load_schema_config()

# =============================================================================
# Service Configuration (Runtime)
# =============================================================================

if _schema_config:
    SUPER_AGENT_NAME = _schema_config.super_agent_name
    SERVICE_PORT = _schema_config.service_port
    ENVIRONMENT = _schema_config.environment
else:
    # Legacy fallback
    SUPER_AGENT_NAME = os.getenv("SUPER_AGENT_NAME", "rca_super_agent")
    SERVICE_PORT = int(os.getenv("PORT", 5001))
    ENVIRONMENT = os.getenv("ENVIRONMENT", "development")

# =============================================================================
# Sub-Agent Configuration (Runtime)
# =============================================================================

if _schema_config:
    # Build SUB_AGENTS from schema configuration
    SUB_AGENTS = [
        {
            "name": agent.name,
            "url": agent.url,
            "id": agent.id,
            "path": agent.path,
            "timeout": agent.timeout,
            "api_key_env_var": agent.api_key_env_var,
            "api_key_header": agent.api_key_header
        }
        for agent in _schema_config.sub_agents
    ]
else:
    # Legacy fallback
    SUB_AGENTS = [
        {"name": "trace_analysis_agent", "url": os.getenv("TRACE_ANALYSIS_URL", "http://localhost:7001")},
        {"name": "log_analysis_agent", "url": os.getenv("LOG_ANALYSIS_URL", "http://localhost:7002")},
        {"name": "metrics_collection_agent", "url": os.getenv("METRICS_COLLECTION_URL", "http://localhost:7003")},
        {"name": "historical_incident_agent", "url": os.getenv("HISTORICAL_INCIDENT_URL", "http://localhost:7004")},
    ]

# Notification agent (legacy, kept for backward compatibility)
NOTIFICATION_AGENT = {"name": "notification_agent", "url": os.getenv("NOTIFICATION_AGENT_URL", "http://localhost:7005")}

# =============================================================================
# Timeout Configuration (Runtime)
# =============================================================================

if _schema_config:
    SUPER_AGENT_TIMEOUT = _schema_config.super_agent_timeout
    MAX_CONCURRENT_SUB_AGENTS = _schema_config.max_concurrent_sub_agents
else:
    SUPER_AGENT_TIMEOUT = int(os.getenv("SUPER_AGENT_TIMEOUT", 120))
    MAX_CONCURRENT_SUB_AGENTS = int(os.getenv("MAX_CONCURRENT_SUB_AGENTS", 5))

# =============================================================================
# Retry Configuration (Runtime)
# =============================================================================

if _schema_config:
    RETRY_ENABLED = _schema_config.retry.enabled
    RETRY_MAX_RETRIES = _schema_config.retry.max_retries
    RETRY_BACKOFF_STRATEGY = _schema_config.retry.backoff_strategy
    RETRY_INITIAL_DELAY_MS = _schema_config.retry.initial_delay_ms
    RETRY_MAX_DELAY_MS = _schema_config.retry.max_delay_ms
    RETRYABLE_ERRORS = _schema_config.retry.retryable_errors
else:
    RETRY_ENABLED = os.getenv("RETRY_ENABLED", "true").lower() == "true"
    RETRY_MAX_RETRIES = int(os.getenv("RETRY_MAX_RETRIES", 3))
    RETRY_BACKOFF_STRATEGY = os.getenv("RETRY_BACKOFF_STRATEGY", "EXPONENTIAL")
    RETRY_INITIAL_DELAY_MS = int(os.getenv("RETRY_INITIAL_DELAY_MS", 1000))
    RETRY_MAX_DELAY_MS = int(os.getenv("RETRY_MAX_DELAY_MS", 30000))
    RETRYABLE_ERRORS = ["ConnectionError", "TimeoutError"]

# =============================================================================
# Circuit Breaker Configuration (Runtime)
# =============================================================================

if _schema_config:
    CIRCUIT_BREAKER_ENABLED = _schema_config.circuit_breaker.enabled
    CIRCUIT_BREAKER_FAILURE_THRESHOLD = _schema_config.circuit_breaker.failure_threshold
    CIRCUIT_BREAKER_RESET_TIMEOUT_MS = _schema_config.circuit_breaker.reset_timeout_ms
else:
    CIRCUIT_BREAKER_ENABLED = os.getenv("CIRCUIT_BREAKER_ENABLED", "false").lower() == "true"
    CIRCUIT_BREAKER_FAILURE_THRESHOLD = int(os.getenv("CIRCUIT_BREAKER_FAILURE_THRESHOLD", 5))
    CIRCUIT_BREAKER_RESET_TIMEOUT_MS = int(os.getenv("CIRCUIT_BREAKER_RESET_TIMEOUT_MS", 60000))

# =============================================================================
# Logging Configuration (Runtime)
# =============================================================================

if _schema_config:
    # Normalize LOG_LEVEL to uppercase for Python logging module
    # (schema might have lowercase, but Python logging needs uppercase)
    LOG_LEVEL = str(_schema_config.logging.level).upper()
    LOG_STRUCTURED = _schema_config.logging.structured
    LOG_DESTINATION = _schema_config.logging.destination
else:
    # Normalize LOG_LEVEL to uppercase for Python logging module
    # (uvicorn uses lowercase, but we convert here for Python logging)
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
    LOG_STRUCTURED = os.getenv("LOGGING_STRUCTURED", "true").lower() == "true"
    LOG_DESTINATION = os.getenv("LOGGING_DESTINATION", "STDOUT")

# =============================================================================
# Tracing & Monitoring Configuration (Runtime)
# =============================================================================

if _schema_config:
    TRACING_ENABLED = _schema_config.tracing.enabled
    TRACING_PROVIDER = _schema_config.tracing.provider
    TRACING_SAMPLING_RATE = _schema_config.tracing.sampling_rate
    OTEL_EXPORTER_ENDPOINT = _schema_config.tracing.otlp_endpoint
    MONITORING_ENABLED = _schema_config.monitoring_enabled
    METRICS_ENDPOINT = _schema_config.metrics_endpoint
else:
    TRACING_ENABLED = os.getenv("TRACING_ENABLED", "true").lower() == "true"
    TRACING_PROVIDER = os.getenv("TRACING_PROVIDER", "OPENTELEMETRY")
    TRACING_SAMPLING_RATE = float(os.getenv("TRACING_SAMPLING_RATE", 1.0))
    OTEL_EXPORTER_ENDPOINT = os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
    MONITORING_ENABLED = os.getenv("MONITORING_ENABLED", "true").lower() == "true"
    METRICS_ENDPOINT = os.getenv("METRICS_ENDPOINT", "/metrics")

# OTEL Service Name
OTEL_SERVICE_NAME = os.getenv("OTEL_SERVICE_NAME", SUPER_AGENT_NAME)

# =============================================================================
# Health Check Configuration (Runtime)
# =============================================================================

if _schema_config:
    HEALTH_LIVENESS_PATH = _schema_config.health_check.liveness_path
    HEALTH_READINESS_PATH = _schema_config.health_check.readiness_path
    HEALTH_LIVENESS_INITIAL_DELAY = _schema_config.health_check.liveness_initial_delay
    HEALTH_READINESS_INITIAL_DELAY = _schema_config.health_check.readiness_initial_delay
else:
    HEALTH_LIVENESS_PATH = os.getenv("HEALTH_LIVENESS_PATH", "/health/live")
    HEALTH_READINESS_PATH = os.getenv("HEALTH_READINESS_PATH", "/health/ready")
    HEALTH_LIVENESS_INITIAL_DELAY = int(os.getenv("HEALTH_LIVENESS_INITIAL_DELAY", 10))
    HEALTH_READINESS_INITIAL_DELAY = int(os.getenv("HEALTH_READINESS_INITIAL_DELAY", 5))

# =============================================================================
# SSE Health Check Polling Configuration
# =============================================================================
# Enable/disable health check polling in SSE streams (dashboard agent status)
HEALTH_CHECK_POLLING_ENABLED = os.getenv("HEALTH_CHECK_POLLING_ENABLED", "true").lower() == "true"
# Interval in seconds between health check polls (default: 10 seconds)
HEALTH_CHECK_POLLING_INTERVAL = int(os.getenv("HEALTH_CHECK_POLLING_INTERVAL", 10))

# =============================================================================
# Handoff Strategy Configuration (Change-Time)
# =============================================================================

if _schema_config:
    HANDOFF_TYPE = _schema_config.handoff.type
    HANDOFF_MESSAGE_FORMAT = _schema_config.handoff.message_format
    HANDOFF_PROTOCOL = _schema_config.handoff.protocol
    HANDOFF_DATA_FLOW = _schema_config.handoff.data_flow
    CONTEXT_PROPAGATION_ENABLED = _schema_config.handoff.context_propagation_enabled
    PROPAGATE_HEADERS = _schema_config.handoff.propagate_headers
else:
    HANDOFF_TYPE = os.getenv("HANDOFF_TYPE", "DIRECT")
    HANDOFF_MESSAGE_FORMAT = os.getenv("HANDOFF_MESSAGE_FORMAT", "JSON")
    HANDOFF_PROTOCOL = os.getenv("HANDOFF_PROTOCOL", "HTTP")
    HANDOFF_DATA_FLOW = os.getenv("HANDOFF_DATA_FLOW", "ACCUMULATE")
    CONTEXT_PROPAGATION_ENABLED = os.getenv("CONTEXT_PROPAGATION_ENABLED", "true").lower() == "true"
    PROPAGATE_HEADERS = ["X-Request-ID", "X-Trace-ID", "X-Workflow-ID"]

# =============================================================================
# State Management Configuration (Change-Time)
# =============================================================================

if _schema_config:
    STATE_PERSISTENCE_STRATEGY = _schema_config.state_persistence_strategy
    STATE_STORAGE_BACKEND = _schema_config.state_storage_backend
    STATE_RETENTION_DAYS = _schema_config.state_retention_days
else:
    STATE_PERSISTENCE_STRATEGY = os.getenv("STATE_PERSISTENCE_STRATEGY", "NONE")
    STATE_STORAGE_BACKEND = os.getenv("STATE_STORAGE_BACKEND", "MEMORY")
    STATE_RETENTION_DAYS = int(os.getenv("STATE_RETENTION_DAYS", 30))

# =============================================================================
# Organization Context (Design-Time)
# =============================================================================

if _schema_config:
    TENANT_ID = _schema_config.tenant_id
    DOMAIN_ID = _schema_config.domain_id
    TEAM_ID = _schema_config.team_id
else:
    TENANT_ID = os.getenv("TENANT_ID", "")
    DOMAIN_ID = os.getenv("DOMAIN_ID", "")
    TEAM_ID = os.getenv("TEAM_ID", "")

# =============================================================================
# Governance Enforcement Configuration (v16 - Schema-Driven)
# =============================================================================
# Policies and guardrails are loaded from catalogAssociations in PHTN-SCHEMA.json.
# Only applicable RUNTIME + AGENT/SUPER_AGENT entries are present in the schema
# (injected at schema generation time by the platform).
# =============================================================================

def _load_catalog_associations():
    """Load catalogAssociations from schema config if available."""
    if not _schema_config:
        return None
    try:
        from core.config_loader import ConfigLoader
        loader = ConfigLoader()
        orch_config = loader.load_orchestration()
        return getattr(orch_config, "catalogAssociations", None)
    except Exception as e:
        logger.warning(f"Failed to load catalogAssociations: {e}")
        return None

_catalog_associations = _load_catalog_associations()

# Auto-detect governance enablement from schema
_has_schema_policies = (
    _catalog_associations is not None
    and (
        len(getattr(_catalog_associations, "policies", []) or []) > 0
        or len(getattr(_catalog_associations, "guardrails", []) or []) > 0
    )
)

# Env-var override (force enable/disable), otherwise auto-detect from schema
_gov_env = os.getenv("GOVERNANCE_ENFORCEMENT_ENABLED", "").lower()
if _gov_env in ("true", "1", "yes"):
    GOVERNANCE_ENFORCEMENT_ENABLED = True
elif _gov_env in ("false", "0", "no"):
    GOVERNANCE_ENFORCEMENT_ENABLED = False
else:
    GOVERNANCE_ENFORCEMENT_ENABLED = _has_schema_policies

GOVERNANCE_FAIL_MODE = os.getenv("GOVERNANCE_FAIL_MODE", "open")
GOVERNANCE_API_URL = os.getenv("GOVERNANCE_API_URL", "")
GOVERNANCE_CACHE_TTL_SECONDS = int(os.getenv("GOVERNANCE_CACHE_TTL_SECONDS", "60"))

# Expose the typed policy/guardrail lists from schema
GOVERNANCE_POLICIES = getattr(_catalog_associations, "policies", []) if _catalog_associations else []
GOVERNANCE_GUARDRAILS = getattr(_catalog_associations, "guardrails", []) if _catalog_associations else []

# =============================================================================
# Helper Functions
# =============================================================================

def get_sub_agent_url(agent_name: str) -> Optional[str]:
    """Get sub-agent URL by name"""
    for agent in SUB_AGENTS:
        if agent.get("name") == agent_name:
            return agent.get("url")
    return None


def get_sub_agent_by_id(agent_id: str) -> Optional[Dict[str, Any]]:
    """Get sub-agent configuration by ID"""
    for agent in SUB_AGENTS:
        if agent.get("id") == agent_id:
            return agent
    return None


def get_api_key(env_var: str) -> Optional[str]:
    """Get API key from environment variable"""
    return os.getenv(env_var)


def get_config_summary() -> Dict[str, Any]:
    """Get configuration summary for logging/debugging"""
    return {
        "mode": "schema" if _schema_config else "legacy",
        "service": {
            "name": SUPER_AGENT_NAME,
            "port": SERVICE_PORT,
            "environment": ENVIRONMENT
        },
        "sub_agents": len(SUB_AGENTS),
        "timeouts": {
            "super_agent": SUPER_AGENT_TIMEOUT,
            "max_concurrent": MAX_CONCURRENT_SUB_AGENTS
        },
        "retry": {
            "enabled": RETRY_ENABLED,
            "max_retries": RETRY_MAX_RETRIES,
            "strategy": RETRY_BACKOFF_STRATEGY
        },
        "circuit_breaker": {
            "enabled": CIRCUIT_BREAKER_ENABLED
        },
        "governance": {
            "enabled": GOVERNANCE_ENFORCEMENT_ENABLED,
            "policies_count": len(GOVERNANCE_POLICIES),
            "guardrails_count": len(GOVERNANCE_GUARDRAILS),
            "fail_mode": GOVERNANCE_FAIL_MODE
        },
        "logging": {
            "level": LOG_LEVEL,
            "structured": LOG_STRUCTURED
        },
        "tracing": {
            "enabled": TRACING_ENABLED,
            "sampling_rate": TRACING_SAMPLING_RATE
        },
        "handoff": {
            "type": HANDOFF_TYPE,
            "data_flow": HANDOFF_DATA_FLOW
        },
        "state_management": {
            "strategy": STATE_PERSISTENCE_STRATEGY,
            "backend": STATE_STORAGE_BACKEND
        }
    }


# Log configuration mode on import
if _schema_config:
    logger.info(f"✅ Configuration loaded from PHTN-SCHEMA.json (schema-driven mode)")
else:
    logger.info(f"⚠️ Using legacy hardcoded configuration (PHTN-SCHEMA.json not found)")
