"""
PHTN.AI Super-Agent Framework - Circuit Breaker Implementation

Implements the Circuit Breaker pattern for resilient sub-agent communication.
Prevents cascading failures by automatically detecting unhealthy agents and
short-circuiting calls to them during a cooling period.

States:
- CLOSED: Normal operation, requests flow through
- OPEN: Agent is unhealthy, requests are immediately rejected
- HALF_OPEN: Testing if agent has recovered

Configuration from PHTN-SCHEMA.json:
- superAgent.configuration.circuitBreaker.enabled
- superAgent.configuration.circuitBreaker.failureThreshold
- superAgent.configuration.circuitBreaker.successThreshold  
- superAgent.configuration.circuitBreaker.timeout (cooling period)
- superAgent.configuration.circuitBreaker.halfOpenRequests

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import asyncio
import logging
import time
from enum import Enum
from typing import Dict, Any, Optional, Callable, TypeVar, List
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from collections import defaultdict
import threading

logger = logging.getLogger(__name__)

T = TypeVar('T')


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = "CLOSED"      # Normal operation
    OPEN = "OPEN"          # Failing, reject all requests
    HALF_OPEN = "HALF_OPEN"  # Testing recovery


@dataclass
class CircuitBreakerConfig:
    """
    Circuit breaker configuration from PHTN-SCHEMA.json
    
    Maps to superAgent.configuration.circuitBreaker
    """
    enabled: bool = True
    
    # Number of failures before opening the circuit
    failure_threshold: int = 5
    
    # Number of successes in HALF_OPEN before closing
    success_threshold: int = 2
    
    # Time to wait before testing recovery (seconds)
    timeout_seconds: int = 30
    
    # Number of requests to allow in HALF_OPEN state
    half_open_requests: int = 3
    
    # Types of errors that count as failures
    failure_errors: List[str] = field(default_factory=lambda: [
        "TimeoutError",
        "ConnectionError", 
        "ConnectionRefusedError",
        "HTTPStatusError",
        "NetworkError"
    ])
    
    # Sliding window for failure counting (seconds)
    failure_window_seconds: int = 60
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CircuitBreakerConfig":
        """Create config from PHTN-SCHEMA.json circuitBreaker section."""
        if not data:
            return cls(enabled=False)
        
        return cls(
            enabled=data.get("enabled", True),
            failure_threshold=data.get("failureThreshold", 5),
            success_threshold=data.get("successThreshold", 2),
            timeout_seconds=data.get("timeout", 30),
            half_open_requests=data.get("halfOpenRequests", 3),
            failure_errors=data.get("failureErrors", [
                "TimeoutError", "ConnectionError", "ConnectionRefusedError"
            ]),
            failure_window_seconds=data.get("failureWindowSeconds", 60)
        )


@dataclass
class CircuitMetrics:
    """Metrics for a single circuit breaker."""
    total_requests: int = 0
    successful_requests: int = 0
    failed_requests: int = 0
    rejected_requests: int = 0  # Requests rejected due to open circuit
    state_changes: int = 0
    last_failure_time: Optional[datetime] = None
    last_success_time: Optional[datetime] = None
    last_state_change: Optional[datetime] = None
    current_state: CircuitState = CircuitState.CLOSED
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_requests": self.total_requests,
            "successful_requests": self.successful_requests,
            "failed_requests": self.failed_requests,
            "rejected_requests": self.rejected_requests,
            "state_changes": self.state_changes,
            "last_failure_time": self.last_failure_time.isoformat() if self.last_failure_time else None,
            "last_success_time": self.last_success_time.isoformat() if self.last_success_time else None,
            "last_state_change": self.last_state_change.isoformat() if self.last_state_change else None,
            "current_state": self.current_state.value
        }


class CircuitBreakerOpenError(Exception):
    """Raised when a circuit is open and request is rejected."""
    def __init__(self, agent_id: str, message: str = None):
        self.agent_id = agent_id
        self.message = message or f"Circuit breaker is OPEN for agent: {agent_id}"
        super().__init__(self.message)


class AgentCircuitBreaker:
    """
    Circuit breaker for a single sub-agent.
    
    Tracks failures and automatically opens/closes the circuit
    based on the configured thresholds.
    """
    
    def __init__(self, agent_id: str, agent_name: str, config: CircuitBreakerConfig):
        self.agent_id = agent_id
        self.agent_name = agent_name
        self.config = config
        
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0  # For HALF_OPEN state
        self._half_open_requests = 0
        self._last_failure_time: Optional[datetime] = None
        self._opened_at: Optional[datetime] = None
        self._failure_timestamps: List[datetime] = []  # For sliding window
        
        self._lock = threading.RLock()
        self._metrics = CircuitMetrics()
        
        logger.info(
            f"🔌 Circuit breaker initialized for {agent_name} "
            f"(threshold: {config.failure_threshold}, timeout: {config.timeout_seconds}s)"
        )
    
    @property
    def state(self) -> CircuitState:
        """Get current circuit state, handling automatic state transitions."""
        with self._lock:
            if self._state == CircuitState.OPEN:
                # Check if we should transition to HALF_OPEN
                if self._opened_at:
                    elapsed = (datetime.now(timezone.utc) - self._opened_at).total_seconds()
                    if elapsed >= self.config.timeout_seconds:
                        self._transition_to(CircuitState.HALF_OPEN)
            
            return self._state
    
    @property
    def is_closed(self) -> bool:
        return self.state == CircuitState.CLOSED
    
    @property
    def is_open(self) -> bool:
        return self.state == CircuitState.OPEN
    
    @property
    def is_half_open(self) -> bool:
        return self.state == CircuitState.HALF_OPEN
    
    def _transition_to(self, new_state: CircuitState):
        """Transition to a new state."""
        old_state = self._state
        self._state = new_state
        self._metrics.state_changes += 1
        self._metrics.last_state_change = datetime.now(timezone.utc)
        self._metrics.current_state = new_state
        
        if new_state == CircuitState.CLOSED:
            self._failure_count = 0
            self._success_count = 0
            self._half_open_requests = 0
            self._failure_timestamps.clear()
            logger.info(f"✅ Circuit CLOSED for {self.agent_name} - agent recovered")
            
        elif new_state == CircuitState.OPEN:
            self._opened_at = datetime.now(timezone.utc)
            self._success_count = 0
            self._half_open_requests = 0
            logger.warning(
                f"🔴 Circuit OPENED for {self.agent_name} - "
                f"failures: {self._failure_count}/{self.config.failure_threshold}, "
                f"cooling period: {self.config.timeout_seconds}s"
            )
            
        elif new_state == CircuitState.HALF_OPEN:
            self._success_count = 0
            self._half_open_requests = 0
            logger.info(
                f"🟡 Circuit HALF_OPEN for {self.agent_name} - testing recovery"
            )
    
    def _clean_old_failures(self):
        """Remove failures outside the sliding window."""
        cutoff = datetime.now(timezone.utc) - timedelta(seconds=self.config.failure_window_seconds)
        self._failure_timestamps = [
            ts for ts in self._failure_timestamps if ts > cutoff
        ]
        self._failure_count = len(self._failure_timestamps)
    
    def allow_request(self) -> bool:
        """
        Check if a request should be allowed through.
        
        Returns:
            True if request is allowed, False if circuit is open
            
        Raises:
            CircuitBreakerOpenError if circuit is OPEN and request should be rejected
        """
        if not self.config.enabled:
            return True
        
        with self._lock:
            state = self.state  # Triggers automatic state check
            self._metrics.total_requests += 1
            
            if state == CircuitState.CLOSED:
                return True
            
            elif state == CircuitState.OPEN:
                self._metrics.rejected_requests += 1
                logger.warning(
                    f"🚫 Request rejected - circuit OPEN for {self.agent_name} "
                    f"(cooling: {self.config.timeout_seconds}s remaining)"
                )
                raise CircuitBreakerOpenError(
                    self.agent_id,
                    f"Circuit breaker is OPEN for {self.agent_name}. "
                    f"Agent marked unhealthy after {self.config.failure_threshold} failures. "
                    f"Retry after {self.config.timeout_seconds}s cooling period."
                )
            
            elif state == CircuitState.HALF_OPEN:
                # Allow limited requests in HALF_OPEN
                if self._half_open_requests < self.config.half_open_requests:
                    self._half_open_requests += 1
                    logger.info(
                        f"🟡 Allowing test request {self._half_open_requests}/{self.config.half_open_requests} "
                        f"for {self.agent_name} in HALF_OPEN state"
                    )
                    return True
                else:
                    self._metrics.rejected_requests += 1
                    logger.warning(
                        f"🚫 Request rejected - HALF_OPEN limit reached for {self.agent_name}"
                    )
                    raise CircuitBreakerOpenError(
                        self.agent_id,
                        f"Circuit breaker HALF_OPEN limit reached for {self.agent_name}. "
                        f"Waiting for test requests to complete."
                    )
        
        return True
    
    def record_success(self):
        """Record a successful request."""
        if not self.config.enabled:
            return
        
        with self._lock:
            self._metrics.successful_requests += 1
            self._metrics.last_success_time = datetime.now(timezone.utc)
            
            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                logger.info(
                    f"✅ Success in HALF_OPEN for {self.agent_name} "
                    f"({self._success_count}/{self.config.success_threshold})"
                )
                
                if self._success_count >= self.config.success_threshold:
                    self._transition_to(CircuitState.CLOSED)
            
            elif self._state == CircuitState.CLOSED:
                # Clean old failures from sliding window on success
                self._clean_old_failures()
    
    def record_failure(self, error: Exception):
        """Record a failed request."""
        if not self.config.enabled:
            return
        
        with self._lock:
            error_type = type(error).__name__
            
            # Check if this error type counts as a failure
            if not self._is_countable_failure(error):
                logger.debug(
                    f"⚠️  Non-countable error for {self.agent_name}: {error_type}"
                )
                return
            
            self._metrics.failed_requests += 1
            self._metrics.last_failure_time = datetime.now(timezone.utc)
            self._last_failure_time = datetime.now(timezone.utc)
            self._failure_timestamps.append(datetime.now(timezone.utc))
            
            # Clean old failures and recount
            self._clean_old_failures()
            
            logger.warning(
                f"❌ Failure recorded for {self.agent_name}: {error_type} "
                f"({self._failure_count}/{self.config.failure_threshold} in window)"
            )
            
            if self._state == CircuitState.HALF_OPEN:
                # Any failure in HALF_OPEN reopens the circuit
                logger.warning(
                    f"🔴 Failure in HALF_OPEN - reopening circuit for {self.agent_name}"
                )
                self._transition_to(CircuitState.OPEN)
            
            elif self._state == CircuitState.CLOSED:
                if self._failure_count >= self.config.failure_threshold:
                    self._transition_to(CircuitState.OPEN)
    
    def _is_countable_failure(self, error: Exception) -> bool:
        """Check if an error should count towards the failure threshold."""
        error_type = type(error).__name__
        
        # Check against configured failure types
        for failure_type in self.config.failure_errors:
            if failure_type.lower() in error_type.lower():
                return True
            # Also check the error message for common patterns
            if failure_type.lower() in str(error).lower():
                return True
        
        # Also count circuit breaker errors from downstream
        if isinstance(error, CircuitBreakerOpenError):
            return False  # Don't count our own rejections
        
        # Count asyncio timeouts
        if "timeout" in error_type.lower() or "timeout" in str(error).lower():
            return True
        
        # Count connection errors
        if "connection" in error_type.lower() or "connection" in str(error).lower():
            return True
        
        return False
    
    def get_metrics(self) -> CircuitMetrics:
        """Get current circuit breaker metrics."""
        with self._lock:
            self._metrics.current_state = self.state
            return self._metrics
    
    def reset(self):
        """Manually reset the circuit breaker to CLOSED state."""
        with self._lock:
            self._transition_to(CircuitState.CLOSED)
            logger.info(f"🔄 Circuit breaker manually reset for {self.agent_name}")


class CircuitBreakerManager:
    """
    Manages circuit breakers for all sub-agents.
    
    Provides a centralized way to:
    - Create/get circuit breakers for agents
    - Get aggregated health status
    - Export metrics for monitoring
    """
    
    _instance: Optional['CircuitBreakerManager'] = None
    _lock = threading.Lock()
    
    def __init__(self, default_config: CircuitBreakerConfig = None):
        self.default_config = default_config or CircuitBreakerConfig()
        self._breakers: Dict[str, AgentCircuitBreaker] = {}
        self._agent_configs: Dict[str, CircuitBreakerConfig] = {}
        
        logger.info(
            f"CircuitBreakerManager initialized "
            f"(enabled: {self.default_config.enabled}, "
            f"threshold: {self.default_config.failure_threshold})"
        )
    
    @classmethod
    def get_instance(cls, default_config: CircuitBreakerConfig = None) -> 'CircuitBreakerManager':
        """Get singleton instance."""
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls(default_config)
            return cls._instance
    
    @classmethod
    def reset_instance(cls):
        """Reset singleton instance (for testing)."""
        with cls._lock:
            cls._instance = None
    
    def configure_agent(self, agent_id: str, config: CircuitBreakerConfig):
        """Configure circuit breaker for a specific agent."""
        self._agent_configs[agent_id] = config
        
        # Update existing breaker if any
        if agent_id in self._breakers:
            self._breakers[agent_id].config = config
    
    def get_breaker(self, agent_id: str, agent_name: str = None) -> AgentCircuitBreaker:
        """Get or create circuit breaker for an agent."""
        if agent_id not in self._breakers:
            config = self._agent_configs.get(agent_id, self.default_config)
            self._breakers[agent_id] = AgentCircuitBreaker(
                agent_id=agent_id,
                agent_name=agent_name or agent_id,
                config=config
            )
        
        return self._breakers[agent_id]
    
    def allow_request(self, agent_id: str, agent_name: str = None) -> bool:
        """Check if request to agent should be allowed."""
        breaker = self.get_breaker(agent_id, agent_name)
        return breaker.allow_request()
    
    def record_success(self, agent_id: str, agent_name: str = None):
        """Record successful request to agent."""
        breaker = self.get_breaker(agent_id, agent_name)
        breaker.record_success()
    
    def record_failure(self, agent_id: str, error: Exception, agent_name: str = None):
        """Record failed request to agent."""
        breaker = self.get_breaker(agent_id, agent_name)
        breaker.record_failure(error)
    
    def get_agent_status(self, agent_id: str) -> Dict[str, Any]:
        """Get status of a specific agent's circuit breaker."""
        if agent_id not in self._breakers:
            return {"status": "not_initialized", "agent_id": agent_id}
        
        breaker = self._breakers[agent_id]
        metrics = breaker.get_metrics()
        
        return {
            "agent_id": agent_id,
            "agent_name": breaker.agent_name,
            "state": breaker.state.value,
            "is_healthy": breaker.is_closed,
            "metrics": metrics.to_dict()
        }
    
    def get_all_status(self) -> Dict[str, Any]:
        """Get status of all circuit breakers."""
        return {
            "total_agents": len(self._breakers),
            "healthy_agents": sum(1 for b in self._breakers.values() if b.is_closed),
            "unhealthy_agents": sum(1 for b in self._breakers.values() if b.is_open),
            "half_open_agents": sum(1 for b in self._breakers.values() if b.is_half_open),
            "agents": {
                agent_id: self.get_agent_status(agent_id)
                for agent_id in self._breakers
            }
        }
    
    def get_healthy_agents(self) -> List[str]:
        """Get list of healthy agent IDs."""
        return [
            agent_id for agent_id, breaker in self._breakers.items()
            if breaker.is_closed or breaker.is_half_open
        ]
    
    def get_unhealthy_agents(self) -> List[str]:
        """Get list of unhealthy agent IDs."""
        return [
            agent_id for agent_id, breaker in self._breakers.items()
            if breaker.is_open
        ]
    
    def reset_agent(self, agent_id: str):
        """Manually reset an agent's circuit breaker."""
        if agent_id in self._breakers:
            self._breakers[agent_id].reset()
    
    def reset_all(self):
        """Reset all circuit breakers."""
        for breaker in self._breakers.values():
            breaker.reset()
        logger.info("🔄 All circuit breakers reset")


# =============================================================================
# Convenience Functions
# =============================================================================

_global_manager: Optional[CircuitBreakerManager] = None


def init_circuit_breaker_manager(config: CircuitBreakerConfig = None) -> CircuitBreakerManager:
    """Initialize the global circuit breaker manager."""
    global _global_manager
    _global_manager = CircuitBreakerManager.get_instance(config)
    return _global_manager


def get_circuit_breaker_manager() -> Optional[CircuitBreakerManager]:
    """Get the global circuit breaker manager."""
    global _global_manager
    if _global_manager is None:
        _global_manager = CircuitBreakerManager.get_instance()
    return _global_manager


def get_circuit_breaker(agent_id: str, agent_name: str = None) -> AgentCircuitBreaker:
    """Get circuit breaker for an agent."""
    manager = get_circuit_breaker_manager()
    return manager.get_breaker(agent_id, agent_name)

