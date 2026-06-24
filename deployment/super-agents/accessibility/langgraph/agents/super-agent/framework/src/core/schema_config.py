"""
Schema-Driven Configuration for PHTN.AI Super-Agent Framework

CONFIGURATION PHILOSOPHY:
========================
PHTN-SCHEMA.json is the SINGLE SOURCE OF TRUTH for all orchestration configuration.

Environment variables (.env files) should ONLY contain:
1. SECRETS - API keys, passwords, tokens (NEVER in schema for security)
2. ENVIRONMENT-SPECIFIC OVERRIDES - Values that differ between dev/stg/prod
3. INFRASTRUCTURE ENDPOINTS - OTEL endpoints, database URLs

This module:
1. Loads configuration primarily from PHTN-SCHEMA.json
2. Only uses env vars for secrets and explicit overrides
3. Provides typed access to all configuration properties

Usage:
    from core.schema_config import get_config
    config = get_config()
    
    # Access configuration (primarily from schema)
    timeout = config.super_agent_timeout
    log_level = config.log_level
    
    # Secrets are always from env vars
    api_key = config.get_api_key("DATA_FETCHER_API_KEY")
"""

import os
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field
from dotenv import load_dotenv

from core.config_loader import (
    ConfigLoader, OrchestrationConfig,
    ChatInterfaceConfig as PydanticChatInterfaceConfig,
    TestScenario as PydanticTestScenario,
    RealTimeStatusConfig as PydanticRealTimeStatusConfig,
    VoicePipelineConfig as PydanticVoicePipelineConfig,
)

logger = logging.getLogger(__name__)


def _str_to_bool(value: str) -> bool:
    """Convert string to boolean"""
    return value.lower() in ('true', '1', 'yes', 'on')


@dataclass
class SubAgentEndpoint:
    """Sub-agent endpoint configuration"""
    id: str
    name: str
    url: str
    path: str
    method: str
    timeout: int  # in seconds
    headers: Dict[str, str]
    api_key_env_var: str
    api_key_header: str


@dataclass
class RetryConfig:
    """Retry policy configuration"""
    enabled: bool
    max_retries: int
    backoff_strategy: str
    initial_delay_ms: int
    max_delay_ms: int
    retryable_errors: List[str]


@dataclass
class CircuitBreakerConfig:
    """Circuit breaker configuration"""
    enabled: bool
    failure_threshold: int
    reset_timeout_ms: int


@dataclass
class TracingConfig:
    """Tracing configuration"""
    enabled: bool
    provider: str
    sampling_rate: float
    otlp_endpoint: str


@dataclass
class LoggingConfig:
    """Logging configuration"""
    level: str
    structured: bool
    destination: str


@dataclass
class HealthCheckConfig:
    """Health check configuration"""
    liveness_path: str
    liveness_initial_delay: int
    liveness_period: int
    readiness_path: str
    readiness_initial_delay: int
    readiness_period: int


@dataclass
class HandoffConfig:
    """Handoff strategy configuration"""
    type: str
    message_format: str
    protocol: str
    data_flow: str
    state_sharing_enabled: bool
    state_sharing_ttl: int
    context_propagation_enabled: bool
    propagate_headers: List[str]


