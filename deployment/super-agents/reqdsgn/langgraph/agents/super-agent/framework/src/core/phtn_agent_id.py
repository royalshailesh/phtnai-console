"""
X-PHTN-Agent-ID Management for PHTN.AI Super-Agent Framework (v8)

Builds and manages the PHTN Agent ID for distributed tracing across
the super-agent and all sub-agents in the orchestration.

New 18-Part Format (v8 — aligned with sub-agent otel_logging.py):
    X-PHTN-Agent-ID: <TENANT_GROUP>|<TENANT>|<DOMAIN>|<TEAM>|<PROJECT>|<USER>|
                     <AGENT-TYPE>|<SUPER-AGENT-ID>|<AGENT-ID>|
                     <AGENT-INSTANCE-ID>|<AGENT-NAME>|
                     <ENVIRONMENT>|<CORRELATION-ID>|<TRACE-ID>|<SPAN-ID>|
                     <HOP-COUNT>|<AGENT_CAPABILITY>|<AGENT_SKILL>

Position Map (matches sub-agent PHtnAgentIdParts.to_header()):
    [1]  TENANT_GROUP              - Organization/tenant group
    [2]  TENANT                    - Tenant identifier
    [3]  DOMAIN                    - Business domain
    [4]  TEAM                      - Team identifier
    [5]  PROJECT                   - Project identifier
    [6]  USER                      - User/service account
    [7]  AGENT-TYPE                - SUPER-AGENT or SUB-AGENT (for easy filtering)
    [8]  SUPER-AGENT-ID            - Super-agent type ID (from schema)
    [9]  AGENT-ID                  - Agent type ID (own id for super, sub-agent id for sub)
    [10] AGENT-INSTANCE-ID         - Agent instance ID (from Platform UI)
    [11] AGENT-NAME                - Agent display name
    [12] ENVIRONMENT               - development, qa, production
    [13] CORRELATION-ID            - Request correlation ID
    [14] TRACE-ID                  - OpenTelemetry trace ID
    [15] SPAN-ID                   - OpenTelemetry span ID
    [16] HOP-COUNT                 - Distributed call hop count
    [17] AGENT_CAPABILITY          - Capability being invoked
    [18] AGENT_SKILL               - Specific skill being invoked

AGENT-TYPE Values:
    - SUPER-AGENT: Logs from the orchestrator/super-agent
    - SUB-AGENT: Logs from sub-agents invoked by the super-agent

Configurable Headers (via .env):
    - PHTN_AGENT_ID_HEADER: Header name for X-PHTN-Agent-ID (default: "X-PHTN-Agent-ID")
    - PHTN_APP_NAME_HEADER: Header name for App Name (default: "X-App-Name")

Backward Compatibility:
    - Supports v7 format (17 parts) by detecting missing agent_type
    - Supports v6 format (16 parts) by omitting app_name
    - Supports v5 format (13 parts) by omitting instance IDs and trace/span IDs
    - Auto-detects format version based on part count

Author: PHTN.AI Framework Team
Version: 5.0.0 (Schema v8)
"""

import os
import logging
import uuid
import unicodedata
from contextvars import ContextVar
from typing import Optional, Any
from dataclasses import dataclass

from .correlation import get_correlation_id

logger = logging.getLogger(__name__)

# Context variable for storing PHTN Agent ID - thread-safe and async-safe
phtn_agent_id_var: ContextVar[Optional[str]] = ContextVar('phtn_agent_id', default=None)

# Context variable for storing App Name from request header
app_name_var: ContextVar[Optional[str]] = ContextVar('app_name', default=None)

# Configurable header names via environment variables
# Customers can override these in .env file
PHTN_AGENT_ID_HEADER = os.getenv("PHTN_AGENT_ID_HEADER", "X-PHTN-Agent-ID")
PHTN_APP_NAME_HEADER = os.getenv("PHTN_APP_NAME_HEADER", "X-App-Name")

# Format version
PHTN_AGENT_ID_VERSION = "8.0"

# Agent type constants
AGENT_TYPE_SUPER = "SUPER-AGENT"
AGENT_TYPE_SUB = "SUB-AGENT"


