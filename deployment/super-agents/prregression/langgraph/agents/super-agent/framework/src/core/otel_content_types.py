"""
OpenTelemetry Content Type Span Attributes for PHTN.AI Super-Agent Framework

This module provides OTEL span attributes and metrics specifically for content types,
artifacts, and streaming responses as defined in PHTNAI_ORCHESTRATION_SCHEMA_v4.json.

Features:
- Content type span attributes (gen_ai.content_type, gen_ai.mime_type)
- Artifact tracking (count, types, sizes)
- Streaming response metrics
- Content envelope metadata
- GDPR-safe attribute helpers

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import logging
import time
from typing import Dict, Any, Optional, List, Union
from contextlib import contextmanager
from enum import Enum

from opentelemetry import trace, metrics
from opentelemetry.trace import Status, StatusCode, Span

logger = logging.getLogger(__name__)


# =============================================================================
# Content Type Categories (from PHTNAI_ORCHESTRATION_SCHEMA_v4.json)
# =============================================================================

class ContentTypeCategory(str, Enum):
    """Content type categories for OTEL attributes."""
    PRIMITIVE = "PRIMITIVE"
    STRUCTURED = "STRUCTURED"
    RICH_CONTENT = "RICH_CONTENT"
    BINARY = "BINARY"
    STREAMING = "STREAMING"
    REFERENCE = "REFERENCE"
    SPECIAL = "SPECIAL"


# Map content types to categories
CONTENT_TYPE_CATEGORIES = {
    # Primitive (5 types)
    "STRING": ContentTypeCategory.PRIMITIVE,
    "NUMBER": ContentTypeCategory.PRIMITIVE,
    "BOOLEAN": ContentTypeCategory.PRIMITIVE,
    "NULL": ContentTypeCategory.PRIMITIVE,
    "DATETIME": ContentTypeCategory.PRIMITIVE,
    
    # Structured (7 types)
    "JSON_OBJECT": ContentTypeCategory.STRUCTURED,
    "JSON_ARRAY": ContentTypeCategory.STRUCTURED,
    "TABLE": ContentTypeCategory.STRUCTURED,
    "KEY_VALUE": ContentTypeCategory.STRUCTURED,
    "TREE": ContentTypeCategory.STRUCTURED,
    "GRAPH": ContentTypeCategory.STRUCTURED,
    "SCHEMA": ContentTypeCategory.STRUCTURED,
    
    # Rich Content (6 types)
    "TEXT": ContentTypeCategory.RICH_CONTENT,
    "MARKDOWN": ContentTypeCategory.RICH_CONTENT,
    "HTML": ContentTypeCategory.RICH_CONTENT,
    "CODE": ContentTypeCategory.RICH_CONTENT,
    "TEMPLATE": ContentTypeCategory.RICH_CONTENT,
    "RICH_TEXT": ContentTypeCategory.RICH_CONTENT,
    
    # Binary (6 types)
    "IMAGE": ContentTypeCategory.BINARY,
    "AUDIO": ContentTypeCategory.BINARY,
    "VIDEO": ContentTypeCategory.BINARY,
    "PDF": ContentTypeCategory.BINARY,
    "DOCUMENT": ContentTypeCategory.BINARY,
    "BINARY": ContentTypeCategory.BINARY,
    
    # Streaming (3 types)
    "SSE_EVENT": ContentTypeCategory.STREAMING,
    "WEBSOCKET_MESSAGE": ContentTypeCategory.STREAMING,
    "CHUNK": ContentTypeCategory.STREAMING,
    
    # Reference (2 types)
    "URI": ContentTypeCategory.REFERENCE,
    "FILE_REFERENCE": ContentTypeCategory.REFERENCE,
    
    # Special (1 type)
    "HUMAN_INPUT_REQUEST": ContentTypeCategory.SPECIAL,
}


# =============================================================================
# Content Type OTEL Attributes
# =============================================================================

def create_content_type_attributes(
    content_type: Optional[str] = None,
    mime_type: Optional[str] = None,
    encoding: Optional[str] = None,
    content_size_bytes: Optional[int] = None,
    is_streaming: bool = False,
    stream_chunk_count: Optional[int] = None,
    stream_total_bytes: Optional[int] = None
) -> Dict[str, Any]:
    """
    Create OTEL span attributes for content type information.
    
    Based on OpenTelemetry GenAI Semantic Conventions extended for
    multi-agent content types.
    
    Args:
        content_type: PHTN content type (e.g., "JSON_OBJECT", "IMAGE", "MARKDOWN")
        mime_type: MIME type (e.g., "application/json", "image/png")
        encoding: Content encoding (e.g., "utf-8", "base64")
        content_size_bytes: Size of content in bytes
        is_streaming: Whether response is streamed
        stream_chunk_count: Number of stream chunks (if streaming)
        stream_total_bytes: Total bytes streamed (if streaming)
        
    Returns:
        Dictionary of OTEL span attributes
    """
    attrs = {}
    
    if content_type:
        attrs["gen_ai.content_type"] = content_type
        
        # Add category for easier filtering
        category = CONTENT_TYPE_CATEGORIES.get(content_type)
        if category:
            attrs["gen_ai.content_type.category"] = category.value
    
    if mime_type:
        attrs["gen_ai.mime_type"] = mime_type
    
    if encoding:
        attrs["gen_ai.content_encoding"] = encoding
    
    if content_size_bytes is not None:
        attrs["gen_ai.content_size_bytes"] = content_size_bytes
    
    # Streaming attributes
    attrs["gen_ai.streaming"] = is_streaming
    
    if is_streaming:
        if stream_chunk_count is not None:
            attrs["gen_ai.stream.chunk_count"] = stream_chunk_count
        if stream_total_bytes is not None:
            attrs["gen_ai.stream.total_bytes"] = stream_total_bytes
    
    return attrs


def create_artifact_attributes(
    artifact_count: int = 0,
    artifact_types: Optional[List[str]] = None,
    artifact_total_size_bytes: Optional[int] = None,
    artifact_names: Optional[List[str]] = None,
    artifact_storage_backend: Optional[str] = None
) -> Dict[str, Any]:
    """
    Create OTEL span attributes for artifact information.
    
    Args:
        artifact_count: Number of artifacts generated
        artifact_types: List of artifact content types (e.g., ["PDF", "IMAGE"])
        artifact_total_size_bytes: Total size of all artifacts
        artifact_names: List of artifact names (max 10 for attribute size)
        artifact_storage_backend: Storage backend used (LOCAL, S3, GCS, AZURE_BLOB)
        
    Returns:
        Dictionary of OTEL span attributes
    """
    attrs = {
        "gen_ai.artifact_count": artifact_count
    }
    
    if artifact_types:
        # Limit to 10 types for attribute size
        types_str = ",".join(artifact_types[:10])
        if len(artifact_types) > 10:
            types_str += f",... (+{len(artifact_types) - 10} more)"
        attrs["gen_ai.artifact_types"] = types_str
        
        # Count by category
        category_counts = {}
        for art_type in artifact_types:
            category = CONTENT_TYPE_CATEGORIES.get(art_type, ContentTypeCategory.BINARY)
            category_counts[category.value] = category_counts.get(category.value, 0) + 1
        
        for cat, count in category_counts.items():
            attrs[f"gen_ai.artifact_category.{cat.lower()}_count"] = count
    
    if artifact_total_size_bytes is not None:
        attrs["gen_ai.artifact_total_size_bytes"] = artifact_total_size_bytes
        
        # Human-readable size
        if artifact_total_size_bytes < 1024:
            size_human = f"{artifact_total_size_bytes}B"
        elif artifact_total_size_bytes < 1024 * 1024:
            size_human = f"{artifact_total_size_bytes / 1024:.1f}KB"
        elif artifact_total_size_bytes < 1024 * 1024 * 1024:
            size_human = f"{artifact_total_size_bytes / (1024 * 1024):.1f}MB"
        else:
            size_human = f"{artifact_total_size_bytes / (1024 * 1024 * 1024):.1f}GB"
        attrs["gen_ai.artifact_total_size_human"] = size_human
    
    if artifact_names:
        # Limit to 10 names for attribute size
        names_str = ",".join(artifact_names[:10])
        if len(artifact_names) > 10:
            names_str += f",... (+{len(artifact_names) - 10} more)"
        attrs["gen_ai.artifact_names"] = names_str
    
    if artifact_storage_backend:
        attrs["gen_ai.artifact_storage_backend"] = artifact_storage_backend
    
    return attrs


def create_multimodal_input_attributes(
    is_multimodal: bool = False,
    part_count: int = 0,
    content_types: Optional[List[str]] = None,
    primary_type: Optional[str] = None,
    total_size_bytes: Optional[int] = None,
    has_images: bool = False,
    has_audio: bool = False,
    has_video: bool = False,
    has_text: bool = False,
    image_count: int = 0,
    audio_count: int = 0,
    video_count: int = 0,
    text_count: int = 0
) -> Dict[str, Any]:
    """
    Create OTEL span attributes for multimodal input information.
    
    Args:
        is_multimodal: Whether input is multimodal
        part_count: Number of parts in multimodal input
        content_types: List of content types in the input
        primary_type: Primary content type
        total_size_bytes: Total size of all parts
        has_images: Whether input contains images
        has_audio: Whether input contains audio
        has_video: Whether input contains video
        has_text: Whether input contains text
        image_count: Number of image parts
        audio_count: Number of audio parts
        video_count: Number of video parts
        text_count: Number of text parts
        
    Returns:
        Dictionary of OTEL span attributes
    """
    attrs = {
        "gen_ai.input.multimodal": is_multimodal
    }
    
    if is_multimodal:
        attrs["gen_ai.input.multimodal.part_count"] = part_count
        
        if content_types:
            attrs["gen_ai.input.multimodal.content_types"] = ",".join(content_types[:10])
        
        if primary_type:
            attrs["gen_ai.input.multimodal.primary_type"] = primary_type
        
        if total_size_bytes is not None:
            attrs["gen_ai.input.multimodal.total_size_bytes"] = total_size_bytes
            
            # Human-readable size
            if total_size_bytes < 1024:
                size_human = f"{total_size_bytes}B"
            elif total_size_bytes < 1024 * 1024:
                size_human = f"{total_size_bytes / 1024:.1f}KB"
            else:
                size_human = f"{total_size_bytes / (1024 * 1024):.1f}MB"
            attrs["gen_ai.input.multimodal.total_size_human"] = size_human
        
        # Modality flags
        attrs["gen_ai.input.multimodal.has_images"] = has_images
        attrs["gen_ai.input.multimodal.has_audio"] = has_audio
        attrs["gen_ai.input.multimodal.has_video"] = has_video
        attrs["gen_ai.input.multimodal.has_text"] = has_text
        
        # Modality counts
        if image_count > 0:
            attrs["gen_ai.input.multimodal.image_count"] = image_count
        if audio_count > 0:
            attrs["gen_ai.input.multimodal.audio_count"] = audio_count
        if video_count > 0:
            attrs["gen_ai.input.multimodal.video_count"] = video_count
        if text_count > 0:
            attrs["gen_ai.input.multimodal.text_count"] = text_count
    
    return attrs


def create_delta_update_attributes(
    is_delta: bool = False,
    delta_format: Optional[str] = None,
    operation_count: int = 0,
    sequence: int = 0,
    base_version: Optional[str] = None,
    target_version: Optional[str] = None,
    is_text_delta: bool = False,
    text_delta_length: int = 0
) -> Dict[str, Any]:
    """
    Create OTEL span attributes for delta/incremental updates.
    
    Args:
        is_delta: Whether this is a delta update
        delta_format: Format (JSON_PATCH, JSON_MERGE_PATCH, TEXT_DIFF)
        operation_count: Number of operations (for JSON Patch)
        sequence: Sequence number
        base_version: Base version this delta applies to
        target_version: Target version after applying
        is_text_delta: Whether this is a text delta
        text_delta_length: Length of text delta
        
    Returns:
        Dictionary of OTEL span attributes
    """
    attrs = {
        "gen_ai.delta.is_delta": is_delta
    }
    
    if is_delta:
        if delta_format:
            attrs["gen_ai.delta.format"] = delta_format
        
        attrs["gen_ai.delta.sequence"] = sequence
        
        if operation_count > 0:
            attrs["gen_ai.delta.operation_count"] = operation_count
        
        if base_version:
            attrs["gen_ai.delta.base_version"] = base_version
        if target_version:
            attrs["gen_ai.delta.target_version"] = target_version
        
        if is_text_delta:
            attrs["gen_ai.delta.is_text_delta"] = True
            attrs["gen_ai.delta.text_length"] = text_delta_length
    
    return attrs


def add_delta_event(
    span,
    delta_format: str,
    sequence: int,
    operation_count: int = 0,
    applied_successfully: bool = True,
    error_message: Optional[str] = None
):
    """
    Add a delta update event to the current span.
    
    Args:
        span: OTEL span
        delta_format: Delta format
        sequence: Sequence number
        operation_count: Number of operations
        applied_successfully: Whether delta was applied successfully
        error_message: Error message if failed
    """
    if span and span.is_recording():
        attrs = {
            "delta.format": delta_format,
            "delta.sequence": sequence,
            "delta.operation_count": operation_count,
            "delta.applied_successfully": applied_successfully
        }
        
        if error_message:
            attrs["delta.error"] = error_message
        
        span.add_event("delta.applied", attributes=attrs)


def create_input_output_schema_attributes(
    input_content_type: Optional[str] = None,
    input_mime_type: Optional[str] = None,
    output_content_type: Optional[str] = None,
    output_mime_type: Optional[str] = None,
    has_input_schema: bool = False,
    has_output_schema: bool = False,
    input_multimodal: bool = False,
    output_artifacts_enabled: bool = False,
    output_streaming_enabled: bool = False
) -> Dict[str, Any]:
    """
    Create OTEL span attributes for agent input/output schema information.
    
    Args:
        input_content_type: Expected input content type
        input_mime_type: Expected input MIME type
        output_content_type: Expected output content type
        output_mime_type: Expected output MIME type
        has_input_schema: Whether agent has input JSON schema
        has_output_schema: Whether agent has output JSON schema
        input_multimodal: Whether agent accepts multimodal input
        output_artifacts_enabled: Whether agent can produce artifacts
        output_streaming_enabled: Whether agent supports streaming output
        
    Returns:
        Dictionary of OTEL span attributes
    """
    attrs = {}
    
    # Input schema attributes
    if input_content_type:
        attrs["gen_ai.input.content_type"] = input_content_type
    if input_mime_type:
        attrs["gen_ai.input.mime_type"] = input_mime_type
    attrs["gen_ai.input.has_schema"] = has_input_schema
    attrs["gen_ai.input.multimodal"] = input_multimodal
    
    # Output schema attributes
    if output_content_type:
        attrs["gen_ai.output.content_type"] = output_content_type
    if output_mime_type:
        attrs["gen_ai.output.mime_type"] = output_mime_type
    attrs["gen_ai.output.has_schema"] = has_output_schema
    attrs["gen_ai.output.artifacts_enabled"] = output_artifacts_enabled
    attrs["gen_ai.output.streaming_enabled"] = output_streaming_enabled
    
    return attrs


def create_content_envelope_attributes(
    envelope_content_type: Optional[str] = None,
    envelope_mime_type: Optional[str] = None,
    envelope_encoding: Optional[str] = None,
    has_uri: bool = False,
    has_inline_data: bool = False,
    has_schema_ref: bool = False
) -> Dict[str, Any]:
    """
    Create OTEL span attributes for content envelope metadata.
    
    Args:
        envelope_content_type: Content type in envelope
        envelope_mime_type: MIME type in envelope
        envelope_encoding: Encoding in envelope
        has_uri: Whether envelope contains URI reference
        has_inline_data: Whether envelope contains inline data
        has_schema_ref: Whether envelope references a schema
        
    Returns:
        Dictionary of OTEL span attributes
    """
    attrs = {}
    
    if envelope_content_type:
        attrs["gen_ai.envelope.content_type"] = envelope_content_type
    if envelope_mime_type:
        attrs["gen_ai.envelope.mime_type"] = envelope_mime_type
    if envelope_encoding:
        attrs["gen_ai.envelope.encoding"] = envelope_encoding
    
    attrs["gen_ai.envelope.has_uri"] = has_uri
    attrs["gen_ai.envelope.has_inline_data"] = has_inline_data
    attrs["gen_ai.envelope.has_schema_ref"] = has_schema_ref
    
    return attrs


# =============================================================================
# Span Event Helpers
# =============================================================================

def add_content_type_event(
    span: Span,
    event_name: str,
    content_type: Optional[str] = None,
    mime_type: Optional[str] = None,
    size_bytes: Optional[int] = None,
    additional_attrs: Optional[Dict[str, Any]] = None
):
    """
    Add a content type event to a span.
    
    Args:
        span: The span to add the event to
        event_name: Name of the event (e.g., "content.received", "artifact.uploaded")
        content_type: Content type
        mime_type: MIME type
        size_bytes: Size in bytes
        additional_attrs: Additional event attributes
    """
    if not span.is_recording():
        return
    
    attrs = {}
    if content_type:
        attrs["content_type"] = content_type
    if mime_type:
        attrs["mime_type"] = mime_type
    if size_bytes is not None:
        attrs["size_bytes"] = size_bytes
    
    if additional_attrs:
        attrs.update(additional_attrs)
    
    span.add_event(event_name, attrs)


def add_artifact_event(
    span: Span,
    artifact_name: str,
    artifact_type: str,
    artifact_size_bytes: int,
    artifact_uri: Optional[str] = None,
    storage_backend: Optional[str] = None
):
    """
    Add an artifact upload/creation event to a span.
    
    Args:
        span: The span to add the event to
        artifact_name: Name of the artifact
        artifact_type: Content type of the artifact
        artifact_size_bytes: Size in bytes
        artifact_uri: URI where artifact is stored
        storage_backend: Storage backend used
    """
    if not span.is_recording():
        return
    
    attrs = {
        "artifact.name": artifact_name,
        "artifact.type": artifact_type,
        "artifact.size_bytes": artifact_size_bytes
    }
    
    if artifact_uri:
        # Only include URI scheme for GDPR safety (no full path)
        if "://" in artifact_uri:
            scheme = artifact_uri.split("://")[0]
            attrs["artifact.uri_scheme"] = scheme
    
    if storage_backend:
        attrs["artifact.storage_backend"] = storage_backend
    
    span.add_event("artifact.created", attrs)


def add_stream_chunk_event(
    span: Span,
    chunk_index: int,
    chunk_size_bytes: int,
    chunk_type: Optional[str] = None,
    is_final: bool = False
):
    """
    Add a streaming chunk event to a span.
    
    Args:
        span: The span to add the event to
        chunk_index: Index of the chunk (0-based)
        chunk_size_bytes: Size of the chunk in bytes
        chunk_type: Type of chunk content
        is_final: Whether this is the final chunk
    """
    if not span.is_recording():
        return
    
    attrs = {
        "chunk.index": chunk_index,
        "chunk.size_bytes": chunk_size_bytes,
        "chunk.is_final": is_final
    }
    
    if chunk_type:
        attrs["chunk.type"] = chunk_type
    
    span.add_event("stream.chunk", attrs)


# =============================================================================
# Content Type Metrics
# =============================================================================

class ContentTypeMetrics:
    """
    OTEL metrics for content type tracking.
    
    Provides counters and histograms for:
    - Content type distribution
    - Artifact counts and sizes
    - Streaming statistics
    """
    
    def __init__(self, meter):
        """
        Initialize content type metrics.
        
        Args:
            meter: OTEL meter instance
        """
        self.meter = meter
        self._create_metrics()
    
    def _create_metrics(self):
        """Create content type metrics."""
        # Content type counters
        self.content_type_counter = self.meter.create_counter(
            name="phtn.content_type.count",
            description="Count of content types processed",
            unit="1"
        )
        
        # Artifact metrics
        self.artifact_counter = self.meter.create_counter(
            name="phtn.artifact.count",
            description="Count of artifacts created",
            unit="1"
        )
        
        self.artifact_size_histogram = self.meter.create_histogram(
            name="phtn.artifact.size",
            description="Size of artifacts in bytes",
            unit="By"
        )
        
        # Streaming metrics
        self.stream_chunk_counter = self.meter.create_counter(
            name="phtn.stream.chunk_count",
            description="Count of stream chunks sent",
            unit="1"
        )
        
        self.stream_bytes_counter = self.meter.create_counter(
            name="phtn.stream.bytes_total",
            description="Total bytes streamed",
            unit="By"
        )
        
        self.stream_duration_histogram = self.meter.create_histogram(
            name="phtn.stream.duration",
            description="Duration of streaming responses",
            unit="s"
        )
        
        # Validation metrics
        self.validation_counter = self.meter.create_counter(
            name="phtn.content_type.validation.count",
            description="Count of content type validations",
            unit="1"
        )
        
        self.validation_mismatch_counter = self.meter.create_counter(
            name="phtn.content_type.validation.mismatch_count",
            description="Count of content type mismatches",
            unit="1"
        )
        
        self.validation_warning_counter = self.meter.create_counter(
            name="phtn.content_type.validation.warning_count",
            description="Count of content type validation warnings",
            unit="1"
        )
        
        self.validation_duration_histogram = self.meter.create_histogram(
            name="phtn.content_type.validation.duration",
            description="Duration of content type validation",
            unit="ms"
        )
        
        # Multimodal metrics
        self.multimodal_input_counter = self.meter.create_counter(
            name="phtn.multimodal.input_count",
            description="Count of multimodal inputs processed",
            unit="1"
        )
        
        self.multimodal_part_counter = self.meter.create_counter(
            name="phtn.multimodal.part_count",
            description="Count of multimodal parts processed",
            unit="1"
        )
        
        self.multimodal_size_histogram = self.meter.create_histogram(
            name="phtn.multimodal.input_size",
            description="Size of multimodal inputs in bytes",
            unit="By"
        )
        
        # Cost tracking metrics
        self.cost_counter = self.meter.create_counter(
            name="phtn.cost.total_usd",
            description="Total cost in USD",
            unit="1"  # Using "1" as OTEL doesn't have currency unit
        )
        
        self.cost_by_content_type_counter = self.meter.create_counter(
            name="phtn.cost.by_content_type_usd",
            description="Cost by content type in USD",
            unit="1"
        )
        
        self.cost_by_agent_counter = self.meter.create_counter(
            name="phtn.cost.by_agent_usd",
            description="Cost by agent in USD",
            unit="1"
        )
        
        self.cost_histogram = self.meter.create_histogram(
            name="phtn.cost.per_call_usd",
            description="Cost per agent call in USD",
            unit="1"
        )
        
        self.token_counter = self.meter.create_counter(
            name="phtn.cost.tokens_total",
            description="Total tokens processed",
            unit="1"
        )
        
        self.image_cost_counter = self.meter.create_counter(
            name="phtn.cost.images_processed",
            description="Number of images processed",
            unit="1"
        )
        
        # Delta/Incremental update metrics
        self.delta_counter = self.meter.create_counter(
            name="phtn.delta.count",
            description="Count of delta updates processed",
            unit="1"
        )
        
        self.delta_operation_counter = self.meter.create_counter(
            name="phtn.delta.operation_count",
            description="Count of delta operations",
            unit="1"
        )
        
        self.delta_error_counter = self.meter.create_counter(
            name="phtn.delta.error_count",
            description="Count of delta application errors",
            unit="1"
        )
    
    def record_content_type(
        self,
        content_type: str,
        agent_name: str,
        direction: str = "output"  # "input" or "output"
    ):
        """
        Record a content type occurrence.
        
        Args:
            content_type: The content type
            agent_name: Name of the agent
            direction: Whether this is input or output
        """
        category = CONTENT_TYPE_CATEGORIES.get(content_type, ContentTypeCategory.STRUCTURED)
        
        self.content_type_counter.add(
            1,
            attributes={
                "content_type": content_type,
                "content_type_category": category.value,
                "agent_name": agent_name,
                "direction": direction
            }
        )
    
    def record_artifact(
        self,
        artifact_type: str,
        artifact_size_bytes: int,
        agent_name: str,
        storage_backend: str = "LOCAL"
    ):
        """
        Record an artifact creation.
        
        Args:
            artifact_type: Type of artifact
            artifact_size_bytes: Size in bytes
            agent_name: Name of the agent
            storage_backend: Storage backend used
        """
        category = CONTENT_TYPE_CATEGORIES.get(artifact_type, ContentTypeCategory.BINARY)
        
        self.artifact_counter.add(
            1,
            attributes={
                "artifact_type": artifact_type,
                "artifact_category": category.value,
                "agent_name": agent_name,
                "storage_backend": storage_backend
            }
        )
        
        self.artifact_size_histogram.record(
            artifact_size_bytes,
            attributes={
                "artifact_type": artifact_type,
                "agent_name": agent_name
            }
        )
    
    def record_stream_chunk(
        self,
        chunk_size_bytes: int,
        agent_name: str,
        chunk_type: Optional[str] = None
    ):
        """
        Record a stream chunk.
        
        Args:
            chunk_size_bytes: Size of the chunk
            agent_name: Name of the agent
            chunk_type: Type of chunk content
        """
        attrs = {
            "agent_name": agent_name
        }
        if chunk_type:
            attrs["chunk_type"] = chunk_type
        
        self.stream_chunk_counter.add(1, attributes=attrs)
        self.stream_bytes_counter.add(chunk_size_bytes, attributes=attrs)
    
    def record_validation(
        self,
        agent_name: str,
        valid: bool,
        has_warnings: bool = False,
        expected_type: Optional[str] = None,
        actual_type: Optional[str] = None,
        validation_time_ms: float = 0.0
    ):
        """
        Record a content type validation result.
        
        Args:
            agent_name: Name of the agent
            valid: Whether validation passed
            has_warnings: Whether there were warnings
            expected_type: Expected content type
            actual_type: Actual content type
            validation_time_ms: Time taken for validation in milliseconds
        """
        # Record validation count
        self.validation_counter.add(
            1,
            attributes={
                "agent_name": agent_name,
                "valid": str(valid),
                "has_warnings": str(has_warnings)
            }
        )
        
        # Record mismatch if types differ
        if expected_type and actual_type and expected_type != actual_type:
            self.validation_mismatch_counter.add(
                1,
                attributes={
                    "agent_name": agent_name,
                    "expected_type": expected_type,
                    "actual_type": actual_type
                }
            )
        
        # Record warnings
        if has_warnings:
            self.validation_warning_counter.add(
                1,
                attributes={
                    "agent_name": agent_name,
                    "expected_type": expected_type or "unknown",
                    "actual_type": actual_type or "unknown"
                }
            )
        
        # Record validation duration
        if validation_time_ms > 0:
            self.validation_duration_histogram.record(
                validation_time_ms,
                attributes={
                    "agent_name": agent_name
                }
            )
    
    def record_multimodal_input(
        self,
        agent_name: str,
        part_count: int,
        content_types: List[str],
        total_size_bytes: int,
        has_images: bool = False,
        has_audio: bool = False,
        has_video: bool = False
    ):
        """
        Record a multimodal input.
        
        Args:
            agent_name: Name of the agent
            part_count: Number of parts in the input
            content_types: List of content types
            total_size_bytes: Total size of all parts
            has_images: Whether input contains images
            has_audio: Whether input contains audio
            has_video: Whether input contains video
        """
        # Record multimodal input count
        modalities = []
        if has_images:
            modalities.append("image")
        if has_audio:
            modalities.append("audio")
        if has_video:
            modalities.append("video")
        
        self.multimodal_input_counter.add(
            1,
            attributes={
                "agent_name": agent_name,
                "part_count": str(part_count),
                "modalities": ",".join(modalities) if modalities else "text_only"
            }
        )
        
        # Record part count by type
        for content_type in content_types:
            self.multimodal_part_counter.add(
                1,
                attributes={
                    "agent_name": agent_name,
                    "content_type": content_type
                }
            )
        
        # Record size
        if total_size_bytes > 0:
            self.multimodal_size_histogram.record(
                total_size_bytes,
                attributes={
                    "agent_name": agent_name,
                    "has_images": str(has_images),
                    "has_audio": str(has_audio),
                    "has_video": str(has_video)
                }
            )
    
    def record_delta(
        self,
        agent_name: str,
        delta_format: str,
        operation_count: int = 0,
        sequence: int = 0,
        applied_successfully: bool = True,
        is_text_delta: bool = False
    ):
        """
        Record delta/incremental update metrics.
        
        Args:
            agent_name: Name of the agent
            delta_format: Delta format (JSON_PATCH, JSON_MERGE_PATCH, TEXT_DIFF)
            operation_count: Number of operations in the delta
            sequence: Sequence number
            applied_successfully: Whether delta was applied successfully
            is_text_delta: Whether this is a text delta
        """
        # Record delta count
        self.delta_counter.add(
            1,
            attributes={
                "agent_name": agent_name,
                "delta_format": delta_format,
                "is_text_delta": str(is_text_delta),
                "success": str(applied_successfully)
            }
        )
        
        # Record operation count
        if operation_count > 0:
            self.delta_operation_counter.add(
                operation_count,
                attributes={
                    "agent_name": agent_name,
                    "delta_format": delta_format
                }
            )
        
        # Record errors
        if not applied_successfully:
            self.delta_error_counter.add(
                1,
                attributes={
                    "agent_name": agent_name,
                    "delta_format": delta_format
                }
            )
    
    def record_cost(
        self,
        agent_name: str,
        content_type: str,
        total_cost_usd: float,
        input_cost_usd: float = 0.0,
        output_cost_usd: float = 0.0,
        processing_cost_usd: float = 0.0,
        storage_cost_usd: float = 0.0,
        tokens_input: int = 0,
        tokens_output: int = 0,
        image_count: int = 0,
        model: str = None,
        pricing_model: str = None
    ):
        """
        Record cost metrics for content processing.
        
        Args:
            agent_name: Name of the agent
            content_type: Content type being processed
            total_cost_usd: Total cost in USD
            input_cost_usd: Input processing cost
            output_cost_usd: Output processing cost
            processing_cost_usd: Additional processing cost (images, audio, etc.)
            storage_cost_usd: Storage cost for artifacts
            tokens_input: Number of input tokens
            tokens_output: Number of output tokens
            image_count: Number of images processed
            model: Model name used
            pricing_model: Pricing model type
        """
        # Record total cost
        self.cost_counter.add(
            total_cost_usd,
            attributes={
                "agent_name": agent_name,
                "model": model or "unknown"
            }
        )
        
        # Record cost by content type
        self.cost_by_content_type_counter.add(
            total_cost_usd,
            attributes={
                "content_type": content_type,
                "pricing_model": pricing_model or "unknown"
            }
        )
        
        # Record cost by agent
        self.cost_by_agent_counter.add(
            total_cost_usd,
            attributes={
                "agent_name": agent_name,
                "content_type": content_type
            }
        )
        
        # Record cost histogram for distribution analysis
        if total_cost_usd > 0:
            self.cost_histogram.record(
                total_cost_usd,
                attributes={
                    "agent_name": agent_name,
                    "content_type": content_type,
                    "model": model or "unknown"
                }
            )
        
        # Record tokens
        if tokens_input > 0 or tokens_output > 0:
            self.token_counter.add(
                tokens_input + tokens_output,
                attributes={
                    "agent_name": agent_name,
                    "direction": "input" if tokens_input > tokens_output else "output",
                    "model": model or "unknown"
                }
            )
        
        # Record image count
        if image_count > 0:
            self.image_cost_counter.add(
                image_count,
                attributes={
                    "agent_name": agent_name,
                    "model": model or "unknown"
                }
            )
    
    def record_stream_complete(
        self,
        total_chunks: int,
        total_bytes: int,
        duration_seconds: float,
        agent_name: str
    ):
        """
        Record completion of a streaming response.
        
        Args:
            total_chunks: Total number of chunks
            total_bytes: Total bytes streamed
            duration_seconds: Duration of streaming
            agent_name: Name of the agent
        """
        self.stream_duration_histogram.record(
            duration_seconds,
            attributes={
                "agent_name": agent_name,
                "total_chunks": str(total_chunks),
                "total_bytes": str(total_bytes)
            }
        )


# =============================================================================
# Context Manager for Content Type Tracing
# =============================================================================

@contextmanager
def trace_content_processing(
    tracer,
    operation: str,
    content_type: Optional[str] = None,
    agent_name: Optional[str] = None,
    additional_attrs: Optional[Dict[str, Any]] = None
):
    """
    Context manager for tracing content type processing.
    
    Args:
        tracer: OTEL tracer instance
        operation: Operation name (e.g., "content.process", "artifact.upload")
        content_type: Content type being processed
        agent_name: Name of the agent
        additional_attrs: Additional span attributes
        
    Yields:
        Span object
    """
    attrs = {}
    
    if content_type:
        attrs.update(create_content_type_attributes(content_type=content_type))
    
    if agent_name:
        attrs["phtn.agent.name"] = agent_name
    
    if additional_attrs:
        attrs.update(additional_attrs)
    
    with tracer.start_as_current_span(operation, attributes=attrs) as span:
        start_time = time.time()
        
        try:
            yield span
            span.set_status(Status(StatusCode.OK))
        except Exception as e:
            span.set_status(Status(StatusCode.ERROR, str(e)))
            span.record_exception(e)
            raise
        finally:
            duration = time.time() - start_time
            span.set_attribute("duration_seconds", duration)


# =============================================================================
# Helper Functions for Workflow Builder Integration
# =============================================================================

def extract_content_type_from_output(
    agent_output: Dict[str, Any],
    agent_config: Any
) -> Dict[str, Any]:
    """
    Extract content type information from agent output for OTEL attributes.
    
    Args:
        agent_output: The agent's output dictionary
        agent_config: The agent configuration (SubAgentConfig)
        
    Returns:
        Dictionary of content type attributes for OTEL
    """
    attrs = {}
    
    # Check if output has content envelope structure
    if isinstance(agent_output, dict):
        # Check for explicit content type in output
        if "contentType" in agent_output:
            attrs.update(create_content_type_attributes(
                content_type=agent_output.get("contentType"),
                mime_type=agent_output.get("mimeType"),
                encoding=agent_output.get("encoding")
            ))
        
        # Check for artifacts
        artifacts = agent_output.get("artifacts", [])
        if artifacts:
            artifact_types = []
            artifact_names = []
            total_size = 0
            
            for artifact in artifacts:
                if isinstance(artifact, dict):
                    art_type = artifact.get("type") or artifact.get("contentType")
                    if art_type:
                        artifact_types.append(art_type)
                    art_name = artifact.get("name")
                    if art_name:
                        artifact_names.append(art_name)
                    art_size = artifact.get("size") or artifact.get("sizeBytes") or 0
                    total_size += art_size
            
            attrs.update(create_artifact_attributes(
                artifact_count=len(artifacts),
                artifact_types=artifact_types,
                artifact_total_size_bytes=total_size if total_size > 0 else None,
                artifact_names=artifact_names if artifact_names else None
            ))
        
        # Check for streaming indicator
        if agent_output.get("streaming") or agent_output.get("isStreaming"):
            attrs["gen_ai.streaming"] = True
            if "streamChunkCount" in agent_output:
                attrs["gen_ai.stream.chunk_count"] = agent_output["streamChunkCount"]
    
    # Get expected content type from agent config's output schema
    if agent_config:
        output_schema = getattr(agent_config, 'outputSchema', None)
        if output_schema:
            # Handle both dict and Pydantic model
            if hasattr(output_schema, 'contentType'):
                expected_type = output_schema.contentType
            elif isinstance(output_schema, dict):
                expected_type = output_schema.get('contentType')
            else:
                expected_type = None
            
            if expected_type:
                attrs["gen_ai.output.expected_content_type"] = expected_type
                
                # Check if actual matches expected
                actual_type = attrs.get("gen_ai.content_type")
                if actual_type and actual_type != expected_type:
                    attrs["gen_ai.output.content_type_mismatch"] = True
    
    return attrs


def extract_content_type_from_config(agent_config: Any) -> Dict[str, Any]:
    """
    Extract content type schema information from agent configuration.
    
    Args:
        agent_config: The agent configuration (SubAgentConfig)
        
    Returns:
        Dictionary of schema-based content type attributes
    """
    attrs = {}
    
    if not agent_config:
        return attrs
    
    # Input schema
    input_schema = getattr(agent_config, 'inputSchema', None)
    if input_schema:
        if hasattr(input_schema, 'contentType'):
            input_content_type = input_schema.contentType
            input_mime_type = getattr(input_schema, 'mimeType', None)
            input_multimodal = getattr(input_schema, 'multimodal', None)
        elif isinstance(input_schema, dict):
            input_content_type = input_schema.get('contentType')
            input_mime_type = input_schema.get('mimeType')
            input_multimodal = input_schema.get('multimodal')
        else:
            input_content_type = None
            input_mime_type = None
            input_multimodal = None
        
        if input_content_type:
            attrs["gen_ai.input.content_type"] = input_content_type
        if input_mime_type:
            attrs["gen_ai.input.mime_type"] = input_mime_type
        if input_multimodal:
            attrs["gen_ai.input.multimodal"] = True
    
    # Output schema
    output_schema = getattr(agent_config, 'outputSchema', None)
    if output_schema:
        if hasattr(output_schema, 'contentType'):
            output_content_type = output_schema.contentType
            output_mime_type = getattr(output_schema, 'mimeType', None)
            output_artifacts = getattr(output_schema, 'artifacts', None)
            output_streaming = getattr(output_schema, 'streaming', None)
        elif isinstance(output_schema, dict):
            output_content_type = output_schema.get('contentType')
            output_mime_type = output_schema.get('mimeType')
            output_artifacts = output_schema.get('artifacts')
            output_streaming = output_schema.get('streaming')
        else:
            output_content_type = None
            output_mime_type = None
            output_artifacts = None
            output_streaming = None
        
        if output_content_type:
            attrs["gen_ai.output.content_type"] = output_content_type
        if output_mime_type:
            attrs["gen_ai.output.mime_type"] = output_mime_type
        if output_artifacts:
            attrs["gen_ai.output.artifacts_enabled"] = True
            if isinstance(output_artifacts, list):
                attrs["gen_ai.output.artifact_types"] = ",".join(
                    a.get("contentType", "UNKNOWN") if isinstance(a, dict) else str(a)
                    for a in output_artifacts[:5]
                )
        if output_streaming:
            streaming_enabled = output_streaming.get("enabled", False) if isinstance(output_streaming, dict) else bool(output_streaming)
            attrs["gen_ai.output.streaming_enabled"] = streaming_enabled
    
    return attrs


# =============================================================================
# Global Metrics Instance
# =============================================================================

_content_type_metrics: Optional[ContentTypeMetrics] = None


def initialize_content_type_metrics(meter) -> ContentTypeMetrics:
    """
    Initialize global content type metrics.
    
    Args:
        meter: OTEL meter instance
        
    Returns:
        ContentTypeMetrics instance
    """
    global _content_type_metrics
    _content_type_metrics = ContentTypeMetrics(meter)
    logger.info("✅ Content type OTEL metrics initialized")
    return _content_type_metrics


def get_content_type_metrics() -> Optional[ContentTypeMetrics]:
    """
    Get the global content type metrics instance.
    
    Returns:
        ContentTypeMetrics instance, or None if not initialized
    """
    return _content_type_metrics


# =============================================================================
# Export
# =============================================================================

__all__ = [
    # Enums
    "ContentTypeCategory",
    "CONTENT_TYPE_CATEGORIES",
    
    # Attribute creators
    "create_content_type_attributes",
    "create_artifact_attributes",
    "create_input_output_schema_attributes",
    "create_content_envelope_attributes",
    "create_multimodal_input_attributes",
    "create_delta_update_attributes",
    
    # Event helpers
    "add_content_type_event",
    "add_artifact_event",
    "add_stream_chunk_event",
    "add_delta_event",
    
    # Metrics
    "ContentTypeMetrics",
    "initialize_content_type_metrics",
    "get_content_type_metrics",
    
    # Context manager
    "trace_content_processing",
    
    # Helper functions
    "extract_content_type_from_output",
    "extract_content_type_from_config",
]