@dataclass
class SchemaConfig:
    """
    Unified configuration combining PHTN-SCHEMA.json and environment variables
    
    Environment variables take precedence over schema defaults.
    """
    # Service Identity
    service_name: str
    service_port: int
    environment: str
    
    # Super-Agent Configuration
    super_agent_id: str
    super_agent_name: str
    super_agent_type: str
    orchestration_pattern: str
    super_agent_timeout: int
    max_concurrent_sub_agents: int
    
    # Logging
    logging: LoggingConfig
    
    # Tracing & Monitoring
    tracing: TracingConfig
    monitoring_enabled: bool
    metrics_endpoint: str
    
    # Retry Policy
    retry: RetryConfig
    
    # Circuit Breaker
    circuit_breaker: CircuitBreakerConfig
    
    # Health Checks
    health_check: HealthCheckConfig
    
    # Handoff Strategy
    handoff: HandoffConfig
    
    # State Management
    state_persistence_strategy: str
    state_storage_backend: str
    state_retention_days: int
    
    # Sub-Agent Endpoints
    sub_agents: List[SubAgentEndpoint] = field(default_factory=list)
    
    # Organization Context
    tenant_id: str = ""
    domain_id: str = ""
    team_id: str = ""
    
    # Chat Interface — 100% from schema
    chat_interface: Optional[PydanticChatInterfaceConfig] = field(default=None, repr=False)
    
    # Test Scenarios — 100% from schema
    test_scenarios: Optional[List[PydanticTestScenario]] = field(default=None, repr=False)
    
    # Real-Time Status — 100% from schema
    real_time_status: Optional[PydanticRealTimeStatusConfig] = field(default=None, repr=False)
    
    # Voice Pipeline — 100% from schema (v15)
    voice_pipeline: Optional[PydanticVoicePipelineConfig] = field(default=None, repr=False)
    
    # Raw schema for advanced access
    _raw_schema: Optional[OrchestrationConfig] = field(default=None, repr=False)
    
    def get_sub_agent(self, agent_id: str) -> Optional[SubAgentEndpoint]:
        """Get sub-agent endpoint by ID"""
        for agent in self.sub_agents:
            if agent.id == agent_id:
                return agent
        return None
    
    def get_sub_agent_by_name(self, name: str) -> Optional[SubAgentEndpoint]:
        """Get sub-agent endpoint by name"""
        for agent in self.sub_agents:
            if agent.name == name:
                return agent
        return None
    
    def get_api_key(self, env_var: str) -> Optional[str]:
        """Get API key from environment variable"""
        return os.getenv(env_var)


def _load_env_file(env: str = "dev") -> None:
    """Load environment-specific .env file"""
    # core/ → src/ → framework/
    config_dir = Path(__file__).parent.parent.parent / "config"
    env_file = config_dir / f".env.{env}"
    
    if env_file.exists():
        load_dotenv(env_file)
        logger.info(f"Loaded environment file: {env_file}")
    else:
        logger.warning(f"Environment file not found: {env_file}")


def _build_sub_agent_endpoints(schema: OrchestrationConfig) -> List[SubAgentEndpoint]:
    """
    Build sub-agent endpoint configurations from schema.
    
    All configuration comes from PHTN-SCHEMA.json.
    URL can be optionally overridden via environment variable for local dev.
    """
    endpoints = []
    
    for agent in schema.subAgents:
        # URL from schema, with optional env override for local dev
        # Only check for override if explicitly set (not using defaults)
        url_env_var = f"{agent.name.upper()}_URL"
        url_override = os.getenv(url_env_var)
        url = url_override if url_override else agent.endpoint.url
        
        # Timeout 100% from schema (in ms, convert to seconds)
        timeout = agent.endpoint.timeout // 1000 if agent.endpoint.timeout else 30
        
        endpoints.append(SubAgentEndpoint(
            id=agent.id,
            name=agent.name,
            url=url,
            path=agent.endpoint.path or "/rpc",
            method=agent.endpoint.method or "POST",
            timeout=timeout,
            headers=agent.endpoint.headers or {},
            # API key env var name from schema - actual key loaded from env at runtime
            api_key_env_var=agent.authentication.credentialPath or "",
            api_key_header=agent.authentication.headerName or "X-API-Key"
        ))
    
    return endpoints