def _ascii_safe(value: str) -> str:
    """Normalize unicode to ASCII-safe string for HTTP headers (e→e, n→n, etc.)."""
    normalized = unicodedata.normalize("NFKD", value)
    return normalized.encode("ascii", "ignore").decode("ascii")


def get_sub_agent_instance_id(agent_id: str, config_instance_id: Optional[str] = None) -> str:
    """
    Get sub-agent instance ID with ENV priority.
    
    Priority:
        1. Environment variable: PHTN_SUB_AGENT_INSTANCE_ID_{AGENT_ID} (uppercase, hyphens to underscores)
        2. Environment variable: PHTN_SUB_AGENT_INSTANCE_ID (generic fallback)
        3. Schema config (instanceId from sub-agent config)
    
    Args:
        agent_id: The sub-agent ID (e.g., "agent-flight-search-001")
        config_instance_id: Instance ID from schema config (fallback)
        
    Returns:
        Resolved instance ID string
        
    Example ENV vars:
        PHTN_SUB_AGENT_INSTANCE_ID_AGENT_FLIGHT_SEARCH_001=inst-flight-prod-001
        PHTN_SUB_AGENT_INSTANCE_ID=inst-default-001
    """
    # Normalize agent_id for env var lookup (uppercase, replace hyphens with underscores)
    normalized_id = agent_id.upper().replace("-", "_")
    
    # Priority 1: Agent-specific ENV var
    specific_env_var = f"PHTN_SUB_AGENT_INSTANCE_ID_{normalized_id}"
    specific_value = os.getenv(specific_env_var)
    if specific_value:
        logger.debug(f"Using {specific_env_var} from ENV: {specific_value}")
        return specific_value
    
    # Priority 2: Generic ENV var
    generic_value = os.getenv("PHTN_SUB_AGENT_INSTANCE_ID")
    if generic_value:
        logger.debug(f"Using PHTN_SUB_AGENT_INSTANCE_ID from ENV: {generic_value}")
        return generic_value
    
    # Priority 3: Schema config
    if config_instance_id:
        logger.debug(f"Using instanceId from schema for {agent_id}: {config_instance_id}")
        return config_instance_id
    
    return ""


def get_app_name() -> Optional[str]:
    """Get the current App Name from context."""
    return app_name_var.get()


def set_app_name(app_name: str) -> str:
    """Set the App Name in context (from incoming request header)."""
    app_name_var.set(app_name)
    return app_name


@dataclass
class PhtnAgentIdConfig:
    """Configuration for building PHTN Agent ID (v8 - 18 parts)."""
    # Base format parts (positions 1-6)
    tenant_group: str = ""
    tenant: str = ""
    domain: str = ""
    team: str = ""
    project: str = ""
    user: str = ""
    
    # Super-agent info (positions 8, 10)
    super_agent_id: str = ""
    super_agent_instance_id: str = ""
    
    # Environment (position 13)
    environment: str = "development"
    
    # Legacy: base_format for backward compatibility
    base_format: str = ""
    
    @classmethod
    def from_orchestration_config(cls, config: Any) -> "PhtnAgentIdConfig":
        """
        Create config from OrchestrationConfig object.
        
        Instance ID Priority:
            1. Environment variable (PHTN_SUPER_AGENT_INSTANCE_ID)
            2. Schema config (superAgent.instanceId)
        
        Args:
            config: OrchestrationConfig from config_loader
            
        Returns:
            PhtnAgentIdConfig instance
        """
        # Get base format from superAgent.phtnAgentId
        base_format = config.superAgent.phtnAgentId or ""
        
        # Parse base format into parts (TenantGroup|Tenant|Domain|Team|Project|User)
        base_parts = base_format.split("|") if base_format else []
        
        # Get super agent ID and instance ID
        super_agent_id = config.superAgent.id or config.superAgent.name or "unknown"
        
        # Instance ID Priority: ENV first, then schema config
        super_agent_instance_id = os.getenv("PHTN_SUPER_AGENT_INSTANCE_ID") or \
                                   getattr(config.superAgent, 'instanceId', None) or ""
        
        if os.getenv("PHTN_SUPER_AGENT_INSTANCE_ID"):
            logger.info(f"Using PHTN_SUPER_AGENT_INSTANCE_ID from ENV: {super_agent_instance_id}")
        elif getattr(config.superAgent, 'instanceId', None):
            logger.info(f"Using super_agent_instance_id from schema: {super_agent_instance_id}")
        
        # Get environment from config
        environment = "development"  # Default
        if hasattr(config.superAgent, 'environment') and config.superAgent.environment:
            environment = config.superAgent.environment.get('ENVIRONMENT', 'development')
        elif hasattr(config.superAgent, 'configuration') and config.superAgent.configuration:
            env_vars = config.superAgent.configuration.get('environmentVariables', {})
            if isinstance(env_vars, dict):
                environment = env_vars.get('ENVIRONMENT', 'development')
        
        return cls(
            tenant_group=base_parts[0] if len(base_parts) > 0 else "",
            tenant=base_parts[1] if len(base_parts) > 1 else "",
            domain=base_parts[2] if len(base_parts) > 2 else "",
            team=base_parts[3] if len(base_parts) > 3 else "",
            project=base_parts[4] if len(base_parts) > 4 else "",
            user=base_parts[5] if len(base_parts) > 5 else "",
            super_agent_id=super_agent_id,
            super_agent_instance_id=super_agent_instance_id,
            environment=environment,
            base_format=base_format
        )


