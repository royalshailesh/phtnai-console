"""
PHTN.AI Super-Agent Framework - Token/Cost Budget Enforcement

Enforces execution budgets to prevent runaway costs from external sub-agents.
Since we don't control sub-agents (Azure AI, Databricks, Vertex, etc.),
we must enforce limits at the super-agent level.

Configuration from PHTN-SCHEMA.json:
- observability.costTracking.enabled
- observability.costTracking.budgetLimits.maxTokensPerRequest
- observability.costTracking.budgetLimits.maxCostPerRequest
- observability.costTracking.budgetLimits.maxTokensPerDay
- observability.costTracking.budgetLimits.maxCostPerDay

Features:
- Per-request token limits
- Per-request cost limits  
- Step/invocation limits
- Daily/hourly quotas
- Per-agent cost tracking
- Budget exceeded alerts

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import asyncio
import logging
import time
from enum import Enum
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from collections import defaultdict
import threading
import json

logger = logging.getLogger(__name__)


class BudgetType(Enum):
    """Types of budgets that can be enforced."""
    TOKENS = "tokens"
    COST = "cost"
    STEPS = "steps"
    TIME = "time"


class BudgetScope(Enum):
    """Scope of budget enforcement."""
    REQUEST = "request"       # Per-orchestration request
    AGENT = "agent"           # Per-agent limit
    HOURLY = "hourly"         # Per-hour rolling window
    DAILY = "daily"           # Per-day rolling window
    WORKFLOW = "workflow"     # Entire workflow execution


@dataclass
class BudgetLimits:
    """
    Budget limits from PHTN-SCHEMA.json observability.costTracking.budgetLimits
    """
    # Per-request limits
    max_tokens_per_request: int = 100000        # Maximum tokens in single orchestration
    max_cost_per_request: float = 10.0          # Maximum cost in $ per orchestration
    max_steps_per_request: int = 50             # Maximum agent invocations per orchestration
    max_time_per_request: int = 300             # Maximum seconds per orchestration
    
    # Rolling window limits
    max_tokens_per_hour: int = 1000000
    max_cost_per_hour: float = 100.0
    max_tokens_per_day: int = 10000000
    max_cost_per_day: float = 1000.0
    
    # Per-agent limits
    max_tokens_per_agent_call: int = 50000
    max_cost_per_agent_call: float = 5.0
    
    # Alerting thresholds (percentage of limit)
    warning_threshold: float = 0.8   # 80% - warn
    critical_threshold: float = 0.95  # 95% - critical
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "BudgetLimits":
        """Create from PHTN-SCHEMA.json costTracking.budgetLimits section."""
        if not data:
            return cls()
        
        return cls(
            max_tokens_per_request=data.get("maxTokensPerRequest", 100000),
            max_cost_per_request=data.get("maxCostPerRequest", 10.0),
            max_steps_per_request=data.get("maxStepsPerRequest", 50),
            max_time_per_request=data.get("maxTimePerRequest", 300),
            max_tokens_per_hour=data.get("maxTokensPerHour", 1000000),
            max_cost_per_hour=data.get("maxCostPerHour", 100.0),
            max_tokens_per_day=data.get("maxTokensPerDay", 10000000),
            max_cost_per_day=data.get("maxCostPerDay", 1000.0),
            max_tokens_per_agent_call=data.get("maxTokensPerAgentCall", 50000),
            max_cost_per_agent_call=data.get("maxCostPerAgentCall", 5.0),
            warning_threshold=data.get("warningThreshold", 0.8),
            critical_threshold=data.get("criticalThreshold", 0.95)
        )


@dataclass
class BudgetUsage:
    """Current usage for a specific scope."""
    tokens_used: int = 0
    cost_incurred: float = 0.0
    steps_taken: int = 0
    time_elapsed: float = 0.0
    start_time: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "tokens_used": self.tokens_used,
            "cost_incurred": round(self.cost_incurred, 4),
            "steps_taken": self.steps_taken,
            "time_elapsed": round(self.time_elapsed, 2),
            "start_time": self.start_time.isoformat() if self.start_time else None
        }


class BudgetExceededError(Exception):
    """Raised when a budget limit is exceeded."""
    def __init__(
        self,
        budget_type: BudgetType,
        scope: BudgetScope,
        limit: float,
        current: float,
        message: str = None
    ):
        self.budget_type = budget_type
        self.scope = scope
        self.limit = limit
        self.current = current
        self.message = message or (
            f"{budget_type.value.title()} budget exceeded for {scope.value}: "
            f"{current} / {limit}"
        )
        super().__init__(self.message)


@dataclass
class BudgetAlert:
    """Alert when approaching or exceeding budget."""
    timestamp: datetime
    budget_type: BudgetType
    scope: BudgetScope
    threshold: str  # "warning", "critical", "exceeded"
    current_value: float
    limit_value: float
    percentage: float
    message: str
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp.isoformat(),
            "budget_type": self.budget_type.value,
            "scope": self.scope.value,
            "threshold": self.threshold,
            "current_value": self.current_value,
            "limit_value": self.limit_value,
            "percentage": round(self.percentage * 100, 1),
            "message": self.message
        }


class RequestBudgetTracker:
    """
    Tracks budget usage for a single orchestration request.
    
    Created at the start of each request and disposed at the end.
    """
    
    def __init__(
        self,
        request_id: str,
        limits: BudgetLimits,
        parent_enforcer: 'BudgetEnforcer'
    ):
        self.request_id = request_id
        self.limits = limits
        self.parent = parent_enforcer
        
        self.usage = BudgetUsage(start_time=datetime.utcnow())
        self.agent_usage: Dict[str, BudgetUsage] = {}
        self.alerts: List[BudgetAlert] = []
        self._lock = threading.Lock()
        
        logger.debug(f"📊 Budget tracker created for request: {request_id}")
    
    def check_can_proceed(self) -> Tuple[bool, Optional[str]]:
        """
        Check if the request can proceed based on current usage.
        
        Returns:
            (can_proceed, reason_if_blocked)
        """
        with self._lock:
            # Check tokens
            if self.usage.tokens_used >= self.limits.max_tokens_per_request:
                return False, f"Token limit exceeded: {self.usage.tokens_used}/{self.limits.max_tokens_per_request}"
            
            # Check cost
            if self.usage.cost_incurred >= self.limits.max_cost_per_request:
                return False, f"Cost limit exceeded: ${self.usage.cost_incurred:.2f}/${self.limits.max_cost_per_request:.2f}"
            
            # Check steps
            if self.usage.steps_taken >= self.limits.max_steps_per_request:
                return False, f"Step limit exceeded: {self.usage.steps_taken}/{self.limits.max_steps_per_request}"
            
            # Check time
            if self.usage.start_time:
                elapsed = (datetime.utcnow() - self.usage.start_time).total_seconds()
                if elapsed >= self.limits.max_time_per_request:
                    return False, f"Time limit exceeded: {elapsed:.0f}s/{self.limits.max_time_per_request}s"
            
            return True, None
    
    def record_agent_call(
        self,
        agent_id: str,
        agent_name: str,
        tokens: int = 0,
        cost: float = 0.0,
        duration: float = 0.0
    ) -> Tuple[bool, Optional[str]]:
        """
        Record an agent call and check limits.
        
        Args:
            agent_id: Agent identifier
            agent_name: Agent name for logging
            tokens: Tokens used by this call
            cost: Cost of this call in $
            duration: Duration in seconds
            
        Returns:
            (within_limits, warning_message)
        """
        with self._lock:
            # Check per-agent limits first
            if tokens > self.limits.max_tokens_per_agent_call:
                logger.warning(
                    f"⚠️  Agent {agent_name} exceeded per-call token limit: "
                    f"{tokens}/{self.limits.max_tokens_per_agent_call}"
                )
                # We still record it but flag it
            
            if cost > self.limits.max_cost_per_agent_call:
                logger.warning(
                    f"⚠️  Agent {agent_name} exceeded per-call cost limit: "
                    f"${cost:.4f}/${self.limits.max_cost_per_agent_call:.2f}"
                )
            
            # Update request totals
            self.usage.tokens_used += tokens
            self.usage.cost_incurred += cost
            self.usage.steps_taken += 1
            self.usage.time_elapsed = (
                datetime.utcnow() - self.usage.start_time
            ).total_seconds() if self.usage.start_time else 0
            
            # Update per-agent tracking
            if agent_id not in self.agent_usage:
                self.agent_usage[agent_id] = BudgetUsage(start_time=datetime.utcnow())
            
            self.agent_usage[agent_id].tokens_used += tokens
            self.agent_usage[agent_id].cost_incurred += cost
            self.agent_usage[agent_id].steps_taken += 1
            self.agent_usage[agent_id].time_elapsed += duration
            
            # Also record in parent for rolling windows
            self.parent._record_usage(tokens, cost)
            
            # Check for warnings
            warning = self._check_thresholds()
            
            logger.debug(
                f"📊 Budget update - Request {self.request_id}: "
                f"tokens={self.usage.tokens_used}, cost=${self.usage.cost_incurred:.4f}, "
                f"steps={self.usage.steps_taken}"
            )
            
            return True, warning
    
    def _check_thresholds(self) -> Optional[str]:
        """Check if any thresholds are being approached."""
        warnings = []
        
        # Check token threshold
        token_pct = self.usage.tokens_used / self.limits.max_tokens_per_request
        if token_pct >= self.limits.critical_threshold:
            warnings.append(f"Token usage critical: {token_pct*100:.0f}%")
            self._add_alert(BudgetType.TOKENS, "critical", token_pct)
        elif token_pct >= self.limits.warning_threshold:
            warnings.append(f"Token usage warning: {token_pct*100:.0f}%")
            self._add_alert(BudgetType.TOKENS, "warning", token_pct)
        
        # Check cost threshold
        cost_pct = self.usage.cost_incurred / self.limits.max_cost_per_request
        if cost_pct >= self.limits.critical_threshold:
            warnings.append(f"Cost critical: {cost_pct*100:.0f}%")
            self._add_alert(BudgetType.COST, "critical", cost_pct)
        elif cost_pct >= self.limits.warning_threshold:
            warnings.append(f"Cost warning: {cost_pct*100:.0f}%")
            self._add_alert(BudgetType.COST, "warning", cost_pct)
        
        # Check steps threshold
        step_pct = self.usage.steps_taken / self.limits.max_steps_per_request
        if step_pct >= self.limits.critical_threshold:
            warnings.append(f"Steps critical: {step_pct*100:.0f}%")
            self._add_alert(BudgetType.STEPS, "critical", step_pct)
        elif step_pct >= self.limits.warning_threshold:
            warnings.append(f"Steps warning: {step_pct*100:.0f}%")
            self._add_alert(BudgetType.STEPS, "warning", step_pct)
        
        return "; ".join(warnings) if warnings else None
    
    def _add_alert(self, budget_type: BudgetType, threshold: str, percentage: float):
        """Add a budget alert."""
        limit_map = {
            BudgetType.TOKENS: self.limits.max_tokens_per_request,
            BudgetType.COST: self.limits.max_cost_per_request,
            BudgetType.STEPS: self.limits.max_steps_per_request,
            BudgetType.TIME: self.limits.max_time_per_request
        }
        
        usage_map = {
            BudgetType.TOKENS: self.usage.tokens_used,
            BudgetType.COST: self.usage.cost_incurred,
            BudgetType.STEPS: self.usage.steps_taken,
            BudgetType.TIME: self.usage.time_elapsed
        }
        
        alert = BudgetAlert(
            timestamp=datetime.utcnow(),
            budget_type=budget_type,
            scope=BudgetScope.REQUEST,
            threshold=threshold,
            current_value=usage_map[budget_type],
            limit_value=limit_map[budget_type],
            percentage=percentage,
            message=f"{budget_type.value.title()} {threshold}: {percentage*100:.0f}% of limit"
        )
        
        self.alerts.append(alert)
        
        if threshold == "critical":
            logger.warning(f"🚨 {alert.message} for request {self.request_id}")
        else:
            logger.info(f"⚠️  {alert.message} for request {self.request_id}")
    
    def get_summary(self) -> Dict[str, Any]:
        """Get budget usage summary for this request."""
        with self._lock:
            return {
                "request_id": self.request_id,
                "usage": self.usage.to_dict(),
                "limits": {
                    "max_tokens": self.limits.max_tokens_per_request,
                    "max_cost": self.limits.max_cost_per_request,
                    "max_steps": self.limits.max_steps_per_request,
                    "max_time": self.limits.max_time_per_request
                },
                "percentages": {
                    "tokens": round(self.usage.tokens_used / self.limits.max_tokens_per_request * 100, 1),
                    "cost": round(self.usage.cost_incurred / self.limits.max_cost_per_request * 100, 1),
                    "steps": round(self.usage.steps_taken / self.limits.max_steps_per_request * 100, 1),
                    "time": round(self.usage.time_elapsed / self.limits.max_time_per_request * 100, 1)
                },
                "per_agent": {
                    agent_id: usage.to_dict()
                    for agent_id, usage in self.agent_usage.items()
                },
                "alerts": [a.to_dict() for a in self.alerts]
            }


class BudgetEnforcer:
    """
    Enforces budget limits across all orchestration requests.
    
    Manages:
    - Per-request budget trackers
    - Rolling window (hourly/daily) quotas
    - Aggregated metrics
    """
    
    _instance: Optional['BudgetEnforcer'] = None
    _lock = threading.Lock()
    
    def __init__(self, limits: BudgetLimits = None, enabled: bool = True):
        self.limits = limits or BudgetLimits()
        self.enabled = enabled
        
        self._request_trackers: Dict[str, RequestBudgetTracker] = {}
        self._hourly_usage: Dict[str, BudgetUsage] = {}  # Keyed by hour
        self._daily_usage: Dict[str, BudgetUsage] = {}   # Keyed by date
        self._total_usage = BudgetUsage(start_time=datetime.utcnow())
        self._alerts: List[BudgetAlert] = []
        
        self._tracker_lock = threading.Lock()
        
        logger.info(
            f"BudgetEnforcer initialized "
            f"(enabled: {enabled}, "
            f"max_tokens/req: {self.limits.max_tokens_per_request}, "
            f"max_cost/req: ${self.limits.max_cost_per_request})"
        )
    
    @classmethod
    def get_instance(cls, limits: BudgetLimits = None, enabled: bool = True) -> 'BudgetEnforcer':
        """Get singleton instance."""
        with cls._lock:
            if cls._instance is None:
                cls._instance = cls(limits, enabled)
            return cls._instance
    
    @classmethod
    def reset_instance(cls):
        """Reset singleton instance (for testing)."""
        with cls._lock:
            cls._instance = None
    
    def create_request_tracker(self, request_id: str) -> RequestBudgetTracker:
        """Create a budget tracker for a new request."""
        if not self.enabled:
            # Return a permissive tracker
            return RequestBudgetTracker(request_id, self.limits, self)
        
        # Check rolling window limits before allowing new request
        can_proceed, reason = self._check_rolling_limits()
        if not can_proceed:
            raise BudgetExceededError(
                BudgetType.TOKENS,
                BudgetScope.DAILY,
                0, 0,
                reason
            )
        
        with self._tracker_lock:
            tracker = RequestBudgetTracker(request_id, self.limits, self)
            self._request_trackers[request_id] = tracker
            return tracker
    
    def get_request_tracker(self, request_id: str) -> Optional[RequestBudgetTracker]:
        """Get existing tracker for a request."""
        with self._tracker_lock:
            return self._request_trackers.get(request_id)
    
    def complete_request(self, request_id: str) -> Dict[str, Any]:
        """Complete and cleanup a request's budget tracker."""
        with self._tracker_lock:
            tracker = self._request_trackers.pop(request_id, None)
            if tracker:
                return tracker.get_summary()
            return {}
    
    def _check_rolling_limits(self) -> Tuple[bool, Optional[str]]:
        """Check if rolling window limits allow new requests."""
        now = datetime.utcnow()
        current_hour = now.strftime("%Y-%m-%d-%H")
        current_day = now.strftime("%Y-%m-%d")
        
        # Check hourly limits
        hourly = self._hourly_usage.get(current_hour, BudgetUsage())
        if hourly.tokens_used >= self.limits.max_tokens_per_hour:
            return False, f"Hourly token limit exceeded: {hourly.tokens_used}/{self.limits.max_tokens_per_hour}"
        if hourly.cost_incurred >= self.limits.max_cost_per_hour:
            return False, f"Hourly cost limit exceeded: ${hourly.cost_incurred:.2f}/${self.limits.max_cost_per_hour:.2f}"
        
        # Check daily limits
        daily = self._daily_usage.get(current_day, BudgetUsage())
        if daily.tokens_used >= self.limits.max_tokens_per_day:
            return False, f"Daily token limit exceeded: {daily.tokens_used}/{self.limits.max_tokens_per_day}"
        if daily.cost_incurred >= self.limits.max_cost_per_day:
            return False, f"Daily cost limit exceeded: ${daily.cost_incurred:.2f}/${self.limits.max_cost_per_day:.2f}"
        
        return True, None
    
    def _record_usage(self, tokens: int, cost: float):
        """Record usage in rolling windows."""
        now = datetime.utcnow()
        current_hour = now.strftime("%Y-%m-%d-%H")
        current_day = now.strftime("%Y-%m-%d")
        
        # Update hourly
        if current_hour not in self._hourly_usage:
            self._hourly_usage[current_hour] = BudgetUsage(start_time=now)
        self._hourly_usage[current_hour].tokens_used += tokens
        self._hourly_usage[current_hour].cost_incurred += cost
        
        # Update daily
        if current_day not in self._daily_usage:
            self._daily_usage[current_day] = BudgetUsage(start_time=now)
        self._daily_usage[current_day].tokens_used += tokens
        self._daily_usage[current_day].cost_incurred += cost
        
        # Update total
        self._total_usage.tokens_used += tokens
        self._total_usage.cost_incurred += cost
        
        # Clean old data (keep last 48 hours, 30 days)
        self._cleanup_old_data()
        
        # Check rolling thresholds
        self._check_rolling_thresholds()
    
    def _cleanup_old_data(self):
        """Remove old usage data to prevent memory growth."""
        now = datetime.utcnow()
        
        # Clean hourly (keep last 48 hours)
        cutoff_hour = (now - timedelta(hours=48)).strftime("%Y-%m-%d-%H")
        self._hourly_usage = {
            k: v for k, v in self._hourly_usage.items()
            if k >= cutoff_hour
        }
        
        # Clean daily (keep last 30 days)
        cutoff_day = (now - timedelta(days=30)).strftime("%Y-%m-%d")
        self._daily_usage = {
            k: v for k, v in self._daily_usage.items()
            if k >= cutoff_day
        }
    
    def _check_rolling_thresholds(self):
        """Check rolling window thresholds for alerts."""
        now = datetime.utcnow()
        current_hour = now.strftime("%Y-%m-%d-%H")
        current_day = now.strftime("%Y-%m-%d")
        
        hourly = self._hourly_usage.get(current_hour, BudgetUsage())
        daily = self._daily_usage.get(current_day, BudgetUsage())
        
        # Check hourly thresholds
        hourly_token_pct = hourly.tokens_used / self.limits.max_tokens_per_hour
        if hourly_token_pct >= self.limits.warning_threshold:
            self._add_rolling_alert(
                BudgetType.TOKENS,
                BudgetScope.HOURLY,
                hourly.tokens_used,
                self.limits.max_tokens_per_hour,
                hourly_token_pct
            )
        
        # Check daily thresholds
        daily_cost_pct = daily.cost_incurred / self.limits.max_cost_per_day
        if daily_cost_pct >= self.limits.warning_threshold:
            self._add_rolling_alert(
                BudgetType.COST,
                BudgetScope.DAILY,
                daily.cost_incurred,
                self.limits.max_cost_per_day,
                daily_cost_pct
            )
    
    def _add_rolling_alert(
        self,
        budget_type: BudgetType,
        scope: BudgetScope,
        current: float,
        limit: float,
        percentage: float
    ):
        """Add a rolling window alert."""
        threshold = "critical" if percentage >= self.limits.critical_threshold else "warning"
        
        alert = BudgetAlert(
            timestamp=datetime.utcnow(),
            budget_type=budget_type,
            scope=scope,
            threshold=threshold,
            current_value=current,
            limit_value=limit,
            percentage=percentage,
            message=f"{scope.value.title()} {budget_type.value} {threshold}: {percentage*100:.0f}%"
        )
        
        # Only keep latest alerts
        self._alerts = [a for a in self._alerts if 
                       (datetime.utcnow() - a.timestamp).total_seconds() < 3600]
        self._alerts.append(alert)
        
        logger.warning(f"🚨 {alert.message}")
    
    def get_current_usage(self) -> Dict[str, Any]:
        """Get current usage across all scopes."""
        now = datetime.utcnow()
        current_hour = now.strftime("%Y-%m-%d-%H")
        current_day = now.strftime("%Y-%m-%d")
        
        return {
            "enabled": self.enabled,
            "total": self._total_usage.to_dict(),
            "hourly": self._hourly_usage.get(current_hour, BudgetUsage()).to_dict(),
            "daily": self._daily_usage.get(current_day, BudgetUsage()).to_dict(),
            "limits": {
                "per_request": {
                    "max_tokens": self.limits.max_tokens_per_request,
                    "max_cost": self.limits.max_cost_per_request,
                    "max_steps": self.limits.max_steps_per_request,
                    "max_time": self.limits.max_time_per_request
                },
                "hourly": {
                    "max_tokens": self.limits.max_tokens_per_hour,
                    "max_cost": self.limits.max_cost_per_hour
                },
                "daily": {
                    "max_tokens": self.limits.max_tokens_per_day,
                    "max_cost": self.limits.max_cost_per_day
                }
            },
            "active_requests": len(self._request_trackers),
            "recent_alerts": [a.to_dict() for a in self._alerts[-10:]]
        }
    
    def estimate_remaining_budget(self) -> Dict[str, Any]:
        """Estimate remaining budget for the current period."""
        now = datetime.utcnow()
        current_hour = now.strftime("%Y-%m-%d-%H")
        current_day = now.strftime("%Y-%m-%d")
        
        hourly = self._hourly_usage.get(current_hour, BudgetUsage())
        daily = self._daily_usage.get(current_day, BudgetUsage())
        
        return {
            "hourly_remaining": {
                "tokens": self.limits.max_tokens_per_hour - hourly.tokens_used,
                "cost": round(self.limits.max_cost_per_hour - hourly.cost_incurred, 2)
            },
            "daily_remaining": {
                "tokens": self.limits.max_tokens_per_day - daily.tokens_used,
                "cost": round(self.limits.max_cost_per_day - daily.cost_incurred, 2)
            }
        }


