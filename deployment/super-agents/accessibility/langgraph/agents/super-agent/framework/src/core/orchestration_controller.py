"""
PHTN.AI Super-Agent Framework - Priority 2: Orchestration Controller

Implements Priority 2 "Should Have" features:
1. Global Task Timeout Kill Switch
   - Hard stop orchestration after superAgent.configuration.timeout
   - Gracefully cancel all running agents
   - Return partial results when possible

2. Tiered Response Degradation
   - Tier 1: All agents → Full response
   - Tier 2: Critical agents only → Partial response  
   - Tier 3: Super-agent only → Degraded response

3. Step Budget Enforcement
   - Max number of agent invocations per workflow
   - Configurable via superAgent.configuration.maxStepsPerRequest

Configuration from PHTN-SCHEMA.json:
- superAgent.configuration.timeout → Global orchestration timeout
- superAgent.configuration.maxStepsPerRequest → Step budget
- subAgents[].priority → Agent criticality (critical/normal/optional)
- subAgents[].configuration.degradationTier → Response tier

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import asyncio
import logging
import time
from enum import Enum
from typing import Dict, Any, Optional, List, Set, Callable, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
import threading
from functools import wraps

logger = logging.getLogger(__name__)


# =============================================================================
# Enums and Constants
# =============================================================================

class OrchestrationState(Enum):
    """State of the orchestration execution."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    CANCELLED = "cancelled"
    TIMEOUT = "timeout"
    DEGRADED = "degraded"
    ERROR = "error"


class DegradationTier(Enum):
    """Response degradation tiers."""
    TIER_1_FULL = 1          # All agents → Full response
    TIER_2_CRITICAL = 2      # Critical agents only → Partial response
    TIER_3_SUPER_ONLY = 3    # Super-agent only → Degraded response


class AgentPriority(Enum):
    """Agent priority for degradation decisions."""
    CRITICAL = "critical"     # Must complete for valid response
    NORMAL = "normal"         # Should complete but can be skipped
    OPTIONAL = "optional"     # Nice to have, skip under pressure


# =============================================================================
# Exceptions
# =============================================================================

class OrchestrationTimeoutError(Exception):
    """Raised when global orchestration timeout is exceeded."""
    def __init__(
        self,
        timeout_seconds: float,
        elapsed_seconds: float,
        completed_agents: List[str],
        pending_agents: List[str],
        partial_results: Dict[str, Any] = None
    ):
        self.timeout_seconds = timeout_seconds
        self.elapsed_seconds = elapsed_seconds
        self.completed_agents = completed_agents
        self.pending_agents = pending_agents
        self.partial_results = partial_results or {}
        
        msg = (
            f"Orchestration timeout after {elapsed_seconds:.2f}s "
            f"(limit: {timeout_seconds}s). "
            f"Completed: {len(completed_agents)}, Pending: {len(pending_agents)}"
        )
        super().__init__(msg)


class StepBudgetExceededError(Exception):
    """Raised when step budget is exceeded."""
    def __init__(
        self,
        max_steps: int,
        current_steps: int,
        agent_name: str = None
    ):
        self.max_steps = max_steps
        self.current_steps = current_steps
        self.agent_name = agent_name
        
        msg = f"Step budget exceeded: {current_steps}/{max_steps} steps"
        if agent_name:
            msg += f" (blocked agent: {agent_name})"
        super().__init__(msg)


class DegradedResponseError(Exception):
    """Indicates response is degraded due to agent failures."""
    def __init__(
        self,
        tier: DegradationTier,
        available_agents: List[str],
        failed_agents: List[str],
        partial_results: Dict[str, Any]
    ):
        self.tier = tier
        self.available_agents = available_agents
        self.failed_agents = failed_agents
        self.partial_results = partial_results
        
        msg = f"Response degraded to {tier.name}: {len(available_agents)} agents available"
        super().__init__(msg)


# =============================================================================
# Data Classes
# =============================================================================

@dataclass
class AgentInvocation:
    """Record of a single agent invocation."""
    agent_id: str
    agent_name: str
    step_number: int
    start_time: datetime
    end_time: Optional[datetime] = None
    duration_ms: Optional[float] = None
    status: str = "running"
    result: Optional[Dict[str, Any]] = None
    error: Optional[str] = None
    priority: AgentPriority = AgentPriority.NORMAL