class PhtnAgentIdBuilder:
    """
    Builder for constructing PHTN Agent IDs (v8 - 18 parts).
    
    Usage:
        builder = PhtnAgentIdBuilder(config)
        
        # For super-agent logs (AGENT-TYPE = SUPER-AGENT):
        phtn_id = builder.build_super_agent_id(app_name, correlation_id, trace_id, span_id)
        
        # For sub-agent calls (AGENT-TYPE = SUB-AGENT):
        phtn_id = builder.build_sub_agent_id("data_fetcher_agent", "inst-001", app_name, correlation_id, trace_id, span_id)
    """
    
    def __init__(self, config: PhtnAgentIdConfig):
        self.config = config
        logger.debug(f"PhtnAgentIdBuilder initialized (v8 - 18 parts):")
        logger.debug(f"  Tenant Group: {config.tenant_group}")
        logger.debug(f"  Tenant: {config.tenant}")
        logger.debug(f"  Domain: {config.domain}")
        logger.debug(f"  Team: {config.team}")
        logger.debug(f"  Project: {config.project}")
        logger.debug(f"  User: {config.user}")
        logger.debug(f"  Super Agent ID: {config.super_agent_id}")
        logger.debug(f"  Super Agent Instance ID: {config.super_agent_instance_id}")
        logger.debug(f"  Environment: {config.environment}")
    
    def _get_base_parts(self) -> list:
        """Get the first 6 parts (tenant info)."""
        return [
            self.config.tenant_group,
            self.config.tenant,
            self.config.domain,
            self.config.team,
            self.config.project,
            self.config.user
        ]
    
    def build_super_agent_id(
        self, 
        app_name: Optional[str] = None,
        correlation_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        span_id: Optional[str] = None
    ) -> str:
        """
        Build PHTN Agent ID for super-agent logs (AGENT-TYPE = SUPER-AGENT).
        
        Format (18 parts — matches PHTN-AGENT-ID schema v10):
            TenantGroup|Tenant|Domain|Team|Project|User|
            SUPER-AGENT|SuperAgentId|SubAgentId|SuperAgentInstanceId|SubAgentInstanceId|
            AppName|Environment|CorrelationId|TraceId|SpanId|Capability|Skill
        
        Args:
            app_name: Application name / agent display name
            correlation_id: Optional correlation ID (uses current context if not provided)
            trace_id: Optional OpenTelemetry trace ID
            span_id: Optional OpenTelemetry span ID
            
        Returns:
            Full PHTN Agent ID string (18 parts)
        """
        corr_id = correlation_id or get_correlation_id() or str(uuid.uuid4())[:8]
        t_id = trace_id or ""
        s_id = span_id or ""
        a_name = app_name or get_app_name() or "super-agent"
        
        parts = [
            # Positions 1-6: Tenant info
            *self._get_base_parts(),
            # Position 7: Agent Type (SUPER-AGENT for orchestrator logs)
            AGENT_TYPE_SUPER,
            # Position 8: Super-agent ID
            self.config.super_agent_id,
            # Position 9: Sub-agent ID (empty for super-agent)
            "",
            # Position 10: Super-agent Instance ID
            self.config.super_agent_instance_id,
            # Position 11: Sub-agent Instance ID (empty for super-agent)
            "",
            # Position 12: App Name
            a_name,
            # Position 13: Environment
            self.config.environment,
            # Positions 14-16: Tracing
            corr_id,
            t_id,
            s_id,
            # Positions 17-18: Capability/Skill (empty for super-agent)
            "",
            ""
        ]
        
        return _ascii_safe("|".join(parts))
    
    def build_sub_agent_id(
        self, 
        sub_agent_id: str, 
        sub_agent_instance_id: Optional[str] = None,
        app_name: Optional[str] = None,
        correlation_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        span_id: Optional[str] = None
    ) -> str:
        """
        Build PHTN Agent ID for sub-agent invocation (AGENT-TYPE = SUB-AGENT).
        
        Format (18 parts — matches PHTN-AGENT-ID schema v10):
            TenantGroup|Tenant|Domain|Team|Project|User|
            SUB-AGENT|SuperAgentId|SubAgentId|SuperAgentInstanceId|SubAgentInstanceId|
            AppName|Environment|CorrelationId|TraceId|SpanId|Capability|Skill
        
        Args:
            sub_agent_id: The sub-agent's type ID
            sub_agent_instance_id: The sub-agent's instance ID (from Platform UI)
            app_name: Application name / agent display name
            correlation_id: Optional correlation ID
            trace_id: Optional OpenTelemetry trace ID
            span_id: Optional OpenTelemetry span ID
            
        Returns:
            Full PHTN Agent ID string (18 parts)
        """
        corr_id = correlation_id or get_correlation_id() or str(uuid.uuid4())[:8]
        t_id = trace_id or ""
        s_id = span_id or ""
        sub_inst_id = sub_agent_instance_id or ""
        a_name = app_name or get_app_name() or sub_agent_id
        
        parts = [
            # Positions 1-6: Tenant info
            *self._get_base_parts(),
            # Position 7: Agent Type (SUB-AGENT for sub-agent invocations)
            AGENT_TYPE_SUB,
            # Position 8: Super-agent ID
            self.config.super_agent_id,
            # Position 9: Sub-agent ID
            sub_agent_id,
            # Position 10: Super-agent Instance ID
            self.config.super_agent_instance_id,
            # Position 11: Sub-agent Instance ID
            sub_inst_id,
            # Position 12: App Name
            a_name,
            # Position 13: Environment
            self.config.environment,
            # Positions 14-16: Tracing
            corr_id,
            t_id,
            s_id,
            # Positions 17-18: Capability/Skill (empty)
            "",
            ""
        ]
        
        return _ascii_safe("|".join(parts))
    
    def build_sub_agent_id_with_skill(
        self, 
        sub_agent_id: str, 
        sub_agent_instance_id: Optional[str] = None,
        app_name: Optional[str] = None,
        capability_id: Optional[str] = None,
        skill_id: Optional[str] = None,
        correlation_id: Optional[str] = None,
        trace_id: Optional[str] = None,
        span_id: Optional[str] = None
    ) -> str:
        """
        Build PHTN Agent ID for sub-agent invocation with capability and skill info.
        
        Format (18 parts — matches PHTN-AGENT-ID schema v10):
            TenantGroup|Tenant|Domain|Team|Project|User|
            SUB-AGENT|SuperAgentId|SubAgentId|SuperAgentInstanceId|SubAgentInstanceId|
            AppName|Environment|CorrelationId|TraceId|SpanId|CapabilityId|SkillId
        
        Args:
            sub_agent_id: The sub-agent's type ID
            sub_agent_instance_id: The sub-agent's instance ID
            app_name: Application name / agent display name
            capability_id: The capability being invoked (e.g., DATA_RETRIEVAL)
            skill_id: The specific skill being invoked (e.g., fetch.api)
            correlation_id: Optional correlation ID
            trace_id: Optional OpenTelemetry trace ID
            span_id: Optional OpenTelemetry span ID
            
        Returns:
            Full PHTN Agent ID string (18 parts)
        """
        corr_id = correlation_id or get_correlation_id() or str(uuid.uuid4())[:8]
        t_id = trace_id or ""
        s_id = span_id or ""
        sub_inst_id = sub_agent_instance_id or ""
        a_name = app_name or get_app_name() or sub_agent_id
        cap_id = capability_id or ""
        sk_id = skill_id or ""
        
        parts = [
            # Positions 1-6: Tenant info
            *self._get_base_parts(),
            # Position 7: Agent Type (SUB-AGENT for sub-agent invocations)
            AGENT_TYPE_SUB,
            # Position 8: Super-agent ID
            self.config.super_agent_id,
            # Position 9: Sub-agent ID
            sub_agent_id,
            # Position 10: Super-agent Instance ID
            self.config.super_agent_instance_id,
            # Position 11: Sub-agent Instance ID
            sub_inst_id,
            # Position 12: App Name
            a_name,
            # Position 13: Environment
            self.config.environment,
            # Positions 14-16: Tracing
            corr_id,
            t_id,
            s_id,
            # Positions 17-18: Capability/Skill
            cap_id,
            sk_id
        ]
        
        return _ascii_safe("|".join(parts))