def load_config(env: str = None) -> SchemaConfig:
    """
    Load configuration from PHTN-SCHEMA.json (single source of truth).
    
    Environment variables are ONLY used for:
    1. SECRETS (API keys) - referenced by subAgents[].authentication.credentialPath
    2. INFRASTRUCTURE ENDPOINTS - OTEL_EXPORTER_OTLP_ENDPOINT
    3. EXPLICIT OVERRIDES - LOG_LEVEL, PORT (when explicitly set)
    
    All other configuration comes directly from PHTN-SCHEMA.json.
    
    Args:
        env: Environment name (dev, stg, prod). If None, uses ENVIRONMENT env var
        
    Returns:
        SchemaConfig instance with all configuration
    """
    # Determine environment
    if env is None:
        env = os.getenv("ENVIRONMENT", "dev").lower()
        # Map full names to short names
        env_map = {"development": "dev", "staging": "stg", "production": "prod"}
        env = env_map.get(env, env)
    
    # Load environment file (for secrets only)
    _load_env_file(env)
    
    # Load schema - this is the SINGLE SOURCE OF TRUTH
    loader = ConfigLoader()
    schema = loader.load_orchestration()
    
    # Extract super-agent config from schema
    sa = schema.superAgent
    sa_config = sa.configuration or {}
    
    # ==========================================================================
    # ALL CONFIGURATION FROM SCHEMA (not env vars)
    # ==========================================================================
    
    # Retry policy - 100% from schema
    retry_config = sa_config.get("retryPolicy", {})
    retry = RetryConfig(
        enabled=retry_config.get("enabled", True),
        max_retries=retry_config.get("maxRetries", 3),
        backoff_strategy=retry_config.get("backoffStrategy", "EXPONENTIAL"),
        initial_delay_ms=retry_config.get("initialDelayMs", 1000),
        max_delay_ms=retry_config.get("maxDelayMs", 30000),
        retryable_errors=retry_config.get("retryableErrors", ["ConnectionError", "TimeoutError"])
    )
    
    # Circuit breaker - 100% from schema
    cb_config = sa_config.get("circuitBreaker", {})
    circuit_breaker = CircuitBreakerConfig(
        enabled=cb_config.get("enabled", False),
        failure_threshold=cb_config.get("failureThreshold", 5),
        reset_timeout_ms=cb_config.get("resetTimeoutMs", 60000)
    )
    
    # Logging - from schema, with LOG_LEVEL override allowed
    log_config = sa_config.get("logging", {})
    schema_log_level = log_config.get("level", "INFO")
    logging_cfg = LoggingConfig(
        level=os.getenv("LOG_LEVEL", schema_log_level),  # Allow override for debugging
        structured=log_config.get("structured", True),
        destination=log_config.get("destination", "STDOUT")
    )
    
    # Tracing - from schema, with OTEL endpoint from env (infrastructure)
    mon_config = sa_config.get("monitoring", {})
    trace_config = mon_config.get("tracing", {})
    schema_otel_endpoint = sa.environment.get("OTEL_EXPORTER_OTLP_ENDPOINT", "http://localhost:4317")
    tracing = TracingConfig(
        enabled=trace_config.get("enabled", True),
        provider=trace_config.get("provider", "OPENTELEMETRY"),
        sampling_rate=trace_config.get("samplingRate", 1.0),
        # OTEL endpoint from env (infrastructure - may differ per environment)
        otlp_endpoint=os.getenv("OTEL_EXPORTER_OTLP_ENDPOINT", schema_otel_endpoint)
    )
    
    # Health checks - 100% from schema
    hc_config = schema.deployment.healthChecks if schema.deployment and schema.deployment.healthChecks else {}
    liveness = hc_config.get("liveness", {})
    readiness = hc_config.get("readiness", {})
    health_check = HealthCheckConfig(
        liveness_path=liveness.get("path", "/health/live"),
        liveness_initial_delay=liveness.get("initialDelaySeconds", 10),
        liveness_period=liveness.get("periodSeconds", 10),
        readiness_path=readiness.get("path", "/health/ready"),
        readiness_initial_delay=readiness.get("initialDelaySeconds", 5),
        readiness_period=readiness.get("periodSeconds", 5)
    )
    
    # Handoff strategy - 100% from schema
    hs = schema.handoffStrategy
    context_prop = hs.contextPropagation or {}
    handoff = HandoffConfig(
        type=hs.type,
        message_format=hs.messageFormat,
        protocol=hs.communicationProtocol,
        data_flow=hs.dataFlow,
        state_sharing_enabled=(hs.stateSharing or {}).get("enabled", True),
        state_sharing_ttl=(hs.stateSharing or {}).get("ttlSeconds", 1800),
        context_propagation_enabled=context_prop.get("enabled", True),
        propagate_headers=context_prop.get("propagateHeaders", ["X-Request-ID", "X-Trace-ID", "X-Workflow-ID"])
    )
    
    # ==========================================================================
    # Build complete config - SCHEMA is source of truth
    # Only PORT is allowed as env override (for local dev flexibility)
    # ==========================================================================
    
    # Service port - allow PORT env override for local development
    schema_port = 5001  # Default
    if hasattr(sa, 'environment') and sa.environment:
        schema_port = int(sa.environment.get("PORT", 5001))
    service_port = int(os.getenv("PORT", schema_port))
    
    config = SchemaConfig(
        # Service Identity - from schema
        service_name=sa.name,
        service_port=service_port,
        environment=sa.environment.get("ENVIRONMENT", "development") if sa.environment else "development",
        
        # Super-Agent - 100% from schema
        super_agent_id=sa.id,
        super_agent_name=sa.name,
        super_agent_type=sa.type,
        orchestration_pattern=sa.orchestrationPattern,
        super_agent_timeout=sa_config.get("timeout", 120),
        max_concurrent_sub_agents=sa_config.get("maxConcurrentSubAgents", 5),
        
        # Logging & Tracing
        logging=logging_cfg,
        tracing=tracing,
        monitoring_enabled=mon_config.get("enabled", True),
        metrics_endpoint=mon_config.get("metricsEndpoint", "/metrics"),
        
        # Policies - from schema
        retry=retry,
        circuit_breaker=circuit_breaker,
        
        # Health & Handoff - from schema
        health_check=health_check,
        handoff=handoff,
        
        # State Management - 100% from schema
        state_persistence_strategy=schema.stateManagement.persistenceStrategy,
        state_storage_backend=schema.stateManagement.storageBackend,
        state_retention_days=schema.stateManagement.stateRetentionDays,
        
        # Sub-Agents - from schema (URLs can be overridden via env)
        sub_agents=_build_sub_agent_endpoints(schema),
        
        # Organization Context - 100% from schema
        tenant_id=schema.orchestrationMetadata.tenantId or "",
        domain_id=schema.orchestrationMetadata.domainId or "",
        team_id=schema.orchestrationMetadata.teamId or "",
        
        # Chat Interface — 100% from schema
        chat_interface=schema.chatInterface,
        
        # Test Scenarios — 100% from schema
        test_scenarios=schema.testScenarios,
        
        # Real-Time Status — 100% from schema
        real_time_status=schema.realTimeStatus,
        
        # Voice Pipeline — 100% from schema (v15)
        voice_pipeline=schema.voicePipeline,
        
        # Raw schema for advanced access
        _raw_schema=schema
    )
    
    logger.info(f"Configuration loaded for environment: {config.environment}")
    logger.info(f"   Service: {config.service_name}:{config.service_port}")
    logger.info(f"   Log Level: {config.logging.level}")
    logger.info(f"   Tracing: {config.tracing.enabled} (sampling: {config.tracing.sampling_rate})")
    logger.info(f"   Sub-Agents: {len(config.sub_agents)}")
    if config.chat_interface:
        logger.info(f"   Chat Interface: enabled={config.chat_interface.enabled}, endpoint={config.chat_interface.endpoint}")
    if config.test_scenarios:
        logger.info(f"   Test Scenarios: {len(config.test_scenarios)}")
    if config.voice_pipeline and config.voice_pipeline.enabled:
        logger.info(f"   Voice Pipeline: enabled, defaultMode={config.voice_pipeline.defaultMode}")
    
    return config