# =============================================================================
# Cost Estimation Utilities
# =============================================================================

# Approximate token costs for common models ($ per 1000 tokens)
MODEL_COSTS = {
    # OpenAI
    "gpt-4o": {"input": 0.005, "output": 0.015},
    "gpt-4o-mini": {"input": 0.00015, "output": 0.0006},
    "gpt-4-turbo": {"input": 0.01, "output": 0.03},
    "gpt-3.5-turbo": {"input": 0.0005, "output": 0.0015},
    
    # Azure OpenAI (same as OpenAI)
    "azure-gpt-4o": {"input": 0.005, "output": 0.015},
    "azure-gpt-4": {"input": 0.03, "output": 0.06},
    
    # Anthropic Claude
    "claude-3-opus": {"input": 0.015, "output": 0.075},
    "claude-3-sonnet": {"input": 0.003, "output": 0.015},
    "claude-3-haiku": {"input": 0.00025, "output": 0.00125},
    
    # Google Vertex AI
    "gemini-1.5-pro": {"input": 0.00125, "output": 0.005},
    "gemini-1.5-flash": {"input": 0.000075, "output": 0.0003},
    
    # Default for unknown models
    "default": {"input": 0.001, "output": 0.002}
}


def estimate_cost(
    input_tokens: int,
    output_tokens: int,
    model: str = "default"
) -> float:
    """
    Estimate cost based on token counts and model.
    
    Args:
        input_tokens: Number of input tokens
        output_tokens: Number of output tokens
        model: Model name for pricing
        
    Returns:
        Estimated cost in dollars
    """
    # Get model pricing
    model_key = model.lower()
    pricing = MODEL_COSTS.get(model_key, MODEL_COSTS["default"])
    
    # Calculate cost (per 1000 tokens)
    input_cost = (input_tokens / 1000) * pricing["input"]
    output_cost = (output_tokens / 1000) * pricing["output"]
    
    return input_cost + output_cost


def estimate_tokens(text: str) -> int:
    """
    Rough estimate of token count for text.
    
    Uses a simple heuristic: ~4 characters per token on average.
    For production, use tiktoken or the model's tokenizer.
    """
    if not text:
        return 0
    
    # Rough estimate: 4 characters per token
    return len(text) // 4


# =============================================================================
# Convenience Functions
# =============================================================================

_global_enforcer: Optional[BudgetEnforcer] = None


def init_budget_enforcer(limits: BudgetLimits = None, enabled: bool = True) -> BudgetEnforcer:
    """Initialize the global budget enforcer."""
    global _global_enforcer
    _global_enforcer = BudgetEnforcer.get_instance(limits, enabled)
    return _global_enforcer


def get_budget_enforcer() -> BudgetEnforcer:
    """Get the global budget enforcer."""
    global _global_enforcer
    if _global_enforcer is None:
        _global_enforcer = BudgetEnforcer.get_instance()
    return _global_enforcer


def create_request_budget_tracker(request_id: str) -> RequestBudgetTracker:
    """Create a budget tracker for a request."""
    enforcer = get_budget_enforcer()
    return enforcer.create_request_tracker(request_id)

