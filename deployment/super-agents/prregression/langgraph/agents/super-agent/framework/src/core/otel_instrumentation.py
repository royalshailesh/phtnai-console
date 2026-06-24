"""
OpenTelemetry Instrumentation Layer for PHTN.AI Super-Agent Framework

This module provides comprehensive observability through:
- Distributed tracing with context propagation
- Custom metrics (counters, histograms, gauges)
- Structured JSON logging with trace context
- Automatic instrumentation for FastAPI and HTTP clients

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import logging
import json
import time
import os
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Optional, Callable
from contextlib import contextmanager
from functools import wraps
from logging.handlers import RotatingFileHandler

# OpenTelemetry imports
from opentelemetry import trace, metrics
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor, ConsoleSpanExporter
from opentelemetry.sdk.metrics import MeterProvider
from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader, ConsoleMetricExporter
from opentelemetry.sdk.resources import Resource
from opentelemetry.exporter.otlp.proto.grpc.trace_exporter import OTLPSpanExporter
from opentelemetry.exporter.otlp.proto.grpc.metric_exporter import OTLPMetricExporter
from opentelemetry.trace import Status, StatusCode
from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
from opentelemetry.baggage.propagation import W3CBaggagePropagator
from opentelemetry.propagate import set_global_textmap, get_global_textmap
from opentelemetry.propagators.composite import CompositeHTTPPropagator
from opentelemetry.sdk.metrics.export import MetricExporter, AggregationTemporality


class FileMetricExporter(MetricExporter):
    """Custom metric exporter that writes metrics to a JSON file."""
    
    def __init__(self, file_path: str):
        """Initialize file metric exporter.
        
        Args:
            file_path: Path to write metrics to
        """
        self.file_path = file_path
        # Create directory if it doesn't exist
        Path(file_path).parent.mkdir(parents=True, exist_ok=True)
    
    def export(self, metrics_data) -> int:
        """Export metrics to file.
        
        Args:
            metrics_data: Metrics data to export
            
        Returns:
            Status code (0 for success)
        """
        try:
            # Extract metrics from ResourceMetrics
            metric_records = []
            
            if hasattr(metrics_data, 'resource_metrics'):
                for resource_metric in metrics_data.resource_metrics:
                    if hasattr(resource_metric, 'scope_metrics'):
                        for scope_metric in resource_metric.scope_metrics:
                            if hasattr(scope_metric, 'metrics'):
                                for metric in scope_metric.metrics:
                                    # Try to extract useful data from metric
                                    metric_name = getattr(metric, 'name', 'unknown')
                                    metric_description = getattr(metric, 'description', '')
                                    
                                    # Extract data points
                                    if hasattr(metric, 'data') and hasattr(metric.data, 'data_points'):
                                        for data_point in metric.data.data_points:
                                            record = {
                                                "metric_name": metric_name,
                                                "description": metric_description,
                                                "timestamp": datetime.now().isoformat()
                                            }
                                            
                                            # Add attributes if available
                                            if hasattr(data_point, 'attributes') and data_point.attributes:
                                                record["attributes"] = data_point.attributes
                                            
                                            # Add value (could be value, sum, count, etc.)
                                            if hasattr(data_point, 'value'):
                                                record["value"] = data_point.value
                                            if hasattr(data_point, 'sum'):
                                                record["sum"] = data_point.sum
                                            if hasattr(data_point, 'count'):
                                                record["count"] = data_point.count
                                            if hasattr(data_point, 'min'):
                                                record["min"] = data_point.min
                                            if hasattr(data_point, 'max'):
                                                record["max"] = data_point.max
                                            
                                            metric_records.append(record)
            
            # Write to file
            with open(self.file_path, 'a') as f:
                for record in metric_records:
                    f.write(json.dumps(record) + "\n")
            
            return 0  # SUCCESS
        except Exception as e:
            logging.error(f"Failed to export metrics to file: {e}")
            return 1  # FAILURE
    
    def shutdown(self) -> None:
        """Shutdown exporter."""
        pass
    
    def force_flush(self, timeout_millis: int = 30000) -> bool:
        """Force flush any pending data."""
        return True


class OTELInstrumentation:
    """
    OpenTelemetry instrumentation for PHTN.AI orchestrations.
    
    Features:
    - Automatic span creation for agent executions
    - Custom metrics for orchestration performance
    - Structured logging with trace context
    - Context propagation across agent boundaries
    """
    
    def __init__(
        self,
        service_name: str,
        service_version: str = "1.0.0",
        environment: str = "production",
        otlp_endpoint: Optional[str] = None,
        enable_console_export: bool = False,
        logs_dir: Optional[str] = None
    ):
        """
        Initialize OTEL instrumentation.
        
        Args:
            service_name: Name of the service (e.g., "rca-super-agent")
            service_version: Version of the service
            environment: Deployment environment (dev, staging, prod)
            otlp_endpoint: OTLP collector endpoint (e.g., "http://localhost:4317")
            enable_console_export: Whether to export to console (for debugging)
            logs_dir: Directory to write log files (default: ./logs)
        """
        self.service_name = service_name
        self.service_version = service_version
        self.environment = environment
        self.otlp_endpoint = otlp_endpoint
        self.logs_dir = logs_dir or os.path.join(os.getcwd(), "logs")
        
        # Ensure logs directory exists
        Path(self.logs_dir).mkdir(parents=True, exist_ok=True)
        
        # Create resource with service information
        self.resource = Resource.create({
            "service.name": service_name,
            "service.version": service_version,
            "deployment.environment": environment,
            "phtn.framework": "langgraph",
            "phtn.framework.version": "1.0.0"
        })
        
        # Initialize tracing
        self._setup_tracing(enable_console_export)
        
        # Initialize metrics
        self._setup_metrics(enable_console_export)
        
        # Initialize logging
        self._setup_logging()
        
        # Set up context propagation
        self._setup_propagation()
        
        self.logger = logging.getLogger(__name__)
        self.logger.info(
            f"OTEL instrumentation initialized for {service_name} v{service_version}"
        )
    
    def _setup_tracing(self, enable_console: bool):
        """Set up distributed tracing."""
        trace_provider = TracerProvider(resource=self.resource)
        
        # Add OTLP exporter if endpoint is provided
        if self.otlp_endpoint:
            otlp_exporter = OTLPSpanExporter(endpoint=self.otlp_endpoint, insecure=True)
            trace_provider.add_span_processor(BatchSpanProcessor(otlp_exporter))
        
        # Add console exporter for debugging
        if enable_console:
            console_exporter = ConsoleSpanExporter()
            trace_provider.add_span_processor(BatchSpanProcessor(console_exporter))
        
        trace.set_tracer_provider(trace_provider)
        self.tracer = trace.get_tracer(__name__)
    
    def _setup_metrics(self, enable_console: bool):
        """Set up custom metrics."""
        # Create metric readers
        readers = []
        
        if self.otlp_endpoint:
            otlp_metric_exporter = OTLPMetricExporter(
                endpoint=self.otlp_endpoint,
                insecure=True
            )
            readers.append(PeriodicExportingMetricReader(otlp_metric_exporter))
        
        if enable_console:
            console_metric_exporter = ConsoleMetricExporter()
            readers.append(PeriodicExportingMetricReader(console_metric_exporter))
        
        # Add file exporter for metrics
        metrics_file = os.path.join(self.logs_dir, "metrics.jsonl")
        file_metric_exporter = FileMetricExporter(metrics_file)
        readers.append(PeriodicExportingMetricReader(file_metric_exporter))
        
        # Create meter provider
        meter_provider = MeterProvider(
            resource=self.resource,
            metric_readers=readers
        )
        metrics.set_meter_provider(meter_provider)
        self.meter = metrics.get_meter(__name__)
        
        # Create custom metrics
        self._create_metrics()
    
    def _create_metrics(self):
        """Create custom metrics for orchestration."""
        # Counters
        self.orchestration_counter = self.meter.create_counter(
            name="phtn.orchestration.executions",
            description="Total number of orchestration executions",
            unit="1"
        )
        
        self.agent_execution_counter = self.meter.create_counter(
            name="phtn.agent.executions",
            description="Total number of agent executions",
            unit="1"
        )
        
        self.agent_error_counter = self.meter.create_counter(
            name="phtn.agent.errors",
            description="Total number of agent execution errors",
            unit="1"
        )
        
        # Histograms
        self.orchestration_duration = self.meter.create_histogram(
            name="phtn.orchestration.duration",
            description="Duration of orchestration execution",
            unit="s"
        )
        
        self.agent_duration = self.meter.create_histogram(
            name="phtn.agent.duration",
            description="Duration of agent execution",
            unit="s"
        )
        
        self.parallel_group_duration = self.meter.create_histogram(
            name="phtn.parallel.group.duration",
            description="Duration of parallel group execution",
            unit="s"
        )
        
        # Gauges (via observable gauge)
        self.active_orchestrations = self.meter.create_up_down_counter(
            name="phtn.orchestration.active",
            description="Number of active orchestrations",
            unit="1"
        )
    
    def _setup_logging(self):
        """Set up structured JSON logging with trace context and file handlers."""
        # Create custom log formatter that includes trace context
        class TraceContextFormatter(logging.Formatter):
            def format(self, record):
                # Get current span context
                span = trace.get_current_span()
                span_context = span.get_span_context()
                
                # Create log record with trace context
                log_data = {
                    "timestamp": self.formatTime(record),
                    "level": record.levelname,
                    "logger": record.name,
                    "message": record.getMessage(),
                    "trace_id": format(span_context.trace_id, '032x') if span_context.is_valid else None,
                    "span_id": format(span_context.span_id, '016x') if span_context.is_valid else None,
                    "service.name": record.__dict__.get('service_name'),
                    "phtn.workflow.id": record.__dict__.get('workflow_id'),
                    "phtn.agent.name": record.__dict__.get('agent_name')
                }
                
                # Add exception info if present
                if record.exc_info:
                    log_data["exception"] = self.formatException(record.exc_info)
                
                return json.dumps(log_data)
        
        # Configure root logger
        root_logger = logging.getLogger()
        root_logger.setLevel(logging.DEBUG)
        
        # Remove existing handlers
        for handler in root_logger.handlers[:]:
            root_logger.removeHandler(handler)
        
        # Console handler
        console_handler = logging.StreamHandler()
        console_handler.setFormatter(TraceContextFormatter())
        root_logger.addHandler(console_handler)
        
        # File handler for all logs
        log_file = os.path.join(self.logs_dir, "application.log")
        file_handler = RotatingFileHandler(
            log_file,
            maxBytes=10 * 1024 * 1024,  # 10MB
            backupCount=10
        )
        file_handler.setFormatter(TraceContextFormatter())
        root_logger.addHandler(file_handler)
    
    def _setup_propagation(self):
        """Set up context propagation for distributed tracing."""
        # Use W3C Trace Context and Baggage propagation
        propagator = CompositeHTTPPropagator([
            TraceContextTextMapPropagator(),
            W3CBaggagePropagator()
        ])
        set_global_textmap(propagator)
    
    @contextmanager
    def trace_orchestration(
        self,
        workflow_id: str,
        workflow_name: str,
        orchestration_pattern: str,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Create a span for the entire orchestration execution.
        
        Args:
            workflow_id: Unique workflow identifier
            workflow_name: Human-readable workflow name
            orchestration_pattern: Pattern type (SEQUENTIAL, PARALLEL, DAG, etc.)
            metadata: Additional metadata to attach to span
            
        Yields:
            Span object for the orchestration
        """
        attributes = {
            "phtn.workflow.id": workflow_id,
            "phtn.workflow.name": workflow_name,
            "phtn.orchestration.pattern": orchestration_pattern,
            "phtn.orchestration.type": "super_agent"
        }
        
        if metadata:
            for key, value in metadata.items():
                attributes[f"phtn.metadata.{key}"] = str(value)
        
        with self.tracer.start_as_current_span(
            "orchestration.execute",
            attributes=attributes
        ) as span:
            start_time = time.time()
            self.active_orchestrations.add(1)
            
            try:
                yield span
                span.set_status(Status(StatusCode.OK))
                
                # Record metrics
                duration = time.time() - start_time
                self.orchestration_duration.record(
                    duration,
                    attributes={
                        "workflow_name": workflow_name,
                        "pattern": orchestration_pattern,
                        "status": "success"
                    }
                )
                self.orchestration_counter.add(
                    1,
                    attributes={
                        "workflow_name": workflow_name,
                        "status": "success"
                    }
                )
                
            except Exception as e:
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
                
                # Record error metrics
                duration = time.time() - start_time
                self.orchestration_duration.record(
                    duration,
                    attributes={
                        "workflow_name": workflow_name,
                        "pattern": orchestration_pattern,
                        "status": "error"
                    }
                )
                self.orchestration_counter.add(
                    1,
                    attributes={
                        "workflow_name": workflow_name,
                        "status": "error"
                    }
                )
                raise
            
            finally:
                self.active_orchestrations.add(-1)
    
    @contextmanager
    def trace_agent_execution(
        self,
        agent_id: str,
        agent_name: str,
        agent_type: str,
        node_id: str,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Create a span for a single agent execution.
        
        Args:
            agent_id: Unique agent identifier
            agent_name: Agent name
            agent_type: Agent type (ANALYZER, GENERATOR, etc.)
            node_id: Workflow node ID
            metadata: Additional metadata
            
        Yields:
            Span object for the agent execution
        """
        attributes = {
            "phtn.agent.id": agent_id,
            "phtn.agent.name": agent_name,
            "phtn.agent.type": agent_type,
            "phtn.node.id": node_id
        }
        
        if metadata:
            for key, value in metadata.items():
                attributes[f"phtn.agent.{key}"] = str(value)
        
        with self.tracer.start_as_current_span(
            f"agent.{agent_name}",
            attributes=attributes
        ) as span:
            start_time = time.time()
            
            try:
                yield span
                span.set_status(Status(StatusCode.OK))
                
                # Record metrics
                duration = time.time() - start_time
                self.agent_duration.record(
                    duration,
                    attributes={
                        "agent_name": agent_name,
                        "agent_type": agent_type,
                        "status": "success"
                    }
                )
                self.agent_execution_counter.add(
                    1,
                    attributes={
                        "agent_name": agent_name,
                        "status": "success"
                    }
                )
                
            except Exception as e:
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
                
                # Record error metrics
                duration = time.time() - start_time
                self.agent_duration.record(
                    duration,
                    attributes={
                        "agent_name": agent_name,
                        "agent_type": agent_type,
                        "status": "error"
                    }
                )
                self.agent_execution_counter.add(
                    1,
                    attributes={
                        "agent_name": agent_name,
                        "status": "error"
                    }
                )
                self.agent_error_counter.add(
                    1,
                    attributes={
                        "agent_name": agent_name,
                        "error_type": type(e).__name__
                    }
                )
                raise
    
    @contextmanager
    def trace_parallel_group(
        self,
        group_id: str,
        group_name: str,
        agent_count: int,
        metadata: Optional[Dict[str, Any]] = None
    ):
        """
        Create a span for parallel group execution.
        
        Args:
            group_id: Unique group identifier
            group_name: Group name
            agent_count: Number of agents in parallel group
            metadata: Additional metadata
            
        Yields:
            Span object for the parallel group
        """
        attributes = {
            "phtn.parallel.group.id": group_id,
            "phtn.parallel.group.name": group_name,
            "phtn.parallel.agent.count": agent_count
        }
        
        if metadata:
            for key, value in metadata.items():
                attributes[f"phtn.parallel.{key}"] = str(value)
        
        with self.tracer.start_as_current_span(
            f"parallel.{group_name}",
            attributes=attributes
        ) as span:
            start_time = time.time()
            
            try:
                yield span
                span.set_status(Status(StatusCode.OK))
                
                # Record metrics
                duration = time.time() - start_time
                self.parallel_group_duration.record(
                    duration,
                    attributes={
                        "group_name": group_name,
                        "agent_count": str(agent_count),
                        "status": "success"
                    }
                )
                
            except Exception as e:
                span.set_status(Status(StatusCode.ERROR, str(e)))
                span.record_exception(e)
                
                # Record error metrics
                duration = time.time() - start_time
                self.parallel_group_duration.record(
                    duration,
                    attributes={
                        "group_name": group_name,
                        "agent_count": str(agent_count),
                        "status": "error"
                    }
                )
                raise
    
    def inject_context(self, carrier: Dict[str, str]) -> Dict[str, str]:
        """
        Inject trace context into carrier (e.g., HTTP headers).
        
        Args:
            carrier: Dictionary to inject context into
            
        Returns:
            Carrier with injected trace context
        """
        propagator = get_global_textmap()
        propagator.inject(carrier)
        return carrier
    
    def extract_context(self, carrier: Dict[str, str]):
        """
        Extract trace context from carrier (e.g., HTTP headers).
        
        Args:
            carrier: Dictionary containing trace context
            
        Returns:
            Extracted context
        """
        propagator = get_global_textmap()
        return propagator.extract(carrier)
    
    def trace_function(self, span_name: Optional[str] = None):
        """
        Decorator to automatically trace a function.
        
        Args:
            span_name: Optional custom span name (defaults to function name)
            
        Returns:
            Decorated function
        """
        def decorator(func: Callable) -> Callable:
            @wraps(func)
            def wrapper(*args, **kwargs):
                name = span_name or f"{func.__module__}.{func.__name__}"
                with self.tracer.start_as_current_span(name):
                    return func(*args, **kwargs)
            return wrapper
        return decorator
    
    def add_event(self, name: str, attributes: Optional[Dict[str, Any]] = None):
        """
        Add an event to the current span.
        
        Args:
            name: Event name
            attributes: Event attributes
        """
        span = trace.get_current_span()
        if span.is_recording():
            span.add_event(name, attributes or {})
    
    def set_attribute(self, key: str, value: Any):
        """
        Set an attribute on the current span.
        
        Args:
            key: Attribute key
            value: Attribute value
        """
        span = trace.get_current_span()
        if span.is_recording():
            span.set_attribute(key, value)
    
    def get_trace_id(self) -> Optional[str]:
        """
        Get the current trace ID.
        
        Returns:
            Trace ID as hex string, or None if no active trace
        """
        span = trace.get_current_span()
        span_context = span.get_span_context()
        if span_context.is_valid:
            return format(span_context.trace_id, '032x')
        return None
    
    def get_span_id(self) -> Optional[str]:
        """
        Get the current span ID.
        
        Returns:
            Span ID as hex string, or None if no active span
        """
        span = trace.get_current_span()
        span_context = span.get_span_context()
        if span_context.is_valid:
            return format(span_context.span_id, '016x')
        return None


# Global instrumentation instance (initialized by app.py)
_instrumentation: Optional[OTELInstrumentation] = None


# =============================================================================
# GDPR-COMPLIANT SPAN ATTRIBUTE HELPERS
# =============================================================================

def create_gdpr_safe_agent_attributes(
    agent_id: str,
    agent_name: str,
    agent_type: str,
    phtn_agent_id: str,
    capability_id: Optional[str] = None,
    skill_id: Optional[str] = None,
    provider: Optional[str] = None,
    workflow_context: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Create GDPR-safe span attributes for agent invocation.
    
    These attributes are designed to provide observability value
    without exposing any PII or sensitive data.
    
    GDPR Compliance:
    - No user data, queries, or content logged
    - Only structural/metadata information
    - Safe for export to any telemetry backend
    
    Args:
        agent_id: Agent identifier (safe)
        agent_name: Agent name (safe)
        agent_type: Agent type like RETRIEVER, TRANSFORMER (safe)
        phtn_agent_id: Full PHTN agent ID (safe)
        capability_id: Optional capability being invoked (safe)
        skill_id: Optional skill being invoked (safe)
        provider: Optional provider/platform (safe)
        workflow_context: Safe workflow context values
        
    Returns:
        Dictionary of GDPR-safe span attributes
    """
    attrs = {
        # PHTN Agent Identification (all safe - no PII)
        "phtn.agent.id": agent_id,
        "phtn.agent.name": agent_name,
        "phtn.agent.type": agent_type,
        "phtn.agent.phtn_id": phtn_agent_id,
    }
    
    # Optional agent attributes
    if capability_id:
        attrs["phtn.agent.capability"] = capability_id
    if skill_id:
        attrs["phtn.agent.skill"] = skill_id
    if provider:
        attrs["phtn.agent.provider"] = provider
    
    # Workflow context (only safe values)
    if workflow_context:
        safe_context_keys = [
            "workflow_id", "execution_id", "correlation_id",
            "node_id", "trace_id", "span_id", "tenant_id"
        ]
        for key in safe_context_keys:
            if key in workflow_context:
                attrs[f"phtn.{key.replace('_', '.')}"] = str(workflow_context[key])
    
    return attrs


def create_gdpr_safe_http_attributes(
    http_status_code: Optional[int] = None,
    request_size_bytes: int = 0,
    response_size_bytes: int = 0,
    method: str = "POST"
) -> Dict[str, Any]:
    """
    Create GDPR-safe HTTP span attributes.
    
    These follow OTEL HTTP semantic conventions but exclude
    any attributes that could contain PII (like URL query params).
    
    Args:
        http_status_code: HTTP response status code
        request_size_bytes: Size of request body
        response_size_bytes: Size of response body
        method: HTTP method
        
    Returns:
        Dictionary of GDPR-safe HTTP attributes
    """
    attrs = {
        "http.request.method": method,
        "http.request.body.size": request_size_bytes,
        "http.response.body.size": response_size_bytes,
    }
    
    if http_status_code:
        attrs["http.response.status_code"] = http_status_code
    
    return attrs


def create_genai_attributes(
    model: Optional[str] = None,
    system: Optional[str] = None,
    prompt_tokens: Optional[int] = None,
    completion_tokens: Optional[int] = None,
    total_tokens: Optional[int] = None,
    estimated_cost_usd: Optional[float] = None
) -> Dict[str, Any]:
    """
    Create GenAI semantic convention attributes for LLM observability.
    
    Based on OpenTelemetry GenAI Semantic Conventions:
    https://opentelemetry.io/docs/specs/semconv/gen-ai/
    
    GDPR Safety:
    - Only numerical and categorical data
    - No prompt/completion content
    - No user identifiers
    
    Args:
        model: Model name (e.g., "gpt-4-turbo", "claude-3-opus")
        system: AI system/provider (e.g., "openai", "anthropic")
        prompt_tokens: Number of input tokens
        completion_tokens: Number of output tokens
        total_tokens: Total tokens used
        estimated_cost_usd: Estimated cost in USD
        
    Returns:
        Dictionary of GenAI semantic convention attributes
    """
    attrs = {}
    
    if system:
        attrs["gen_ai.system"] = system
    if model:
        attrs["gen_ai.response.model"] = model
    if prompt_tokens is not None:
        attrs["gen_ai.usage.prompt_tokens"] = prompt_tokens
    if completion_tokens is not None:
        attrs["gen_ai.usage.completion_tokens"] = completion_tokens
    if total_tokens is not None:
        attrs["gen_ai.usage.total_tokens"] = total_tokens
    if estimated_cost_usd is not None:
        attrs["phtn.cost.estimated_usd"] = estimated_cost_usd
    
    return attrs


def create_error_attributes(
    error_type: str,
    error_category: str,
    error_retryable: bool = False,
    jsonrpc_error_code: Optional[int] = None
) -> Dict[str, Any]:
    """
    Create GDPR-safe error attributes.
    
    CRITICAL: Only logs error TYPE, never the error MESSAGE
    which may contain PII (user queries, data, etc.)
    
    Args:
        error_type: Exception class name (e.g., "TimeoutError")
        error_category: Error category (e.g., "network", "timeout")
        error_retryable: Whether the error is retryable
        jsonrpc_error_code: JSON-RPC error code if applicable
        
    Returns:
        Dictionary of GDPR-safe error attributes
    """
    attrs = {
        "phtn.error.type": error_type,
        "phtn.error.category": error_category,
        "phtn.error.retryable": error_retryable,
    }
    
    if jsonrpc_error_code is not None:
        attrs["phtn.error.jsonrpc_code"] = jsonrpc_error_code
    
    return attrs


def create_data_structure_summary(
    input_keys: Optional[list] = None,
    output_keys: Optional[list] = None,
    max_keys: int = 20
) -> Dict[str, Any]:
    """
    Create a summary of data structure for observability.
    
    GDPR Compliance: Only logs KEY NAMES, never values.
    This allows understanding data flow without exposing
    any user data.
    
    Args:
        input_keys: List of input field names
        output_keys: List of output field names
        max_keys: Maximum keys to include in summary
        
    Returns:
        Dictionary with data structure summary
    """
    attrs = {}
    
    if input_keys is not None:
        attrs["phtn.agent.input.key_count"] = len(input_keys)
        # Limit keys to avoid large attributes
        truncated_keys = input_keys[:max_keys]
        if len(input_keys) > max_keys:
            truncated_keys.append("...")
        attrs["phtn.agent.input.keys"] = ",".join(str(k) for k in truncated_keys)
    
    if output_keys is not None:
        attrs["phtn.agent.output.key_count"] = len(output_keys)
        truncated_keys = output_keys[:max_keys]
        if len(output_keys) > max_keys:
            truncated_keys.append("...")
        attrs["phtn.agent.output.keys"] = ",".join(str(k) for k in truncated_keys)
    
    return attrs


# =============================================================================
# GLOBAL INSTRUMENTATION MANAGEMENT
# =============================================================================

def initialize_otel(
    service_name: str,
    service_version: str = "1.0.0",
    environment: str = "production",
    otlp_endpoint: Optional[str] = None,
    enable_console_export: bool = False,
    logs_dir: Optional[str] = None
) -> OTELInstrumentation:
    """
    Initialize global OTEL instrumentation.
    
    Args:
        service_name: Name of the service
        service_version: Version of the service
        environment: Deployment environment
        otlp_endpoint: OTLP collector endpoint
        enable_console_export: Whether to export to console
        logs_dir: Directory to write logs and metrics
        
    Returns:
        Initialized OTELInstrumentation instance
    """
    global _instrumentation
    _instrumentation = OTELInstrumentation(
        service_name=service_name,
        service_version=service_version,
        environment=environment,
        otlp_endpoint=otlp_endpoint,
        enable_console_export=enable_console_export,
        logs_dir=logs_dir
    )
    
    # Initialize content type metrics
    try:
        from .otel_content_types import initialize_content_type_metrics
        initialize_content_type_metrics(_instrumentation.meter)
        logging.getLogger(__name__).info("✅ Content type OTEL metrics initialized")
    except ImportError:
        logging.getLogger(__name__).debug("Content type OTEL metrics not available")
    except Exception as e:
        logging.getLogger(__name__).warning(f"Failed to initialize content type metrics: {e}")
    
    return _instrumentation


def get_otel() -> Optional[OTELInstrumentation]:
    """
    Get the global OTEL instrumentation instance.
    
    Returns:
        OTELInstrumentation instance, or None if not initialized
    """
    return _instrumentation