# Global builder instance (initialized when config is loaded)
_phtn_builder: Optional[PhtnAgentIdBuilder] = None


def init_phtn_agent_id(config: Any) -> PhtnAgentIdBuilder:
    """
    Initialize the global PHTN Agent ID builder from orchestration config.
    
    Args:
        config: OrchestrationConfig from config_loader
        
    Returns:
        Initialized PhtnAgentIdBuilder
    """
    global _phtn_builder
    phtn_config = PhtnAgentIdConfig.from_orchestration_config(config)
    _phtn_builder = PhtnAgentIdBuilder(phtn_config)
    logger.info(f"PHTN Agent ID Builder initialized (v8 - 18 parts)")
    logger.info(f"  Super Agent: {phtn_config.super_agent_id} (instance: {phtn_config.super_agent_instance_id or 'N/A'})")
    logger.info(f"  Agent Types: {AGENT_TYPE_SUPER} / {AGENT_TYPE_SUB}")
    logger.info(f"  Header: {PHTN_AGENT_ID_HEADER}")
    logger.info(f"  App Name Header: {PHTN_APP_NAME_HEADER}")
    return _phtn_builder


def get_phtn_builder() -> Optional[PhtnAgentIdBuilder]:
    """Get the global PHTN Agent ID builder."""
    return _phtn_builder


