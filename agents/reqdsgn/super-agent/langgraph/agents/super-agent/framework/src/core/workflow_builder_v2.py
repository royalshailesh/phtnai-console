"""
Enhanced Dynamic Workflow Builder for LangGraph (v2)

Builds LangGraph StateGraph dynamically from PHTN-SCHEMA.json with:
- TRUE parallel execution using asyncio
- BROADCAST/GATHER handoff strategies
- Conditional routing and DAG patterns
- OTEL instrumentation integration
- Advanced error handling
- Schema-driven configuration (Phase 2 enhancements)

Author: PHTN.AI Framework Team
Version: 2.1.0
"""

import asyncio
import json
import logging
import operator
import ssl
import time
import uuid
from datetime import datetime
from typing import Annotated, Dict, Any, Callable, List, Optional, Set
from langgraph.graph import StateGraph, END
from pydantic import BaseModel, Field

from .config_loader import (
    ConfigLoader,
    OrchestrationConfig,
    WorkflowNodeConfig,
    SubAgentConfig,
    HandoffStrategyConfig
)
from .parallel_executor import ParallelExecutor, FailureStrategy, ParallelExecutionResult
from .otel_instrumentation import get_otel
from .observability import get_metrics_collector

# Import Priority 1 production features
from .circuit_breaker import (
    CircuitBreakerManager,
    CircuitBreakerConfig,
    CircuitBreakerOpenError,
    get_circuit_breaker_manager
)
from .schema_validator import (
    SchemaValidator,
    ValidationResult,
    get_schema_validator,
    validate_agent_input,
    validate_agent_output
)
from .budget_enforcer import (
    BudgetEnforcer,
    BudgetLimits,
    RequestBudgetTracker,
    BudgetExceededError,
    get_budget_enforcer,
    estimate_tokens,
    estimate_cost
)

# Import Priority 2 features
from .orchestration_controller import (
    OrchestrationController,
    OrchestrationContext,
    DegradationTier,
    AgentPriority,
    DegradationConfig,
    OrchestrationTimeoutError,
    StepBudgetExceededError,
    get_orchestration_controller
)

# Import enhanced A2A client
from clients.a2a_client import A2AClient, A2AClientFactory, SubAgentClientConfig

# Import correlation ID for distributed tracing
from .correlation import get_correlation_id, get_correlation_headers, CORRELATION_ID_HEADER

# Import governance enforcement (v17 schema-driven)
from .governance_enforcer import GovernanceEnforcer, GovernanceViolation

# Import PHTN Agent ID for enterprise tracing (v7 - 17 parts)
from .phtn_agent_id import (
    get_phtn_builder,
    build_sub_agent_phtn_id,
    build_sub_agent_phtn_id_with_skill,
    get_app_name,
    get_sub_agent_instance_id,
    PHTN_AGENT_ID_HEADER,
    PHTN_APP_NAME_HEADER
)

# Import Content Type OTEL instrumentation
from .otel_content_types import (
    create_content_type_attributes,
    create_artifact_attributes,
    extract_content_type_from_output,
    extract_content_type_from_config,
    add_artifact_event,
    add_stream_chunk_event,
    get_content_type_metrics,
    ContentTypeCategory,
    CONTENT_TYPE_CATEGORIES
)

logger = logging.getLogger(__name__)

# Agent trace logger for input/output tracking (separate from main logs)
agent_trace_logger = logging.getLogger("agent_trace")


# =============================================================================
# Error Handling Configuration from Schema
# =============================================================================

class RetryConfig:
    """Retry configuration from schema."""
    def __init__(
        self,
        enabled: bool = True,
        max_retries: int = 3,
        backoff_strategy: str = "EXPONENTIAL",
        initial_delay_ms: int = 1000,
        max_delay_ms: int = 30000,
        retryable_errors: List[str] = None
    ):
        self.enabled = enabled
        self.max_retries = max_retries
        self.backoff_strategy = backoff_strategy
        self.initial_delay_ms = initial_delay_ms
        self.max_delay_ms = max_delay_ms
        self.retryable_errors = retryable_errors or ["ConnectionError", "TimeoutError"]
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "RetryConfig":
        if not data:
            return cls()
        return cls(
            enabled=data.get("enabled", True),
            max_retries=data.get("maxRetries", 3),
            backoff_strategy=data.get("backoffStrategy", "EXPONENTIAL"),
            initial_delay_ms=data.get("initialDelayMs", 1000),
            max_delay_ms=data.get("maxDelayMs", 30000),
            retryable_errors=data.get("retryableErrors", ["ConnectionError", "TimeoutError"])
        )
    
    def get_delay(self, attempt: int) -> float:
        """Calculate delay for retry attempt based on backoff strategy."""
        if self.backoff_strategy == "EXPONENTIAL":
            delay_ms = min(
                self.initial_delay_ms * (2 ** attempt),
                self.max_delay_ms
            )
        elif self.backoff_strategy == "LINEAR":
            delay_ms = min(
                self.initial_delay_ms * (attempt + 1),
                self.max_delay_ms
            )
        else:  # FIXED
            delay_ms = self.initial_delay_ms
        
        return delay_ms / 1000.0  # Convert to seconds


# ---------------------------------------------------------------------------
# LangGraph state reducers
# These are used with Annotated[] to tell LangGraph how to merge state values
# when parallel branches converge (fan-in).
# ---------------------------------------------------------------------------

def _last_value(a: Any, b: Any) -> Any:
    """Return the newer value; used for scalar fields (last-write-wins)."""
    return b if b is not None and b != "" else a


def _merge_dict(a: Dict, b: Dict) -> Dict:
    """Merge two dicts; keys in b override keys in a."""
    return {**(a or {}), **(b or {})}


def _concat_list(a: List, b: List) -> List:
    """Concatenate two lists (used for errors, warnings, visited_nodes)."""
    return (a or []) + (b or [])


def _dedup_list(a: List, b: List) -> List:
    """Concatenate and deduplicate (used for visited_nodes)."""
    seen: set = set()
    result: List = []
    for item in (a or []) + (b or []):
        key = item if not isinstance(item, dict) else json.dumps(item, sort_keys=True)
        if key not in seen:
            seen.add(key)
            result.append(item)
    return result


def _take_max_int(a: int, b: int) -> int:
    return max(a or 0, b or 0)


def _sum_float(a: float, b: float) -> float:
    return (a or 0.0) + (b or 0.0)


def _take_max_float(a: float, b: float) -> float:
    return max(a or 0.0, b or 0.0)


class WorkflowState(BaseModel):
    """
    Global workflow state shared across all nodes.
    Enhanced for parallel execution, OTEL tracing, and schema-driven configuration.

    All fields use Annotated reducers so LangGraph can safely merge state updates
    from parallel branches (fan-in) without raising InvalidUpdateError.

    Initialized from workflow.globalState in PHTN-SCHEMA.json
    """
    # Core state (from workflow.globalState)
    workflow_id: Annotated[str, _last_value]
    execution_id: Annotated[str, _last_value]
    phtn_agent_id: Annotated[str, _last_value]

    # Lifecycle state (from stateManagement.lifecycleStates)
    lifecycle_state: Annotated[str, _last_value] = "RUNNING"

    # Organization context (from orchestrationMetadata)
    tenant_id: Annotated[str, _last_value] = ""
    project_id: Annotated[str, _last_value] = ""
    domain_id: Annotated[str, _last_value] = ""
    team_id: Annotated[str, _last_value] = ""

    # Input/Output
    input: Annotated[Dict[str, Any], _merge_dict] = Field(default_factory=dict)
    output: Annotated[Dict[str, Any], _merge_dict] = Field(default_factory=dict)

    # Execution context
    current_node: Annotated[str, _last_value] = ""
    visited_nodes: Annotated[List[str], _dedup_list] = Field(default_factory=list)
    step: Annotated[int, _take_max_int] = 0
    start_time: Annotated[str, _last_value] = ""
    end_time: Annotated[str, _last_value] = ""

    # Shared state between agents (ACCUMULATE pattern)
    shared_state: Annotated[Dict[str, Any], _merge_dict] = Field(default_factory=dict)
    context: Annotated[Dict[str, Any], _merge_dict] = Field(default_factory=dict)

    # Agent-specific outputs (keyed by agent name)
    agent_outputs: Annotated[Dict[str, Any], _merge_dict] = Field(default_factory=dict)

    # Parallel execution state
    parallel_results: Annotated[Dict[str, Any], _merge_dict] = Field(default_factory=dict)
    parallel_errors: Annotated[Dict[str, str], _merge_dict] = Field(default_factory=dict)

    # Error handling
    errors: Annotated[List[Dict[str, Any]], _concat_list] = Field(default_factory=list)
    warnings: Annotated[List[Dict[str, Any]], _concat_list] = Field(default_factory=list)

    # Metadata
    metadata: Annotated[Dict[str, Any], _merge_dict] = Field(default_factory=dict)

    # Tracing context (from observability.tracing)
    trace_id: Annotated[str, _last_value] = ""
    span_id: Annotated[str, _last_value] = ""
    parent_span_id: Annotated[str, _last_value] = ""

    # Cost tracking (for AIOps)
    token_usage: Annotated[Dict[str, Any], _merge_dict] = Field(default_factory=dict)
    estimated_cost: Annotated[float, _sum_float] = 0.0

    # Performance metrics
    node_durations: Annotated[Dict[str, float], _merge_dict] = Field(default_factory=dict)
    total_duration: Annotated[float, _take_max_float] = 0.0

    class Config:
        arbitrary_types_allowed = True

    def __add__(self, other: "WorkflowState") -> "WorkflowState":
        """Merge two WorkflowState objects from parallel branches.

        LangGraph calls ``a + b`` when fan-in branches return state updates.
        Strategy:
        - Dicts: deep-merge (other wins on key conflicts)
        - Lists: concatenate (errors, warnings, visited_nodes)
        - Scalars: take the value from ``other`` (last-write-wins)
        """
        merged = self.dict()
        other_dict = other.dict()

        for key in ("input", "output", "shared_state", "context",
                    "agent_outputs", "parallel_results", "parallel_errors",
                    "metadata", "token_usage", "node_durations"):
            base = merged.get(key) or {}
            incoming = other_dict.get(key) or {}
            merged[key] = {**base, **incoming}

        merged["errors"] = (merged.get("errors") or []) + (other_dict.get("errors") or [])
        merged["warnings"] = (merged.get("warnings") or []) + (other_dict.get("warnings") or [])
        seen: set = set()
        combined_visited: list = []
        for n in (merged.get("visited_nodes") or []) + (other_dict.get("visited_nodes") or []):
            if n not in seen:
                seen.add(n)
                combined_visited.append(n)
        merged["visited_nodes"] = combined_visited

        for key in ("workflow_id", "execution_id", "phtn_agent_id",
                    "lifecycle_state", "tenant_id", "project_id",
                    "domain_id", "team_id", "current_node",
                    "trace_id", "span_id", "parent_span_id", "start_time", "end_time"):
            val = other_dict.get(key)
            if val:
                merged[key] = val

        merged["step"] = max(merged.get("step", 0), other_dict.get("step", 0))
        merged["estimated_cost"] = (merged.get("estimated_cost") or 0.0) + (other_dict.get("estimated_cost") or 0.0)
        merged["total_duration"] = max(merged.get("total_duration", 0.0), other_dict.get("total_duration", 0.0))

        return WorkflowState(**merged)

    @classmethod
    def initialize_from_schema(
        cls,
        config: OrchestrationConfig,
        user_input: Dict[str, Any]
    ) -> "WorkflowState":
        """
        Initialize workflow state from PHTN-SCHEMA.json configuration.
        
        Uses:
        - workflow.globalState for initial values
        - orchestrationMetadata for org context
        - stateManagement.initialState for lifecycle
        
        Args:
            config: Orchestration configuration from schema
            user_input: User-provided input to the workflow
            
        Returns:
            Initialized WorkflowState
        """
        global_state = config.workflow.globalState or {}
        metadata = config.orchestrationMetadata
        state_mgmt = config.stateManagement
        
        # Generate execution ID and trace ID
        execution_id = str(uuid.uuid4())
        trace_id = str(uuid.uuid4()).replace("-", "")[:32]
        
        # Resolve template variables in globalState
        resolved_global_state = {}
        for key, value in global_state.items():
            if isinstance(value, str):
                if value == "${timestamp}":
                    resolved_global_state[key] = datetime.utcnow().isoformat()
                elif value == "${uuid}":
                    resolved_global_state[key] = str(uuid.uuid4())
                else:
                    resolved_global_state[key] = value
            else:
                resolved_global_state[key] = value
        
        return cls(
            # Core state
            workflow_id=config.workflowId,
            execution_id=resolved_global_state.get("execution_id", execution_id),
            phtn_agent_id=config.superAgent.phtnAgentId,
            
            # Lifecycle state
            lifecycle_state=state_mgmt.initialState if state_mgmt else "RUNNING",
            
            # Organization context
            tenant_id=resolved_global_state.get("tenant_id", metadata.tenantId or ""),
            project_id=resolved_global_state.get("project_id", ""),
            domain_id=metadata.domainId or "",
            team_id=metadata.teamId or "",
            
            # Input
            input=user_input,
            
            # Timestamps
            start_time=resolved_global_state.get("workflow_start_time", datetime.utcnow().isoformat()),
            
            # Tracing
            trace_id=trace_id,
            
            # Metadata
            metadata={
                "orchestration_name": metadata.name,
                "orchestration_version": metadata.version,
                "schema_version": config.schemaVersion,
                **resolved_global_state
            }
        )