# Global config instance (singleton)
_config: Optional[SchemaConfig] = None


def get_config(env: str = None, reload: bool = False) -> SchemaConfig:
    """
    Get global configuration instance (singleton)
    
    Args:
        env: Environment name (dev, stg, prod)
        reload: Force reload configuration
        
    Returns:
        SchemaConfig instance
    """
    global _config
    if _config is None or reload:
        _config = load_config(env)
    return _config


def configure_logging(config: SchemaConfig = None) -> None:
    """
    Configure Python logging based on schema configuration
    
    Args:
        config: SchemaConfig instance. If None, loads default config.
    """
    if config is None:
        config = get_config()
    
    # Map log level strings to logging constants
    level_map = {
        "DEBUG": logging.DEBUG,
        "INFO": logging.INFO,
        "WARNING": logging.WARNING,
        "WARN": logging.WARNING,
        "ERROR": logging.ERROR,
        "CRITICAL": logging.CRITICAL
    }
    
    level = level_map.get(config.logging.level.upper(), logging.INFO)
    
    # Configure format based on structured logging setting
    if config.logging.structured:
        log_format = '{"timestamp": "%(asctime)s", "level": "%(levelname)s", "logger": "%(name)s", "message": "%(message)s"}'
    else:
        log_format = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    
    logging.basicConfig(
        level=level,
        format=log_format,
        datefmt='%Y-%m-%dT%H:%M:%S%z'
    )
    
    logger.info(f"Logging configured: level={config.logging.level}, structured={config.logging.structured}")