def get_phtn_agent_id() -> Optional[str]:
    """Get the current PHTN Agent ID from context."""
    return phtn_agent_id_var.get()


def set_phtn_agent_id(phtn_agent_id: str) -> str:
    """Set the PHTN Agent ID in context."""
    phtn_agent_id_var.set(phtn_agent_id)
    return phtn_agent_id


def build_super_agent_phtn_id(
    app_name: Optional[str] = None,
    correlation_id: Optional[str] = None,
    trace_id: Optional[str] = None,
    span_id: Optional[str] = None
) -> str:
    """
    Build PHTN Agent ID for super-agent (convenience function).
    
    Returns:
        PHTN Agent ID string or "no-phtn-builder" if not initialized
    """
    if _phtn_builder:
        return _phtn_builder.build_super_agent_id(app_name, correlation_id, trace_id, span_id)
    return "no-phtn-builder"


def build_sub_agent_phtn_id(
    sub_agent_id: str, 
    sub_agent_instance_id: Optional[str] = None,
    app_name: Optional[str] = None,
    correlation_id: Optional[str] = None,
    trace_id: Optional[str] = None,
    span_id: Optional[str] = None
) -> str:
    """
    Build PHTN Agent ID for sub-agent invocation (convenience function).
    
    Args:
        sub_agent_id: The sub-agent's type ID
        sub_agent_instance_id: The sub-agent's instance ID
        app_name: Application name from request header
        correlation_id: Optional correlation ID
        trace_id: Optional trace ID
        span_id: Optional span ID
        
    Returns:
        PHTN Agent ID string or "no-phtn-builder" if not initialized
    """
    if _phtn_builder:
        return _phtn_builder.build_sub_agent_id(
            sub_agent_id, 
            sub_agent_instance_id,
            app_name,
            correlation_id,
            trace_id,
            span_id
        )
    return "no-phtn-builder"