class WorkflowBuilderV2:
    """
    Enhanced workflow builder with TRUE parallel execution support.
    
    Features:
    - Parallel node execution with BROADCAST/GATHER
    - Conditional routing based on state
    - DAG pattern support
    - OTEL instrumentation
    - Advanced error handling (FAIL_FAST, FAIL_SLOW, PARTIAL_SUCCESS)
    - Schema-driven configuration for timeouts, retries, and handoffs
    
    Configuration Sources (from PHTN-SCHEMA.json):
    - superAgent.configuration: Global timeouts, retry policies
    - subAgents[].endpoint.timeout: Per-agent timeouts
    - subAgents[].configuration.retryPolicy: Per-agent retry settings
    - workflow.nodes[].inputMapping: Input data transformation
    - workflow.nodes[].outputMapping: Output data mapping
    - workflow.nodes[].errorHandling: Error handling strategies
    - handoffStrategy: Data flow and context propagation
    """
    
    def __init__(
        self,
        config: OrchestrationConfig,
        orchestration_tracker=None,
        enable_otel: bool = True
    ):
        """
        Initialize enhanced workflow builder.
        
        Args:
            config: Orchestration configuration from PHTN-SCHEMA.json
            orchestration_tracker: Optional tracker for real-time status
            enable_otel: Enable OTEL instrumentation
        """
        self.config = config
        self.orchestration_tracker = orchestration_tracker
        self.enable_otel = enable_otel
        
        # Build agent and node maps
        self.sub_agents_map = {agent.id: agent for agent in config.subAgents}
        self.sub_agents_by_name = {agent.name: agent for agent in config.subAgents}
        self.nodes_map = {node.id: node for node in config.workflow.nodes}
        self.workflow_config = config.workflow
        self.handoff_strategy = config.handoffStrategy
        self.state_management = config.stateManagement
        
        # Extract super-agent configuration
        sa_config = config.superAgent.configuration or {}
        
        # Global timeout and retry settings (from superAgent.configuration)
        self.global_timeout = sa_config.get("timeout", 120)
        self.global_retry_config = RetryConfig.from_dict(sa_config.get("retryPolicy", {}))
        
        # Build per-agent timeout and retry configurations
        self.agent_timeouts = {}
        self.agent_retry_configs = {}
        for agent in config.subAgents:
            # Timeout from endpoint (in ms, convert to seconds)
            endpoint_timeout = agent.endpoint.timeout // 1000 if agent.endpoint.timeout else 30
            self.agent_timeouts[agent.id] = endpoint_timeout
            self.agent_timeouts[agent.name] = endpoint_timeout
            
            # Retry config from agent configuration
            agent_config = agent.configuration or {}
            retry_dict = agent_config.get("retryPolicy", {})
            self.agent_retry_configs[agent.id] = RetryConfig.from_dict(retry_dict)
            self.agent_retry_configs[agent.name] = self.agent_retry_configs[agent.id]
        
        # Context propagation headers (from handoffStrategy.contextPropagation)
        context_prop = config.handoffStrategy.contextPropagation or {}
        self.propagate_headers = context_prop.get("propagateHeaders", [
            "X-Request-ID", "X-Trace-ID", "X-Workflow-ID", "X-PHTN-Agent-ID"
        ])
        self.context_propagation_enabled = context_prop.get("enabled", True)
        
        # State sharing configuration
        state_sharing = config.handoffStrategy.stateSharing or {}
        self.state_sharing_enabled = state_sharing.get("enabled", True)
        self.state_sharing_ttl = state_sharing.get("ttlSeconds", 1800)
        
        # Initialize parallel executor
        max_concurrency = sa_config.get("maxConcurrentSubAgents", 10)
        self.parallel_executor = ParallelExecutor(
            max_concurrency=max_concurrency,
            default_timeout=self.global_timeout,
            failure_strategy=FailureStrategy.FAIL_SLOW
        )
        
        # Initialize A2A client factory for schema-driven sub-agent communication
        self.a2a_factory = A2AClientFactory(config)
        self._a2a_clients: Dict[str, A2AClient] = {}
        
        # =============================================================
        # Priority 1 Production Features
        # =============================================================
        
        # 1. Circuit Breaker - Initialize from superAgent.configuration.circuitBreaker
        circuit_breaker_config = sa_config.get("circuitBreaker", {})
        self.circuit_breaker_enabled = circuit_breaker_config.get("enabled", False)
        if self.circuit_breaker_enabled:
            cb_config = CircuitBreakerConfig.from_dict(circuit_breaker_config)
            self.circuit_breaker_manager = CircuitBreakerManager.get_instance(cb_config)
            logger.info(f"  Circuit Breaker: ENABLED (threshold={cb_config.failure_threshold}, timeout={cb_config.timeout_seconds}s)")
        else:
            self.circuit_breaker_manager = None
            logger.info(f"  Circuit Breaker: DISABLED")
        
        # 2. Schema Validator - Initialize for input/output validation
        self.schema_validator = get_schema_validator()
        self.input_validation_enabled = True  # Can be configured via schema
        self.output_validation_enabled = True
        logger.info(f"  Schema Validator: ENABLED (input={self.input_validation_enabled}, output={self.output_validation_enabled})")
        
        # 3. Budget Enforcer - Initialize from observability.costTracking
        observability_config = getattr(config, 'observability', None)
        cost_tracking = None
        if observability_config:
            cost_tracking = getattr(observability_config, 'costTracking', None)
        
        self.budget_enforcer_enabled = False
        if cost_tracking and hasattr(cost_tracking, 'enabled'):
            self.budget_enforcer_enabled = cost_tracking.enabled
        
        if self.budget_enforcer_enabled and cost_tracking:
            budget_limits_dict = getattr(cost_tracking, 'budgetLimits', None)
            if budget_limits_dict:
                # Convert Pydantic model to dict if needed
                if hasattr(budget_limits_dict, 'dict'):
                    budget_limits_dict = budget_limits_dict.dict()
                elif hasattr(budget_limits_dict, 'model_dump'):
                    budget_limits_dict = budget_limits_dict.model_dump()
            budget_limits = BudgetLimits.from_dict(budget_limits_dict or {})
            self.budget_enforcer = BudgetEnforcer.get_instance(budget_limits, enabled=True)
            logger.info(f"  Budget Enforcer: ENABLED (max_tokens/req={budget_limits.max_tokens_per_request}, max_cost/req=${budget_limits.max_cost_per_request})")
        else:
            self.budget_enforcer = get_budget_enforcer()  # Get default instance
            self.budget_enforcer.enabled = False
            logger.info(f"  Budget Enforcer: DISABLED (costTracking not configured in schema)")
        
        # Current request budget tracker (set per-request)
        self._current_budget_tracker: Optional[RequestBudgetTracker] = None
        
        # =============================================================
        # Priority 2: Orchestration Controller
        # =============================================================
        
        # Get max steps from config
        max_steps = sa_config.get("maxStepsPerRequest", 50)
        
        # Build degradation config
        degradation_dict = sa_config.get("degradation", {})
        degradation_config = DegradationConfig.from_dict(degradation_dict, config.subAgents)
        
        # Initialize orchestration controller
        self.orchestration_controller = OrchestrationController(
            timeout_seconds=self.global_timeout,
            max_steps=max_steps,
            degradation_config=degradation_config
        )
        
        # Kill switch configuration
        kill_switch_config = sa_config.get("killSwitch", {})
        self.kill_switch_enabled = kill_switch_config.get("enabled", True)
        self.graceful_shutdown_seconds = kill_switch_config.get("gracefulShutdownSeconds", 5)
        self.preserve_partial_results = kill_switch_config.get("preservePartialResults", True)
        
        logger.info(f"  Priority 2 - Orchestration Controller: ENABLED")
        logger.info(f"    Global Timeout Kill Switch: {self.kill_switch_enabled} ({self.global_timeout}s)")
        logger.info(f"    Tiered Degradation: {degradation_config.enabled}")
        logger.info(f"    Step Budget: max_steps={max_steps}")
        logger.info(f"    Critical Agents: {list(degradation_config.critical_agents)}")
        
        # =============================================================
        # Governance Enforcement (v17 schema-driven)
        # =============================================================
        catalog = getattr(config, 'catalogAssociations', None)
        gov_policies = getattr(catalog, 'policies', []) if catalog else []
        gov_guardrails = getattr(catalog, 'guardrails', []) if catalog else []
        self.governance_enabled = bool(gov_policies or gov_guardrails)
        self.governance_enforcer: Optional[GovernanceEnforcer] = None
        if self.governance_enabled:
            self.governance_enforcer = GovernanceEnforcer(
                policies=gov_policies,
                guardrails=gov_guardrails,
                enabled=True,
                fail_mode=sa_config.get("governanceFailMode", "open"),
            )
            logger.info(f"  Governance Enforcer: ENABLED ({len(gov_policies)} policies, {len(gov_guardrails)} guardrails)")
        else:
            logger.info(f"  Governance Enforcer: DISABLED (no catalogAssociations in schema)")
        
        # Analyze workflow structure
        self.parallel_groups = self._identify_parallel_groups()
        
        logger.info(f"WorkflowBuilderV2 initialized for: {config.orchestrationMetadata.name}")
        logger.info(f"  Pattern: {config.superAgent.orchestrationPattern}")
        logger.info(f"  Parallel Groups: {len(self.parallel_groups)}")
        logger.info(f"  Total Nodes: {len(config.workflow.nodes)}")
        logger.info(f"  Total Agents: {len(config.subAgents)}")
        logger.info(f"  Global Timeout: {self.global_timeout}s")
        logger.info(f"  Global Retry: enabled={self.global_retry_config.enabled}, max={self.global_retry_config.max_retries}")
        logger.info(f"  Handoff: {config.handoffStrategy.type}, flow={config.handoffStrategy.dataFlow}")
        logger.info(f"  Context Propagation: {self.context_propagation_enabled}")
        logger.info(f"  A2A Client Factory: initialized")
    
    def create_initial_state(self, user_input: Dict[str, Any]) -> WorkflowState:
        """
        Create initial workflow state from schema configuration.
        
        This method uses workflow.globalState and other schema properties
        to initialize the state properly.
        
        Args:
            user_input: User-provided input to the workflow
            
        Returns:
            Initialized WorkflowState
        """
        return WorkflowState.initialize_from_schema(self.config, user_input)
    
    def get_agent_timeout(self, agent_id: str) -> int:
        """
        Get timeout for a specific agent.
        
        Priority:
        1. Node-specific timeout (workflow.nodes[].timeout)
        2. Agent endpoint timeout (subAgents[].endpoint.timeout)
        3. Global timeout (superAgent.configuration.timeout)
        
        Args:
            agent_id: Agent ID or name
            
        Returns:
            Timeout in seconds
        """
        return self.agent_timeouts.get(agent_id, self.global_timeout)
    
    def get_agent_retry_config(self, agent_id: str) -> RetryConfig:
        """
        Get retry configuration for a specific agent.
        
        Priority:
        1. Agent-specific retry (subAgents[].configuration.retryPolicy)
        2. Global retry (superAgent.configuration.retryPolicy)
        
        Args:
            agent_id: Agent ID or name
            
        Returns:
            RetryConfig instance
        """
        return self.agent_retry_configs.get(agent_id, self.global_retry_config)
    
    def get_a2a_client(self, agent_id: str) -> Optional[A2AClient]:
        """
        Get or create A2A client for a specific agent.
        
        Uses the A2A client factory to create properly configured clients
        with authentication, timeouts, and headers from the schema.
        
        Args:
            agent_id: Agent ID or name
            
        Returns:
            Configured A2AClient or None if agent not found
        """
        if agent_id in self._a2a_clients:
            return self._a2a_clients[agent_id]
        
        client = self.a2a_factory.get_client(agent_id)
        if client:
            self._a2a_clients[agent_id] = client
            # Also cache by name if we have the config
            if client.config:
                self._a2a_clients[client.config.agent_name] = client
        
        return client
    
    async def health_check_all_agents(self) -> Dict[str, Dict[str, Any]]:
        """
        Perform health check on all configured sub-agents.
        
        Returns:
            Dictionary of agent_id -> health check result
        """
        return await self.a2a_factory.health_check_all()
    
    def _identify_parallel_groups(self) -> Dict[str, List[str]]:
        """
        Identify parallel execution groups from workflow structure.
        
        Looks for PARALLEL nodes and their connected AGENT nodes.
        Also checks for 'parallelAgents' field directly on PARALLEL nodes.
        
        Returns:
            Dict mapping parallel_node_id to list of agent_node_ids (or agent IDs)
        """
        parallel_groups = {}
        
        for node in self.workflow_config.nodes:
            if node.type == "PARALLEL":
                connected_agents = []
                
                # First, check if node has parallelAgents field directly (now a proper field)
                if node.parallelAgents and isinstance(node.parallelAgents, list):
                    connected_agents = list(node.parallelAgents)
                    logger.info(
                        f"  Found parallel group '{node.id}' with {len(connected_agents)} agents from parallelAgents field: {node.parallelAgents}"
                    )
                
                # Also check in configuration dict (fallback)
                if not connected_agents and node.configuration:
                    parallel_agents_list = node.configuration.get('parallelAgents')
                    if parallel_agents_list and isinstance(parallel_agents_list, list):
                        connected_agents = list(parallel_agents_list)
                        logger.info(
                            f"  Found parallel group '{node.id}' with {len(connected_agents)} agents from configuration.parallelAgents"
                        )
                
                # Fallback: Check edges from the PARALLEL node to AGENT nodes
                if not connected_agents:
                    potential_agents = []
                    for edge in self.workflow_config.edges:
                        if edge.source == node.id:
                            target_node = self.nodes_map.get(edge.target)
                            if target_node and target_node.type == "AGENT":
                                potential_agents.append(edge.target)
                    
                    if potential_agents:
                        # Check if all potential agents converge to the same target (fan-out/fan-in)
                        convergence_targets = {}
                        for agent_id in potential_agents:
                            agent_targets = [
                                e.target for e in self.workflow_config.edges
                                if e.source == agent_id and e.target != node.id
                            ]
                            convergence_targets[agent_id] = set(agent_targets)
                        
                        all_targets = set()
                        for targets in convergence_targets.values():
                            all_targets.update(targets)
                        
                        if len(all_targets) <= 1:
                            # All agents converge to the same node (or have no outgoing edges)
                            # This is the standard parallel fan-out/fan-in pattern
                            connected_agents = list(potential_agents)
                            convergence_node = all_targets.pop() if all_targets else None
                            logger.info(
                                f"  Found parallel group '{node.id}' with {len(connected_agents)} "
                                f"agents from edges (convergence: {convergence_node})"
                            )
                        else:
                            # Agents go to different targets - not a simple parallel group
                            logger.info(
                                f"  PARALLEL node '{node.id}' has edges to {potential_agents} "
                                f"but they diverge to different targets {all_targets} - treating as sequential flow"
                            )
                
                if connected_agents:
                    parallel_groups[node.id] = connected_agents
                else:
                    logger.warning(f"  ⚠️ PARALLEL node '{node.id}' has no agents defined!")
        
        return parallel_groups
    
    def build(self) -> StateGraph:
        """
        Build LangGraph StateGraph with parallel execution support.
        
        Returns:
            Compiled StateGraph ready for execution
        """
        logger.info("🏗️  Building enhanced LangGraph workflow (v2)...")
        
        # Create graph
        graph = StateGraph(WorkflowState)
        
        # Track which nodes are part of parallel groups
        parallel_agent_nodes = set()
        for agents in self.parallel_groups.values():
            parallel_agent_nodes.update(agents)
        
        # Add nodes
        for node_config in self.workflow_config.nodes:
            if node_config.type in ["START", "END"]:
                continue
            
            # Skip individual AGENT nodes that are part of parallel groups
            # They will be executed by the PARALLEL node handler
            if node_config.id in parallel_agent_nodes:
                logger.info(f"  ⏭️  Skipping {node_config.id} (part of parallel group)")
                continue
            
            handler = self._create_node_handler(node_config)
            graph.add_node(node_config.id, handler)
            logger.info(f"  ✅ Added node: {node_config.id} ({node_config.type})")
        
        # Add edges (with special handling for parallel groups)
        self._add_edges(graph, parallel_agent_nodes)
        
        # Compile graph
        compiled_graph = graph.compile()
        logger.info("✅ Enhanced LangGraph workflow built successfully (v2)")
        
        return compiled_graph
    
    def _add_edges(self, graph: StateGraph, parallel_agent_nodes: Set[str]):
        """Add edges with special handling for parallel groups."""
        
        # Track edges to skip (those connecting to/from parallel agent nodes)
        skip_edges = set()
        
        # For each parallel group, find the convergence point
        parallel_convergence = {}
        parallel_edge_added = set()
        for parallel_node_id, agent_ids_or_node_ids in self.parallel_groups.items():
            # Check if these are direct agent IDs (from parallelAgents field) or node IDs
            first_item = agent_ids_or_node_ids[0] if agent_ids_or_node_ids else None
            is_direct_agent_ids = first_item and first_item in self.sub_agents_map
            
            if is_direct_agent_ids:
                # Using parallelAgents field - find edge from the PARALLEL node itself
                for edge in self.workflow_config.edges:
                    if edge.source == parallel_node_id:
                        parallel_convergence[parallel_node_id] = edge.target
                        logger.info(f"  Found convergence for parallel group '{parallel_node_id}' from PARALLEL node edge: → {edge.target}")
                        break
            else:
                # Edge-based: agents are node IDs with their own edges - find common convergence target
                convergence_targets = None
                
                for agent_node_id in agent_ids_or_node_ids:
                    targets = {
                        edge.target for edge in self.workflow_config.edges
                        if edge.source == agent_node_id
                    }
                    
                    if convergence_targets is None:
                        convergence_targets = targets
                    else:
                        convergence_targets = convergence_targets.intersection(targets)
                    
                    # Mark agent outgoing edges to skip (handled by PARALLEL handler)
                    for edge in self.workflow_config.edges:
                        if edge.source == agent_node_id:
                            skip_edges.add((edge.source, edge.target))
                
                # Mark edges from PARALLEL node to its agent nodes to skip (avoid LangGraph duplicates)
                for edge in self.workflow_config.edges:
                    if edge.source == parallel_node_id and edge.target in agent_ids_or_node_ids:
                        skip_edges.add((edge.source, edge.target))
                
                # Store convergence point
                if convergence_targets:
                    parallel_convergence[parallel_node_id] = list(convergence_targets)[0]
                    logger.info(f"  Found convergence for parallel group '{parallel_node_id}' from agent edges: → {parallel_convergence[parallel_node_id]}")
        
        # Add explicit edges from PARALLEL nodes to their convergence points
        for parallel_node_id, convergence_target in parallel_convergence.items():
            graph.add_edge(parallel_node_id, convergence_target)
            logger.info(f"  ✅ Added edge: {parallel_node_id} (parallel) → {convergence_target}")
        
        # Determine entry point - handle special 'start' marker
        start_node = self.workflow_config.startNode
        entry_point = None
        
        # If startNode is 'start', find the actual first node from edges
        if start_node and start_node.lower() == 'start':
            for edge in self.workflow_config.edges:
                if edge.source.lower() == 'start':
                    entry_point = edge.target
                    break
        else:
            # startNode is an actual node
            entry_point = start_node
        
        if entry_point:
            graph.set_entry_point(entry_point)
            logger.info(f"  ✅ Set entry point: {entry_point}")
        
        # Determine end node - handle special 'end' marker
        end_node = self.workflow_config.endNode
        actual_end_node = None
        
        if end_node and end_node.lower() == 'end':
            # Find the node that points to 'end'
            for edge in self.workflow_config.edges:
                if edge.target.lower() == 'end':
                    actual_end_node = edge.source
                    break
        else:
            actual_end_node = end_node
        
        # Build a set of END-type nodes that should map to LangGraph's END
        end_nodes = set()
        for node_config in self.workflow_config.nodes:
            if node_config.type == "END":
                end_nodes.add(node_config.id)
        logger.info(f"  END nodes that map to LangGraph END: {end_nodes}")
        
        # Helper function to resolve target - map END nodes to LangGraph END
        def resolve_target(target: str) -> str:
            return END if target in end_nodes else target
        
        # Group conditional edges by source node to handle multiple branches
        conditional_edges_by_source = {}
        direct_edges = []
        
        for edge_config in self.workflow_config.edges:
            source = edge_config.source
            target = edge_config.target
            
            # Skip edges from/to special 'start' and 'end' markers
            if source.lower() == 'start' or target.lower() == 'end':
                continue
            
            # Skip edges from parallel agent nodes
            if (source, target) in skip_edges:
                continue
            
            # Handle edges from PARALLEL nodes to convergence point
            if source in self.parallel_groups:
                if source not in parallel_edge_added:
                    convergence = parallel_convergence.get(source)
                    if convergence:
                        graph.add_edge(source, convergence)
                        logger.info(f"  ✅ Added edge: {source} (parallel) → {convergence}")
                    else:
                        graph.add_edge(source, target)
                        logger.info(f"  ✅ Added edge: {source} (parallel, direct) → {target}")
                    parallel_edge_added.add(source)
                continue
            
            # Group conditional edges by source, collect direct edges separately
            if edge_config.condition:
                if source not in conditional_edges_by_source:
                    conditional_edges_by_source[source] = []
                conditional_edges_by_source[source].append(edge_config)
            else:
                direct_edges.append(edge_config)
        
        # Add direct edges
        for edge_config in direct_edges:
            resolved_target = resolve_target(edge_config.target)
            graph.add_edge(edge_config.source, resolved_target)
            target_display = "END" if resolved_target == END else edge_config.target
            logger.info(f"  ✅ Added edge: {edge_config.source} → {target_display}")
        
        # Add conditional edges (grouped by source to avoid duplicate branch names)
        for source, edges in conditional_edges_by_source.items():
            if len(edges) == 1:
                # Single conditional edge - use simple handler
                edge_config = edges[0]
                resolved_target = resolve_target(edge_config.target)
                condition_handler = self._create_condition_handler(edge_config)
                graph.add_conditional_edges(
                    source,
                    condition_handler,
                    {
                        edge_config.label or "default": resolved_target,
                        "fallback": END
                    }
                )
                target_display = "END" if resolved_target == END else edge_config.target
                logger.info(
                    f"  ✅ Added conditional edge: {source} → {target_display} "
                    f"(condition: {edge_config.condition})"
                )
            else:
                # Multiple conditional edges from same source - create multi-branch handler
                condition_handler = self._create_multi_branch_condition_handler(source, edges, end_nodes)
                branch_map = {}
                for edge in edges:
                    label = edge.label or edge.target.replace("_node", "")
                    resolved_target = resolve_target(edge.target)
                    branch_map[label] = resolved_target
                # Add fallback to END
                branch_map["__end__"] = END
                
                graph.add_conditional_edges(
                    source,
                    condition_handler,
                    branch_map
                )
                targets = [e.target for e in edges]
                logger.info(
                    f"  ✅ Added multi-branch conditional edge: {source} → {targets}"
                )
        
        # Add edge from actual end node to END (only if not already an END node)
        if actual_end_node and actual_end_node not in end_nodes:
            graph.add_edge(actual_end_node, END)
            logger.info(f"  ✅ Added edge: {actual_end_node} → END")
    
    def _get_first_node_after_start(self) -> Optional[str]:
        """Get the first node after START node."""
        for edge in self.workflow_config.edges:
            if edge.source == self.workflow_config.startNode:
                return edge.target
        return None
    
    def _create_node_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler function for a workflow node."""
        node_type = node_config.type
        
        if node_type == "AGENT":
            return self._create_agent_handler(node_config)
        elif node_type == "HUMAN_IN_THE_LOOP":
            # HITL nodes are treated as special agents with longer timeouts
            return self._create_hitl_handler(node_config)
        elif node_type == "CONDITION":
            return self._create_condition_node_handler(node_config)
        elif node_type == "PARALLEL":
            # Check if this PARALLEL node has its own agentId and parallelSkills
            # In that case, it's a single agent that runs skills in parallel internally,
            # not a parallel orchestration of multiple agents
            if node_config.agentId and node_config.parallelSkills:
                # Check if there are no agents in the parallel group for this node
                if node_config.id not in self.parallel_groups or not self.parallel_groups[node_config.id]:
                    logger.info(
                        f"  PARALLEL node '{node_config.id}' has agentId and parallelSkills - "
                        f"treating as single agent with internal parallel execution"
                    )
                    return self._create_agent_handler(node_config)
            return self._create_parallel_handler(node_config)
        elif node_type == "TRANSFORM":
            return self._create_transform_handler(node_config)
        elif node_type == "LOOP":
            return self._create_loop_handler(node_config)
        else:
            raise ValueError(f"Unsupported node type: {node_type}")
    
    def _create_hitl_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """
        Create handler for HUMAN_IN_THE_LOOP node.
        
        HITL nodes are similar to agent nodes but:
        - Have longer default timeouts (for human response time)
        - Handle PENDING responses by creating workflow checkpoints
        - Support conditional bypass if already approved
        - Pass HITL-specific config from schema to the agent
        
        When the HITL agent returns PENDING:
        - A checkpoint is created in the state store (Redis)
        - The workflow pauses until webhook callback
        - The approval result is injected into shared_state when resumed
        """
        agent_id = node_config.agentId
        agent_config = self.sub_agents_map.get(agent_id)
        
        if not agent_config:
            raise ValueError(f"HITL Agent {agent_id} not found in configuration")
        
        agent_name = agent_config.name
        
        # Get HITL-specific configuration from multiple sources
        # Priority: node.hitlConfiguration > agent.configuration.hitlConfig > superAgent.configuration.humanInTheLoop
        node_hitl_config = node_config.hitlConfiguration or {}
        agent_hitl_config = (agent_config.configuration or {}).get('hitlConfig', {})
        super_hitl_config = (self.config.superAgent.configuration or {}).get('humanInTheLoop', {})
        
        # Merge configurations (node > agent > super-agent)
        merged_hitl_config = {**super_hitl_config, **agent_hitl_config, **node_hitl_config}
        
        wait_for_approval = merged_hitl_config.get('waitForApproval', True)
        
        # Extract demo_mode from configuration or environment
        # Default to False for real HITL approval workflow
        # Set HITL_DEMO_MODE=true or demoMode=true in schema to enable auto-approval
        import os
        demo_mode = merged_hitl_config.get('demoMode', 
                        os.environ.get('HITL_DEMO_MODE', 'false').lower() == 'true')
        
        # Extract timeout from configuration (seconds)
        # Priority: node timeout > hitlConfig.timeoutSeconds > superAgent.humanInTheLoop.approvalTimeoutSeconds
        if node_config.timeout:
            timeout_seconds = node_config.timeout
        else:
            timeout_seconds = merged_hitl_config.get('timeoutSeconds',
                                merged_hitl_config.get('approvalTimeoutSeconds', 180))
        
        # Polling configuration for waiting on approval
        polling_interval = merged_hitl_config.get('pollingIntervalSeconds', 5)
        max_poll_attempts = timeout_seconds // polling_interval
        
        # Auto-approve configuration
        auto_approve_config = merged_hitl_config.get('autoApproveConditions', {})
        auto_approve_enabled = auto_approve_config.get('enabled', False)
        
        logger.info(f"🧑‍💼 Creating HITL handler for: {agent_name}")
        logger.info(f"   Demo Mode: {demo_mode}")
        logger.info(f"   Timeout: {timeout_seconds}s")
        logger.info(f"   Auto-Approve: {auto_approve_enabled}")
        logger.info(f"   Wait for Approval: {wait_for_approval}")
        logger.info(f"   Polling Interval: {polling_interval}s")
        
        async def hitl_handler(state: WorkflowState) -> WorkflowState:
            """Execute HITL agent and handle PENDING responses with checkpointing."""
            logger.info(f"🧑‍💼 Executing Human-in-the-Loop: {agent_name}")
            logger.info(f"   Wait for approval: {wait_for_approval}")
            logger.info(f"   Demo mode: {demo_mode}")
            logger.info(f"   Timeout: {timeout_seconds}s")
            
            # Build HITL-specific input to pass to the agent
            hitl_input_config = {
                'demo_mode': demo_mode,
                'timeout_seconds': timeout_seconds,
                'auto_approve_enabled': auto_approve_enabled,
                'execution_id': state.execution_id,
                'workflow_id': state.workflow_id,
                'correlation_id': state.trace_id,
                # Pass full config for advanced scenarios
                'hitl_config': merged_hitl_config
            }
            
            # OTEL tracing
            otel = get_otel() if self.enable_otel else None
            
            if otel:
                with otel.trace_agent_execution(
                    agent_id=agent_id,
                    agent_name=agent_name,
                    agent_type="HUMAN_IN_THE_LOOP",
                    node_id=node_config.id
                ):
                    new_state = await self._execute_agent(
                        state, node_config, agent_config,
                        hitl_input_config=hitl_input_config
                    )
            else:
                new_state = await self._execute_agent(
                    state, node_config, agent_config,
                    hitl_input_config=hitl_input_config
                )
            
            # Check if HITL agent returned PENDING
            approval_result = new_state.shared_state.get('approval_result', {})
            decision = approval_result.get('decision', '').upper()
            
            if decision == 'PENDING' and wait_for_approval:
                logger.info(f"⏳ HITL agent returned PENDING - workflow will wait for approval")
                
                # Get approval details for checkpoint
                approval_id = approval_result.get('approval_id')
                approval_url = approval_result.get('approval_url')
                dashboard_url = approval_result.get('dashboard_url')
                
                logger.info(f"   Approval ID: {approval_id}")
                logger.info(f"   Dashboard URL: {dashboard_url}")
                logger.info(f"   Polling for approval (interval: {polling_interval}s, max: {max_poll_attempts} attempts)")
                
                # Poll the HITL agent for approval status
                # In demo mode this completes quickly, in real mode it waits
                import httpx
                hitl_endpoint = agent_config.endpoint.url
                
                for attempt in range(1, int(max_poll_attempts) + 1):
                    await asyncio.sleep(polling_interval)
                    
                    try:
                        async with httpx.AsyncClient(timeout=10.0) as client:
                            response = await client.get(f"{hitl_endpoint}/api/approvals/{approval_id}")
                            
                            if response.status_code == 200:
                                approval_data = response.json()
                                current_status = approval_data.get('approval', {}).get('status', 'PENDING')
                                
                                if current_status in ['APPROVED', 'REJECTED', 'TIMEOUT']:
                                    logger.info(f"✅ Approval decision received: {current_status}")
                                    
                                    # Update shared state with final decision
                                    new_state.shared_state['approval_result'] = {
                                        'decision': current_status,
                                        'approval_id': approval_id,
                                        'approver': approval_data.get('approval', {}).get('approver', {}),
                                        'comments': approval_data.get('approval', {}).get('comments', ''),
                                        'decision_timestamp': approval_data.get('approval', {}).get('decision_timestamp')
                                    }
                                    break
                                else:
                                    logger.debug(f"   Poll {attempt}/{max_poll_attempts}: Still PENDING...")
                            else:
                                logger.warning(f"   Poll {attempt}: HITL agent returned {response.status_code}")
                                
                    except Exception as e:
                        logger.warning(f"   Poll {attempt}: Error polling HITL agent: {e}")
                else:
                    # Polling exhausted without decision
                    logger.warning(f"⏰ HITL approval timed out after {timeout_seconds}s")
                    new_state.shared_state['approval_result'] = {
                        'decision': 'TIMEOUT',
                        'approval_id': approval_id,
                        'timeout_at': datetime.utcnow().isoformat(),
                        'message': f'Approval timed out after {timeout_seconds} seconds'
                    }
            
            return new_state
        
        return hitl_handler
    
    def _create_agent_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler for AGENT node (sequential execution)."""
        agent_id = node_config.agentId
        agent_config = self.sub_agents_map.get(agent_id)
        
        if not agent_config:
            raise ValueError(f"Agent {agent_id} not found in configuration")
        
        agent_name = agent_config.name
        
        async def agent_handler(state: WorkflowState) -> WorkflowState:
            """Execute single agent."""
            logger.info(f"🚀 Executing agent: {agent_name}")
            
            # OTEL tracing
            otel = get_otel() if self.enable_otel else None
            
            if otel:
                with otel.trace_agent_execution(
                    agent_id=agent_id,
                    agent_name=agent_name,
                    agent_type=agent_config.type,
                    node_id=node_config.id
                ):
                    return await self._execute_agent(state, node_config, agent_config)
            else:
                return await self._execute_agent(state, node_config, agent_config)
        
        return agent_handler
    
    async def _execute_agent(
        self,
        state: WorkflowState,
        node_config: WorkflowNodeConfig,
        agent_config: SubAgentConfig,
        hitl_input_config: Optional[Dict[str, Any]] = None
    ) -> WorkflowState:
        """
        Execute a single agent with schema-driven error handling.
        
        Uses configuration from:
        - workflow.nodes[].timeout: Node-specific timeout
        - workflow.nodes[].inputMapping: Input data transformation
        - workflow.nodes[].outputMapping: Output data mapping
        - workflow.nodes[].errorHandling: Error handling strategy (SKIP/FAIL)
        - subAgents[].endpoint.timeout: Agent endpoint timeout
        - subAgents[].configuration.retryPolicy: Agent retry settings
        
        Priority 1 Production Features:
        - Circuit Breaker: Prevents calling unhealthy agents
        - Schema Validation: Validates input/output against JSON Schema
        - Budget Enforcement: Tracks and limits token/cost usage
        
        Args:
            state: Current workflow state
            node_config: Workflow node configuration
            agent_config: Sub-agent configuration
            hitl_input_config: Optional HITL-specific configuration to merge into input
                              (only provided for HUMAN_IN_THE_LOOP nodes)
        """
        agent_name = agent_config.name
        agent_id = agent_config.id
        node_start_time = datetime.utcnow()
        execution_id = state.execution_id
        
        # =============================================================
        # PRIORITY 2: PRE-EXECUTION CHECKS
        # =============================================================
        
        # Get agent priority from config
        agent_priority = AgentPriority.NORMAL
        agent_config_dict = agent_config.configuration or {}
        if isinstance(agent_config_dict, dict):
            priority_str = agent_config_dict.get("priority", "normal")
        else:
            priority_str = getattr(agent_config_dict, 'priority', 'normal') or 'normal'
        try:
            agent_priority = AgentPriority(priority_str.lower())
        except ValueError:
            agent_priority = AgentPriority.NORMAL
        
        # Check if we can execute (step budget, degradation, timeout)
        can_execute, block_reason = self.orchestration_controller.pre_agent_check(
            execution_id=execution_id,
            agent_id=agent_id,
            agent_name=agent_name,
            priority=agent_priority
        )
        
        if not can_execute:
            logger.warning(f"⏭️  Agent {agent_name} blocked by Priority 2 check: {block_reason}")
            
            # Handle based on block reason
            if "timeout" in block_reason.lower():
                state.errors.append({
                    "agent": agent_name,
                    "error": "Global orchestration timeout exceeded",
                    "strategy": "TIMEOUT",
                    "priority2_feature": "kill_switch"
                })
            elif "step budget" in block_reason.lower():
                state.errors.append({
                    "agent": agent_name,
                    "error": block_reason,
                    "strategy": "BUDGET_EXCEEDED",
                    "priority2_feature": "step_budget"
                })
            elif "degradation" in block_reason.lower():
                state.warnings.append({
                    "agent": agent_name,
                    "warning": block_reason,
                    "priority": agent_priority.value,
                    "priority2_feature": "degradation"
                })
            
            if self.orchestration_tracker:
                self.orchestration_tracker.update_agent_status(agent_name, "skipped")
            
            return state
        
        # Record agent start (consumes step budget)
        self.orchestration_controller.record_agent_start(
            execution_id=execution_id,
            agent_id=agent_id,
            agent_name=agent_name,
            priority=agent_priority
        )
        
        # Update tracker
        if self.orchestration_tracker:
            self.orchestration_tracker.update_agent_status(agent_name, "processing")
            # Small delay to ensure SSE catches the status update
            await asyncio.sleep(0.05)
        
        try:
            # =============================================================
            # CIRCUIT BREAKER CHECK - Priority 1 Feature
            # =============================================================
            if self.circuit_breaker_enabled and self.circuit_breaker_manager:
                try:
                    self.circuit_breaker_manager.allow_request(agent_id, agent_name)
                    logger.debug(f"🔌 Circuit breaker: Request allowed for {agent_name}")
                except CircuitBreakerOpenError as e:
                    logger.error(f"🔴 Circuit breaker OPEN for {agent_name}: {e.message}")
                    # Handle based on error strategy
                    error_strategy = (
                        node_config.errorHandling.get("strategy", "FAIL")
                        if node_config.errorHandling else "FAIL"
                    )
                    if error_strategy == "SKIP":
                        logger.warning(f"⚠️  Skipping agent {agent_name} due to open circuit")
                        state.errors.append({
                            "agent": agent_name,
                            "error": str(e),
                            "strategy": "SKIP",
                            "circuit_breaker": True
                        })
                        if self.orchestration_tracker:
                            self.orchestration_tracker.update_agent_status(agent_name, "skipped")
                        return state
                    else:
                        raise
            
            # =============================================================
            # BUDGET CHECK - Priority 1 Feature
            # =============================================================
            if self._current_budget_tracker:
                can_proceed, reason = self._current_budget_tracker.check_can_proceed()
                if not can_proceed:
                    logger.error(f"💰 Budget exceeded for {agent_name}: {reason}")
                    raise BudgetExceededError(
                        budget_type=None,
                        scope=None,
                        limit=0,
                        current=0,
                        message=f"Budget exceeded before calling {agent_name}: {reason}"
                    )
            
            # Apply input mapping using JMESPath (from workflow.nodes[].inputMapping)
            agent_input = self._apply_input_mapping(state, node_config.inputMapping or {})
            
            # =============================================================
            # MULTIMODAL INPUT PROCESSING - v4 Schema Support
            # =============================================================
            # Check if agent accepts multimodal input and process accordingly
            try:
                from .content_types import (
                    is_multimodal_input,
                    parse_multimodal_input,
                    validate_multimodal_input,
                    MultimodalInput
                )
                from .otel_content_types import (
                    create_multimodal_input_attributes,
                    get_content_type_metrics
                )
                
                # Check if input schema has multimodal enabled
                input_schema = agent_config.inputSchema
                multimodal_config = None
                
                if input_schema:
                    if hasattr(input_schema, 'multimodal'):
                        multimodal_config = input_schema.multimodal
                    elif isinstance(input_schema, dict):
                        multimodal_config = input_schema.get('multimodal')
                
                # Check if input is multimodal format
                if is_multimodal_input(agent_input):
                    multimodal_input = parse_multimodal_input(agent_input)
                    
                    logger.info(f"🎨 Multimodal input detected for {agent_name}")
                    logger.info(f"   Parts: {len(multimodal_input.parts)}")
                    logger.info(f"   Content types: {multimodal_input.get_content_types()}")
                    logger.info(f"   Total size: {multimodal_input.get_total_size()} bytes")
                    
                    # Validate multimodal input if config is present
                    if multimodal_config:
                        allowed_types = None
                        if hasattr(multimodal_config, 'allowedTypes'):
                            allowed_types = multimodal_config.allowedTypes
                        elif isinstance(multimodal_config, dict):
                            allowed_types = multimodal_config.get('allowedTypes')
                        
                        image_config = None
                        if hasattr(multimodal_config, 'imageConfig'):
                            image_config = multimodal_config.imageConfig
                        elif isinstance(multimodal_config, dict):
                            image_config = multimodal_config.get('imageConfig')
                        
                        audio_config = None
                        if hasattr(multimodal_config, 'audioConfig'):
                            audio_config = multimodal_config.audioConfig
                        elif isinstance(multimodal_config, dict):
                            audio_config = multimodal_config.get('audioConfig')
                        
                        video_config = None
                        if hasattr(multimodal_config, 'videoConfig'):
                            video_config = multimodal_config.videoConfig
                        elif isinstance(multimodal_config, dict):
                            video_config = multimodal_config.get('videoConfig')
                        
                        validation_result = validate_multimodal_input(
                            multimodal_input,
                            allowed_types=allowed_types,
                            image_config=image_config,
                            audio_config=audio_config,
                            video_config=video_config
                        )
                        
                        if validation_result.get("errors"):
                            for error in validation_result["errors"]:
                                logger.error(f"❌ Multimodal validation error: {error}")
                                state.errors.append({
                                    "agent": agent_name,
                                    "type": "multimodal_validation",
                                    "error": error
                                })
                        
                        if validation_result.get("warnings"):
                            for warning in validation_result["warnings"]:
                                logger.warning(f"⚠️  Multimodal validation warning: {warning}")
                                state.warnings.append({
                                    "agent": agent_name,
                                    "type": "multimodal_validation",
                                    "warning": warning
                                })
                    
                    # Add OTEL attributes for multimodal input
                    try:
                        from opentelemetry import trace as otel_trace
                        current_span = otel_trace.get_current_span()
                        
                        if current_span and current_span.is_recording():
                            image_parts = multimodal_input.get_image_parts()
                            audio_parts = multimodal_input.get_audio_parts()
                            video_parts = multimodal_input.get_video_parts()
                            text_parts = multimodal_input.get_text_parts()
                            
                            mm_attrs = create_multimodal_input_attributes(
                                is_multimodal=True,
                                part_count=len(multimodal_input.parts),
                                content_types=multimodal_input.get_content_types(),
                                primary_type=multimodal_input.primaryType.value if hasattr(multimodal_input.primaryType, 'value') else str(multimodal_input.primaryType),
                                total_size_bytes=multimodal_input.get_total_size(),
                                has_images=len(image_parts) > 0,
                                has_audio=len(audio_parts) > 0,
                                has_video=len(video_parts) > 0,
                                has_text=len(text_parts) > 0,
                                image_count=len(image_parts),
                                audio_count=len(audio_parts),
                                video_count=len(video_parts),
                                text_count=len(text_parts)
                            )
                            
                            for key, value in mm_attrs.items():
                                current_span.set_attribute(key, value)
                            
                            # Add event for multimodal input
                            current_span.add_event(
                                "multimodal.input.processed",
                                attributes={
                                    "part_count": len(multimodal_input.parts),
                                    "content_types": ",".join(multimodal_input.get_content_types()),
                                    "total_size_bytes": multimodal_input.get_total_size()
                                }
                            )
                        
                        # Record multimodal metrics
                        content_metrics = get_content_type_metrics()
                        if content_metrics and hasattr(content_metrics, 'record_multimodal_input'):
                            content_metrics.record_multimodal_input(
                                agent_name=agent_name,
                                part_count=len(multimodal_input.parts),
                                content_types=multimodal_input.get_content_types(),
                                total_size_bytes=multimodal_input.get_total_size(),
                                has_images=len(multimodal_input.get_image_parts()) > 0,
                                has_audio=len(multimodal_input.get_audio_parts()) > 0,
                                has_video=len(multimodal_input.get_video_parts()) > 0
                            )
                    except Exception as otel_err:
                        logger.debug(f"⚠️  OTEL multimodal attributes failed: {otel_err}")
                    
                    # Convert to dict for agent call
                    agent_input = multimodal_input.to_dict()
                    
            except ImportError:
                logger.debug(f"Multimodal support not available for {agent_name}")
            except Exception as mm_err:
                logger.debug(f"⚠️  Multimodal processing failed for {agent_name}: {mm_err}")
            
            # =============================================================
            # CAPABILITY & SKILL INJECTION - Skill-Based Orchestration
            # =============================================================
            # If agent has invokedCapability configured, add skill and capability to input
            # This allows the sub-agent to route to the correct skill handler
            invoked_capability = getattr(agent_config, 'invokedCapability', None)
            if invoked_capability is None and hasattr(agent_config, '__dict__'):
                # Try from raw dict if Pydantic model doesn't have it
                invoked_capability = agent_config.__dict__.get('invokedCapability')
            
            # Extract capability_id and skill_id for X-PHTN-Agent-ID header construction
            capability_id = None
            skill_id = None
            
            if invoked_capability:
                capability_id = invoked_capability.get('capabilityId') if isinstance(invoked_capability, dict) else getattr(invoked_capability, 'capabilityId', None)
                skill_id = invoked_capability.get('skillId') if isinstance(invoked_capability, dict) else getattr(invoked_capability, 'skillId', None)
                skill_params = invoked_capability.get('parameters', {}) if isinstance(invoked_capability, dict) else getattr(invoked_capability, 'parameters', {})
                
                 # 🔧 Don't add capability/skill to agent_input - they belong in headers only
                # These are metadata for observability, not agent input
                # They're added to X-PHTN-Agent-ID header below
                
                if skill_params:
                    # Only merge skill parameters into agent input (skill params don't override existing)
                    for key, value in skill_params.items():
                        if key not in agent_input:
                            agent_input[key] = value
            
            # =============================================================
            # HITL CONFIG MERGE - Phase 1: Schema-to-HITL Config Propagation
            # =============================================================
            # For HUMAN_IN_THE_LOOP nodes, merge HITL-specific config into agent_input
            # This is additive and doesn't break existing functionality
            if hitl_input_config:
                logger.info(f"🧑‍💼 Merging HITL configuration into agent input")
                logger.info(f"   Demo Mode: {hitl_input_config.get('demo_mode')}")
                logger.info(f"   Timeout: {hitl_input_config.get('timeout_seconds')}s")
                logger.info(f"   Auto-Approve: {hitl_input_config.get('auto_approve_enabled')}")
                
                # Merge HITL config into agent_input (HITL config values take precedence)
                agent_input = {**agent_input, **hitl_input_config}
            
            # =============================================================
            # INPUT SCHEMA VALIDATION - Priority 1 Feature
            # =============================================================
            if self.input_validation_enabled and agent_config.inputSchema:
                validation_result = self.schema_validator.validate_input(
                    agent_id=agent_id,
                    agent_name=agent_name,
                    input_data=agent_input,
                    input_schema=agent_config.inputSchema
                )
                
                if not validation_result.valid:
                    logger.error(
                        f"❌ Input validation failed for {agent_name}: "
                        f"{validation_result.get_error_summary()}"
                    )
                    # Use validated (coerced) data if available
                    if validation_result.validated_data:
                        logger.info(f"   Using coerced input data")
                        agent_input = validation_result.validated_data
                    else:
                        # Add to warnings but continue (graceful degradation)
                        state.warnings.append({
                            "agent": agent_name,
                            "type": "input_validation",
                            "errors": validation_result.error_count,
                            "summary": validation_result.get_error_summary()
                        })
                else:
                    logger.debug(f"✅ Input validation passed for {agent_name}")
            
            # =============================================================
            # GOVERNANCE PRE-EXECUTION CHECK - v17 Schema-Driven
            # =============================================================
            if self.governance_enforcer:
                gov_input = {**state.input, **agent_input} if agent_input else state.input
                try:
                    self.governance_enforcer.pre_execution_check(
                        agent_id=agent_id,
                        agent_name=agent_name,
                        input_data=gov_input,
                        context=dict(state.context) if state.context else {},
                    )
                    logger.info(f"✅ Governance pre-check passed for {agent_name}")
                except GovernanceViolation as gov_error:
                    logger.error(
                        f"🛡️ Agent {agent_name} BLOCKED by governance pre-check: "
                        f"{gov_error.policy_name} ({gov_error.violation_type}) - {gov_error.details}"
                    )
                    if self.orchestration_tracker:
                        self.orchestration_tracker.update_agent_status(agent_name, "blocked")
                    state.errors.append({
                        "agent": agent_name,
                        "error": f"Governance violation: {gov_error.policy_name} - {gov_error.details}",
                        "violation_type": gov_error.violation_type,
                        "policy_id": gov_error.policy_id,
                        "action": gov_error.action,
                        "phase": "PRE_EXECUTION",
                        "strategy": "GOVERNANCE_BLOCKED"
                    })
                    gov_error.phase = "PRE_EXECUTION"
                    raise
                except Exception as gov_err:
                    logger.warning(f"Governance pre-check error for {agent_name}: {gov_err}")
            
            # Get timeout: node-specific > agent-specific > global
            # Priority: workflow.nodes[].timeout > subAgents[].endpoint.timeout > superAgent.configuration.timeout
            if node_config.timeout:
                timeout = node_config.timeout
            else:
                timeout = self.get_agent_timeout(agent_id)
            
            # Get retry config: agent-specific > global
            retry_config = self.get_agent_retry_config(agent_id)
            max_retries = retry_config.max_retries if retry_config.enabled else 0
            
            # Get enhanced A2A client from factory (includes auth headers, proper timeout, etc.)
            client = self.get_a2a_client(agent_id)
            if not client:
                # Fallback to basic client if factory fails
                endpoint_url = agent_config.endpoint.url
                client = A2AClient(endpoint_url, timeout=timeout)
                logger.warning(f"⚠️  Using basic A2A client for {agent_name} (factory client not available)")
            
            # Endpoint URL for logging
            endpoint_url = agent_config.endpoint.url
            endpoint_path = agent_config.endpoint.path or "/rpc"
            full_url = f"{endpoint_url.rstrip('/')}{endpoint_path}"
            
            # Log authentication info
            auth_type = agent_config.authentication.type if agent_config.authentication else "NONE"
            
            logger.info(f"📞 Calling agent {agent_name} via enhanced A2A client")
            logger.info(f"   URL: {full_url}")
            logger.info(f"   Method: agent.execute")
            logger.info(f"   Auth: {auth_type}")
            logger.info(f"   Input keys: {list(agent_input.keys())}")
            logger.info(f"   Timeout: {timeout}s (source: {'node' if node_config.timeout else 'agent/global'})")
            logger.info(f"   Retry: enabled={retry_config.enabled}, max={max_retries}, strategy={retry_config.backoff_strategy}")
            
            # Log capability and skill being invoked for observability
            if capability_id or skill_id:
                logger.info(f"   🎯 Invoking Capability: {capability_id or 'N/A'}")
                logger.info(f"   🔧 Invoking Skill: {skill_id or 'N/A'}")
            
            # Build context with propagation headers including X-Correlation-ID
            execution_context = dict(state.context)
            
            # Get current correlation ID for distributed tracing
            correlation_id = get_correlation_id()
            if correlation_id:
                execution_context[CORRELATION_ID_HEADER] = correlation_id
                logger.debug(f"   Propagating correlation ID: {correlation_id}")
            
            # Build X-PHTN-Agent-ID for this sub-agent invocation WITH capability and skill info
            # v8 format (18 parts): TenantGroup|Tenant|Domain|Team|Project|User|AgentType|SuperAgentId|SubAgentId|
            #                       SuperAgentInstanceId|SubAgentInstanceId|AppName|Environment|CorrelationId|TraceId|SpanId|CapabilityId|SkillId
            # Instance ID Priority: ENV first (PHTN_SUB_AGENT_INSTANCE_ID_{AGENT_ID}), then schema config
            config_instance_id = getattr(agent_config, 'instanceId', None) or ""
            sub_agent_instance_id = get_sub_agent_instance_id(agent_id, config_instance_id)
            app_name = get_app_name() or ""  # Get app name from request context
            phtn_id = build_sub_agent_phtn_id_with_skill(
                sub_agent_id=agent_id, 
                sub_agent_instance_id=sub_agent_instance_id,
                app_name=app_name,
                capability_id=capability_id, 
                skill_id=skill_id, 
                correlation_id=correlation_id,
                trace_id=state.trace_id,
                span_id=state.execution_id[:8] if state.execution_id else ""  # Use first 8 chars of execution_id as span
            )
            execution_context[PHTN_AGENT_ID_HEADER] = phtn_id
            # Propagate app name header to sub-agent so it can be included in logs and tracing
            if app_name:
                execution_context[PHTN_APP_NAME_HEADER] = app_name
            logger.info(f"   X-PHTN-Agent-ID: {phtn_id}")
            
            if self.context_propagation_enabled:
                execution_context["X-Request-ID"] = state.execution_id
                execution_context["X-Trace-ID"] = state.trace_id
                execution_context["X-Workflow-ID"] = state.workflow_id
                # Note: X-PHTN-Agent-ID already set above with full context (no need for separate state.phtn_agent_id)
                # Also set correlation ID if not already present
                if CORRELATION_ID_HEADER not in execution_context and correlation_id:
                    execution_context[CORRELATION_ID_HEADER] = correlation_id
            
            # =============================================================
            # SCHEMA-BASED INPUT FILTERING - Remove metadata fields
            # =============================================================
            # Filter agent_input to only include fields defined in the agent's input schema
            # This removes orchestration metadata like capability, skill, correlation_id, trace_id
            # that are added for observability but not part of the agent's contract
            if agent_config.inputSchema and hasattr(agent_config.inputSchema, 'schema'):
                schema_dict = agent_config.inputSchema.schema if isinstance(agent_config.inputSchema.schema, dict) else agent_config.inputSchema.schema.__dict__ if hasattr(agent_config.inputSchema.schema, '__dict__') else {}
                schema_properties = schema_dict.get('properties', {}) if isinstance(schema_dict, dict) else {}
                
                if schema_properties:
                    # Filter to only schema-defined fields
                    original_keys = list(agent_input.keys())
                    filtered_input = {k: v for k, v in agent_input.items() if k in schema_properties}
                    removed_keys = [k for k in original_keys if k not in filtered_input]
                    
                    if removed_keys:
                        logger.debug(f"   🔧 Filtered out metadata fields: {removed_keys}")
                        logger.debug(f"   Input fields: {original_keys} → {list(filtered_input.keys())}")
                        agent_input = filtered_input
            
            params = {"input": agent_input, "context": execution_context}
            
            # � DEBUG: Log the actual payload being sent
            logger.info(f"🔍 Payload being sent to {agent_name}:")
            logger.info(f"   Keys in agent_input: {list(agent_input.keys()) if agent_input else 'None'}")
            if agent_input:
                for key, value in agent_input.items():
                    if isinstance(value, str) and len(value) > 200:
                        logger.info(f"   {key}: <string with {len(value)} chars>")
                    elif isinstance(value, list):
                        logger.info(f"   {key}: <list with {len(value)} items>")
                    elif isinstance(value, dict):
                        logger.info(f"   {key}: <dict with keys: {list(value.keys())}>")
                    else:
                        logger.info(f"   {key}: {value}")
            
            # �📝 Log agent input to agent_trace.log
            # Structured JSON log for agent input (agent_trace)
            agent_trace_logger.info(json.dumps({
                "input": agent_input,
                "agent_name": agent_name,
                "agent_id": agent_id
            }, default=str))
            
            # Retry logic with schema-driven backoff strategy
            last_error = None
            agent_result = None
            agent_output = {}
            
            for attempt in range(max_retries + 1):
                try:
                    if attempt > 0:
                        wait_time = retry_config.get_delay(attempt - 1)
                        logger.warning(f"⚠️  Retry attempt {attempt}/{max_retries} for {agent_name} after {wait_time:.2f}s")
                        logger.warning(f"   Backoff strategy: {retry_config.backoff_strategy}")
                        await asyncio.sleep(wait_time)
                    
                    logger.debug(f"   Attempt {attempt + 1}: Sending request to {endpoint_url}")
                    result = await asyncio.wait_for(
                        client.rpc("agent.execute", params, context=execution_context),
                        timeout=timeout
                    )
                    
                    # Check for JSON-RPC error response (only if error is not None/null)
                    if result.get("error"):
                        # Handle both dict and string error formats
                        if isinstance(result["error"], dict):
                            error_code = result["error"].get("code", "unknown")
                            error_message = result["error"].get("message", "Unknown error")
                        else:
                            error_code = "unknown"
                            error_message = str(result["error"])
                        
                        logger.error(f"❌ Agent {agent_name} returned JSON-RPC error:")
                        logger.error(f"   Code: {error_code}")
                        logger.error(f"   Message: {error_message}")
                        logger.error(f"   Full error: {str(result['error'])[:200]}")
                        raise Exception(f"JSON-RPC Error {error_code}: {error_message}")
                    
                    logger.info(f"✅ Agent {agent_name} responded successfully (attempt {attempt + 1})")
                    logger.debug(f"   Response keys: {list(result.keys()) if isinstance(result, dict) else type(result).__name__}")
                    
                    # Handle both JSON-RPC format (result.output) and Plain REST format (flat response)
                    if "result" in result:
                        # JSON-RPC 2.0 format: {result: {output: {...}}}
                        agent_result = result.get("result", {})
                        agent_output = agent_result.get("output", {})
                    else:
                        # Plain REST format: {data...} - use response directly
                        agent_result = {}
                        agent_output = result
                    
                    # Filter out observability/metadata fields from agent output
                    # These fields are for monitoring/logging only and should not be passed to next agent
                    if isinstance(agent_output, dict):
                        metadata_fields = ['_observability', '_metadata', '_trace', '_debug']
                        filtered_output = {k: v for k, v in agent_output.items() if k not in metadata_fields}
                        
                        # Log if we filtered anything out
                        removed_fields = [f for f in metadata_fields if f in agent_output]
                        if removed_fields:
                            logger.debug(f"   Filtered metadata fields from {agent_name} output: {removed_fields}")
                        
                        agent_output = filtered_output
                    
                    # Structured JSON log for agent output (agent_trace)
                    agent_trace_logger.info(json.dumps({
                        "output": agent_output,
                        "agent_name": agent_name,
                        "agent_id": agent_id
                    }, default=str))
                    
                    # Log response details
                    logger.info(f"   Response output keys: {list(agent_output.keys()) if isinstance(agent_output, dict) else 'N/A'}")
                    if isinstance(agent_output, dict) and "status" in agent_output:
                        logger.info(f"   Agent status: {agent_output['status']}")
                    
                    break  # Success, exit retry loop
                    
                except asyncio.TimeoutError:
                    last_error = f"Timeout after {timeout}s"
                    logger.error(f"⏱️  Agent {agent_name} timeout (attempt {attempt + 1}/{max_retries + 1})")
                    logger.error(f"   URL: {endpoint_url}")
                    logger.error(f"   Timeout: {timeout}s")
                    if attempt == max_retries:
                        logger.error(f"❌ Agent {agent_name} failed after {max_retries + 1} attempts: {last_error}")
                        raise Exception(f"Agent timeout after {max_retries + 1} attempts: {last_error}")
                
                except ConnectionError as e:
                    last_error = f"Connection error: {str(e)}"
                    logger.error(f"🔌 Agent {agent_name} connection error (attempt {attempt + 1}/{max_retries + 1})")
                    logger.error(f"   URL: {endpoint_url}")
                    logger.error(f"   Error: {str(e)}")
                    if attempt == max_retries:
                        logger.error(f"❌ Agent {agent_name} failed after {max_retries + 1} attempts: {last_error}")
                        raise Exception(f"Agent connection failed after {max_retries + 1} attempts: {last_error}")
                
                except Exception as e:
                    last_error = str(e)
                    logger.error(f"⚠️  Agent {agent_name} error (attempt {attempt + 1}/{max_retries + 1})")
                    logger.error(f"   URL: {endpoint_url}")
                    logger.error(f"   Error type: {type(e).__name__}")
                    logger.error(f"   Error: {str(e)}")
                    if attempt == max_retries:
                        logger.error(f"❌ Agent {agent_name} failed after {max_retries + 1} attempts: {last_error}")
                        logger.error(f"   Full traceback:", exc_info=True)
                        raise
            agent_context = agent_result.get("context", {})
            
            # Calculate node duration for performance tracking
            node_end_time = datetime.utcnow()
            node_duration = (node_end_time - node_start_time).total_seconds()
            
            # =============================================================
            # OUTPUT SCHEMA VALIDATION - Priority 1 Feature
            # =============================================================
            if self.output_validation_enabled and agent_config.outputSchema:
                output_validation = self.schema_validator.validate_output(
                    agent_id=agent_id,
                    agent_name=agent_name,
                    output_data=agent_output,
                    output_schema=agent_config.outputSchema
                )
                
                if not output_validation.valid:
                    logger.warning(
                        f"⚠️  Output validation failed for {agent_name}: "
                        f"{output_validation.get_error_summary()}"
                    )
                    # Add to warnings - we still proceed but flag it
                    state.warnings.append({
                        "agent": agent_name,
                        "type": "output_validation",
                        "errors": output_validation.error_count,
                        "summary": output_validation.get_error_summary()
                    })
                else:
                    logger.debug(f"✅ Output validation passed for {agent_name}")
            
            # =============================================================
            # GOVERNANCE POST-EXECUTION CHECK - v17 Schema-Driven
            # =============================================================
            if self.governance_enforcer and agent_output:
                try:
                    self.governance_enforcer.post_execution_check(
                        agent_id=agent_id,
                        agent_name=agent_name,
                        input_data=agent_input,
                        output_data=agent_output,
                        context=dict(state.context) if state.context else {},
                    )
                    logger.info(f"✅ Governance post-check passed for {agent_name}")
                except GovernanceViolation as gov_error:
                    logger.error(
                        f"🛡️ Agent {agent_name} output BLOCKED by governance post-check: "
                        f"{gov_error.policy_name} ({gov_error.violation_type}) - {gov_error.details}"
                    )
                    if self.orchestration_tracker:
                        self.orchestration_tracker.update_agent_status(agent_name, "blocked")
                    state.errors.append({
                        "agent": agent_name,
                        "error": f"Governance violation (output): {gov_error.policy_name} - {gov_error.details}",
                        "violation_type": gov_error.violation_type,
                        "policy_id": gov_error.policy_id,
                        "action": gov_error.action,
                        "phase": "POST_EXECUTION",
                        "strategy": "GOVERNANCE_BLOCKED"
                    })
                    gov_error.phase = "POST_EXECUTION"
                    raise
                except Exception as gov_err:
                    logger.warning(f"Governance post-check error for {agent_name}: {gov_err}")
            
            # =============================================================
            # CIRCUIT BREAKER SUCCESS - Priority 1 Feature
            # =============================================================
            if self.circuit_breaker_enabled and self.circuit_breaker_manager:
                self.circuit_breaker_manager.record_success(agent_id, agent_name)
                logger.debug(f"🔌 Circuit breaker: Success recorded for {agent_name}")
            
            # =============================================================
            # BUDGET TRACKING - Priority 1 Feature
            # =============================================================
            if self._current_budget_tracker:
                # Estimate tokens from input/output (rough estimation)
                input_text = json.dumps(agent_input) if agent_input else ""
                output_text = json.dumps(agent_output) if agent_output else ""
                
                estimated_input_tokens = estimate_tokens(input_text)
                estimated_output_tokens = estimate_tokens(output_text)
                estimated_cost = estimate_cost(estimated_input_tokens, estimated_output_tokens)
                
                within_limits, warning = self._current_budget_tracker.record_agent_call(
                    agent_id=agent_id,
                    agent_name=agent_name,
                    tokens=estimated_input_tokens + estimated_output_tokens,
                    cost=estimated_cost,
                    duration=node_duration
                )
                
                if warning:
                    logger.warning(f"💰 Budget warning for {agent_name}: {warning}")
                    state.warnings.append({
                        "agent": agent_name,
                        "type": "budget_warning",
                        "message": warning
                    })
                
                # Update state with token tracking
                state.tokens_used += estimated_input_tokens + estimated_output_tokens
                state.estimated_cost += estimated_cost
                
                logger.debug(
                    f"💰 Budget: {agent_name} used ~{estimated_input_tokens + estimated_output_tokens} tokens, "
                    f"~${estimated_cost:.4f}"
                )
            
            # =============================================================
            # CONTENT TYPE PROCESSING - v4 Schema Support
            # =============================================================
            # Process output based on contentType in outputSchema if available
            agent_output = self._process_agent_output_content_type(
                agent_output, 
                agent_config, 
                state,
                agent_name
            )
            
            # =============================================================
            # OTEL CONTENT TYPE SPAN ATTRIBUTES
            # =============================================================
            # Add content type attributes to current span for observability
            try:
                from opentelemetry import trace as otel_trace
                current_span = otel_trace.get_current_span()
                
                if current_span and current_span.is_recording():
                    # Extract content type info from agent config (schema-defined)
                    config_content_attrs = extract_content_type_from_config(agent_config)
                    for key, value in config_content_attrs.items():
                        current_span.set_attribute(key, value)
                    
                    # Extract content type info from actual output
                    output_content_attrs = extract_content_type_from_output(agent_output, agent_config)
                    for key, value in output_content_attrs.items():
                        current_span.set_attribute(key, value)
                    
                    # Log content type info
                    if output_content_attrs:
                        content_type = output_content_attrs.get("gen_ai.content_type", "N/A")
                        artifact_count = output_content_attrs.get("gen_ai.artifact_count", 0)
                        is_streaming = output_content_attrs.get("gen_ai.streaming", False)
                        logger.debug(f"📊 OTEL Content Type: {agent_name} -> type={content_type}, artifacts={artifact_count}, streaming={is_streaming}")
                    
                    # Record content type metrics
                    content_metrics = get_content_type_metrics()
                    if content_metrics:
                        # Record output content type
                        output_type = output_content_attrs.get("gen_ai.content_type") or config_content_attrs.get("gen_ai.output.content_type")
                        if output_type:
                            content_metrics.record_content_type(output_type, agent_name, "output")
                        
                        # Record artifacts
                        artifact_count = output_content_attrs.get("gen_ai.artifact_count", 0)
                        if artifact_count > 0:
                            artifact_types_str = output_content_attrs.get("gen_ai.artifact_types", "")
                            artifact_types = artifact_types_str.split(",") if artifact_types_str else []
                            total_size = output_content_attrs.get("gen_ai.artifact_total_size_bytes", 0)
                            
                            for art_type in artifact_types:
                                if art_type and not art_type.startswith("..."):
                                    content_metrics.record_artifact(
                                        artifact_type=art_type.strip(),
                                        artifact_size_bytes=total_size // max(len(artifact_types), 1),
                                        agent_name=agent_name
                                    )
            except Exception as otel_err:
                # Don't fail agent execution due to OTEL errors
                logger.debug(f"⚠️  OTEL content type attributes failed for {agent_name}: {otel_err}")
            
            # =============================================================
            # CONTENT TYPE VALIDATION - Warn on Mismatched Types
            # =============================================================
            # Validate that actual output matches declared contentType
            try:
                from .content_types import validate_agent_output_content_type
                
                # Get output schema
                output_schema = agent_config.outputSchema
                if output_schema:
                    # Convert Pydantic model to dict if needed
                    if hasattr(output_schema, 'dict'):
                        output_schema_dict = output_schema.dict()
                    elif hasattr(output_schema, 'model_dump'):
                        output_schema_dict = output_schema.model_dump()
                    elif isinstance(output_schema, dict):
                        output_schema_dict = output_schema
                    else:
                        output_schema_dict = None
                    
                    if output_schema_dict:
                        validation_result = validate_agent_output_content_type(
                            agent_output=agent_output,
                            output_schema=output_schema_dict,
                            agent_name=agent_name,
                            strict=False  # Warn, don't fail
                        )
                        
                        # Log validation result
                        if validation_result.warnings:
                            for warning in validation_result.warnings:
                                logger.warning(f"⚠️  Content Type Warning: {warning}")
                                state.warnings.append({
                                    "agent": agent_name,
                                    "type": "content_type_mismatch",
                                    "message": warning,
                                    "expected": validation_result.expected_type,
                                    "actual": validation_result.actual_type
                                })
                        
                        if validation_result.errors:
                            for error in validation_result.errors:
                                logger.error(f"❌ Content Type Error: {error}")
                        
                        # Add OTEL attributes for validation
                        try:
                            from opentelemetry import trace as otel_trace
                            current_span = otel_trace.get_current_span()
                            if current_span and current_span.is_recording():
                                current_span.set_attribute("gen_ai.content_type.validation.valid", validation_result.valid)
                                current_span.set_attribute("gen_ai.content_type.validation.warning_count", len(validation_result.warnings))
                                current_span.set_attribute("gen_ai.content_type.validation.error_count", len(validation_result.errors))
                                
                                if validation_result.is_compatible:
                                    current_span.set_attribute("gen_ai.content_type.validation.is_compatible", True)
                                    if validation_result.compatibility_reason:
                                        current_span.set_attribute("gen_ai.content_type.validation.compatibility_reason", validation_result.compatibility_reason)
                                
                                if not validation_result.valid or validation_result.warnings:
                                    # Add event for mismatch
                                    current_span.add_event(
                                        "content_type.validation",
                                        attributes={
                                            "valid": validation_result.valid,
                                            "expected_type": validation_result.expected_type or "",
                                            "actual_type": validation_result.actual_type or "",
                                            "is_compatible": validation_result.is_compatible,
                                            "warning_count": len(validation_result.warnings),
                                            "validation_time_ms": validation_result.validation_time_ms
                                        }
                                    )
                                
                                # Record validation metrics
                                content_metrics = get_content_type_metrics()
                                if content_metrics and hasattr(content_metrics, 'record_validation'):
                                    content_metrics.record_validation(
                                        agent_name=agent_name,
                                        valid=validation_result.valid,
                                        has_warnings=len(validation_result.warnings) > 0,
                                        expected_type=validation_result.expected_type,
                                        actual_type=validation_result.actual_type
                                    )
                        except Exception:
                            pass  # Don't fail on OTEL errors
                        
                        # Log suggestions if there are issues
                        if validation_result.suggestions and (validation_result.warnings or validation_result.errors):
                            logger.info(f"💡 Suggestions for {agent_name}:")
                            for suggestion in validation_result.suggestions:
                                logger.info(f"   - {suggestion}")
                                
            except ImportError:
                logger.debug(f"Content type validation not available for {agent_name}")
            except Exception as validation_err:
                logger.debug(f"⚠️  Content type validation failed for {agent_name}: {validation_err}")
            
            # =============================================================
            # COST TRACKING PER CONTENT TYPE - v4 Schema Support
            # =============================================================
            # Track costs based on content type (text, images, audio, etc.)
            try:
                from .content_type_cost import (
                    estimate_content_cost,
                    create_cost_otel_attributes,
                    ContentTypeCostTracker
                )
                
                # Get content type from output schema or detect from output
                output_schema = agent_config.outputSchema
                content_type = "JSON_OBJECT"  # Default
                
                if output_schema:
                    if hasattr(output_schema, 'contentType') and output_schema.contentType:
                        content_type = output_schema.contentType
                    elif isinstance(output_schema, dict) and output_schema.get('contentType'):
                        content_type = output_schema.get('contentType')
                
                # Get model from agent config (for pricing)
                model = "default"
                if hasattr(agent_config, 'llmConfig') and agent_config.llmConfig:
                    llm_config = agent_config.llmConfig
                    if hasattr(llm_config, 'model'):
                        model = llm_config.model
                    elif isinstance(llm_config, dict):
                        model = llm_config.get('model', 'default')
                
                # Build metadata for cost estimation
                cost_metadata = {}
                
                # Check for image metadata
                if content_type == "IMAGE" or (isinstance(agent_output, dict) and 'images' in agent_output):
                    images = agent_output.get('images', []) if isinstance(agent_output, dict) else []
                    cost_metadata['count'] = len(images) if images else 1
                
                # Check for artifacts (may have storage costs)
                if isinstance(agent_output, dict) and 'artifacts' in agent_output:
                    artifacts = agent_output.get('artifacts', [])
                    total_artifact_size = sum(
                        a.get('size', 0) or a.get('sizeBytes', 0) 
                        for a in artifacts if isinstance(a, dict)
                    )
                    cost_metadata['size_bytes'] = total_artifact_size
                
                # Estimate cost
                cost_estimate = estimate_content_cost(
                    content=agent_output,
                    content_type=content_type,
                    model=model,
                    is_input=False,  # This is output
                    metadata=cost_metadata
                )
                
                # Log cost
                if cost_estimate.total_cost > 0:
                    logger.debug(
                        f"💰 Cost estimate for {agent_name}: ${cost_estimate.total_cost:.6f} "
                        f"(type={content_type}, model={model})"
                    )
                
                # Add OTEL attributes for cost
                try:
                    from opentelemetry import trace as otel_trace
                    current_span = otel_trace.get_current_span()
                    
                    if current_span and current_span.is_recording():
                        cost_attrs = create_cost_otel_attributes(cost_estimate)
                        for key, value in cost_attrs.items():
                            current_span.set_attribute(key, value)
                        
                        # Add cost event
                        if cost_estimate.total_cost > 0:
                            current_span.add_event(
                                "cost.estimated",
                                attributes={
                                    "content_type": content_type,
                                    "total_cost_usd": cost_estimate.total_cost,
                                    "model": model,
                                    "pricing_model": cost_estimate.pricing_model
                                }
                            )
                    
                    # Record cost metrics
                    content_metrics = get_content_type_metrics()
                    if content_metrics and hasattr(content_metrics, 'record_cost'):
                        content_metrics.record_cost(
                            agent_name=agent_name,
                            content_type=content_type,
                            total_cost_usd=cost_estimate.total_cost,
                            input_cost_usd=cost_estimate.input_cost,
                            output_cost_usd=cost_estimate.output_cost,
                            processing_cost_usd=cost_estimate.processing_cost,
                            storage_cost_usd=cost_estimate.storage_cost,
                            tokens_input=cost_estimate.tokens_input,
                            tokens_output=cost_estimate.tokens_output,
                            image_count=cost_estimate.image_count,
                            model=model,
                            pricing_model=cost_estimate.pricing_model
                        )
                except Exception as otel_cost_err:
                    logger.debug(f"⚠️  OTEL cost attributes failed for {agent_name}: {otel_cost_err}")
                
                # Store cost in state for aggregation
                if not hasattr(state, 'cost_tracking'):
                    state.cost_tracking = {}
                state.cost_tracking[agent_name] = cost_estimate.to_dict()
                
            except ImportError:
                logger.debug(f"Cost tracking not available for {agent_name}")
            except Exception as cost_err:
                logger.debug(f"⚠️  Cost tracking failed for {agent_name}: {cost_err}")
            
            # Store agent output by name for easy access (used in outputMapping)
            state.agent_outputs[agent_name] = agent_output
            state.agent_outputs[agent_id] = agent_output
            
            # Apply handoff strategy with output mapping
            state = self._apply_handoff_strategy(
                state,
                agent_output,
                agent_context,
                node_config.outputMapping or {},
                agent_name
            )
            
            # Update state
            state.current_node = node_config.id
            state.visited_nodes.append(node_config.id)
            state.step += 1
            state.node_durations[node_config.id] = node_duration
            
            # Update tracker
            if self.orchestration_tracker:
                self.orchestration_tracker.update_agent_status(agent_name, "completed")
                # Small delay to ensure SSE catches the status update
                await asyncio.sleep(0.05)
            
            # =============================================================
            # PRIORITY 2: RECORD AGENT COMPLETION
            # =============================================================
            self.orchestration_controller.record_agent_complete(
                execution_id=execution_id,
                agent_id=agent_id,
                result=agent_output,
                error=None
            )
            
            # Record metrics
            metrics_collector = get_metrics_collector()
            if metrics_collector:
                metrics_collector.record_agent_execution(
                    agent_name=agent_name,
                    duration=node_duration,
                    status="success"
                )
            
            logger.info(f"✅ Agent {agent_name} completed successfully (duration: {node_duration:.2f}s)")
            return state
            
        except Exception as e:
            logger.error(f"❌ Agent {agent_name} failed: {str(e)}", exc_info=True)
            
            # =============================================================
            # CIRCUIT BREAKER FAILURE - Priority 1 Feature
            # =============================================================
            if self.circuit_breaker_enabled and self.circuit_breaker_manager:
                # Don't record our own circuit breaker errors as failures
                if not isinstance(e, CircuitBreakerOpenError):
                    self.circuit_breaker_manager.record_failure(agent_id, e, agent_name)
                    logger.debug(f"🔌 Circuit breaker: Failure recorded for {agent_name}")
            
            # Record error metrics
            metrics_collector = get_metrics_collector()
            if metrics_collector:
                try:
                    # Calculate duration using node_start_time
                    error_duration = (datetime.utcnow() - node_start_time).total_seconds()
                except Exception:
                    error_duration = 0
                metrics_collector.record_agent_execution(
                    agent_name=agent_name,
                    duration=error_duration,
                    status="error"
                )
            
            # Update tracker
            if self.orchestration_tracker:
                self.orchestration_tracker.update_agent_status(agent_name, "error")
            
            # =============================================================
            # PRIORITY 2: RECORD AGENT FAILURE
            # =============================================================
            self.orchestration_controller.record_agent_complete(
                execution_id=execution_id,
                agent_id=agent_id,
                result=None,
                error=str(e)
            )
            
            # Handle error based on strategy
            error_strategy = (
                node_config.errorHandling.get("strategy", "FAIL")
                if node_config.errorHandling else "FAIL"
            )
            
            if error_strategy == "SKIP":
                logger.warning(f"⚠️  Skipping failed agent: {agent_name}")
                state.errors.append({
                    "agent": agent_name,
                    "error": str(e),
                    "strategy": "SKIP"
                })
                return state
            else:
                raise
    
    def _create_parallel_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler for PARALLEL node - executes multiple agents concurrently."""
        parallel_node_id = node_config.id
        agent_ids_or_node_ids = self.parallel_groups.get(parallel_node_id, [])
        
        if not agent_ids_or_node_ids:
            raise ValueError(f"No agents found for parallel node: {parallel_node_id}")
        
        # Get agent configurations - support both node IDs and direct agent IDs
        agent_nodes = []
        agents_config = []
        
        for agent_ref in agent_ids_or_node_ids:
            # First check if it's a node ID (has corresponding node in workflow)
            if agent_ref in self.nodes_map:
                node = self.nodes_map[agent_ref]
                agent_nodes.append(node)
                if node.agentId in self.sub_agents_map:
                    agents_config.append(self.sub_agents_map[node.agentId])
                else:
                    logger.warning(f"Agent {node.agentId} not found in sub_agents_map")
            # Otherwise check if it's a direct agent ID (from parallelAgents field)
            elif agent_ref in self.sub_agents_map:
                agent_config = self.sub_agents_map[agent_ref]
                agents_config.append(agent_config)
                # Create a virtual node config for this agent
                virtual_node = WorkflowNodeConfig(
                    id=f"{parallel_node_id}_{agent_ref}",
                    name=agent_config.name,
                    type="AGENT",
                    agentId=agent_ref,
                    inputMapping=node_config.inputMapping,  # Use parent node's mapping
                    outputMapping=node_config.outputMapping,
                    timeout=node_config.timeout
                )
                agent_nodes.append(virtual_node)
                logger.info(f"  Created virtual node for parallel agent: {agent_ref}")
            else:
                logger.warning(f"Agent reference '{agent_ref}' not found in nodes_map or sub_agents_map")
        
        # Get parallel configuration
        parallel_config = node_config.configuration.get("parallel", {}) if node_config.configuration else {}
        max_concurrency = parallel_config.get("maxConcurrency", 10)
        failure_strategy_str = parallel_config.get("failureStrategy", "FAIL_SLOW")
        failure_strategy = FailureStrategy[failure_strategy_str]
        
        # Determine if partial success is allowed
        min_success_count = parallel_config.get("minSuccessCount")
        
        async def parallel_handler(state: WorkflowState) -> WorkflowState:
            """Execute multiple agents in parallel."""
            logger.info(
                f"🔀 Executing parallel group: {node_config.name or parallel_node_id} "
                f"({len(agents_config)} agents)"
            )
            
            # OTEL tracing
            otel = get_otel() if self.enable_otel else None
            
            if otel:
                with otel.trace_parallel_group(
                    group_id=parallel_node_id,
                    group_name=node_config.name or parallel_node_id,
                    agent_count=len(agents_config)
                ):
                    return await self._execute_parallel_group(
                        state,
                        agent_nodes,
                        agents_config,
                        min_success_count,
                        failure_strategy
                    )
            else:
                return await self._execute_parallel_group(
                    state,
                    agent_nodes,
                    agents_config,
                    min_success_count,
                    failure_strategy
                )
        
        return parallel_handler
    
    async def _execute_parallel_group(
        self,
        state: WorkflowState,
        agent_nodes: List[WorkflowNodeConfig],
        agents_config: List[SubAgentConfig],
        min_success_count: Optional[int],
        failure_strategy: FailureStrategy
    ) -> WorkflowState:
        """Execute parallel group of agents."""
        
        # Prepare agent executor function
        async def execute_single_agent(agent_config: Dict[str, Any], input_data: Dict[str, Any]):
            """Execute a single agent in the parallel group."""
            # Import logger locally to avoid closure issues
            import logging
            local_logger = logging.getLogger("core.workflow_builder_v2")
            # Get agent trace logger for input/output tracking
            agent_trace_logger = logging.getLogger("agent_trace")
            
            agent_id = agent_config['id']
            agent_name = agent_config['name']
            node_config = agent_config['node_config']
            
            # Update tracker
            if self.orchestration_tracker:
                self.orchestration_tracker.update_agent_status(agent_name, "processing")
                # Small delay to ensure SSE catches the status update
                await asyncio.sleep(0.05)
            
            try:
                # Track start time for metrics
                agent_start_time = time.time()
                
                # Apply input mapping for this specific agent
                agent_input = self._apply_input_mapping(state, node_config.inputMapping or {})
                
                # 📝 Log agent input to agent_trace.log
                # Structured JSON log for parallel agent input (agent_trace)
                agent_trace_logger.info(json.dumps({
                    "input": agent_input,
                    "agent_name": agent_name,
                    "agent_id": agent_id
                }, default=str))
                
                # Get timeout and retry configuration from schema
                # Note: endpoint_url will be retrieved from configured client below
                timeout = agent_config.get('timeout', 30)
                max_retries = agent_config.get('max_retries', 3)
                retry_cfg = agent_config.get('retry_config')
                
                # Extract capability and skill from agent config for parallel execution
                parallel_capability_id = agent_config.get('capability_id')
                parallel_skill_id = agent_config.get('skill_id')
                
                # ✅ FIX: Get A2A client with authentication configuration from schema
                # This ensures authentication headers are automatically added based on PHTN-SCHEMA.json
                client = self.get_a2a_client(agent_id)
                if not client:
                    # Fallback: Try to create basic client without auth if factory fails
                    # This handles cases where agent config might be missing but we still want to attempt the call
                    # Note: agent_config here is a Dict from agents_list, not SubAgentConfig
                    endpoint_url = agent_config.get('endpoint_url', '')
                    if endpoint_url:
                        from clients.a2a_client import A2AClient
                        client = A2AClient(endpoint_url, timeout=timeout)
                        local_logger.warning(
                            f"⚠️  [PARALLEL] Using basic A2A client for {agent_name} (id: {agent_id}) "
                            f"without authentication. Factory client creation failed."
                        )
                        local_logger.warning(
                            f"   This may cause 401 Unauthorized errors if agent requires authentication. "
                            f"Check PHTN-SCHEMA.json subAgents configuration for {agent_id}."
                        )
                    else:
                        local_logger.error(
                            f"❌ [PARALLEL] Failed to create A2A client for {agent_name} (id: {agent_id})"
                        )
                        local_logger.error(
                            f"   No endpoint URL available. Check PHTN-SCHEMA.json subAgents configuration."
                        )
                        raise Exception(
                            f"Agent configuration not found for {agent_id}. "
                            f"Check PHTN-SCHEMA.json subAgents configuration."
                        )
                
                # Get endpoint info from configured client (includes auth config)
                endpoint_url = client.base_url
                endpoint_path = client.config.endpoint.path if client.config else "/rpc"
                full_url = f"{endpoint_url.rstrip('/')}{endpoint_path}"
                
                # Get authentication type for logging (now available from config)
                auth_type = (
                    client.config.authentication.type.value 
                    if client.config and client.config.authentication 
                    else "NONE"
                )
                
                local_logger.info(f"📞 [PARALLEL] Calling agent {agent_name} via A2A client with authentication")
                local_logger.info(f"   URL: {full_url}")
                local_logger.info(f"   Method: agent.execute")
                local_logger.info(f"   Auth: {auth_type}")  # ✅ Now logged correctly
                local_logger.info(f"   Input keys: {list(agent_input.keys())}")
                local_logger.info(f"   Timeout: {timeout}s, Max retries: {max_retries}")
                
                # Log capability and skill being invoked for observability
                if parallel_capability_id or parallel_skill_id:
                    local_logger.info(f"   🎯 Invoking Capability: {parallel_capability_id or 'N/A'}")
                    local_logger.info(f"   🔧 Invoking Skill: {parallel_skill_id or 'N/A'}")
                
                # Build context with correlation ID for distributed tracing
                parallel_context = dict(state.context)
                correlation_id = get_correlation_id()
                if correlation_id:
                    parallel_context[CORRELATION_ID_HEADER] = correlation_id
                    local_logger.debug(f"   Propagating correlation ID: {correlation_id}")
                
                # Build X-PHTN-Agent-ID for this sub-agent invocation WITH capability and skill info
                # v8 format (18 parts): TenantGroup|Tenant|Domain|Team|Project|User|AgentType|SuperAgentId|SubAgentId|
                #                       SuperAgentInstanceId|SubAgentInstanceId|AppName|Environment|CorrelationId|TraceId|SpanId|CapabilityId|SkillId
                # Instance ID Priority: ENV first (PHTN_SUB_AGENT_INSTANCE_ID_{AGENT_ID}), then schema config
                config_instance_id = agent_config.get('instance_id', '') or agent_config.get('instanceId', '')
                parallel_sub_agent_instance_id = get_sub_agent_instance_id(agent_id, config_instance_id)
                parallel_app_name = get_app_name() or ""  # Get app name from request context
                phtn_id = build_sub_agent_phtn_id_with_skill(
                    sub_agent_id=agent_id, 
                    sub_agent_instance_id=parallel_sub_agent_instance_id,
                    app_name=parallel_app_name,
                    capability_id=parallel_capability_id, 
                    skill_id=parallel_skill_id, 
                    correlation_id=correlation_id,
                    trace_id=state.trace_id,
                    span_id=state.execution_id[:8] if state.execution_id else ""  # Use first 8 chars of execution_id as span
                )
                parallel_context[PHTN_AGENT_ID_HEADER] = phtn_id
                local_logger.info(f"   X-PHTN-Agent-ID: {phtn_id}")
                
                # GOVERNANCE PRE-EXECUTION CHECK (parallel path)
                if self.governance_enforcer:
                    gov_input = {**state.input, **agent_input} if agent_input else state.input
                    try:
                        self.governance_enforcer.pre_execution_check(
                            agent_id=agent_id,
                            agent_name=agent_name,
                            input_data=gov_input,
                            context=parallel_context,
                        )
                        local_logger.info(f"✅ [PARALLEL] Governance pre-check passed for {agent_name}")
                    except GovernanceViolation as gov_error:
                        local_logger.error(
                            f"🛡️ [PARALLEL] Agent {agent_name} BLOCKED by governance pre-check: "
                            f"{gov_error.policy_name} ({gov_error.violation_type}) - {gov_error.details}"
                        )
                        if self.orchestration_tracker:
                            self.orchestration_tracker.update_agent_status(agent_name, "blocked")
                        gov_error.phase = "PRE_EXECUTION"
                        raise
                    except Exception as gov_err:
                        local_logger.warning(f"[PARALLEL] Governance pre-check error for {agent_name}: {gov_err}")
                
                params = {"input": agent_input, "context": parallel_context}
                
                # Retry logic with schema-driven backoff strategy
                last_error = None
                for attempt in range(max_retries + 1):
                    try:
                        if attempt > 0:
                            # Use retry_config for backoff calculation if available
                            if retry_cfg:
                                wait_time = retry_cfg.get_delay(attempt - 1)
                            else:
                                wait_time = 1.0 * (2 ** (attempt - 1))  # Default exponential backoff
                            local_logger.warning(f"⚠️  [PARALLEL] Retry attempt {attempt}/{max_retries} for {agent_name} after {wait_time:.2f}s")
                            await asyncio.sleep(wait_time)
                        
                        local_logger.debug(f"   Attempt {attempt + 1}: Sending request to {full_url}")
                        # ✅ FIX: client.rpc() now automatically includes authentication headers
                        # Authentication is handled by A2AClient._build_headers_async() which:
                        # 1. Loads credentials from ENV_VAR, AZURE_KEY_VAULT, etc. based on schema
                        # 2. Acquires OAuth2 tokens if needed (with caching)
                        # 3. Adds appropriate auth header (Authorization, X-API-Key, etc.)
                        result = await asyncio.wait_for(
                            client.rpc("agent.execute", params, context=parallel_context),
                            timeout=timeout
                        )
                        
                        # Check for JSON-RPC error response
                        if "error" in result:
                            error_code = result["error"].get("code", "unknown")
                            error_message = result["error"].get("message", "Unknown error")
                            local_logger.error(f"❌ [PARALLEL] Agent {agent_name} returned JSON-RPC error:")
                            local_logger.error(f"   Code: {error_code}")
                            local_logger.error(f"   Message: {error_message}")
                            local_logger.error(f"   Full error: {str(result['error'])[:200]}")
                            raise Exception(f"JSON-RPC Error {error_code}: {error_message}")
                        
                        local_logger.info(f"✅ [PARALLEL] Agent {agent_name} responded successfully (attempt {attempt + 1})")
                        local_logger.debug(f"   Response keys: {list(result.keys()) if isinstance(result, dict) else type(result).__name__}")
                        
                        agent_result = result.get("result", {})
                        agent_output = agent_result.get("output", {})
                        
                        # Structured JSON log for parallel agent output (agent_trace)
                        agent_trace_logger.info(json.dumps({
                            "output": agent_output,
                            "agent_name": agent_name,
                            "agent_id": agent_id
                        }, default=str))
                        
                        # Log response details
                        local_logger.info(f"   Response output keys: {list(agent_output.keys())}")
                        if "status" in agent_output:
                            local_logger.info(f"   Agent status: {agent_output['status']}")
                        
                        break  # Success, exit retry loop
                        
                    except asyncio.TimeoutError:
                        last_error = f"Timeout after {timeout}s"
                        local_logger.error(f"⏱️  [PARALLEL] Agent {agent_name} timeout (attempt {attempt + 1}/{max_retries + 1})")
                        local_logger.error(f"   URL: {full_url}")
                        local_logger.error(f"   Timeout: {timeout}s")
                        if attempt == max_retries:
                            local_logger.error(f"❌ [PARALLEL] Agent {agent_name} failed after {max_retries + 1} attempts: {last_error}")
                            raise Exception(f"Agent timeout after {max_retries + 1} attempts: {last_error}")
                    
                    except ConnectionError as e:
                        last_error = f"Connection error: {str(e)}"
                        local_logger.error(f"🔌 [PARALLEL] Agent {agent_name} connection error (attempt {attempt + 1}/{max_retries + 1})")
                        local_logger.error(f"   URL: {full_url}")
                        local_logger.error(f"   Error: {str(e)}")
                        if attempt == max_retries:
                            local_logger.error(f"❌ [PARALLEL] Agent {agent_name} failed after {max_retries + 1} attempts: {last_error}")
                            raise Exception(f"Agent connection failed after {max_retries + 1} attempts: {last_error}")
                    
                    except Exception as e:
                        last_error = str(e)
                        local_logger.error(f"⚠️  [PARALLEL] Agent {agent_name} error (attempt {attempt + 1}/{max_retries + 1})")
                        local_logger.error(f"   URL: {full_url}")
                        local_logger.error(f"   Error type: {type(e).__name__}")
                        local_logger.error(f"   Error: {str(e)}")
                        if attempt == max_retries:
                            local_logger.error(f"❌ [PARALLEL] Agent {agent_name} failed after {max_retries + 1} attempts: {last_error}")
                            local_logger.error(f"   Full traceback:", exc_info=True)
                            raise
                
                # GOVERNANCE POST-EXECUTION CHECK (parallel path)
                if self.governance_enforcer and agent_output:
                    try:
                        self.governance_enforcer.post_execution_check(
                            agent_id=agent_id,
                            agent_name=agent_name,
                            input_data=agent_input,
                            output_data=agent_output,
                            context=parallel_context,
                        )
                        local_logger.info(f"✅ [PARALLEL] Governance post-check passed for {agent_name}")
                    except GovernanceViolation as gov_error:
                        local_logger.error(
                            f"🛡️ [PARALLEL] Agent {agent_name} output BLOCKED by governance post-check: "
                            f"{gov_error.policy_name} ({gov_error.violation_type}) - {gov_error.details}"
                        )
                        if self.orchestration_tracker:
                            self.orchestration_tracker.update_agent_status(agent_name, "blocked")
                        gov_error.phase = "POST_EXECUTION"
                        raise
                    except Exception as gov_err:
                        local_logger.warning(f"[PARALLEL] Governance post-check error for {agent_name}: {gov_err}")
                
                # Update tracker
                if self.orchestration_tracker:
                    self.orchestration_tracker.update_agent_status(agent_name, "completed")
                    # Small delay to ensure SSE catches the status update
                    await asyncio.sleep(0.05)
                
                # Record metrics for parallel agent
                metrics_collector = get_metrics_collector()
                if metrics_collector:
                    agent_duration = time.time() - agent_start_time
                    metrics_collector.record_agent_execution(
                        agent_name=agent_name,
                        duration=agent_duration,
                        status="success"
                    )
                
                local_logger.info(f"✅ Parallel agent {agent_name} completed")
                return agent_output
                
            except Exception as e:
                local_logger.error(f"❌ Parallel agent {agent_name} failed: {str(e)}")
                
                # Record error metrics for parallel agent
                metrics_collector = get_metrics_collector()
                if metrics_collector:
                    try:
                        error_duration = time.time() - agent_start_time
                    except NameError:
                        error_duration = 0
                    metrics_collector.record_agent_execution(
                        agent_name=agent_name,
                        duration=error_duration,
                        status="error"
                    )
                
                # Update tracker
                if self.orchestration_tracker:
                    self.orchestration_tracker.update_agent_status(agent_name, "error")
                
                raise
        
        # Prepare agent list for parallel executor with schema-driven configuration
        agents_list = []
        for agent_node, agent_config in zip(agent_nodes, agents_config):
            # Get agent-specific timeout and retry config
            agent_timeout = agent_node.timeout if agent_node.timeout else self.get_agent_timeout(agent_config.id)
            agent_retry = self.get_agent_retry_config(agent_config.id)
            
            # Extract capability and skill for X-PHTN-Agent-ID header
            invoked_cap = getattr(agent_config, 'invokedCapability', None)
            if invoked_cap is None and hasattr(agent_config, '__dict__'):
                invoked_cap = agent_config.__dict__.get('invokedCapability')
            
            capability_id = None
            skill_id = None
            if invoked_cap:
                capability_id = invoked_cap.get('capabilityId') if isinstance(invoked_cap, dict) else getattr(invoked_cap, 'capabilityId', None)
                skill_id = invoked_cap.get('skillId') if isinstance(invoked_cap, dict) else getattr(invoked_cap, 'skillId', None)
            
            agents_list.append({
                'id': agent_config.id,
                'instanceId': getattr(agent_config, 'instanceId', None) or "",  # v6: Sub-agent instance ID
                'name': agent_config.name,
                'endpoint_url': agent_config.endpoint.url,
                'endpoint_path': agent_config.endpoint.path or "/rpc",
                'node_config': agent_node,
                'timeout': agent_timeout,
                'max_retries': agent_retry.max_retries if agent_retry.enabled else 0,
                'retry_config': agent_retry,
                'capability_id': capability_id,
                'skill_id': skill_id
            })
        
        # Execute in parallel
        result = await self.parallel_executor.execute_parallel(
            agents=agents_list,
            input_data=state.input,
            agent_executor_func=execute_single_agent,
            min_success_count=min_success_count,
            failure_strategy=failure_strategy
        )
        
        # GATHER results
        gathered_output = self.parallel_executor.gather_results(result, merge_strategy="merge")
        
        # Update state with gathered results
        state.parallel_results.update(result.results)
        state.parallel_errors.update({k: str(v) for k, v in result.errors.items()})
        
        # Apply handoff strategy for gathered results
        state = self._apply_handoff_strategy(
            state,
            gathered_output,
            {},
            {}
        )
        
        # Update state
        state.step += 1
        
        logger.info(
            f"✅ Parallel group completed: {len(result.results)}/{len(agents_list)} succeeded "
            f"(duration: {result.total_duration:.2f}s)"
        )
        
        # Record parallel group metrics
        metrics_collector = get_metrics_collector()
        if metrics_collector:
            metrics_collector.record_parallel_execution(
                group_id=agent_nodes[0].id if agent_nodes else "parallel_group",
                agent_count=len(agents_list),
                duration=result.total_duration
            )
        
        if not result.success:
            gov_violations = []
            other_errors = []
            for agent_name, error in result.errors.items():
                if isinstance(error, GovernanceViolation):
                    gov_violations.append({
                        "agent": agent_name,
                        "policy": error.policy_name,
                        "violation_type": error.violation_type,
                        "action": error.action,
                        "details": error.details,
                        "phase": getattr(error, 'phase', 'PRE_EXECUTION')
                    })
                else:
                    other_errors.append({"agent": agent_name, "error": str(error)})

            if gov_violations:
                state.errors.extend(gov_violations)
                first = gov_violations[0]
                raise GovernanceViolation(
                    policy_id=first.get("policy", ""),
                    policy_name=first["policy"],
                    violation_type=first["violation_type"],
                    action=first["action"],
                    details=f"{first['details']} (blocked {len(gov_violations)} agent(s))",
                    phase=first.get("phase", "PRE_EXECUTION"),
                )
            raise Exception(
                f"Parallel execution failed: {len(result.errors)} agents failed"
            )
        
        return state
    
    def _apply_input_mapping(
        self,
        state: WorkflowState,
        mapping: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        Apply input mapping from state to agent input using JMESPath.
        
        Supports two formats:
        
        Format 1 - Simple string mapping:
        {
            "query": "$.input.query",           # Extract from state.input.query
            "data": "$.shared_state.fetched_data"  # Extract from state.shared_state.fetched_data
        }
        
        Format 2 - Nested dict mapping:
        {
            "data_summary": {
                "record_count": "$.shared_state.fetch_count",
                "quality_score": "$.shared_state.validation_result.quality_score"
            }
        }
        """
        import jmespath
        import logging
        local_logger = logging.getLogger("core.workflow_builder_v2")
        
        if not mapping:
            return state.input
        
        agent_input = {}
        state_dict = state.dict()
        
        def extract_value(source_path: str, state_data: Dict[str, Any]) -> Any:
            """Extract a value using JMESPath, handling $. prefix."""
            if isinstance(source_path, str):
                # Strip $. prefix if present (not valid JMESPath)
                original_path = source_path
                if source_path.startswith("$."):
                    source_path = source_path[2:]  # Remove "$."
                
                try:
                    result = jmespath.search(source_path, state_data)
                    local_logger.info(f"JMESPath '{original_path}' -> '{source_path}' = {type(result).__name__} (found={'yes' if result is not None else 'no'})")
                    return result
                except Exception as e:
                    local_logger.warning(f"JMESPath error for '{source_path}': {e}")
                    return None
            return source_path
        
        for target_key, source_path_or_nested in mapping.items():
            try:
                if isinstance(source_path_or_nested, dict):
                    # =============================================================
                    # NESTED MAPPING - Recursively extract values
                    # =============================================================
                    nested_result = {}
                    for nested_key, nested_source in source_path_or_nested.items():
                        if isinstance(nested_source, str):
                            value = extract_value(nested_source, state_dict)
                            if value is not None:
                                nested_result[nested_key] = value
                        elif isinstance(nested_source, dict):
                            # Double-nested (rare, but support it)
                            inner_result = {}
                            for inner_key, inner_source in nested_source.items():
                                if isinstance(inner_source, str):
                                    value = extract_value(inner_source, state_dict)
                                    if value is not None:
                                        inner_result[inner_key] = value
                            if inner_result:
                                nested_result[nested_key] = inner_result
                        else:
                            nested_result[nested_key] = nested_source
                    
                    if nested_result:
                        agent_input[target_key] = nested_result
                        local_logger.debug(f"Input mapping: {target_key} = <{type(nested_result).__name__} with {len(nested_result) if isinstance(nested_result, (dict, list)) else '?'} items>")
                
                elif isinstance(source_path_or_nested, str):
                    # =============================================================
                    # SIMPLE STRING MAPPING
                    # =============================================================
                    value = extract_value(source_path_or_nested, state_dict)
                    if value is not None:
                        agent_input[target_key] = value
                        local_logger.debug(f"Input mapping: {target_key} = <{type(value).__name__}>")
                
                else:
                    # Direct value (literal)
                    agent_input[target_key] = source_path_or_nested
                    
            except Exception as e:
                local_logger.warning(f"Failed to map {source_path_or_nested} to {target_key}: {e}")
        
        return agent_input
    
    def _process_agent_output_content_type(
        self,
        agent_output: Dict[str, Any],
        agent_config,
        state: WorkflowState,
        agent_name: str = ""
    ) -> Dict[str, Any]:
        """
        Process agent output based on content type configuration.
        
        Handles:
        1. Content type validation if outputSchema.contentType is set
        2. Artifact processing if outputSchema.artifacts.enabled is true
        3. ContentEnvelope unwrapping for complex types
        
        Backward Compatible: If no contentType in schema, returns output as-is.
        
        Args:
            agent_output: Raw agent output
            agent_config: SubAgentConfig with outputSchema
            state: Current workflow state (for context)
            agent_name: Agent name for logging
            
        Returns:
            Processed agent output
        """
        # Try to import content types module (optional dependency)
        try:
            from .content_types import (
                ContentType, 
                ContentEnvelope,
                process_output_with_schema,
                Artifact
            )
            content_types_available = True
        except ImportError:
            content_types_available = False
            logger.debug(f"Content types module not available for {agent_name}, skipping content type processing")
            return agent_output
        
        # Get output schema
        output_schema = agent_config.outputSchema
        if not output_schema:
            return agent_output
        
        # Check if this is a new-format schema with contentType
        content_type_str = output_schema.get("contentType") if isinstance(output_schema, dict) else None
        if not content_type_str:
            # Legacy schema - no content type processing needed
            return agent_output
        
        logger.debug(f"📦 Processing output content type for {agent_name}: {content_type_str}")
        
        # Process output based on content type
        try:
            processed_output = process_output_with_schema(agent_output, output_schema)
            
            # Handle artifacts if present and enabled
            artifacts_config = output_schema.get("artifacts", {})
            if artifacts_config.get("enabled") and "artifacts" in agent_output:
                processed_output = self._process_output_artifacts(
                    processed_output,
                    output_schema,
                    state,
                    agent_name
                )
            
            return processed_output
            
        except Exception as e:
            logger.warning(f"⚠️  Content type processing failed for {agent_name}: {e}")
            # Return original output on failure (graceful degradation)
            return agent_output
    
    def _process_output_artifacts(
        self,
        agent_output: Dict[str, Any],
        output_schema: Dict[str, Any],
        state: WorkflowState,
        agent_name: str = ""
    ) -> Dict[str, Any]:
        """
        Process artifacts in agent output.
        
        If artifacts contain inline data, upload to configured storage backend
        and replace with URIs.
        
        Args:
            agent_output: Agent output with potential artifacts
            output_schema: Output schema with artifact configuration
            state: Current workflow state
            agent_name: Agent name for logging
            
        Returns:
            Output with artifact URIs
        """
        try:
            from .artifact_store import get_artifact_store, Artifact
            from .content_types import ContentType
        except ImportError:
            logger.debug("Artifact store not available, skipping artifact processing")
            return agent_output
        
        artifacts_config = output_schema.get("artifacts", {})
        if not artifacts_config.get("enabled"):
            return agent_output
        
        artifacts = agent_output.get("artifacts", [])
        if not artifacts:
            return agent_output
        
        # Get storage configuration
        max_count = artifacts_config.get("maxCount", 5)
        storage_backend = artifacts_config.get("storageBackend")
        
        # Process artifacts
        processed_artifacts = []
        for i, artifact_data in enumerate(artifacts[:max_count]):
            try:
                # Skip if already has URI (already stored)
                if isinstance(artifact_data, dict) and artifact_data.get("uri"):
                    processed_artifacts.append(artifact_data)
                    continue
                
                # Extract artifact info
                if isinstance(artifact_data, dict):
                    name = artifact_data.get("name", f"artifact_{i}")
                    data = artifact_data.get("data")
                    mime_type = artifact_data.get("mimeType", "application/octet-stream")
                    artifact_type = artifact_data.get("type", "ARTIFACT")
                else:
                    # If artifact is raw bytes or string
                    name = f"artifact_{i}"
                    data = artifact_data
                    mime_type = "application/octet-stream"
                    artifact_type = "ARTIFACT"
                
                if data is None:
                    processed_artifacts.append(artifact_data)
                    continue
                
                # Handle base64 encoded data
                if isinstance(data, str):
                    import base64
                    try:
                        # Try to decode as base64
                        data_bytes = base64.b64decode(data)
                    except Exception:
                        # If not base64, encode as UTF-8
                        data_bytes = data.encode("utf-8")
                elif isinstance(data, bytes):
                    data_bytes = data
                else:
                    # Convert to JSON string
                    data_bytes = json.dumps(data).encode("utf-8")
                
                # Get artifact store and upload
                try:
                    store = get_artifact_store()
                    
                    try:
                        content_type = ContentType(artifact_type)
                    except ValueError:
                        content_type = ContentType.ARTIFACT
                    
                    artifact = Artifact(
                        name=name,
                        type=content_type,
                        mimeType=mime_type
                    )
                    
                    # Upload to storage (run in async context)
                    import asyncio
                    loop = asyncio.get_event_loop()
                    if loop.is_running():
                        # We're already in async context
                        metadata_coro = store.upload(
                            artifact, 
                            data_bytes, 
                            state.workflow_id, 
                            agent_name
                        )
                        # Create a task and wait for it
                        import concurrent.futures
                        with concurrent.futures.ThreadPoolExecutor() as executor:
                            future = executor.submit(asyncio.run, metadata_coro)
                            metadata = future.result(timeout=30)
                    else:
                        metadata = asyncio.run(store.upload(
                            artifact, 
                            data_bytes, 
                            state.workflow_id, 
                            agent_name
                        ))
                    
                    # Replace inline data with URI
                    processed_artifacts.append({
                        "name": name,
                        "type": artifact_type,
                        "mimeType": mime_type,
                        "uri": metadata.uri,
                        "size": metadata.size,
                        "checksum": metadata.checksum
                    })
                    
                    logger.info(f"📦 Artifact uploaded: {name} -> {metadata.uri}")
                    
                except Exception as e:
                    logger.warning(f"⚠️  Failed to upload artifact {name}: {e}")
                    processed_artifacts.append(artifact_data)
                    
            except Exception as e:
                logger.warning(f"⚠️  Failed to process artifact {i}: {e}")
                processed_artifacts.append(artifact_data)
        
        agent_output["artifacts"] = processed_artifacts
        return agent_output
    
    def _apply_handoff_strategy(
        self,
        state: WorkflowState,
        agent_output: Dict[str, Any],
        agent_context: Dict[str, Any],
        output_mapping: Dict[str, Any],
        agent_name: str = ""
    ) -> WorkflowState:
        """
        Apply handoff strategy to merge agent output into state.
        
        Uses configuration from:
        - handoffStrategy.dataFlow: ACCUMULATE, PASS_THROUGH, MERGE, SPLIT
        - workflow.nodes[].outputMapping: JMESPath-based output mapping
        
        Output Mapping Formats (from schema):
        
        Format 1 - Flat mapping (source key -> target path):
        {
            "data": "fetcher.data",           # Maps agent_output["data"] -> state.shared_state["fetcher"]["data"]
            "count": "fetcher.count",         # Maps agent_output["count"] -> state.shared_state["fetcher"]["count"]
        }
        
        Format 2 - Nested mapping (target key -> {field: JMESPath expression}):
        {
            "approval_result": {
                "decision": "$.decision",     # Maps agent_output["decision"] -> state.shared_state["approval_result"]["decision"]
                "approver": "$.approver",     # Maps agent_output["approver"] -> state.shared_state["approval_result"]["approver"]
            }
        }
        """
        import jmespath
        data_flow = self.handoff_strategy.dataFlow
        
        logger.info(f"🔄 Applying handoff strategy: {data_flow}")
        logger.info(f"   Agent: {agent_name}")
        logger.info(f"   Agent output keys: {list(agent_output.keys())}")
        logger.info(f"   Output mapping keys: {list(output_mapping.keys()) if isinstance(output_mapping, dict) else type(output_mapping).__name__}")
        
        if data_flow == "ACCUMULATE":
            logger.info(f"   Strategy: ACCUMULATE - merging agent output into state")
            
            # Merge agent output into state.input for next agent
            state.input = {**state.input, **agent_output}
            state.context = {**state.context, **agent_context}
            
            if output_mapping:
                logger.info(f"   Applying output mapping using JMESPath notation")
                for output_key, target_path_or_nested in output_mapping.items():
                    
                    # Check if this is a nested mapping (dict) or flat mapping (string)
                    if isinstance(target_path_or_nested, dict):
                        # =============================================================
                        # NESTED MAPPING FORMAT (e.g., approval_result: {decision: $.decision})
                        # =============================================================
                        # Extract values from agent_output using JMESPath and build nested structure
                        nested_result = {}
                        for field_name, jmespath_expr in target_path_or_nested.items():
                            # JMESPath expressions start with $. - strip it for jmespath library
                            if isinstance(jmespath_expr, str) and jmespath_expr.startswith("$."):
                                # Convert $.field to just field for jmespath
                                expr = jmespath_expr[2:]  # Remove "$."
                                try:
                                    value = jmespath.search(expr, agent_output)
                                    if value is not None:
                                        nested_result[field_name] = value
                                        logger.debug(f"      {jmespath_expr} -> {output_key}.{field_name} = <{type(value).__name__}>")
                                except Exception as e:
                                    logger.warning(f"      JMESPath error for {jmespath_expr}: {e}")
                            elif isinstance(jmespath_expr, dict):
                                # Nested dict within nested mapping - recursively extract
                                inner_result = {}
                                for inner_field, inner_expr in jmespath_expr.items():
                                    if isinstance(inner_expr, str) and inner_expr.startswith("$."):
                                        expr = inner_expr[2:]
                                        try:
                                            value = jmespath.search(expr, agent_output)
                                            if value is not None:
                                                inner_result[inner_field] = value
                                        except Exception as e:
                                            logger.warning(f"      JMESPath error for {inner_expr}: {e}")
                                if inner_result:
                                    nested_result[field_name] = inner_result
                            else:
                                # Direct value or other type
                                nested_result[field_name] = jmespath_expr
                        
                        # Store the nested result in shared_state
                        if nested_result:
                            state.shared_state[output_key] = nested_result
                            logger.info(f"      ✅ Nested mapping: shared_state['{output_key}'] = <dict with {len(nested_result)} keys>")
                    
                    elif isinstance(target_path_or_nested, str):
                        # =============================================================
                        # FLAT MAPPING FORMAT (e.g., data: fetcher.data)
                        # =============================================================
                        target_path = target_path_or_nested
                        
                        # Check if target_path is a JMESPath expression (starts with $.)
                        if target_path.startswith("$."):
                            # It's a JMESPath source expression, extract from agent_output
                            expr = target_path[2:]
                            try:
                                value = jmespath.search(expr, agent_output)
                                if value is not None:
                                    # Check if output_key contains dots - create nested structure
                                    if "." in output_key:
                                        self._set_nested_value(state.shared_state, output_key, value)
                                        logger.debug(f"      {target_path} -> shared_state.{output_key} = <{type(value).__name__}> (nested)")
                                    else:
                                        state.shared_state[output_key] = value
                                        logger.debug(f"      {target_path} -> shared_state.{output_key} = <{type(value).__name__}>")
                            except Exception as e:
                                logger.warning(f"      JMESPath error for {target_path}: {e}")
                        else:
                            # It's a target path - get value from agent_output[output_key]
                            value = agent_output.get(output_key)
                            
                            if value is not None:
                                # Parse target path (e.g., "fetcher.data" or "output.status")
                                path_parts = target_path.split(".")
                                
                                if len(path_parts) == 1:
                                    # Simple mapping to shared_state
                                    state.shared_state[target_path] = value
                                    logger.debug(f"      {output_key} -> shared_state.{target_path}")
                                
                                elif path_parts[0] == "output":
                                    # Map to state.output
                                    nested_key = ".".join(path_parts[1:])
                                    self._set_nested_value(state.output, nested_key, value)
                                    logger.debug(f"      {output_key} -> output.{nested_key}")
                                
                                else:
                                    # Map to state.shared_state with nested structure
                                    # e.g., "fetcher.data" -> shared_state["fetcher"]["data"]
                                    self._set_nested_value(state.shared_state, target_path, value)
                                    logger.debug(f"      {output_key} -> shared_state.{target_path}")
            else:
                # No mapping specified - store under agent name
                if agent_name:
                    state.shared_state[agent_name] = agent_output
                    logger.debug(f"      Stored output under shared_state.{agent_name}")
                else:
                    state.shared_state.update(agent_output)
                    logger.debug(f"      Updated shared_state with all agent output")
        
        elif data_flow == "PASS_THROUGH":
            logger.info(f"   Strategy: PASS_THROUGH - replacing state with agent output")
            state.input = agent_output
            state.context = agent_context
        
        elif data_flow == "MERGE":
            logger.info(f"   Strategy: MERGE - deep merging agent output into state")
            state.input = self._deep_merge(state.input, agent_output)
            state.context = self._deep_merge(state.context, agent_context)
        
        elif data_flow == "SPLIT":
            logger.info(f"   Strategy: SPLIT - storing agent output separately")
            if agent_name:
                state.shared_state[agent_name] = agent_output
        
        logger.info(f"✅ Handoff complete. State input keys: {list(state.input.keys())}")
        logger.info(f"   Shared state keys: {list(state.shared_state.keys())}")
        return state
    
    def _set_nested_value(self, data: Dict[str, Any], path: str, value: Any) -> None:
        """Set a nested value in a dictionary using dot notation."""
        parts = path.split(".")
        current = data
        
        for part in parts[:-1]:
            if part not in current:
                current[part] = {}
            current = current[part]
        
        current[parts[-1]] = value
    
    def _deep_merge(self, base: Dict[str, Any], update: Dict[str, Any]) -> Dict[str, Any]:
        """Deep merge two dictionaries."""
        result = dict(base)
        
        for key, value in update.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        
        return result
    
    def _create_condition_handler(self, edge_config) -> Callable:
        """Create condition evaluator for conditional edges."""
        condition_expr = edge_config.condition
        target_label = edge_config.label or "default"
        
        def condition_evaluator(state: WorkflowState) -> str:
            import jmespath
            state_dict = state.dict()
            
            # For simple equality conditions like "approval_result.decision == 'APPROVED'"
            # Try to evaluate as Python expression first, then fall back to JMESPath
            try:
                # Extract the path and expected value from the condition
                # Handle patterns like "x.y == 'VALUE'" or "x.y == VALUE"
                if " == " in condition_expr:
                    parts = condition_expr.split(" == ")
                    if len(parts) == 2:
                        path = parts[0].strip()
                        expected = parts[1].strip().strip("'\"")
                        
                        actual = None
                        
                        # =============================================================
                        # PRIORITY 1: Check shared_state first (where output mappings store data)
                        # =============================================================
                        # For paths like "approval_result.decision", check shared_state["approval_result"]["decision"]
                        shared_state = state_dict.get('shared_state', {})
                        if shared_state:
                            actual = jmespath.search(path, shared_state)
                            if actual is not None:
                                logger.debug(f"  Found in shared_state: {path} = <{type(actual).__name__}>")
                        
                        # =============================================================
                        # PRIORITY 2: Check full state dict
                        # =============================================================
                        if actual is None:
                            actual = jmespath.search(path, state_dict)
                            if actual is not None:
                                logger.debug(f"  Found in state_dict: {path} = <{type(actual).__name__}>")
                        
                        # =============================================================
                        # PRIORITY 3: Check input dict for flat keys
                        # =============================================================
                        if actual is None and '.' in path:
                            # Try flat key (e.g., "decision" instead of "approval_result.decision")
                            flat_key = path.split('.')[-1]
                            if flat_key in state_dict.get('input', {}):
                                actual = state_dict['input'].get(flat_key)
                                logger.debug(f"  Found in input (flat key): {flat_key} = <{type(actual).__name__}>")
                            elif flat_key in state_dict:
                                actual = state_dict.get(flat_key)
                                logger.debug(f"  Found in state_dict (flat key): {flat_key} = <{type(actual).__name__}>")
                        
                        # =============================================================
                        # PRIORITY 4: Check agent_outputs
                        # =============================================================
                        if actual is None:
                            agent_outputs = state_dict.get('agent_outputs', {})
                            if agent_outputs:
                                actual = jmespath.search(path, agent_outputs)
                                if actual is not None:
                                    logger.debug(f"  Found in agent_outputs: {path} = <{type(actual).__name__}>")
                        
                        logger.info(f"🔍 Condition evaluation: {path} == '{expected}'")
                        logger.info(f"   Actual value: <{type(actual).__name__}> (match={'yes' if actual is not None else 'no'})")
                        logger.info(f"   Shared state keys: {list(shared_state.keys())}")
                        
                        # Case-insensitive string comparison
                        actual_str = str(actual).upper() if actual is not None else None
                        expected_str = str(expected).upper()
                        
                        if actual_str == expected_str:
                            logger.info(f"✅ Condition met: {condition_expr} → routing to {target_label}")
                            return target_label
                        else:
                            logger.info(f"❌ Condition not met: {condition_expr} (actual: <{type(actual).__name__}>, expected: {expected})")
                            return "fallback"
                
                # Fallback to simple JMESPath search
                result = jmespath.search(condition_expr, state_dict)
                logger.debug(f"JMESPath result for '{condition_expr}': {type(result).__name__} (truthy={bool(result)})")
                return target_label if result else "fallback"
                
            except Exception as e:
                logger.warning(f"Condition evaluation error: {e}")
                # Default to proceeding with the target
                logger.info(f"⚠️ Condition evaluation failed, defaulting to: {target_label}")
                return target_label
        
        return condition_evaluator
    
    def _create_multi_branch_condition_handler(self, source: str, edges: list, end_nodes: set = None) -> Callable:
        """Create condition evaluator for multiple conditional edges from the same source.
        
        This handles cases where a node has multiple outgoing conditional edges,
        each with different conditions leading to different targets.
        """
        end_nodes = end_nodes or set()
        
        # Build list of (condition, label, target) tuples
        branches = []
        default_label = None
        for edge in edges:
            label = edge.label or edge.target.replace("_node", "")
            branches.append((edge.condition, label, edge.target))
            # Use first branch as default if no explicit default
            if default_label is None:
                default_label = label
        
        def multi_branch_evaluator(state: WorkflowState) -> str:
            import jmespath
            state_dict = state.dict()
            shared_state = state_dict.get('shared_state', {})
            
            logger.info(f"🔀 Multi-branch evaluation for: {source}")
            logger.info(f"   Branches: {[(b[0], b[1]) for b in branches]}")
            logger.info(f"   Shared state keys: {list(shared_state.keys())}")
            
            for condition_expr, label, target in branches:
                try:
                    result = self._evaluate_condition(condition_expr, state_dict, shared_state)
                    logger.info(f"   Condition '{condition_expr}' → {result}")
                    if result:
                        logger.info(f"✅ Branch selected: {label} → {target}")
                        return label
                except Exception as e:
                    logger.warning(f"   Condition evaluation error for '{condition_expr}': {e}")
                    continue
            
            # No condition matched - use default or END
            logger.info(f"⚠️ No condition matched, using default: {default_label}")
            return default_label or "__end__"
        
        return multi_branch_evaluator
    
    def _evaluate_condition(self, condition_expr: str, state_dict: dict, shared_state: dict) -> bool:
        """Evaluate a condition expression against state.
        
        Supports:
        - Simple equality: "field == 'value'"
        - Negation: "!field" or "!is_duplicate"
        - Boolean: "field" (truthy check)
        - Compound: "field1 && field2" or "field1 || field2"
        - Parentheses: "(field1 || field2) && field3"
        """
        import jmespath
        
        # Strip outer whitespace
        condition_expr = condition_expr.strip()
        
        # Handle parentheses - strip outer parentheses if they wrap the entire expression
        if condition_expr.startswith("(") and condition_expr.endswith(")"):
            # Check if the parentheses are balanced and wrap the entire expression
            depth = 0
            balanced = True
            for i, char in enumerate(condition_expr):
                if char == "(":
                    depth += 1
                elif char == ")":
                    depth -= 1
                # If depth reaches 0 before the end, parentheses don't wrap entire expression
                if depth == 0 and i < len(condition_expr) - 1:
                    balanced = False
                    break
            if balanced and depth == 0:
                # Parentheses wrap entire expression, strip them
                return self._evaluate_condition(condition_expr[1:-1], state_dict, shared_state)
        
        # Handle compound conditions with && (AND) - respect parentheses
        if " && " in condition_expr:
            parts = self._split_respecting_parens(condition_expr, " && ")
            if len(parts) > 1:
                return all(self._evaluate_condition(p.strip(), state_dict, shared_state) for p in parts)
        
        # Handle compound conditions with || (OR) - respect parentheses
        if " || " in condition_expr:
            parts = self._split_respecting_parens(condition_expr, " || ")
            if len(parts) > 1:
                return any(self._evaluate_condition(p.strip(), state_dict, shared_state) for p in parts)
        
        # Handle negation
        if condition_expr.startswith("!"):
            inner = condition_expr[1:].strip()
            return not self._evaluate_condition(inner, state_dict, shared_state)
        
        # Handle equality comparison
        if " == " in condition_expr:
            parts = condition_expr.split(" == ")
            if len(parts) == 2:
                path = parts[0].strip()
                expected = parts[1].strip().strip("'\"")
                actual = self._get_value_from_state(path, state_dict, shared_state)
                # Case-insensitive string comparison
                actual_str = str(actual).upper() if actual is not None else ""
                expected_str = str(expected).upper()
                return actual_str == expected_str
        
        # Handle inequality comparison
        if " != " in condition_expr:
            parts = condition_expr.split(" != ")
            if len(parts) == 2:
                path = parts[0].strip()
                expected = parts[1].strip().strip("'\"")
                actual = self._get_value_from_state(path, state_dict, shared_state)
                actual_str = str(actual).upper() if actual is not None else ""
                expected_str = str(expected).upper()
                return actual_str != expected_str
        
        # Simple boolean/truthy check
        value = self._get_value_from_state(condition_expr, state_dict, shared_state)
        return bool(value)
    
    def _split_respecting_parens(self, expr: str, delimiter: str) -> list:
        """Split expression by delimiter, respecting parentheses.
        
        For example: "a && (b || c) && d" split by " && " returns ["a", "(b || c)", "d"]
        """
        parts = []
        current = []
        depth = 0
        i = 0
        
        while i < len(expr):
            # Check for delimiter at current position (only at depth 0)
            if depth == 0 and expr[i:i+len(delimiter)] == delimiter:
                parts.append("".join(current).strip())
                current = []
                i += len(delimiter)
                continue
            
            char = expr[i]
            if char == "(":
                depth += 1
            elif char == ")":
                depth -= 1
            
            current.append(char)
            i += 1
        
        # Add the last part
        if current:
            parts.append("".join(current).strip())
        
        return parts
    
    def _get_value_from_state(self, path: str, state_dict: dict, shared_state: dict):
        """Get a value from state using JMESPath, checking multiple locations."""
        import jmespath
        
        # Priority 1: Check shared_state
        if shared_state:
            result = jmespath.search(path, shared_state)
            if result is not None:
                return result
        
        # Priority 2: Check full state dict
        result = jmespath.search(path, state_dict)
        if result is not None:
            return result
        
        # Priority 3: Check input dict for flat keys
        if '.' in path:
            flat_key = path.split('.')[-1]
            if flat_key in state_dict.get('input', {}):
                return state_dict['input'].get(flat_key)
            if flat_key in state_dict:
                return state_dict.get(flat_key)
        else:
            # Direct key lookup
            if path in state_dict.get('input', {}):
                return state_dict['input'].get(path)
            if path in shared_state:
                return shared_state.get(path)
            if path in state_dict:
                return state_dict.get(path)
        
        # Priority 4: Check agent_outputs
        agent_outputs = state_dict.get('agent_outputs', {})
        if agent_outputs:
            result = jmespath.search(path, agent_outputs)
            if result is not None:
                return result
        
        return None
    
    def _create_condition_node_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler for CONDITION node."""
        async def condition_handler(state: WorkflowState) -> WorkflowState:
            state.current_node = node_config.id
            state.visited_nodes.append(node_config.id)
            return state
        return condition_handler
    
    def _create_transform_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler for TRANSFORM node."""
        async def transform_handler(state: WorkflowState) -> WorkflowState:
            state.current_node = node_config.id
            state.visited_nodes.append(node_config.id)
            return state
        return transform_handler
    
    def _create_loop_handler(self, node_config: WorkflowNodeConfig) -> Callable:
        """Create handler for LOOP node."""
        async def loop_handler(state: WorkflowState) -> WorkflowState:
            state.current_node = node_config.id
            state.visited_nodes.append(node_config.id)
            return state
        return loop_handler