@dataclass
class OrchestrationContext:
    """
    Context for tracking orchestration execution state.
    
    Used by the Kill Switch, Degradation Controller, and Step Budget.
    """
    # Identification
    execution_id: str
    workflow_id: str
    
    # Timeout configuration (from superAgent.configuration.timeout)
    timeout_seconds: float = 120.0
    
    # Step budget (from superAgent.configuration.maxStepsPerRequest)
    max_steps: int = 50
    
    # State tracking
    state: OrchestrationState = OrchestrationState.PENDING
    start_time: Optional[datetime] = None
    end_time: Optional[datetime] = None
    
    # Agent tracking
    completed_agents: List[str] = field(default_factory=list)
    pending_agents: Set[str] = field(default_factory=set)
    running_agents: Set[str] = field(default_factory=set)
    failed_agents: Dict[str, str] = field(default_factory=dict)  # agent_id -> error
    
    # Step counting
    current_step: int = 0
    invocations: List[AgentInvocation] = field(default_factory=list)
    
    # Degradation state
    current_tier: DegradationTier = DegradationTier.TIER_1_FULL
    degradation_reason: Optional[str] = None
    
    # Results
    partial_results: Dict[str, Any] = field(default_factory=dict)
    final_results: Dict[str, Any] = field(default_factory=dict)
    
    # Cancellation
    cancellation_requested: bool = False
    cancelled_agents: List[str] = field(default_factory=list)
    
    # Threading
    _lock: threading.Lock = field(default_factory=threading.Lock, repr=False)
    
    def elapsed_seconds(self) -> float:
        """Get elapsed time since orchestration started."""
        if not self.start_time:
            return 0.0
        end = self.end_time or datetime.utcnow()
        return (end - self.start_time).total_seconds()
    
    def remaining_seconds(self) -> float:
        """Get remaining time before timeout."""
        elapsed = self.elapsed_seconds()
        return max(0, self.timeout_seconds - elapsed)
    
    def is_timeout(self) -> bool:
        """Check if orchestration has timed out."""
        return self.elapsed_seconds() >= self.timeout_seconds
    
    def can_proceed(self) -> bool:
        """Check if orchestration can continue executing."""
        return (
            not self.cancellation_requested and
            not self.is_timeout() and
            self.current_step < self.max_steps and
            self.state in [OrchestrationState.PENDING, OrchestrationState.RUNNING]
        )
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for API responses."""
        return {
            "execution_id": self.execution_id,
            "workflow_id": self.workflow_id,
            "state": self.state.value,
            "timeout_seconds": self.timeout_seconds,
            "elapsed_seconds": round(self.elapsed_seconds(), 2),
            "remaining_seconds": round(self.remaining_seconds(), 2),
            "max_steps": self.max_steps,
            "current_step": self.current_step,
            "completed_agents": self.completed_agents,
            "pending_agents": list(self.pending_agents),
            "running_agents": list(self.running_agents),
            "failed_agents": self.failed_agents,
            "current_tier": self.current_tier.name,
            "degradation_reason": self.degradation_reason,
            "cancellation_requested": self.cancellation_requested
        }


@dataclass
class DegradationConfig:
    """
    Configuration for tiered response degradation.
    
    Loaded from PHTN-SCHEMA.json subAgents[].configuration.degradationTier
    and superAgent.configuration.degradation
    """
    # Enable degradation
    enabled: bool = True
    
    # Thresholds for tier transitions
    tier2_threshold_percent: float = 0.5  # Move to Tier 2 if < 50% agents respond
    tier3_threshold_percent: float = 0.2  # Move to Tier 3 if < 20% agents respond
    
    # Time thresholds (percentage of timeout)
    tier2_time_threshold: float = 0.7     # Consider Tier 2 at 70% of timeout
    tier3_time_threshold: float = 0.9     # Consider Tier 3 at 90% of timeout
    
    # Agent priority mapping (agent_id -> priority)
    agent_priorities: Dict[str, AgentPriority] = field(default_factory=dict)
    
    # Critical agents that must complete for Tier 1
    critical_agents: Set[str] = field(default_factory=set)
    
    # Response templates for degraded responses
    tier2_message: str = "Partial response: Some agents did not complete in time"
    tier3_message: str = "Degraded response: Only super-agent available"
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any], sub_agents: List[Any] = None) -> "DegradationConfig":
        """Create from schema configuration."""
        config = cls(
            enabled=data.get("enabled", True),
            tier2_threshold_percent=data.get("tier2ThresholdPercent", 0.5),
            tier3_threshold_percent=data.get("tier3ThresholdPercent", 0.2),
            tier2_time_threshold=data.get("tier2TimeThreshold", 0.7),
            tier3_time_threshold=data.get("tier3TimeThreshold", 0.9),
            tier2_message=data.get("tier2Message", "Partial response: Some agents did not complete"),
            tier3_message=data.get("tier3Message", "Degraded response: Only super-agent available")
        )
        
        # Parse agent priorities from subAgents configuration
        if sub_agents:
            for agent in sub_agents:
                agent_config = getattr(agent, 'configuration', None) or {}
                if isinstance(agent_config, dict):
                    priority_str = agent_config.get("priority", "normal")
                else:
                    priority_str = getattr(agent_config, 'priority', 'normal') or 'normal'
                
                try:
                    priority = AgentPriority(priority_str.lower())
                except ValueError:
                    priority = AgentPriority.NORMAL
                
                agent_id = getattr(agent, 'id', None) or str(agent)
                config.agent_priorities[agent_id] = priority
                
                if priority == AgentPriority.CRITICAL:
                    config.critical_agents.add(agent_id)
        
        return config


# =============================================================================
# Global Task Timeout Kill Switch
# =============================================================================

class OrchestrationKillSwitch:
    """
    Manages global orchestration timeout with graceful cancellation.
    
    Features:
    - Hard stop after superAgent.configuration.timeout
    - Graceful cancellation of running agents
    - Partial results preservation
    - OTEL span creation for timeout events
    """
    
    def __init__(self, timeout_seconds: float = 120.0):
        self.timeout_seconds = timeout_seconds
        self._contexts: Dict[str, OrchestrationContext] = {}
        self._lock = threading.Lock()
        self._cancellation_callbacks: Dict[str, List[Callable]] = {}
        
        logger.info(f"OrchestrationKillSwitch initialized with {timeout_seconds}s timeout")
    
    def create_context(
        self,
        execution_id: str,
        workflow_id: str,
        timeout_override: Optional[float] = None,
        max_steps: int = 50
    ) -> OrchestrationContext:
        """
        Create a new orchestration context.
        
        Args:
            execution_id: Unique execution ID
            workflow_id: Workflow ID from schema
            timeout_override: Override global timeout for this execution
            max_steps: Maximum agent invocations allowed
            
        Returns:
            OrchestrationContext for tracking
        """
        context = OrchestrationContext(
            execution_id=execution_id,
            workflow_id=workflow_id,
            timeout_seconds=timeout_override or self.timeout_seconds,
            max_steps=max_steps,
            state=OrchestrationState.PENDING
        )
        
        with self._lock:
            self._contexts[execution_id] = context
            self._cancellation_callbacks[execution_id] = []
        
        logger.info(
            f"[KILL_SWITCH] Created context for {execution_id}: "
            f"timeout={context.timeout_seconds}s, max_steps={max_steps}"
        )
        
        return context
    
    def start_orchestration(self, execution_id: str) -> OrchestrationContext:
        """Mark orchestration as started."""
        with self._lock:
            context = self._contexts.get(execution_id)
            if context:
                context.start_time = datetime.utcnow()
                context.state = OrchestrationState.RUNNING
                
                logger.info(f"[KILL_SWITCH] Orchestration {execution_id} started")
                
        return context
    
    def register_cancellation_callback(
        self,
        execution_id: str,
        callback: Callable[[], None]
    ) -> None:
        """Register a callback to be invoked on cancellation."""
        with self._lock:
            if execution_id in self._cancellation_callbacks:
                self._cancellation_callbacks[execution_id].append(callback)
    
    def check_timeout(self, execution_id: str) -> Tuple[bool, Optional[float]]:
        """
        Check if orchestration has timed out.
        
        Returns:
            Tuple of (is_timeout, remaining_seconds)
        """
        context = self._contexts.get(execution_id)
        if not context:
            return False, None
        
        remaining = context.remaining_seconds()
        is_timeout = context.is_timeout()
        
        if is_timeout and context.state == OrchestrationState.RUNNING:
            logger.warning(
                f"[KILL_SWITCH] Timeout detected for {execution_id} "
                f"after {context.elapsed_seconds():.2f}s"
            )
        
        return is_timeout, remaining
    
    async def trigger_kill_switch(
        self,
        execution_id: str,
        reason: str = "Timeout exceeded"
    ) -> OrchestrationContext:
        """
        Trigger the kill switch - cancel all running operations.
        
        This:
        1. Marks orchestration as cancelled/timeout
        2. Invokes all registered cancellation callbacks
        3. Preserves partial results
        4. Logs the event
        
        Args:
            execution_id: Execution to cancel
            reason: Reason for cancellation
            
        Returns:
            Updated OrchestrationContext
        """
        context = self._contexts.get(execution_id)
        if not context:
            logger.warning(f"[KILL_SWITCH] No context found for {execution_id}")
            return None
        
        with context._lock:
            if context.cancellation_requested:
                logger.info(f"[KILL_SWITCH] Already cancelled: {execution_id}")
                return context
            
            context.cancellation_requested = True
            context.state = OrchestrationState.TIMEOUT if "timeout" in reason.lower() else OrchestrationState.CANCELLED
            context.end_time = datetime.utcnow()
        
        logger.warning(
            f"[KILL_SWITCH] TRIGGERED for {execution_id}: {reason}. "
            f"Running agents: {list(context.running_agents)}"
        )
        
        # Invoke cancellation callbacks
        callbacks = self._cancellation_callbacks.get(execution_id, [])
        for callback in callbacks:
            try:
                if asyncio.iscoroutinefunction(callback):
                    await callback()
                else:
                    callback()
            except Exception as e:
                logger.error(f"[KILL_SWITCH] Callback error: {e}")
        
        return context
    
    def record_agent_start(
        self,
        execution_id: str,
        agent_id: str,
        agent_name: str,
        priority: AgentPriority = AgentPriority.NORMAL
    ) -> Optional[AgentInvocation]:
        """Record an agent starting execution."""
        context = self._contexts.get(execution_id)
        if not context:
            return None
        
        with context._lock:
            # Check step budget before allowing
            if context.current_step >= context.max_steps:
                raise StepBudgetExceededError(
                    max_steps=context.max_steps,
                    current_steps=context.current_step,
                    agent_name=agent_name
                )
            
            context.current_step += 1
            context.running_agents.add(agent_id)
            context.pending_agents.discard(agent_id)
            
            invocation = AgentInvocation(
                agent_id=agent_id,
                agent_name=agent_name,
                step_number=context.current_step,
                start_time=datetime.utcnow(),
                priority=priority
            )
            context.invocations.append(invocation)
            
            logger.debug(
                f"[KILL_SWITCH] Agent started: {agent_name} "
                f"(step {context.current_step}/{context.max_steps})"
            )
            
            return invocation
    
    def record_agent_complete(
        self,
        execution_id: str,
        agent_id: str,
        result: Dict[str, Any] = None,
        error: str = None
    ) -> None:
        """Record an agent completing execution."""
        context = self._contexts.get(execution_id)
        if not context:
            return
        
        with context._lock:
            context.running_agents.discard(agent_id)
            
            if error:
                context.failed_agents[agent_id] = error
            else:
                context.completed_agents.append(agent_id)
                if result:
                    context.partial_results[agent_id] = result
            
            # Update invocation record
            for inv in reversed(context.invocations):
                if inv.agent_id == agent_id and inv.status == "running":
                    inv.end_time = datetime.utcnow()
                    inv.duration_ms = (inv.end_time - inv.start_time).total_seconds() * 1000
                    inv.status = "error" if error else "completed"
                    inv.result = result
                    inv.error = error
                    break
            
            logger.debug(
                f"[KILL_SWITCH] Agent completed: {agent_id} "
                f"({'error' if error else 'success'})"
            )
    
    def complete_orchestration(
        self,
        execution_id: str,
        final_results: Dict[str, Any] = None
    ) -> OrchestrationContext:
        """Mark orchestration as completed."""
        context = self._contexts.get(execution_id)
        if not context:
            return None
        
        with context._lock:
            if context.state == OrchestrationState.RUNNING:
                context.state = OrchestrationState.COMPLETED
            context.end_time = datetime.utcnow()
            context.final_results = final_results or context.partial_results
        
        duration = context.elapsed_seconds()
        logger.info(
            f"[KILL_SWITCH] Orchestration {execution_id} completed in {duration:.2f}s. "
            f"Steps: {context.current_step}/{context.max_steps}, "
            f"Completed: {len(context.completed_agents)}, "
            f"Failed: {len(context.failed_agents)}"
        )
        
        return context
    
    def get_context(self, execution_id: str) -> Optional[OrchestrationContext]:
        """Get context for an execution."""
        return self._contexts.get(execution_id)
    
    def cleanup(self, execution_id: str) -> None:
        """Cleanup context after orchestration completes."""
        with self._lock:
            self._contexts.pop(execution_id, None)
            self._cancellation_callbacks.pop(execution_id, None)
    
    @asynccontextmanager
    async def timeout_context(
        self,
        execution_id: str,
        workflow_id: str,
        timeout_override: Optional[float] = None,
        max_steps: int = 50
    ):
        """
        Async context manager for orchestration with automatic timeout.
        
        Usage:
            async with kill_switch.timeout_context(exec_id, wf_id) as ctx:
                # Execute orchestration
                result = await orchestrate()
                
        Raises:
            OrchestrationTimeoutError: If timeout is exceeded
        """
        context = self.create_context(
            execution_id=execution_id,
            workflow_id=workflow_id,
            timeout_override=timeout_override,
            max_steps=max_steps
        )
        self.start_orchestration(execution_id)
        
        async def timeout_monitor():
            """Background task to monitor timeout."""
            await asyncio.sleep(context.timeout_seconds)
            if context.state == OrchestrationState.RUNNING:
                await self.trigger_kill_switch(
                    execution_id,
                    f"Global timeout of {context.timeout_seconds}s exceeded"
                )
        
        monitor_task = asyncio.create_task(timeout_monitor())
        
        try:
            yield context
        except asyncio.CancelledError:
            await self.trigger_kill_switch(execution_id, "Task cancelled")
            raise
        except Exception as e:
            context.state = OrchestrationState.ERROR
            context.end_time = datetime.utcnow()
            raise
        finally:
            monitor_task.cancel()
            try:
                await monitor_task
            except asyncio.CancelledError:
                pass
            
            if context.state == OrchestrationState.RUNNING:
                self.complete_orchestration(execution_id, context.partial_results)


# =============================================================================
# Tiered Response Degradation Controller
# =============================================================================

class DegradationController:
    """
    Manages tiered response degradation based on agent availability.
    
    Tiers:
    - Tier 1: All agents respond → Full response
    - Tier 2: Critical agents only → Partial response
    - Tier 3: Super-agent only → Degraded/cached response
    
    Triggers for degradation:
    - Agent failures (circuit breaker, timeout, error)
    - Time pressure (approaching global timeout)
    - Resource constraints (step budget)
    """
    
    def __init__(self, config: DegradationConfig = None):
        self.config = config or DegradationConfig()
        self._agent_status: Dict[str, bool] = {}  # agent_id -> is_available
        self._lock = threading.Lock()
        
        logger.info(f"DegradationController initialized: enabled={self.config.enabled}")
    
    def set_agent_availability(self, agent_id: str, is_available: bool) -> None:
        """Update agent availability status."""
        with self._lock:
            was_available = self._agent_status.get(agent_id, True)
            self._agent_status[agent_id] = is_available
            
            if was_available and not is_available:
                logger.warning(f"[DEGRADATION] Agent {agent_id} marked unavailable")
            elif not was_available and is_available:
                logger.info(f"[DEGRADATION] Agent {agent_id} restored")
    
    def calculate_tier(
        self,
        context: OrchestrationContext,
        total_agents: int
    ) -> DegradationTier:
        """
        Calculate current degradation tier based on orchestration state.
        
        Args:
            context: Current orchestration context
            total_agents: Total number of agents in workflow
            
        Returns:
            Current DegradationTier
        """
        if not self.config.enabled:
            return DegradationTier.TIER_1_FULL
        
        completed = len(context.completed_agents)
        failed = len(context.failed_agents)
        
        if total_agents == 0:
            return DegradationTier.TIER_3_SUPER_ONLY
        
        success_rate = completed / total_agents
        time_ratio = context.elapsed_seconds() / context.timeout_seconds if context.timeout_seconds > 0 else 0
        
        # Check critical agents
        critical_failed = any(
            agent_id in self.config.critical_agents
            for agent_id in context.failed_agents.keys()
        )
        
        # Tier 3: Severe degradation
        if (
            success_rate < self.config.tier3_threshold_percent or
            time_ratio > self.config.tier3_time_threshold or
            (critical_failed and completed == 0)
        ):
            return DegradationTier.TIER_3_SUPER_ONLY
        
        # Tier 2: Partial degradation
        if (
            success_rate < self.config.tier2_threshold_percent or
            time_ratio > self.config.tier2_time_threshold or
            critical_failed
        ):
            return DegradationTier.TIER_2_CRITICAL
        
        # Tier 1: Full response
        return DegradationTier.TIER_1_FULL
    
    def should_skip_agent(
        self,
        agent_id: str,
        context: OrchestrationContext,
        total_agents: int
    ) -> Tuple[bool, str]:
        """
        Determine if an agent should be skipped due to degradation.
        
        Args:
            agent_id: Agent to check
            context: Current orchestration context
            total_agents: Total agents in workflow
            
        Returns:
            Tuple of (should_skip, reason)
        """
        if not self.config.enabled:
            return False, ""
        
        current_tier = self.calculate_tier(context, total_agents)
        priority = self.config.agent_priorities.get(agent_id, AgentPriority.NORMAL)
        
        # Tier 1: Execute all
        if current_tier == DegradationTier.TIER_1_FULL:
            return False, ""
        
        # Tier 2: Skip optional agents
        if current_tier == DegradationTier.TIER_2_CRITICAL:
            if priority == AgentPriority.OPTIONAL:
                return True, f"Tier 2 degradation: skipping optional agent {agent_id}"
            return False, ""
        
        # Tier 3: Skip all non-critical
        if current_tier == DegradationTier.TIER_3_SUPER_ONLY:
            if priority != AgentPriority.CRITICAL:
                return True, f"Tier 3 degradation: skipping non-critical agent {agent_id}"
            return False, ""
        
        return False, ""
    
    def build_degraded_response(
        self,
        context: OrchestrationContext,
        tier: DegradationTier
    ) -> Dict[str, Any]:
        """
        Build a response appropriate for the degradation tier.
        
        Args:
            context: Orchestration context with partial results
            tier: Current degradation tier
            
        Returns:
            Response dictionary
        """
        base_response = {
            "status": "degraded" if tier != DegradationTier.TIER_1_FULL else "success",
            "degradation_tier": tier.name,
            "execution_id": context.execution_id,
            "steps_used": context.current_step,
            "elapsed_seconds": round(context.elapsed_seconds(), 2),
            "completed_agents": context.completed_agents,
            "failed_agents": list(context.failed_agents.keys()),
            "metadata": {
                "degradation_reason": context.degradation_reason,
                "timeout_seconds": context.timeout_seconds,
                "remaining_seconds": round(context.remaining_seconds(), 2)
            }
        }
        
        if tier == DegradationTier.TIER_1_FULL:
            # Full response with all results
            base_response["results"] = context.partial_results
            base_response["message"] = "All agents completed successfully"
            
        elif tier == DegradationTier.TIER_2_CRITICAL:
            # Filter to critical agent results only
            critical_results = {
                agent_id: result
                for agent_id, result in context.partial_results.items()
                if agent_id in self.config.critical_agents or
                   self.config.agent_priorities.get(agent_id) == AgentPriority.CRITICAL
            }
            base_response["results"] = critical_results
            base_response["message"] = self.config.tier2_message
            base_response["skipped_agents"] = [
                agent_id for agent_id in context.pending_agents
                if agent_id not in self.config.critical_agents
            ]
            
        elif tier == DegradationTier.TIER_3_SUPER_ONLY:
            # Minimal response
            base_response["results"] = {}
            base_response["message"] = self.config.tier3_message
            base_response["fallback"] = True
            base_response["skipped_agents"] = list(context.pending_agents)
        
        return base_response


# =============================================================================
# Step Budget Controller
# =============================================================================

class StepBudgetController:
    """
    Enforces maximum agent invocations per workflow.
    
    Configuration from PHTN-SCHEMA.json:
    - superAgent.configuration.maxStepsPerRequest
    - observability.costTracking.budgetLimits.maxStepsPerRequest
    """
    
    def __init__(self, max_steps: int = 50, warning_threshold: float = 0.8):
        self.max_steps = max_steps
        self.warning_threshold = warning_threshold
        self._execution_steps: Dict[str, int] = {}
        self._lock = threading.Lock()
        
        logger.info(f"StepBudgetController initialized: max_steps={max_steps}")
    
    def get_remaining_steps(self, execution_id: str) -> int:
        """Get remaining steps for an execution."""
        with self._lock:
            used = self._execution_steps.get(execution_id, 0)
            return max(0, self.max_steps - used)
    
    def can_execute_step(self, execution_id: str) -> Tuple[bool, str]:
        """
        Check if another step can be executed.
        
        Returns:
            Tuple of (can_execute, warning_message)
        """
        remaining = self.get_remaining_steps(execution_id)
        
        if remaining <= 0:
            return False, "Step budget exhausted"
        
        used = self._execution_steps.get(execution_id, 0)
        usage_ratio = used / self.max_steps
        
        if usage_ratio >= self.warning_threshold:
            warning = f"Step budget warning: {used}/{self.max_steps} steps used ({usage_ratio:.0%})"
            logger.warning(f"[STEP_BUDGET] {warning}")
            return True, warning
        
        return True, ""
    
    def consume_step(self, execution_id: str, agent_name: str = None) -> int:
        """
        Consume one step from the budget.
        
        Args:
            execution_id: Execution ID
            agent_name: Name of agent consuming the step
            
        Returns:
            Current step count after consumption
            
        Raises:
            StepBudgetExceededError: If budget is exhausted
        """
        with self._lock:
            current = self._execution_steps.get(execution_id, 0)
            
            if current >= self.max_steps:
                raise StepBudgetExceededError(
                    max_steps=self.max_steps,
                    current_steps=current,
                    agent_name=agent_name
                )
            
            self._execution_steps[execution_id] = current + 1
            new_count = current + 1
            
            logger.debug(
                f"[STEP_BUDGET] Step consumed by {agent_name or 'unknown'}: "
                f"{new_count}/{self.max_steps}"
            )
            
            return new_count
    
    def reset(self, execution_id: str) -> None:
        """Reset step counter for an execution."""
        with self._lock:
            self._execution_steps.pop(execution_id, None)
    
    def get_usage(self, execution_id: str) -> Dict[str, Any]:
        """Get step usage statistics."""
        with self._lock:
            used = self._execution_steps.get(execution_id, 0)
            return {
                "steps_used": used,
                "max_steps": self.max_steps,
                "remaining_steps": max(0, self.max_steps - used),
                "usage_percent": round(used / self.max_steps * 100, 1) if self.max_steps > 0 else 0
            }


# =============================================================================
# Unified Orchestration Controller
# =============================================================================

class OrchestrationController:
    """
    Unified controller combining all Priority 2 features:
    - Global Task Timeout Kill Switch
    - Tiered Response Degradation
    - Step Budget Enforcement
    
    This is the main interface for workflow_builder_v2.py to use.
    """
    
    _instance: Optional["OrchestrationController"] = None
    _lock = threading.Lock()
    
    def __init__(
        self,
        timeout_seconds: float = 120.0,
        max_steps: int = 50,
        degradation_config: DegradationConfig = None
    ):
        self.kill_switch = OrchestrationKillSwitch(timeout_seconds)
        self.degradation = DegradationController(degradation_config)
        self.step_budget = StepBudgetController(max_steps)
        
        # Metrics
        self._total_orchestrations = 0
        self._timeouts = 0
        self._degraded_responses = 0
        self._step_budget_exceeded = 0
        
        logger.info(
            f"OrchestrationController initialized: "
            f"timeout={timeout_seconds}s, max_steps={max_steps}"
        )
    
    @classmethod
    def get_instance(
        cls,
        timeout_seconds: float = 120.0,
        max_steps: int = 50,
        degradation_config: DegradationConfig = None
    ) -> "OrchestrationController":
        """Get or create singleton instance."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls(timeout_seconds, max_steps, degradation_config)
        return cls._instance
    
    @classmethod
    def from_schema(cls, config) -> "OrchestrationController":
        """
        Create controller from PHTN-SCHEMA.json configuration.
        
        Args:
            config: OrchestrationConfig from config_loader
            
        Returns:
            Configured OrchestrationController
        """
        # Extract timeout from superAgent.configuration
        sa_config = config.superAgent.configuration or {}
        timeout_seconds = sa_config.get("timeout", 120)
        max_steps = sa_config.get("maxStepsPerRequest", 50)
        
        # Also check observability.costTracking.budgetLimits.maxStepsPerRequest
        observability = getattr(config, 'observability', None)
        if observability:
            cost_tracking = getattr(observability, 'costTracking', None)
            if cost_tracking and hasattr(cost_tracking, 'budgetLimits'):
                budget_limits = cost_tracking.budgetLimits
                if hasattr(budget_limits, 'maxStepsPerRequest'):
                    max_steps = budget_limits.maxStepsPerRequest or max_steps
        
        # Build degradation config from subAgents
        degradation_dict = sa_config.get("degradation", {})
        degradation_config = DegradationConfig.from_dict(
            degradation_dict,
            config.subAgents
        )
        
        return cls(
            timeout_seconds=timeout_seconds,
            max_steps=max_steps,
            degradation_config=degradation_config
        )
    
    @asynccontextmanager
    async def orchestration_context(
        self,
        execution_id: str,
        workflow_id: str,
        total_agents: int,
        timeout_override: Optional[float] = None,
        max_steps_override: Optional[int] = None
    ):
        """
        Context manager for complete orchestration control.
        
        Combines timeout, degradation, and step budget in one interface.
        
        Usage:
            async with controller.orchestration_context(exec_id, wf_id, 3) as ctx:
                # Execute workflow
                for agent in agents:
                    if ctx.can_proceed():
                        await execute_agent(agent)
        """
        max_steps = max_steps_override or self.step_budget.max_steps
        
        async with self.kill_switch.timeout_context(
            execution_id=execution_id,
            workflow_id=workflow_id,
            timeout_override=timeout_override,
            max_steps=max_steps
        ) as context:
            context._total_agents = total_agents
            self._total_orchestrations += 1
            
            try:
                yield context
            finally:
                # Calculate final tier
                tier = self.degradation.calculate_tier(context, total_agents)
                context.current_tier = tier
                
                if tier != DegradationTier.TIER_1_FULL:
                    self._degraded_responses += 1
                    context.degradation_reason = f"Degraded to {tier.name}"
                
                if context.state == OrchestrationState.TIMEOUT:
                    self._timeouts += 1
                
                self.step_budget.reset(execution_id)
                self.kill_switch.cleanup(execution_id)
    
    def pre_agent_check(
        self,
        execution_id: str,
        agent_id: str,
        agent_name: str,
        priority: AgentPriority = AgentPriority.NORMAL
    ) -> Tuple[bool, str]:
        """
        Check if agent can be executed.
        
        Checks:
        1. Timeout not exceeded
        2. Step budget available
        3. Not degraded to skip this agent
        
        Returns:
            Tuple of (can_execute, reason_if_blocked)
        """
        context = self.kill_switch.get_context(execution_id)
        if not context:
            return True, ""
        
        # Check timeout
        if context.is_timeout():
            return False, "Global timeout exceeded"
        
        # Check cancellation
        if context.cancellation_requested:
            return False, "Orchestration cancelled"
        
        # Check step budget
        can_step, warning = self.step_budget.can_execute_step(execution_id)
        if not can_step:
            self._step_budget_exceeded += 1
            return False, "Step budget exhausted"
        
        # Check degradation
        should_skip, skip_reason = self.degradation.should_skip_agent(
            agent_id,
            context,
            getattr(context, '_total_agents', 1)
        )
        if should_skip:
            return False, skip_reason
        
        return True, warning
    
    def record_agent_start(
        self,
        execution_id: str,
        agent_id: str,
        agent_name: str,
        priority: AgentPriority = AgentPriority.NORMAL
    ) -> Optional[AgentInvocation]:
        """Record agent starting and consume step budget."""
        # Consume step
        self.step_budget.consume_step(execution_id, agent_name)
        
        # Record in kill switch
        return self.kill_switch.record_agent_start(
            execution_id=execution_id,
            agent_id=agent_id,
            agent_name=agent_name,
            priority=priority
        )
    
    def record_agent_complete(
        self,
        execution_id: str,
        agent_id: str,
        result: Dict[str, Any] = None,
        error: str = None
    ) -> None:
        """Record agent completion."""
        self.kill_switch.record_agent_complete(
            execution_id=execution_id,
            agent_id=agent_id,
            result=result,
            error=error
        )
        
        # Update degradation availability
        self.degradation.set_agent_availability(agent_id, error is None)
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get controller metrics for monitoring."""
        return {
            "total_orchestrations": self._total_orchestrations,
            "timeouts": self._timeouts,
            "degraded_responses": self._degraded_responses,
            "step_budget_exceeded": self._step_budget_exceeded,
            "timeout_rate": round(self._timeouts / max(1, self._total_orchestrations) * 100, 2),
            "degradation_rate": round(self._degraded_responses / max(1, self._total_orchestrations) * 100, 2)
        }


# =============================================================================
# Singleton accessor
# =============================================================================

def get_orchestration_controller() -> OrchestrationController:
    """Get the global OrchestrationController instance."""
    return OrchestrationController.get_instance()