def build_sub_agent_phtn_id_with_skill(
    sub_agent_id: str, 
    sub_agent_instance_id: Optional[str] = None,
    app_name: Optional[str] = None,
    capability_id: Optional[str] = None,
    skill_id: Optional[str] = None,
    correlation_id: Optional[str] = None,
    trace_id: Optional[str] = None,
    span_id: Optional[str] = None
) -> str:
    """
    Build PHTN Agent ID for sub-agent invocation with capability and skill info.
    
    Args:
        sub_agent_id: The sub-agent's type ID
        sub_agent_instance_id: The sub-agent's instance ID
        app_name: Application name from request header
        capability_id: The capability being invoked (e.g., DATA_RETRIEVAL)
        skill_id: The specific skill being invoked (e.g., fetch.api)
        correlation_id: Optional correlation ID
        trace_id: Optional trace ID
        span_id: Optional span ID
        
    Returns:
        PHTN Agent ID string with capability/skill info, or "no-phtn-builder" if not initialized
    """
    if _phtn_builder:
        return _phtn_builder.build_sub_agent_id_with_skill(
            sub_agent_id,
            sub_agent_instance_id,
            app_name,
            capability_id, 
            skill_id, 
            correlation_id,
            trace_id,
            span_id
        )
    return "no-phtn-builder"


