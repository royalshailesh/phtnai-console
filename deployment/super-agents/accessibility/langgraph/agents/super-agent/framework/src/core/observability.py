"""
Schema-Driven Observability for PHTN.AI Super-Agent Framework

This module provides observability configuration from PHTN-SCHEMA.json:
- Custom metrics from observability.metrics.customMetrics
- Logging configuration from observability.logging
- Tracing configuration from observability.tracing
- Alert configuration from observability.alerts

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import logging
import time
from datetime import datetime
from typing import Dict, Any, List, Optional
from dataclasses import dataclass, field
from enum import Enum
from collections import defaultdict

logger = logging.getLogger(__name__)


class MetricType(Enum):
    """Metric types supported by the framework."""
    COUNTER = "COUNTER"
    HISTOGRAM = "HISTOGRAM"
    GAUGE = "GAUGE"
    SUMMARY = "SUMMARY"


@dataclass
class CustomMetricConfig:
    """Configuration for a custom metric from schema."""
    name: str
    type: MetricType
    description: str
    labels: List[str] = field(default_factory=list)
    unit: str = "1"
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CustomMetricConfig":
        return cls(
            name=data.get("name", ""),
            type=MetricType(data.get("type", "COUNTER")),
            description=data.get("description", ""),
            labels=data.get("labels", []),
            unit=data.get("unit", "1")
        )


@dataclass
class LoggingConfig:
    """Logging configuration from schema."""
    enabled: bool = True
    level: str = "INFO"
    include_agent_logs: bool = True
    structured: bool = True
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "LoggingConfig":
        if not data:
            return cls()
        return cls(
            enabled=data.get("enabled", True),
            level=data.get("level", "INFO"),
            include_agent_logs=data.get("includeAgentLogs", True),
            structured=data.get("structured", True)
        )


@dataclass
class TracingConfig:
    """Tracing configuration from schema."""
    enabled: bool = True
    sampling_rate: float = 1.0
    provider: str = "OPENTELEMETRY"
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TracingConfig":
        if not data:
            return cls()
        return cls(
            enabled=data.get("enabled", True),
            sampling_rate=data.get("samplingRate", 1.0),
            provider=data.get("provider", "OPENTELEMETRY")
        )


@dataclass
class AlertConfig:
    """Alert configuration from schema."""
    name: str
    condition: str
    severity: str
    notification_channels: List[str] = field(default_factory=list)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AlertConfig":
        return cls(
            name=data.get("name", ""),
            condition=data.get("condition", ""),
            severity=data.get("severity", "WARNING"),
            notification_channels=data.get("notificationChannels", [])
        )


@dataclass
class ObservabilityConfig:
    """Complete observability configuration from PHTN-SCHEMA.json."""
    metrics_enabled: bool = True
    custom_metrics: List[CustomMetricConfig] = field(default_factory=list)
    logging: LoggingConfig = field(default_factory=LoggingConfig)
    tracing: TracingConfig = field(default_factory=TracingConfig)
    alerts: List[AlertConfig] = field(default_factory=list)
    metrics_endpoint: str = "/metrics"
    
    @classmethod
    def from_schema(cls, schema) -> "ObservabilityConfig":
        """
        Create ObservabilityConfig from OrchestrationConfig schema.
        
        Reads from:
        - observability.metrics.customMetrics
        - observability.logging
        - observability.tracing
        - observability.alerts
        - superAgent.configuration.monitoring.metricsEndpoint
        """
        obs = schema.observability if hasattr(schema, 'observability') and schema.observability else {}
        sa_config = schema.superAgent.configuration or {}
        monitoring = sa_config.get("monitoring", {})
        
        # Parse custom metrics
        metrics_config = obs.get("metrics", {}) if isinstance(obs, dict) else {}
        custom_metrics = []
        for metric_data in metrics_config.get("customMetrics", []):
            custom_metrics.append(CustomMetricConfig.from_dict(metric_data))
        
        # Parse logging config
        logging_data = obs.get("logging", {}) if isinstance(obs, dict) else {}
        logging_cfg = LoggingConfig.from_dict(logging_data)
        
        # Parse tracing config - merge from observability and superAgent.configuration.monitoring
        tracing_data = obs.get("tracing", {}) if isinstance(obs, dict) else {}
        monitoring_tracing = monitoring.get("tracing", {})
        merged_tracing = {**tracing_data, **monitoring_tracing}
        tracing_cfg = TracingConfig.from_dict(merged_tracing)
        
        # Parse alerts
        alerts = []
        for alert_data in (obs.get("alerts", []) if isinstance(obs, dict) else []):
            alerts.append(AlertConfig.from_dict(alert_data))
        
        return cls(
            metrics_enabled=metrics_config.get("enabled", True),
            custom_metrics=custom_metrics,
            logging=logging_cfg,
            tracing=tracing_cfg,
            alerts=alerts,
            metrics_endpoint=monitoring.get("metricsEndpoint", "/metrics")
        )


class MetricsCollector:
    """
    Collects and exposes metrics based on schema configuration.
    
    Features:
    - Schema-driven custom metrics
    - Automatic metric recording
    - Prometheus-compatible /metrics endpoint
    - In-memory metric storage for frameworks without OTEL
    """
    
    def __init__(self, config: ObservabilityConfig):
        """
        Initialize metrics collector.
        
        Args:
            config: Observability configuration from schema
        """
        self.config = config
        
        # In-memory metric storage
        self._counters: Dict[str, Dict[tuple, int]] = defaultdict(lambda: defaultdict(int))
        self._histograms: Dict[str, List[Dict[str, Any]]] = defaultdict(list)
        self._gauges: Dict[str, Dict[tuple, float]] = defaultdict(lambda: defaultdict(float))
        
        # Metric definitions from schema
        self._metric_definitions = {m.name: m for m in config.custom_metrics}
        
        # Built-in metrics
        self._builtin_metrics = {
            "orchestration_executions_total": CustomMetricConfig(
                name="orchestration_executions_total",
                type=MetricType.COUNTER,
                description="Total number of orchestration executions",
                labels=["workflow_id", "status"]
            ),
            "orchestration_duration_seconds": CustomMetricConfig(
                name="orchestration_duration_seconds",
                type=MetricType.HISTOGRAM,
                description="Duration of orchestration execution",
                labels=["workflow_id"]
            ),
            "agent_executions_total": CustomMetricConfig(
                name="agent_executions_total",
                type=MetricType.COUNTER,
                description="Total number of agent executions",
                labels=["agent_name", "status"]
            ),
            "agent_duration_seconds": CustomMetricConfig(
                name="agent_duration_seconds",
                type=MetricType.HISTOGRAM,
                description="Duration of agent execution",
                labels=["agent_name"]
            ),
            "parallel_group_duration_seconds": CustomMetricConfig(
                name="parallel_group_duration_seconds",
                type=MetricType.HISTOGRAM,
                description="Duration of parallel group execution",
                labels=["group_id", "agent_count"]
            ),
            "sub_agent_health": CustomMetricConfig(
                name="sub_agent_health",
                type=MetricType.GAUGE,
                description="Health status of sub-agents (1=healthy, 0=unhealthy)",
                labels=["agent_name"]
            ),
            "active_orchestrations": CustomMetricConfig(
                name="active_orchestrations",
                type=MetricType.GAUGE,
                description="Number of currently active orchestrations",
                labels=[]
            ),
            # =================================================================
            # ENTERPRISE GENAI/LLM METRICS (GDPR-SAFE)
            # =================================================================
            "genai_tokens_total": CustomMetricConfig(
                name="genai_tokens_total",
                type=MetricType.COUNTER,
                description="Total tokens used by GenAI/LLM sub-agents",
                labels=["agent_name", "model", "provider", "token_type"]
            ),
            "genai_cost_usd_total": CustomMetricConfig(
                name="genai_cost_usd_total",
                type=MetricType.COUNTER,
                description="Estimated cost in USD for GenAI/LLM calls",
                labels=["agent_name", "model", "provider"]
            ),
            "genai_model_latency_seconds": CustomMetricConfig(
                name="genai_model_latency_seconds",
                type=MetricType.HISTOGRAM,
                description="Model inference latency reported by sub-agents",
                labels=["agent_name", "model", "provider"]
            ),
            # =================================================================
            # ENTERPRISE A2A PROTOCOL METRICS
            # =================================================================
            "a2a_request_size_bytes": CustomMetricConfig(
                name="a2a_request_size_bytes",
                type=MetricType.HISTOGRAM,
                description="Size of A2A request payloads in bytes",
                labels=["agent_name"]
            ),
            "a2a_response_size_bytes": CustomMetricConfig(
                name="a2a_response_size_bytes",
                type=MetricType.HISTOGRAM,
                description="Size of A2A response payloads in bytes",
                labels=["agent_name"]
            ),
            "a2a_retry_total": CustomMetricConfig(
                name="a2a_retry_total",
                type=MetricType.COUNTER,
                description="Total number of A2A retry attempts",
                labels=["agent_name", "error_type"]
            ),
            "a2a_error_total": CustomMetricConfig(
                name="a2a_error_total",
                type=MetricType.COUNTER,
                description="Total A2A errors by category",
                labels=["agent_name", "error_category", "error_type"]
            ),
            "a2a_circuit_breaker_state": CustomMetricConfig(
                name="a2a_circuit_breaker_state",
                type=MetricType.GAUGE,
                description="Circuit breaker state (0=closed, 1=half-open, 2=open)",
                labels=["agent_name"]
            ),
            # =================================================================
            # ENTERPRISE TENANT/COST ATTRIBUTION METRICS
            # =================================================================
            "tenant_agent_invocations_total": CustomMetricConfig(
                name="tenant_agent_invocations_total",
                type=MetricType.COUNTER,
                description="Agent invocations per tenant for cost attribution",
                labels=["tenant_id", "agent_name", "status"]
            ),
            "tenant_tokens_total": CustomMetricConfig(
                name="tenant_tokens_total",
                type=MetricType.COUNTER,
                description="Tokens used per tenant for cost attribution",
                labels=["tenant_id", "agent_name"]
            )
        }
        
        logger.info(f"MetricsCollector initialized with {len(config.custom_metrics)} custom metrics")
    
    def increment_counter(
        self,
        name: str,
        labels: Dict[str, str] = None,
        value: int = 1
    ) -> None:
        """
        Increment a counter metric.
        
        Args:
            name: Metric name
            labels: Label values
            value: Increment value
        """
        label_key = tuple(sorted((labels or {}).items()))
        self._counters[name][label_key] += value
    
    def record_histogram(
        self,
        name: str,
        value: float,
        labels: Dict[str, str] = None
    ) -> None:
        """
        Record a histogram observation.
        
        Args:
            name: Metric name
            value: Observed value
            labels: Label values
        """
        self._histograms[name].append({
            "value": value,
            "labels": labels or {},
            "timestamp": datetime.utcnow().isoformat()
        })
    
    def set_gauge(
        self,
        name: str,
        value: float,
        labels: Dict[str, str] = None
    ) -> None:
        """
        Set a gauge metric value.
        
        Args:
            name: Metric name
            value: Gauge value
            labels: Label values
        """
        label_key = tuple(sorted((labels or {}).items()))
        self._gauges[name][label_key] = value
    
    def record_orchestration_start(self, workflow_id: str) -> None:
        """Record orchestration start."""
        self.set_gauge("active_orchestrations", 
                       self._gauges["active_orchestrations"].get((), 0) + 1)
    
    def record_orchestration_end(
        self,
        workflow_id: str,
        duration: float,
        status: str
    ) -> None:
        """Record orchestration completion."""
        self.increment_counter(
            "orchestration_executions_total",
            {"workflow_id": workflow_id, "status": status}
        )
        self.record_histogram(
            "orchestration_duration_seconds",
            duration,
            {"workflow_id": workflow_id}
        )
        self.set_gauge("active_orchestrations",
                       max(0, self._gauges["active_orchestrations"].get((), 0) - 1))
    
    def record_agent_execution(
        self,
        agent_name: str,
        duration: float,
        status: str
    ) -> None:
        """Record agent execution."""
        self.increment_counter(
            "agent_executions_total",
            {"agent_name": agent_name, "status": status}
        )
        self.record_histogram(
            "agent_duration_seconds",
            duration,
            {"agent_name": agent_name}
        )
        
        # Also record to custom metric if defined
        if "agent_execution_count" in self._metric_definitions:
            self.increment_counter(
                "agent_execution_count",
                {"agent_name": agent_name, "status": status}
            )
    
    def record_parallel_execution(
        self,
        group_id: str,
        agent_count: int,
        duration: float
    ) -> None:
        """Record parallel group execution."""
        self.record_histogram(
            "parallel_group_duration_seconds",
            duration,
            {"group_id": group_id, "agent_count": str(agent_count)}
        )
        
        # Also record to custom metric if defined
        if "parallel_execution_duration" in self._metric_definitions:
            self.record_histogram(
                "parallel_execution_duration",
                duration,
                {"agent_count": str(agent_count)}
            )
    
    def record_sub_agent_health(self, agent_name: str, healthy: bool) -> None:
        """Record sub-agent health status."""
        self.set_gauge(
            "sub_agent_health",
            1.0 if healthy else 0.0,
            {"agent_name": agent_name}
        )
    
    # =========================================================================
    # ENTERPRISE GENAI/LLM METRICS (GDPR-SAFE)
    # =========================================================================
    
    def record_genai_tokens(
        self,
        agent_name: str,
        model: str,
        provider: str,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0
    ) -> None:
        """
        Record GenAI/LLM token usage.
        
        GDPR-safe: Only records numerical token counts, no content.
        
        Args:
            agent_name: Name of the sub-agent
            model: Model name (e.g., "gpt-4-turbo")
            provider: AI provider (e.g., "openai")
            prompt_tokens: Number of input/prompt tokens
            completion_tokens: Number of output/completion tokens
            total_tokens: Total tokens (or sum of above)
        """
        base_labels = {"agent_name": agent_name, "model": model, "provider": provider}
        
        if prompt_tokens > 0:
            self.increment_counter(
                "genai_tokens_total",
                {**base_labels, "token_type": "prompt"},
                prompt_tokens
            )
        
        if completion_tokens > 0:
            self.increment_counter(
                "genai_tokens_total",
                {**base_labels, "token_type": "completion"},
                completion_tokens
            )
        
        # Also record total
        actual_total = total_tokens or (prompt_tokens + completion_tokens)
        if actual_total > 0:
            self.increment_counter(
                "genai_tokens_total",
                {**base_labels, "token_type": "total"},
                actual_total
            )
    
    def record_genai_cost(
        self,
        agent_name: str,
        model: str,
        provider: str,
        cost_usd: float
    ) -> None:
        """
        Record estimated GenAI/LLM cost.
        
        Args:
            agent_name: Name of the sub-agent
            model: Model name
            provider: AI provider
            cost_usd: Estimated cost in USD
        """
        if cost_usd > 0:
            # Store as integer (micro-dollars) to avoid floating point issues with counters
            cost_microdollars = int(cost_usd * 1_000_000)
            self.increment_counter(
                "genai_cost_usd_total",
                {"agent_name": agent_name, "model": model, "provider": provider},
                cost_microdollars
            )
    
    def record_genai_model_latency(
        self,
        agent_name: str,
        model: str,
        provider: str,
        latency_seconds: float
    ) -> None:
        """
        Record model inference latency (if reported by sub-agent).
        
        Args:
            agent_name: Name of the sub-agent
            model: Model name
            provider: AI provider
            latency_seconds: Model inference time in seconds
        """
        self.record_histogram(
            "genai_model_latency_seconds",
            latency_seconds,
            {"agent_name": agent_name, "model": model, "provider": provider}
        )
    
    # =========================================================================
    # ENTERPRISE A2A PROTOCOL METRICS
    # =========================================================================
    
    def record_a2a_payload_sizes(
        self,
        agent_name: str,
        request_size_bytes: int,
        response_size_bytes: int
    ) -> None:
        """
        Record A2A request/response payload sizes.
        
        Useful for identifying payload size issues and optimization.
        
        Args:
            agent_name: Name of the sub-agent
            request_size_bytes: Size of request payload
            response_size_bytes: Size of response payload
        """
        if request_size_bytes > 0:
            self.record_histogram(
                "a2a_request_size_bytes",
                float(request_size_bytes),
                {"agent_name": agent_name}
            )
        
        if response_size_bytes > 0:
            self.record_histogram(
                "a2a_response_size_bytes",
                float(response_size_bytes),
                {"agent_name": agent_name}
            )
    
    def record_a2a_retry(
        self,
        agent_name: str,
        error_type: str
    ) -> None:
        """
        Record A2A retry attempt.
        
        GDPR-safe: Only logs error type, not error message.
        
        Args:
            agent_name: Name of the sub-agent
            error_type: Exception class name (e.g., "TimeoutError")
        """
        self.increment_counter(
            "a2a_retry_total",
            {"agent_name": agent_name, "error_type": error_type}
        )
    
    def record_a2a_error(
        self,
        agent_name: str,
        error_category: str,
        error_type: str
    ) -> None:
        """
        Record A2A error.
        
        GDPR-safe: Only logs error category and type, never message content.
        
        Args:
            agent_name: Name of the sub-agent
            error_category: Category like "network", "timeout", "auth"
            error_type: Exception class name
        """
        self.increment_counter(
            "a2a_error_total",
            {"agent_name": agent_name, "error_category": error_category, "error_type": error_type}
        )
    
    def record_circuit_breaker_state(
        self,
        agent_name: str,
        state: str
    ) -> None:
        """
        Record circuit breaker state for an agent.
        
        Args:
            agent_name: Name of the sub-agent
            state: Circuit breaker state ("closed", "half-open", "open")
        """
        state_values = {"closed": 0, "half-open": 1, "open": 2}
        self.set_gauge(
            "a2a_circuit_breaker_state",
            float(state_values.get(state, 0)),
            {"agent_name": agent_name}
        )
    
    # =========================================================================
    # ENTERPRISE TENANT/COST ATTRIBUTION METRICS
    # =========================================================================
    
    def record_tenant_invocation(
        self,
        tenant_id: str,
        agent_name: str,
        status: str
    ) -> None:
        """
        Record agent invocation for tenant cost attribution.
        
        Args:
            tenant_id: Tenant identifier
            agent_name: Name of the sub-agent
            status: Invocation status ("success", "failed", "timeout")
        """
        self.increment_counter(
            "tenant_agent_invocations_total",
            {"tenant_id": tenant_id, "agent_name": agent_name, "status": status}
        )
    
    def record_tenant_tokens(
        self,
        tenant_id: str,
        agent_name: str,
        tokens: int
    ) -> None:
        """
        Record token usage for tenant cost attribution.
        
        Args:
            tenant_id: Tenant identifier
            agent_name: Name of the sub-agent
            tokens: Total tokens used
        """
        if tokens > 0:
            self.increment_counter(
                "tenant_tokens_total",
                {"tenant_id": tenant_id, "agent_name": agent_name},
                tokens
            )
    
    # =========================================================================
    # COMPREHENSIVE AGENT EXECUTION RECORDING (GDPR-COMPLIANT)
    # =========================================================================
    
    def record_agent_execution_complete(
        self,
        agent_name: str,
        duration: float,
        status: str,
        request_size_bytes: int = 0,
        response_size_bytes: int = 0,
        model: str = None,
        provider: str = None,
        prompt_tokens: int = 0,
        completion_tokens: int = 0,
        total_tokens: int = 0,
        estimated_cost_usd: float = 0.0,
        tenant_id: str = None,
        error_category: str = None,
        error_type: str = None
    ) -> None:
        """
        Record complete agent execution with all observability data.
        
        This is the primary method for recording agent invocation metrics.
        All data is GDPR-compliant (no PII or content).
        
        Args:
            agent_name: Name of the sub-agent
            duration: Execution duration in seconds
            status: Execution status ("success", "failed", "timeout")
            request_size_bytes: Size of A2A request
            response_size_bytes: Size of A2A response
            model: LLM model name if applicable
            provider: AI provider if applicable
            prompt_tokens: Prompt/input tokens if applicable
            completion_tokens: Completion/output tokens if applicable
            total_tokens: Total tokens if applicable
            estimated_cost_usd: Estimated cost if applicable
            tenant_id: Tenant ID for cost attribution
            error_category: Error category if failed
            error_type: Error type if failed
        """
        # Record basic execution metrics
        self.record_agent_execution(agent_name, duration, status)
        
        # Record payload sizes
        if request_size_bytes > 0 or response_size_bytes > 0:
            self.record_a2a_payload_sizes(agent_name, request_size_bytes, response_size_bytes)
        
        # Record GenAI metrics if model info available
        if model and provider:
            if prompt_tokens > 0 or completion_tokens > 0 or total_tokens > 0:
                self.record_genai_tokens(
                    agent_name, model, provider,
                    prompt_tokens, completion_tokens, total_tokens
                )
            
            if estimated_cost_usd > 0:
                self.record_genai_cost(agent_name, model, provider, estimated_cost_usd)
        
        # Record tenant metrics for cost attribution
        if tenant_id:
            self.record_tenant_invocation(tenant_id, agent_name, status)
            if total_tokens > 0:
                self.record_tenant_tokens(tenant_id, agent_name, total_tokens)
        
        # Record error metrics if failed
        if status == "failed" and error_category and error_type:
            self.record_a2a_error(agent_name, error_category, error_type)
    
    def get_metrics_prometheus(self) -> str:
        """
        Get metrics in Prometheus exposition format.
        
        Returns:
            Prometheus-formatted metrics string
        """
        lines = []
        lines.append("# PHTN.AI Super-Agent Framework Metrics")
        lines.append(f"# Generated at {datetime.utcnow().isoformat()}")
        lines.append("")
        
        # Output counters
        for metric_name, label_values in self._counters.items():
            metric_def = self._builtin_metrics.get(metric_name) or self._metric_definitions.get(metric_name)
            if metric_def:
                lines.append(f"# HELP {metric_name} {metric_def.description}")
                lines.append(f"# TYPE {metric_name} counter")
            
            for labels, value in label_values.items():
                label_str = ",".join(f'{k}="{v}"' for k, v in labels)
                if label_str:
                    lines.append(f"{metric_name}{{{label_str}}} {value}")
                else:
                    lines.append(f"{metric_name} {value}")
            lines.append("")
        
        # Output gauges
        for metric_name, label_values in self._gauges.items():
            metric_def = self._builtin_metrics.get(metric_name) or self._metric_definitions.get(metric_name)
            if metric_def:
                lines.append(f"# HELP {metric_name} {metric_def.description}")
                lines.append(f"# TYPE {metric_name} gauge")
            
            for labels, value in label_values.items():
                label_str = ",".join(f'{k}="{v}"' for k, v in labels)
                if label_str:
                    lines.append(f"{metric_name}{{{label_str}}} {value}")
                else:
                    lines.append(f"{metric_name} {value}")
            lines.append("")
        
        # Output histogram summaries
        for metric_name, observations in self._histograms.items():
            if not observations:
                continue
            
            metric_def = self._builtin_metrics.get(metric_name) or self._metric_definitions.get(metric_name)
            if metric_def:
                lines.append(f"# HELP {metric_name} {metric_def.description}")
                lines.append(f"# TYPE {metric_name} histogram")
            
            # Group by labels
            by_labels: Dict[tuple, List[float]] = defaultdict(list)
            for obs in observations:
                label_key = tuple(sorted(obs["labels"].items()))
                by_labels[label_key].append(obs["value"])
            
            for labels, values in by_labels.items():
                label_str = ",".join(f'{k}="{v}"' for k, v in labels)
                count = len(values)
                total = sum(values)
                
                # Output count and sum
                if label_str:
                    lines.append(f"{metric_name}_count{{{label_str}}} {count}")
                    lines.append(f"{metric_name}_sum{{{label_str}}} {total:.6f}")
                else:
                    lines.append(f"{metric_name}_count {count}")
                    lines.append(f"{metric_name}_sum {total:.6f}")
            lines.append("")
        
        return "\n".join(lines)
    
    def get_metrics_json(self) -> Dict[str, Any]:
        """
        Get metrics in JSON format.
        
        Returns:
            Dictionary of all metrics
        """
        result = {
            "timestamp": datetime.utcnow().isoformat(),
            "counters": {},
            "gauges": {},
            "histograms": {}
        }
        
        # Convert counters
        for metric_name, label_values in self._counters.items():
            result["counters"][metric_name] = [
                {"labels": dict(labels), "value": value}
                for labels, value in label_values.items()
            ]
        
        # Convert gauges
        for metric_name, label_values in self._gauges.items():
            result["gauges"][metric_name] = [
                {"labels": dict(labels), "value": value}
                for labels, value in label_values.items()
            ]
        
        # Convert histograms with summary stats
        for metric_name, observations in self._histograms.items():
            if observations:
                values = [o["value"] for o in observations]
                result["histograms"][metric_name] = {
                    "count": len(values),
                    "sum": sum(values),
                    "min": min(values),
                    "max": max(values),
                    "avg": sum(values) / len(values) if values else 0,
                    "recent_observations": observations[-10:]  # Last 10 observations
                }
        
        return result


# Global metrics collector instance
_metrics_collector: Optional[MetricsCollector] = None


def initialize_observability(schema) -> MetricsCollector:
    """
    Initialize observability from schema configuration.
    
    Args:
        schema: OrchestrationConfig from PHTN-SCHEMA.json
        
    Returns:
        MetricsCollector instance
    """
    global _metrics_collector
    
    config = ObservabilityConfig.from_schema(schema)
    _metrics_collector = MetricsCollector(config)
    
    # Configure logging based on schema
    log_level = getattr(logging, config.logging.level.upper(), logging.INFO)
    logging.getLogger().setLevel(log_level)
    
    logger.info(f"Observability initialized:")
    logger.info(f"  Metrics: {config.metrics_enabled}")
    logger.info(f"  Custom Metrics: {len(config.custom_metrics)}")
    logger.info(f"  Logging Level: {config.logging.level}")
    logger.info(f"  Tracing: {config.tracing.enabled} (sampling: {config.tracing.sampling_rate})")
    logger.info(f"  Alerts: {len(config.alerts)}")
    
    return _metrics_collector


def get_metrics_collector() -> Optional[MetricsCollector]:
    """Get global metrics collector instance."""
    return _metrics_collector

