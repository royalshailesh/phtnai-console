"""
Enterprise Agent Observability Module for PHTN.AI Super-Agent Framework

This module provides comprehensive, GDPR-compliant observability for sub-agent
invocations in multi-agent orchestration scenarios where sub-agents are external
services (Databricks, Azure ML, VertexAI, etc.) accessed via A2A protocol.

Features:
- GenAI/LLM semantic conventions (OTEL)
- PII-safe span attributes and events
- Response metadata extraction (model, tokens, timing)
- Cost tracking and estimation
- Enterprise metrics collection
- Audit trail for compliance

Compliance:
- GDPR Article 25: Data Protection by Design
- GDPR Article 32: Security of Processing
- SOC 2 Type II compatible logging
- HIPAA-safe (no PHI in telemetry)

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import time
import json
import logging
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple
from dataclasses import dataclass, field
from enum import Enum
from contextlib import contextmanager

from opentelemetry import trace
from opentelemetry.trace import Status, StatusCode, Span

from .pii_sanitizer import (
    PIISanitizer,
    get_pii_sanitizer,
    sanitize_for_spans,
    safe_keys_only,
    SanitizationConfig
)

logger = logging.getLogger(__name__)


class AgentInvocationStatus(Enum):
    """Status of an agent invocation."""
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    SUCCESS = "success"
    PARTIAL_SUCCESS = "partial_success"
    FAILED = "failed"
    TIMEOUT = "timeout"
    CIRCUIT_BREAKER_OPEN = "circuit_breaker_open"
    SKIPPED = "skipped"
    RETRYING = "retrying"


class ErrorCategory(Enum):
    """Categorization of errors for analysis."""
    NETWORK = "network"
    TIMEOUT = "timeout"
    AUTHENTICATION = "authentication"
    AUTHORIZATION = "authorization"
    VALIDATION = "validation"
    RATE_LIMIT = "rate_limit"
    INTERNAL_ERROR = "internal_error"
    UNKNOWN = "unknown"


@dataclass
class GenAIMetadata:
    """
    GenAI/LLM metadata extracted from sub-agent responses.
    
    Based on OpenTelemetry GenAI Semantic Conventions:
    https://opentelemetry.io/docs/specs/semconv/gen-ai/
    
    Note: All fields are optional as external sub-agents may not provide them.
    """
    # Model information
    system: Optional[str] = None  # "openai", "anthropic", "google", etc.
    request_model: Optional[str] = None  # Requested model name
    response_model: Optional[str] = None  # Actual model used
    
    # Token usage
    prompt_tokens: Optional[int] = None
    completion_tokens: Optional[int] = None
    total_tokens: Optional[int] = None
    
    # Generation parameters (if reported)
    temperature: Optional[float] = None
    max_tokens: Optional[int] = None
    top_p: Optional[float] = None
    
    # Timing from sub-agent (if reported)
    model_latency_ms: Optional[float] = None
    processing_time_ms: Optional[float] = None
    
    # Cost (if reported by agent)
    estimated_cost_usd: Optional[float] = None
    
    # Agent metadata
    agent_version: Optional[str] = None
    agent_capabilities: List[str] = field(default_factory=list)


@dataclass
class InvocationMetrics:
    """
    Metrics collected for each agent invocation.
    
    These are GDPR-safe metrics that contain no PII.
    """
    # Timing (all in milliseconds)
    start_time: datetime = field(default_factory=datetime.utcnow)
    end_time: Optional[datetime] = None
    duration_ms: float = 0.0
    network_latency_ms: float = 0.0
    queue_time_ms: float = 0.0
    
    # HTTP metrics
    http_status_code: Optional[int] = None
    request_size_bytes: int = 0
    response_size_bytes: int = 0
    
    # Retry information
    attempt_number: int = 1
    total_retry_count: int = 0
    retry_wait_time_ms: float = 0.0
    
    # Error information (PII-safe)
    error_category: Optional[ErrorCategory] = None
    error_type: Optional[str] = None  # Exception class name only
    error_retryable: bool = False
    jsonrpc_error_code: Optional[int] = None
    
    # Status
    status: AgentInvocationStatus = AgentInvocationStatus.PENDING
    
    # GenAI metadata (if available)
    genai: Optional[GenAIMetadata] = None
    
    def complete(self, status: AgentInvocationStatus):
        """Mark invocation as complete and calculate duration."""
        self.end_time = datetime.utcnow()
        self.duration_ms = (self.end_time - self.start_time).total_seconds() * 1000
        self.status = status


@dataclass
class SafeSpanAttributes:
    """
    GDPR-compliant span attributes for agent invocation tracing.
    
    All attributes are designed to provide observability value
    without exposing any PII or sensitive data.
    """
    # Agent identification (safe)
    agent_id: str
    agent_name: str
    agent_type: str
    phtn_agent_id: str
    
    # Capability/skill (safe)
    capability_id: Optional[str] = None
    skill_id: Optional[str] = None
    
    # Provider/platform (safe)
    provider: Optional[str] = None  # "databricks", "azure_ml", "vertexai", etc.
    
    # Workflow context (safe)
    workflow_id: str = ""
    execution_id: str = ""
    correlation_id: str = ""
    node_id: str = ""
    
    # Timing (safe)
    duration_ms: float = 0.0
    network_latency_ms: float = 0.0
    queue_time_ms: float = 0.0
    
    # HTTP (safe)
    http_method: str = "POST"
    http_status_code: Optional[int] = None
    http_request_size: int = 0
    http_response_size: int = 0
    
    # Retry (safe)
    attempt_number: int = 1
    retry_count: int = 0
    
    # Status (safe)
    status: str = "pending"
    
    # Error (PII-safe - only type, not message)
    error_category: Optional[str] = None
    error_type: Optional[str] = None
    error_retryable: bool = False
    
    # Input/Output summary (structure only, no values)
    input_keys: Optional[str] = None  # Comma-separated key names
    input_key_count: int = 0
    output_keys: Optional[str] = None
    output_key_count: int = 0
    
    # GenAI (safe - no prompt/completion content)
    genai_system: Optional[str] = None
    genai_model: Optional[str] = None
    genai_prompt_tokens: Optional[int] = None
    genai_completion_tokens: Optional[int] = None
    genai_total_tokens: Optional[int] = None
    genai_cost_usd: Optional[float] = None
    
    def to_otel_attributes(self) -> Dict[str, Any]:
        """
        Convert to OTEL-compatible span attributes dictionary.
        
        Uses GenAI semantic conventions where applicable.
        """
        attrs = {
            # PHTN agent attributes
            "phtn.agent.id": self.agent_id,
            "phtn.agent.name": self.agent_name,
            "phtn.agent.type": self.agent_type,
            "phtn.agent.phtn_id": self.phtn_agent_id,
            
            # Workflow context
            "phtn.workflow.id": self.workflow_id,
            "phtn.execution.id": self.execution_id,
            "phtn.correlation.id": self.correlation_id,
            "phtn.node.id": self.node_id,
            
            # Timing
            "phtn.agent.duration_ms": self.duration_ms,
            "phtn.agent.network_latency_ms": self.network_latency_ms,
            "phtn.agent.queue_time_ms": self.queue_time_ms,
            
            # HTTP
            "http.request.method": self.http_method,
            "http.request.body.size": self.http_request_size,
            "http.response.body.size": self.http_response_size,
            
            # Retry
            "phtn.agent.attempt": self.attempt_number,
            "phtn.agent.retry_count": self.retry_count,
            
            # Status
            "phtn.agent.status": self.status,
            
            # Input/Output structure (keys only, GDPR safe)
            "phtn.agent.input.key_count": self.input_key_count,
            "phtn.agent.output.key_count": self.output_key_count,
        }
        
        # Optional attributes
        if self.capability_id:
            attrs["phtn.agent.capability"] = self.capability_id
        if self.skill_id:
            attrs["phtn.agent.skill"] = self.skill_id
        if self.provider:
            attrs["phtn.agent.provider"] = self.provider
        if self.http_status_code:
            attrs["http.response.status_code"] = self.http_status_code
        if self.error_category:
            attrs["phtn.error.category"] = self.error_category
        if self.error_type:
            attrs["phtn.error.type"] = self.error_type
        if self.input_keys:
            attrs["phtn.agent.input.keys"] = self.input_keys
        if self.output_keys:
            attrs["phtn.agent.output.keys"] = self.output_keys
        
        # GenAI semantic conventions (OTEL standard)
        if self.genai_system:
            attrs["gen_ai.system"] = self.genai_system
        if self.genai_model:
            attrs["gen_ai.response.model"] = self.genai_model
        if self.genai_prompt_tokens is not None:
            attrs["gen_ai.usage.prompt_tokens"] = self.genai_prompt_tokens
        if self.genai_completion_tokens is not None:
            attrs["gen_ai.usage.completion_tokens"] = self.genai_completion_tokens
        if self.genai_total_tokens is not None:
            attrs["gen_ai.usage.total_tokens"] = self.genai_total_tokens
        if self.genai_cost_usd is not None:
            attrs["phtn.cost.estimated_usd"] = self.genai_cost_usd
        
        attrs["phtn.error.retryable"] = self.error_retryable
        
        return attrs


class ResponseMetadataExtractor:
    """
    Extracts observability metadata from sub-agent A2A responses.
    
    This class handles various response formats from different platforms
    (Databricks, Azure ML, VertexAI, etc.) and extracts GenAI metadata
    in a GDPR-compliant manner (no PII extraction).
    """
    
    # Known response field mappings for different platforms
    GENAI_FIELD_MAPPINGS = {
        # OpenAI-style responses
        "usage": {
            "prompt_tokens": ["prompt_tokens", "input_tokens"],
            "completion_tokens": ["completion_tokens", "output_tokens"],
            "total_tokens": ["total_tokens"],
        },
        "model": ["model", "model_name", "model_id"],
        
        # Provider indicators
        "provider_fields": {
            "openai": ["openai", "gpt"],
            "anthropic": ["anthropic", "claude"],
            "google": ["google", "gemini", "palm", "vertexai"],
            "azure": ["azure", "deployment"],
            "databricks": ["databricks", "dolly", "mosaic"],
            "huggingface": ["huggingface", "hf"],
        }
    }
    
    def __init__(self, sanitizer: Optional[PIISanitizer] = None):
        """
        Initialize extractor.
        
        Args:
            sanitizer: PII sanitizer for safety. Uses global instance if not provided.
        """
        self.sanitizer = sanitizer or get_pii_sanitizer()
    
    def extract_genai_metadata(self, response: Dict[str, Any]) -> GenAIMetadata:
        """
        Extract GenAI/LLM metadata from sub-agent response.
        
        GDPR Safety: This method only extracts numerical and categorical data,
        never prompt content, completion content, or other potential PII.
        
        Args:
            response: A2A JSON-RPC response
            
        Returns:
            GenAIMetadata with extracted values (None for unavailable fields)
        """
        metadata = GenAIMetadata()
        
        # Navigate to result if it exists
        result = response.get("result", {})
        output = result.get("output", {})
        
        # Also check for observability block if the agent provides it
        observability = (
            result.get("observability", {}) or
            output.get("observability", {}) or
            output.get("_observability", {}) or
            {}
        )
        
        # Extract token usage
        usage = (
            result.get("usage", {}) or
            output.get("usage", {}) or
            observability.get("usage", {}) or
            observability.get("tokens", {}) or
            {}
        )
        
        if usage:
            metadata.prompt_tokens = self._extract_int(usage, ["prompt_tokens", "input_tokens"])
            metadata.completion_tokens = self._extract_int(usage, ["completion_tokens", "output_tokens"])
            metadata.total_tokens = self._extract_int(usage, ["total_tokens"])
            
            # Calculate total if not provided
            if metadata.total_tokens is None and metadata.prompt_tokens and metadata.completion_tokens:
                metadata.total_tokens = metadata.prompt_tokens + metadata.completion_tokens
        
        # Extract model information
        metadata.response_model = self._extract_string(
            {**result, **output, **observability},
            ["model", "model_name", "model_id", "response_model"]
        )
        
        # Infer system/provider from model name or response structure
        metadata.system = self._infer_provider(result, output, observability, metadata.response_model)
        
        # Extract timing if provided by agent
        metadata.processing_time_ms = self._extract_float(
            observability,
            ["processing_time_ms", "processing_time", "latency_ms", "duration_ms"]
        )
        metadata.model_latency_ms = self._extract_float(
            observability,
            ["model_latency_ms", "llm_latency_ms", "inference_time_ms"]
        )
        
        # Extract cost if provided
        metadata.estimated_cost_usd = self._extract_float(
            observability,
            ["cost", "cost_usd", "estimated_cost", "estimated_cost_usd"]
        )
        
        # Extract agent version
        metadata.agent_version = self._extract_string(
            {**result, **observability},
            ["version", "agent_version", "api_version"]
        )
        
        return metadata
    
    def _extract_int(self, data: Dict[str, Any], keys: List[str]) -> Optional[int]:
        """Extract an integer value from multiple possible keys."""
        for key in keys:
            value = data.get(key)
            if value is not None:
                try:
                    return int(value)
                except (ValueError, TypeError):
                    continue
        return None
    
    def _extract_float(self, data: Dict[str, Any], keys: List[str]) -> Optional[float]:
        """Extract a float value from multiple possible keys."""
        for key in keys:
            value = data.get(key)
            if value is not None:
                try:
                    return float(value)
                except (ValueError, TypeError):
                    continue
        return None
    
    def _extract_string(self, data: Dict[str, Any], keys: List[str]) -> Optional[str]:
        """Extract a string value from multiple possible keys."""
        for key in keys:
            value = data.get(key)
            if value is not None and isinstance(value, str):
                return value
        return None
    
    def _infer_provider(
        self,
        result: Dict[str, Any],
        output: Dict[str, Any],
        observability: Dict[str, Any],
        model_name: Optional[str]
    ) -> Optional[str]:
        """Infer the AI provider from response structure or model name."""
        # Check explicit provider field
        provider = self._extract_string(
            {**result, **output, **observability},
            ["provider", "system", "platform", "gen_ai.system"]
        )
        if provider:
            return provider.lower()
        
        # Infer from model name
        if model_name:
            model_lower = model_name.lower()
            if "gpt" in model_lower or "davinci" in model_lower or "turbo" in model_lower:
                return "openai"
            elif "claude" in model_lower:
                return "anthropic"
            elif "gemini" in model_lower or "palm" in model_lower:
                return "google"
            elif "llama" in model_lower or "mistral" in model_lower:
                return "meta" if "llama" in model_lower else "mistral"
        
        return None


class AgentObservabilityCollector:
    """
    Main observability collector for agent invocations.
    
    Provides a unified interface for:
    - OTEL span creation and attribute setting
    - Span event emission
    - Metrics collection
    - GDPR-compliant data handling
    
    Usage:
        collector = AgentObservabilityCollector()
        
        with collector.trace_agent_invocation(
            agent_id="agent-123",
            agent_name="data_fetcher",
            agent_type="RETRIEVER",
            workflow_context={...}
        ) as invocation:
            # Make A2A call
            response = await a2a_client.rpc("agent.execute", params)
            
            # Record response metadata
            invocation.record_response(response, http_status=200)
            
        # Metrics and spans are automatically finalized
    """
    
    def __init__(
        self,
        tracer: Optional[trace.Tracer] = None,
        sanitizer: Optional[PIISanitizer] = None,
        enable_genai_extraction: bool = True
    ):
        """
        Initialize the observability collector.
        
        Args:
            tracer: OTEL tracer. Uses global tracer if not provided.
            sanitizer: PII sanitizer. Uses global instance if not provided.
            enable_genai_extraction: Whether to extract GenAI metadata from responses
        """
        self.tracer = tracer or trace.get_tracer(__name__)
        self.sanitizer = sanitizer or get_pii_sanitizer()
        self.metadata_extractor = ResponseMetadataExtractor(self.sanitizer)
        self.enable_genai_extraction = enable_genai_extraction
        
        logger.info("AgentObservabilityCollector initialized (GDPR-compliant mode)")
    
    @contextmanager
    def trace_agent_invocation(
        self,
        agent_id: str,
        agent_name: str,
        agent_type: str,
        phtn_agent_id: str,
        workflow_context: Dict[str, str],
        capability_id: Optional[str] = None,
        skill_id: Optional[str] = None,
        provider: Optional[str] = None,
        attempt_number: int = 1
    ):
        """
        Context manager for tracing a complete agent invocation.
        
        Yields an InvocationContext that can be used to record events
        and update metrics during the invocation.
        
        Args:
            agent_id: Agent identifier
            agent_name: Agent name
            agent_type: Agent type (RETRIEVER, TRANSFORMER, etc.)
            phtn_agent_id: Full PHTN agent identifier
            workflow_context: Workflow execution context (safe values only)
            capability_id: Optional capability being invoked
            skill_id: Optional skill being invoked
            provider: Optional provider/platform name
            attempt_number: Current attempt number (for retries)
            
        Yields:
            InvocationContext for recording events and metrics
        """
        # Create safe span attributes
        safe_attrs = SafeSpanAttributes(
            agent_id=agent_id,
            agent_name=agent_name,
            agent_type=agent_type,
            phtn_agent_id=phtn_agent_id,
            capability_id=capability_id,
            skill_id=skill_id,
            provider=provider,
            workflow_id=workflow_context.get("workflow_id", ""),
            execution_id=workflow_context.get("execution_id", ""),
            correlation_id=workflow_context.get("correlation_id", ""),
            node_id=workflow_context.get("node_id", ""),
            attempt_number=attempt_number,
        )
        
        # Create metrics tracker
        metrics = InvocationMetrics(attempt_number=attempt_number)
        
        # Create invocation context
        context = InvocationContext(
            safe_attrs=safe_attrs,
            metrics=metrics,
            sanitizer=self.sanitizer,
            metadata_extractor=self.metadata_extractor,
            enable_genai_extraction=self.enable_genai_extraction
        )
        
        # Start span
        with self.tracer.start_as_current_span(
            f"agent.invoke.{agent_name}",
            attributes=safe_attrs.to_otel_attributes()
        ) as span:
            context._span = span
            
            # Add start event
            span.add_event(
                "agent.invocation.start",
                attributes={
                    "phtn.agent.name": agent_name,
                    "phtn.agent.attempt": attempt_number,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
            
            try:
                yield context
                
                # Finalize on success
                if metrics.status == AgentInvocationStatus.PENDING:
                    metrics.complete(AgentInvocationStatus.SUCCESS)
                
                span.set_status(Status(StatusCode.OK))
                
            except Exception as e:
                # Record error
                context.record_error(e)
                span.set_status(Status(StatusCode.ERROR, str(type(e).__name__)))
                span.record_exception(e)
                raise
                
            finally:
                # Update final span attributes
                context._finalize()


class InvocationContext:
    """
    Context for tracking a single agent invocation.
    
    Provides methods to record events, update metrics, and extract
    metadata during an invocation - all in a GDPR-compliant manner.
    """
    
    def __init__(
        self,
        safe_attrs: SafeSpanAttributes,
        metrics: InvocationMetrics,
        sanitizer: PIISanitizer,
        metadata_extractor: ResponseMetadataExtractor,
        enable_genai_extraction: bool = True
    ):
        self.safe_attrs = safe_attrs
        self.metrics = metrics
        self.sanitizer = sanitizer
        self.metadata_extractor = metadata_extractor
        self.enable_genai_extraction = enable_genai_extraction
        self._span: Optional[Span] = None
        self._request_sent_time: Optional[datetime] = None
    
    def record_request_sent(
        self,
        url: str,
        request_size: int,
        timeout: float,
        input_keys: List[str]
    ):
        """
        Record when the HTTP request is sent to the sub-agent.
        
        GDPR Note: Only logs URL (endpoint), size, and key names - no values.
        
        Args:
            url: Request URL (endpoint only, no query params with data)
            request_size: Request body size in bytes
            timeout: Configured timeout in seconds
            input_keys: List of input field names (not values)
        """
        self._request_sent_time = datetime.utcnow()
        
        self.metrics.request_size_bytes = request_size
        self.safe_attrs.http_request_size = request_size
        self.safe_attrs.input_keys = ",".join(input_keys[:20])  # Limit key count
        self.safe_attrs.input_key_count = len(input_keys)
        
        if self._span and self._span.is_recording():
            self._span.add_event(
                "agent.request.sent",
                attributes={
                    "http.request.body.size": request_size,
                    "phtn.timeout_seconds": timeout,
                    "phtn.input.key_count": len(input_keys),
                    "timestamp": self._request_sent_time.isoformat()
                }
            )
    
    def record_response(
        self,
        response: Dict[str, Any],
        http_status_code: int,
        response_size: int
    ):
        """
        Record response from sub-agent.
        
        GDPR Note: Only extracts metadata, never logs response content.
        
        Args:
            response: JSON-RPC response dictionary
            http_status_code: HTTP status code
            response_size: Response body size in bytes
        """
        response_time = datetime.utcnow()
        
        # Calculate network latency
        if self._request_sent_time:
            self.metrics.network_latency_ms = (
                response_time - self._request_sent_time
            ).total_seconds() * 1000
            self.safe_attrs.network_latency_ms = self.metrics.network_latency_ms
        
        # Record HTTP metrics
        self.metrics.http_status_code = http_status_code
        self.metrics.response_size_bytes = response_size
        self.safe_attrs.http_status_code = http_status_code
        self.safe_attrs.http_response_size = response_size
        
        # Extract output structure (keys only)
        result = response.get("result", {})
        output = result.get("output", {})
        if isinstance(output, dict):
            output_keys = list(output.keys())
            self.safe_attrs.output_keys = ",".join(output_keys[:20])
            self.safe_attrs.output_key_count = len(output_keys)
        
        # Extract GenAI metadata if enabled
        if self.enable_genai_extraction:
            genai = self.metadata_extractor.extract_genai_metadata(response)
            self.metrics.genai = genai
            
            # Update span attributes with GenAI info
            if genai.system:
                self.safe_attrs.genai_system = genai.system
            if genai.response_model:
                self.safe_attrs.genai_model = genai.response_model
            if genai.prompt_tokens is not None:
                self.safe_attrs.genai_prompt_tokens = genai.prompt_tokens
            if genai.completion_tokens is not None:
                self.safe_attrs.genai_completion_tokens = genai.completion_tokens
            if genai.total_tokens is not None:
                self.safe_attrs.genai_total_tokens = genai.total_tokens
            if genai.estimated_cost_usd is not None:
                self.safe_attrs.genai_cost_usd = genai.estimated_cost_usd
        
        # Add span event
        if self._span and self._span.is_recording():
            event_attrs = {
                "http.response.status_code": http_status_code,
                "http.response.body.size": response_size,
                "phtn.output.key_count": self.safe_attrs.output_key_count,
                "timestamp": response_time.isoformat()
            }
            
            # Add GenAI info to event if available
            if self.safe_attrs.genai_model:
                event_attrs["gen_ai.response.model"] = self.safe_attrs.genai_model
            if self.safe_attrs.genai_total_tokens:
                event_attrs["gen_ai.usage.total_tokens"] = self.safe_attrs.genai_total_tokens
            
            self._span.add_event("agent.response.received", attributes=event_attrs)
        
        # Check for JSON-RPC error
        if "error" in response:
            error = response["error"]
            self.metrics.jsonrpc_error_code = error.get("code")
            self.safe_attrs.error_category = ErrorCategory.INTERNAL_ERROR.value
            self.metrics.status = AgentInvocationStatus.FAILED
            self.safe_attrs.status = AgentInvocationStatus.FAILED.value
        else:
            self.metrics.status = AgentInvocationStatus.SUCCESS
            self.safe_attrs.status = AgentInvocationStatus.SUCCESS.value
    
    def record_retry(self, attempt: int, reason: str, wait_time_ms: float):
        """
        Record a retry attempt.
        
        Args:
            attempt: Retry attempt number
            reason: Reason for retry (exception type name, not message)
            wait_time_ms: Time waiting before retry
        """
        self.metrics.total_retry_count = attempt - 1
        self.metrics.retry_wait_time_ms += wait_time_ms
        self.safe_attrs.retry_count = attempt - 1
        
        if self._span and self._span.is_recording():
            self._span.add_event(
                "agent.retry.attempt",
                attributes={
                    "phtn.retry.attempt": attempt,
                    "phtn.retry.reason": reason,  # Exception type only
                    "phtn.retry.wait_time_ms": wait_time_ms,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
    
    def record_error(self, error: Exception):
        """
        Record an error during invocation.
        
        GDPR Note: Only logs error type and category, never the error message
        which might contain PII.
        
        Args:
            error: The exception that occurred
        """
        error_type = type(error).__name__
        
        # Categorize error
        category = self._categorize_error(error)
        
        self.metrics.error_type = error_type
        self.metrics.error_category = category
        self.metrics.error_retryable = self._is_retryable(error)
        self.metrics.complete(AgentInvocationStatus.FAILED)
        
        self.safe_attrs.error_type = error_type
        self.safe_attrs.error_category = category.value
        self.safe_attrs.error_retryable = self.metrics.error_retryable
        self.safe_attrs.status = AgentInvocationStatus.FAILED.value
        
        if self._span and self._span.is_recording():
            self._span.add_event(
                "agent.error.occurred",
                attributes={
                    "phtn.error.type": error_type,
                    "phtn.error.category": category.value,
                    "phtn.error.retryable": self.metrics.error_retryable,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
    
    def record_timeout_warning(self, elapsed_pct: float, timeout_seconds: float):
        """
        Record a timeout warning when approaching timeout threshold.
        
        Args:
            elapsed_pct: Percentage of timeout elapsed (0-1)
            timeout_seconds: Configured timeout in seconds
        """
        if self._span and self._span.is_recording():
            self._span.add_event(
                "agent.timeout.warning",
                attributes={
                    "phtn.timeout.elapsed_pct": round(elapsed_pct * 100, 1),
                    "phtn.timeout.seconds": timeout_seconds,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
    
    def record_circuit_breaker_event(self, state: str, failure_count: int):
        """
        Record circuit breaker state change.
        
        Args:
            state: Circuit breaker state (open, half-open, closed)
            failure_count: Number of consecutive failures
        """
        if self._span and self._span.is_recording():
            self._span.add_event(
                f"agent.circuit_breaker.{state}",
                attributes={
                    "phtn.circuit_breaker.state": state,
                    "phtn.circuit_breaker.failure_count": failure_count,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )
    
    def _categorize_error(self, error: Exception) -> ErrorCategory:
        """Categorize an error for analysis."""
        error_type = type(error).__name__.lower()
        error_str = str(type(error)).lower()
        
        if "timeout" in error_type or "timeout" in error_str:
            return ErrorCategory.TIMEOUT
        elif "connect" in error_type or "connection" in error_str:
            return ErrorCategory.NETWORK
        elif "auth" in error_type or "401" in str(error):
            return ErrorCategory.AUTHENTICATION
        elif "permission" in error_type or "403" in str(error):
            return ErrorCategory.AUTHORIZATION
        elif "validation" in error_type:
            return ErrorCategory.VALIDATION
        elif "rate" in error_type or "429" in str(error):
            return ErrorCategory.RATE_LIMIT
        else:
            return ErrorCategory.UNKNOWN
    
    def _is_retryable(self, error: Exception) -> bool:
        """Determine if an error is retryable."""
        category = self._categorize_error(error)
        return category in [
            ErrorCategory.NETWORK,
            ErrorCategory.TIMEOUT,
            ErrorCategory.RATE_LIMIT,
        ]
    
    def _finalize(self):
        """Finalize metrics and span attributes."""
        self.metrics.complete(AgentInvocationStatus(self.safe_attrs.status))
        self.safe_attrs.duration_ms = self.metrics.duration_ms
        
        if self._span and self._span.is_recording():
            # Update span with final attributes
            final_attrs = self.safe_attrs.to_otel_attributes()
            for key, value in final_attrs.items():
                if value is not None:
                    self._span.set_attribute(key, value)
            
            # Add completion event
            self._span.add_event(
                "agent.invocation.complete",
                attributes={
                    "phtn.agent.status": self.safe_attrs.status,
                    "phtn.agent.duration_ms": self.metrics.duration_ms,
                    "timestamp": datetime.utcnow().isoformat()
                }
            )


# Convenience functions for easy integration
def get_agent_observability_collector() -> AgentObservabilityCollector:
    """Get or create a global observability collector instance."""
    global _collector
    if "_collector" not in globals() or _collector is None:
        _collector = AgentObservabilityCollector()
    return _collector


def create_safe_input_summary(input_data: Dict[str, Any]) -> Dict[str, str]:
    """
    Create a GDPR-safe summary of input data for logging.
    
    Returns structure only, no values.
    """
    return safe_keys_only(input_data)