def parse_phtn_agent_id(phtn_id: str) -> dict:
    """
    Parse a PHTN Agent ID string into its components.
    
    Args:
        phtn_id: The PHTN Agent ID string
        
    Returns:
        Dictionary with parsed components
    """
    parts = phtn_id.split("|")
    
    # Determine format version based on part count
    if len(parts) >= 18:
        # v8 format (18 parts) — aligned with sub-agent PHtnAgentIdParts
        return {
            "version": "8.0",
            "tenant_group": parts[0] if len(parts) > 0 else "",
            "tenant": parts[1] if len(parts) > 1 else "",
            "domain": parts[2] if len(parts) > 2 else "",
            "team": parts[3] if len(parts) > 3 else "",
            "project": parts[4] if len(parts) > 4 else "",
            "user": parts[5] if len(parts) > 5 else "",
            "agent_type": parts[6] if len(parts) > 6 else "",
            "super_agent_id": parts[7] if len(parts) > 7 else "",
            "agent_id": parts[8] if len(parts) > 8 else "",
            "sub_agent_id": parts[8] if len(parts) > 8 else "",  # alias
            "agent_instance_id": parts[9] if len(parts) > 9 else "",
            "super_agent_instance_id": parts[9] if len(parts) > 9 else "",  # alias
            "sub_agent_instance_id": parts[9] if len(parts) > 9 else "",  # alias
            "agent_name": parts[10] if len(parts) > 10 else "",
            "app_name": parts[10] if len(parts) > 10 else "",  # alias
            "environment": parts[11] if len(parts) > 11 else "",
            "correlation_id": parts[12] if len(parts) > 12 else "",
            "trace_id": parts[13] if len(parts) > 13 else "",
            "span_id": parts[14] if len(parts) > 14 else "",
            "hop_count": parts[15] if len(parts) > 15 else "1",
            "capability_id": parts[16] if len(parts) > 16 else "",
            "skill_id": parts[17] if len(parts) > 17 else ""
        }
    elif len(parts) >= 17:
        # v7 format (17 parts) - backward compatibility
        return {
            "version": "7.0",
            "tenant_group": parts[0] if len(parts) > 0 else "",
            "tenant": parts[1] if len(parts) > 1 else "",
            "domain": parts[2] if len(parts) > 2 else "",
            "team": parts[3] if len(parts) > 3 else "",
            "project": parts[4] if len(parts) > 4 else "",
            "user": parts[5] if len(parts) > 5 else "",
            "super_agent_id": parts[6] if len(parts) > 6 else "",
            "sub_agent_id": parts[7] if len(parts) > 7 else "",
            "super_agent_instance_id": parts[8] if len(parts) > 8 else "",
            "sub_agent_instance_id": parts[9] if len(parts) > 9 else "",
            "app_name": parts[10] if len(parts) > 10 else "",
            "environment": parts[11] if len(parts) > 11 else "",
            "correlation_id": parts[12] if len(parts) > 12 else "",
            "trace_id": parts[13] if len(parts) > 13 else "",
            "span_id": parts[14] if len(parts) > 14 else "",
            "capability_id": parts[15] if len(parts) > 15 else "",
            "skill_id": parts[16] if len(parts) > 16 else ""
        }
    elif len(parts) >= 16:
        # v6 format (16 parts) - backward compatibility
        return {
            "version": "6.0",
            "tenant_group": parts[0] if len(parts) > 0 else "",
            "tenant": parts[1] if len(parts) > 1 else "",
            "domain": parts[2] if len(parts) > 2 else "",
            "team": parts[3] if len(parts) > 3 else "",
            "project": parts[4] if len(parts) > 4 else "",
            "user": parts[5] if len(parts) > 5 else "",
            "super_agent_id": parts[6] if len(parts) > 6 else "",
            "super_agent_instance_id": parts[7] if len(parts) > 7 else "",
            "sub_agent_id": parts[8] if len(parts) > 8 else "",
            "sub_agent_instance_id": parts[9] if len(parts) > 9 else "",
            "environment": parts[10] if len(parts) > 10 else "",
            "correlation_id": parts[11] if len(parts) > 11 else "",
            "trace_id": parts[12] if len(parts) > 12 else "",
            "span_id": parts[13] if len(parts) > 13 else "",
            "capability_id": parts[14] if len(parts) > 14 else "",
            "skill_id": parts[15] if len(parts) > 15 else ""
        }
    elif len(parts) >= 13:
        # v5 format (13 parts) - backward compatibility
        return {
            "version": "5.0",
            "tenant_group": parts[0] if len(parts) > 0 else "",
            "tenant": parts[1] if len(parts) > 1 else "",
            "domain": parts[2] if len(parts) > 2 else "",
            "team": parts[3] if len(parts) > 3 else "",
            "project": parts[4] if len(parts) > 4 else "",
            "user": parts[5] if len(parts) > 5 else "",
            "super_agent_id": parts[6] if len(parts) > 6 else "",
            "sub_agent_id": parts[7] if len(parts) > 7 else "",
            "app_name": parts[8] if len(parts) > 8 else "",
            "environment": parts[9] if len(parts) > 9 else "",
            "correlation_id": parts[10] if len(parts) > 10 else "",
            "capability_id": parts[11] if len(parts) > 11 else "",
            "skill_id": parts[12] if len(parts) > 12 else ""
        }
    else:
        # Unknown/legacy format
        return {
            "version": "unknown",
            "raw_parts": parts
        }


class PhtnAgentIdFilter(logging.Filter):
    """
    Logging filter that adds phtn_agent_id to log records.
    
    Usage:
        handler.addFilter(PhtnAgentIdFilter())
        
    Then in your log format:
        "%(phtn_agent_id)s - %(message)s"
    """
    
    def filter(self, record: logging.LogRecord) -> bool:
        # Get current PHTN Agent ID from context, or build dynamically
        phtn_id = get_phtn_agent_id()
        if not phtn_id and _phtn_builder:
            # Extract trace_id and span_id from log record if they exist (set by TraceContextFilter)
            trace_id = getattr(record, 'trace_id', None)
            span_id = getattr(record, 'span_id', None)
            correlation_id = getattr(record, 'correlation_id', None)
            phtn_id = _phtn_builder.build_super_agent_id(
                correlation_id=correlation_id,
                trace_id=trace_id,
                span_id=span_id
            )
        record.phtn_agent_id = phtn_id or "no-phtn-agent-id"
        # Also attach app name (from request header) to log record for easier debugging
        try:
            record.app_name = get_app_name() or ""
        except Exception:
            record.app_name = ""
        return True
