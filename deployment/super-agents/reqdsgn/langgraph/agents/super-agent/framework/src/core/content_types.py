"""
Content Type System for PHTN.AI Super-Agent Framework

Implements 30 content types across 7 categories as defined in PHTNAI_ORCHESTRATION_SCHEMA_v4.json:
- Primitive: TEXT, NUMBER, BOOLEAN, NULL
- Structured: JSON_OBJECT, JSON_ARRAY, TABLE, SCHEMA_INSTANCE
- Rich Content: MARKDOWN, HTML, IMAGE, AUDIO, VIDEO, PDF, CHART
- Binary: BINARY_BLOB, FILE_REFERENCE, ARTIFACT, ATTACHMENT
- Streaming: STREAM_CHUNK, SSE_EVENT, DELTA
- Reference: ENTITY_REFERENCE, AGENT_REFERENCE, RESOURCE_LOCATOR
- Special: TOOL_CALL, TOOL_RESULT, ERROR, METADATA, HUMAN_INPUT_REQUEST

This module provides:
1. ContentType enum with all 30 types
2. ContentEnvelope for wrapping content with metadata
3. Utilities for wrapping/unwrapping content
4. MIME type mapping
5. Encoding/decoding utilities

Backward Compatible: If no contentType is specified, defaults to JSON_OBJECT.

Author: PHTN.AI Framework Team
Version: 1.0.0
"""

import base64
import gzip
import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Union

logger = logging.getLogger(__name__)


# =============================================================================
# Content Type Enum - 30 Types across 7 Categories
# =============================================================================

class ContentType(str, Enum):
    """
    30 standardized content types for multi-agent I/O.
    
    Categories:
    - PRIMITIVE: Basic data types
    - STRUCTURED: Complex structured data
    - RICH_CONTENT: Formatted content (text, media)
    - BINARY: Binary/file data
    - STREAMING: Real-time streaming data
    - REFERENCE: Pointers/references to external resources
    - SPECIAL: Workflow-specific types
    """
    
    # =========================================================================
    # PRIMITIVE (4 types)
    # =========================================================================
    TEXT = "TEXT"                           # Plain text string
    NUMBER = "NUMBER"                       # Numeric value (int/float)
    BOOLEAN = "BOOLEAN"                     # True/False
    NULL = "NULL"                           # Null/None value
    
    # =========================================================================
    # STRUCTURED (4 types)
    # =========================================================================
    JSON_OBJECT = "JSON_OBJECT"             # JSON object/dict
    JSON_ARRAY = "JSON_ARRAY"               # JSON array/list
    TABLE = "TABLE"                         # Tabular data (rows/columns)
    SCHEMA_INSTANCE = "SCHEMA_INSTANCE"     # Instance conforming to JSON Schema
    
    # =========================================================================
    # RICH CONTENT (7 types)
    # =========================================================================
    MARKDOWN = "MARKDOWN"                   # Markdown formatted text
    HTML = "HTML"                           # HTML content
    IMAGE = "IMAGE"                         # Image (PNG, JPEG, GIF, WebP)
    AUDIO = "AUDIO"                         # Audio (MP3, WAV, etc.)
    VIDEO = "VIDEO"                         # Video (MP4, WebM, etc.)
    PDF = "PDF"                             # PDF document
    CHART = "CHART"                         # Chart/visualization data
    
    # =========================================================================
    # BINARY (4 types)
    # =========================================================================
    BINARY_BLOB = "BINARY_BLOB"             # Raw binary data
    FILE_REFERENCE = "FILE_REFERENCE"       # Reference to a file (URI)
    ARTIFACT = "ARTIFACT"                   # Named artifact with metadata
    ATTACHMENT = "ATTACHMENT"               # Email-style attachment
    
    # =========================================================================
    # STREAMING (3 types)
    # =========================================================================
    STREAM_CHUNK = "STREAM_CHUNK"           # Chunk of streaming data
    SSE_EVENT = "SSE_EVENT"                 # Server-Sent Event
    DELTA = "DELTA"                         # Incremental update/patch
    
    # =========================================================================
    # REFERENCE (3 types)
    # =========================================================================
    ENTITY_REFERENCE = "ENTITY_REFERENCE"   # Reference to business entity
    AGENT_REFERENCE = "AGENT_REFERENCE"     # Reference to another agent
    RESOURCE_LOCATOR = "RESOURCE_LOCATOR"   # URI/URL to external resource
    
    # =========================================================================
    # SPECIAL (5 types)
    # =========================================================================
    TOOL_CALL = "TOOL_CALL"                 # LLM tool/function call
    TOOL_RESULT = "TOOL_RESULT"             # Result from tool execution
    ERROR = "ERROR"                         # Error response
    METADATA = "METADATA"                   # Metadata/headers
    HUMAN_INPUT_REQUEST = "HUMAN_INPUT_REQUEST"  # HITL request


# =============================================================================
# Content Category Mapping
# =============================================================================

CONTENT_CATEGORIES = {
    "PRIMITIVE": [
        ContentType.TEXT, ContentType.NUMBER, ContentType.BOOLEAN, ContentType.NULL
    ],
    "STRUCTURED": [
        ContentType.JSON_OBJECT, ContentType.JSON_ARRAY, 
        ContentType.TABLE, ContentType.SCHEMA_INSTANCE
    ],
    "RICH_CONTENT": [
        ContentType.MARKDOWN, ContentType.HTML, ContentType.IMAGE,
        ContentType.AUDIO, ContentType.VIDEO, ContentType.PDF, ContentType.CHART
    ],
    "BINARY": [
        ContentType.BINARY_BLOB, ContentType.FILE_REFERENCE,
        ContentType.ARTIFACT, ContentType.ATTACHMENT
    ],
    "STREAMING": [
        ContentType.STREAM_CHUNK, ContentType.SSE_EVENT, ContentType.DELTA
    ],
    "REFERENCE": [
        ContentType.ENTITY_REFERENCE, ContentType.AGENT_REFERENCE,
        ContentType.RESOURCE_LOCATOR
    ],
    "SPECIAL": [
        ContentType.TOOL_CALL, ContentType.TOOL_RESULT, ContentType.ERROR,
        ContentType.METADATA, ContentType.HUMAN_INPUT_REQUEST
    ]
}


# =============================================================================
# Default MIME Type Mapping
# =============================================================================

DEFAULT_MIME_TYPES: Dict[ContentType, str] = {
    # Primitive
    ContentType.TEXT: "text/plain",
    ContentType.NUMBER: "application/json",
    ContentType.BOOLEAN: "application/json",
    ContentType.NULL: "application/json",
    
    # Structured
    ContentType.JSON_OBJECT: "application/json",
    ContentType.JSON_ARRAY: "application/json",
    ContentType.TABLE: "application/json",  # Can also be text/csv
    ContentType.SCHEMA_INSTANCE: "application/json",
    
    # Rich Content
    ContentType.MARKDOWN: "text/markdown",
    ContentType.HTML: "text/html",
    ContentType.IMAGE: "image/png",
    ContentType.AUDIO: "audio/mpeg",
    ContentType.VIDEO: "video/mp4",
    ContentType.PDF: "application/pdf",
    ContentType.CHART: "application/json",
    
    # Binary
    ContentType.BINARY_BLOB: "application/octet-stream",
    ContentType.FILE_REFERENCE: "application/x-uri",
    ContentType.ARTIFACT: "application/octet-stream",
    ContentType.ATTACHMENT: "application/octet-stream",
    
    # Streaming
    ContentType.STREAM_CHUNK: "application/octet-stream",
    ContentType.SSE_EVENT: "text/event-stream",
    ContentType.DELTA: "application/json",
    
    # Reference
    ContentType.ENTITY_REFERENCE: "application/json",
    ContentType.AGENT_REFERENCE: "application/json",
    ContentType.RESOURCE_LOCATOR: "application/x-uri",
    
    # Special
    ContentType.TOOL_CALL: "application/json",
    ContentType.TOOL_RESULT: "application/json",
    ContentType.ERROR: "application/json",
    ContentType.METADATA: "application/json",
    ContentType.HUMAN_INPUT_REQUEST: "application/json",
}


# =============================================================================
# Content Encoding Types
# =============================================================================

class ContentEncoding(str, Enum):
    """Supported content encodings."""
    UTF8 = "utf-8"
    UTF16 = "utf-16"
    ASCII = "ascii"
    BASE64 = "base64"
    GZIP = "gzip"
    GZIP_BASE64 = "gzip+base64"  # Compressed then base64 encoded


# =============================================================================
# Content Envelope - Standard Wrapper
# =============================================================================

@dataclass
class ContentEnvelope:
    """
    Standard envelope for wrapping agent content with type metadata.
    
    Used to:
    1. Identify content type without parsing
    2. Handle encoding/decoding transparently
    3. Support binary data via base64/URI
    4. Enable schema validation
    
    Example:
        ContentEnvelope(
            contentType=ContentType.IMAGE,
            mimeType="image/png",
            encoding=ContentEncoding.BASE64,
            data="iVBORw0KGgo...",  # base64 encoded image
            schema=None
        )
    """
    contentType: ContentType = ContentType.JSON_OBJECT
    mimeType: str = "application/json"
    encoding: str = "utf-8"
    data: Any = None               # The actual content (or base64 for binary)
    uri: Optional[str] = None      # URI reference if content is stored externally
    schema: Optional[Dict] = None  # JSON Schema for validation
    size: Optional[int] = None     # Size in bytes (if known)
    checksum: Optional[str] = None # SHA256 checksum (for integrity)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        result = {
            "contentType": self.contentType.value if isinstance(self.contentType, ContentType) else self.contentType,
            "mimeType": self.mimeType,
            "encoding": self.encoding,
        }
        
        if self.data is not None:
            result["data"] = self.data
        if self.uri:
            result["uri"] = self.uri
        if self.schema:
            result["schema"] = self.schema
        if self.size:
            result["size"] = self.size
        if self.checksum:
            result["checksum"] = self.checksum
        if self.metadata:
            result["metadata"] = self.metadata
            
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ContentEnvelope":
        """Create from dictionary."""
        content_type_str = data.get("contentType", "JSON_OBJECT")
        try:
            content_type = ContentType(content_type_str)
        except ValueError:
            logger.warning(f"Unknown content type '{content_type_str}', defaulting to JSON_OBJECT")
            content_type = ContentType.JSON_OBJECT
        
        return cls(
            contentType=content_type,
            mimeType=data.get("mimeType", DEFAULT_MIME_TYPES.get(content_type, "application/json")),
            encoding=data.get("encoding", "utf-8"),
            data=data.get("data"),
            uri=data.get("uri"),
            schema=data.get("schema"),
            size=data.get("size"),
            checksum=data.get("checksum"),
            metadata=data.get("metadata", {})
        )
    
    def is_binary(self) -> bool:
        """Check if this content type is binary."""
        return self.contentType in CONTENT_CATEGORIES["BINARY"] or \
               self.contentType in [ContentType.IMAGE, ContentType.AUDIO, 
                                    ContentType.VIDEO, ContentType.PDF]
    
    def is_streaming(self) -> bool:
        """Check if this content type is streaming."""
        return self.contentType in CONTENT_CATEGORIES["STREAMING"]
    
    def is_reference(self) -> bool:
        """Check if this content type is a reference."""
        return self.contentType in CONTENT_CATEGORIES["REFERENCE"] or \
               self.contentType == ContentType.FILE_REFERENCE
    
    def get_decoded_data(self) -> Any:
        """
        Get decoded data based on encoding.
        
        Returns:
            Decoded data (str, bytes, or dict depending on type)
        """
        if self.data is None:
            return None
        
        if self.encoding == ContentEncoding.BASE64.value or self.encoding == "base64":
            # Decode base64
            if isinstance(self.data, str):
                return base64.b64decode(self.data)
            return self.data
        
        if self.encoding == ContentEncoding.GZIP_BASE64.value or self.encoding == "gzip+base64":
            # Decode base64 then decompress
            if isinstance(self.data, str):
                compressed = base64.b64decode(self.data)
                return gzip.decompress(compressed)
            return self.data
        
        # Default: return as-is
        return self.data


# =============================================================================
# Artifact - Named Output with Metadata
# =============================================================================

@dataclass
class Artifact:
    """
    Named artifact produced by an agent.
    
    Artifacts are separate from the main response and can be:
    - Stored in external storage (S3, GCS, Azure Blob)
    - Downloaded later via URI
    - Versioned and tracked
    
    Example:
        Artifact(
            name="travel_itinerary",
            type=ContentType.PDF,
            mimeType="application/pdf",
            uri="s3://bucket/itineraries/123.pdf",
            size=45678,
            version="1.0"
        )
    """
    name: str                               # Unique name within agent response
    type: ContentType = ContentType.ARTIFACT
    mimeType: str = "application/octet-stream"
    data: Optional[Any] = None              # Inline data (if small)
    uri: Optional[str] = None               # URI reference (if stored externally)
    size: Optional[int] = None              # Size in bytes
    checksum: Optional[str] = None          # SHA256 checksum
    version: Optional[str] = None           # Version string
    description: Optional[str] = None       # Human-readable description
    metadata: Dict[str, Any] = field(default_factory=dict)
    createdAt: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        result = {
            "name": self.name,
            "type": self.type.value if isinstance(self.type, ContentType) else self.type,
            "mimeType": self.mimeType,
            "createdAt": self.createdAt,
        }
        
        if self.data is not None:
            result["data"] = self.data
        if self.uri:
            result["uri"] = self.uri
        if self.size:
            result["size"] = self.size
        if self.checksum:
            result["checksum"] = self.checksum
        if self.version:
            result["version"] = self.version
        if self.description:
            result["description"] = self.description
        if self.metadata:
            result["metadata"] = self.metadata
            
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Artifact":
        """Create from dictionary."""
        type_str = data.get("type", "ARTIFACT")
        try:
            artifact_type = ContentType(type_str)
        except ValueError:
            artifact_type = ContentType.ARTIFACT
        
        return cls(
            name=data.get("name", "unnamed"),
            type=artifact_type,
            mimeType=data.get("mimeType", "application/octet-stream"),
            data=data.get("data"),
            uri=data.get("uri"),
            size=data.get("size"),
            checksum=data.get("checksum"),
            version=data.get("version"),
            description=data.get("description"),
            metadata=data.get("metadata", {}),
            createdAt=data.get("createdAt", datetime.utcnow().isoformat())
        )


# =============================================================================
# Stream Chunk - For Streaming Responses
# =============================================================================

@dataclass
class StreamChunk:
    """
    Chunk of streaming data for SSE/chunked responses.
    
    Used by agents that support streaming output (e.g., LLM text generation).
    """
    sequence: int                           # Chunk sequence number
    data: Any                               # Chunk data
    type: ContentType = ContentType.STREAM_CHUNK
    isDelta: bool = False                   # True if this is a delta/patch
    isLast: bool = False                    # True if this is the final chunk
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    
    def to_sse(self) -> str:
        """Convert to SSE format."""
        event_data = {
            "sequence": self.sequence,
            "data": self.data,
            "isDelta": self.isDelta,
            "isLast": self.isLast,
            "timestamp": self.timestamp
        }
        return f"data: {json.dumps(event_data)}\n\n"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "sequence": self.sequence,
            "data": self.data,
            "type": self.type.value,
            "isDelta": self.isDelta,
            "isLast": self.isLast,
            "timestamp": self.timestamp
        }


# =============================================================================
# Delta/Incremental Updates
# =============================================================================

class DeltaOperation(str, Enum):
    """
    Operations for delta/incremental updates.
    
    Based on JSON Patch (RFC 6902) and JSON Merge Patch (RFC 7396).
    """
    # JSON Patch operations (RFC 6902)
    ADD = "add"           # Add value at path
    REMOVE = "remove"     # Remove value at path
    REPLACE = "replace"   # Replace value at path
    MOVE = "move"         # Move value from one path to another
    COPY = "copy"         # Copy value from one path to another
    TEST = "test"         # Test value at path (for validation)
    
    # Extended operations
    APPEND = "append"     # Append to array
    INCREMENT = "increment"  # Increment numeric value
    DECREMENT = "decrement"  # Decrement numeric value
    MERGE = "merge"       # Deep merge objects


class DeltaFormat(str, Enum):
    """Supported delta formats."""
    JSON_PATCH = "JSON_PATCH"           # RFC 6902 JSON Patch
    JSON_MERGE_PATCH = "JSON_MERGE_PATCH"  # RFC 7396 JSON Merge Patch
    CUSTOM = "CUSTOM"                   # Custom delta format
    TEXT_DIFF = "TEXT_DIFF"             # Text diff (for strings)


@dataclass
class DeltaOperation_:
    """
    Single delta operation.
    
    Example (JSON Patch style):
        DeltaOperation_(
            op=DeltaOperation.REPLACE,
            path="/status",
            value="completed"
        )
    """
    op: DeltaOperation
    path: str                           # JSON Pointer path (e.g., "/flights/0/price")
    value: Any = None                   # New value (for add, replace, test)
    from_path: Optional[str] = None     # Source path (for move, copy)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to JSON Patch format."""
        result = {
            "op": self.op.value if isinstance(self.op, DeltaOperation) else self.op,
            "path": self.path
        }
        
        if self.value is not None:
            result["value"] = self.value
        if self.from_path:
            result["from"] = self.from_path
            
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DeltaOperation_":
        """Create from dictionary."""
        op_str = data.get("op", "replace")
        try:
            op = DeltaOperation(op_str)
        except ValueError:
            op = DeltaOperation.REPLACE
        
        return cls(
            op=op,
            path=data.get("path", ""),
            value=data.get("value"),
            from_path=data.get("from")
        )


@dataclass
class DeltaUpdate:
    """
    Delta/incremental update for partial state changes.
    
    Supports:
    - JSON Patch (RFC 6902): Array of operations
    - JSON Merge Patch (RFC 7396): Partial object merge
    - Custom delta formats
    
    Use Cases:
    - Streaming LLM responses (token-by-token)
    - Real-time status updates
    - Efficient state synchronization
    - Partial result updates
    
    Example (JSON Patch):
        DeltaUpdate(
            format=DeltaFormat.JSON_PATCH,
            operations=[
                DeltaOperation_(op=DeltaOperation.REPLACE, path="/status", value="processing"),
                DeltaOperation_(op=DeltaOperation.ADD, path="/progress", value=50)
            ]
        )
    
    Example (JSON Merge Patch):
        DeltaUpdate(
            format=DeltaFormat.JSON_MERGE_PATCH,
            patch={"status": "processing", "progress": 50}
        )
    """
    format: DeltaFormat = DeltaFormat.JSON_MERGE_PATCH
    
    # For JSON Patch (RFC 6902)
    operations: List[DeltaOperation_] = field(default_factory=list)
    
    # For JSON Merge Patch (RFC 7396)
    patch: Dict[str, Any] = field(default_factory=dict)
    
    # Metadata
    sequence: int = 0                   # Sequence number for ordering
    base_version: Optional[str] = None  # Version this delta applies to
    target_version: Optional[str] = None  # Version after applying delta
    timestamp: str = field(default_factory=lambda: datetime.utcnow().isoformat())
    
    # For text deltas
    text_delta: Optional[str] = None    # Text to append (for streaming text)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        result = {
            "isDelta": True,
            "format": self.format.value if isinstance(self.format, DeltaFormat) else self.format,
            "sequence": self.sequence,
            "timestamp": self.timestamp
        }
        
        if self.format == DeltaFormat.JSON_PATCH:
            result["operations"] = [op.to_dict() for op in self.operations]
        elif self.format == DeltaFormat.JSON_MERGE_PATCH:
            result["patch"] = self.patch
        elif self.format == DeltaFormat.TEXT_DIFF:
            result["textDelta"] = self.text_delta
        
        if self.base_version:
            result["baseVersion"] = self.base_version
        if self.target_version:
            result["targetVersion"] = self.target_version
            
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "DeltaUpdate":
        """Create from dictionary."""
        format_str = data.get("format", "JSON_MERGE_PATCH")
        try:
            delta_format = DeltaFormat(format_str)
        except ValueError:
            delta_format = DeltaFormat.JSON_MERGE_PATCH
        
        operations = []
        if "operations" in data:
            operations = [DeltaOperation_.from_dict(op) for op in data["operations"]]
        
        return cls(
            format=delta_format,
            operations=operations,
            patch=data.get("patch", {}),
            sequence=data.get("sequence", 0),
            base_version=data.get("baseVersion"),
            target_version=data.get("targetVersion"),
            timestamp=data.get("timestamp", datetime.utcnow().isoformat()),
            text_delta=data.get("textDelta")
        )
    
    @classmethod
    def create_merge_patch(cls, patch: Dict[str, Any], sequence: int = 0) -> "DeltaUpdate":
        """Create a JSON Merge Patch delta."""
        return cls(
            format=DeltaFormat.JSON_MERGE_PATCH,
            patch=patch,
            sequence=sequence
        )
    
    @classmethod
    def create_json_patch(cls, operations: List[Dict[str, Any]], sequence: int = 0) -> "DeltaUpdate":
        """Create a JSON Patch delta from operation dicts."""
        ops = [DeltaOperation_.from_dict(op) for op in operations]
        return cls(
            format=DeltaFormat.JSON_PATCH,
            operations=ops,
            sequence=sequence
        )
    
    @classmethod
    def create_text_delta(cls, text: str, sequence: int = 0) -> "DeltaUpdate":
        """Create a text delta for streaming text."""
        return cls(
            format=DeltaFormat.TEXT_DIFF,
            text_delta=text,
            sequence=sequence
        )


def is_delta_update(data: Any) -> bool:
    """
    Check if data is a delta update.
    
    Args:
        data: Data to check
        
    Returns:
        True if data is a delta update format
    """
    if isinstance(data, DeltaUpdate):
        return True
    
    if isinstance(data, dict):
        # Check for explicit delta flag
        if data.get("isDelta") is True:
            return True
        # Check for JSON Patch format (array of operations)
        if "operations" in data and isinstance(data["operations"], list):
            return True
        # Check for JSON Merge Patch format
        if data.get("format") in ["JSON_PATCH", "JSON_MERGE_PATCH", "TEXT_DIFF"]:
            return True
    
    return False


def parse_delta_update(data: Any) -> Optional[DeltaUpdate]:
    """
    Parse data into DeltaUpdate if it's a delta format.
    
    Args:
        data: Data to parse
        
    Returns:
        DeltaUpdate or None if not a delta
    """
    if isinstance(data, DeltaUpdate):
        return data
    
    if isinstance(data, dict) and is_delta_update(data):
        return DeltaUpdate.from_dict(data)
    
    return None


def apply_json_patch(target: Dict[str, Any], operations: List[DeltaOperation_]) -> Dict[str, Any]:
    """
    Apply JSON Patch operations to target object.
    
    Implements RFC 6902 JSON Patch.
    
    Args:
        target: Target object to patch
        operations: List of patch operations
        
    Returns:
        Patched object (new copy)
    """
    import copy
    result = copy.deepcopy(target)
    
    for op in operations:
        path_parts = op.path.strip("/").split("/") if op.path else []
        
        if op.op == DeltaOperation.ADD:
            _set_path_value(result, path_parts, op.value)
        
        elif op.op == DeltaOperation.REMOVE:
            _remove_path(result, path_parts)
        
        elif op.op == DeltaOperation.REPLACE:
            _set_path_value(result, path_parts, op.value)
        
        elif op.op == DeltaOperation.MOVE:
            if op.from_path:
                from_parts = op.from_path.strip("/").split("/")
                value = _get_path_value(result, from_parts)
                _remove_path(result, from_parts)
                _set_path_value(result, path_parts, value)
        
        elif op.op == DeltaOperation.COPY:
            if op.from_path:
                from_parts = op.from_path.strip("/").split("/")
                value = copy.deepcopy(_get_path_value(result, from_parts))
                _set_path_value(result, path_parts, value)
        
        elif op.op == DeltaOperation.APPEND:
            current = _get_path_value(result, path_parts)
            if isinstance(current, list):
                current.append(op.value)
            elif current is None:
                _set_path_value(result, path_parts, [op.value])
        
        elif op.op == DeltaOperation.INCREMENT:
            current = _get_path_value(result, path_parts)
            if isinstance(current, (int, float)):
                increment = op.value if isinstance(op.value, (int, float)) else 1
                _set_path_value(result, path_parts, current + increment)
        
        elif op.op == DeltaOperation.DECREMENT:
            current = _get_path_value(result, path_parts)
            if isinstance(current, (int, float)):
                decrement = op.value if isinstance(op.value, (int, float)) else 1
                _set_path_value(result, path_parts, current - decrement)
        
        elif op.op == DeltaOperation.MERGE:
            current = _get_path_value(result, path_parts)
            if isinstance(current, dict) and isinstance(op.value, dict):
                merged = deep_merge(current, op.value)
                _set_path_value(result, path_parts, merged)
    
    return result


def apply_merge_patch(target: Dict[str, Any], patch: Dict[str, Any]) -> Dict[str, Any]:
    """
    Apply JSON Merge Patch to target object.
    
    Implements RFC 7396 JSON Merge Patch.
    
    Args:
        target: Target object to patch
        patch: Merge patch object
        
    Returns:
        Patched object (new copy)
    """
    return deep_merge(target, patch)


def deep_merge(base: Dict[str, Any], updates: Dict[str, Any]) -> Dict[str, Any]:
    """
    Deep merge two dictionaries.
    
    - None values in updates remove keys from base
    - Nested dicts are merged recursively
    - Other values are replaced
    
    Args:
        base: Base dictionary
        updates: Updates to apply
        
    Returns:
        Merged dictionary (new copy)
    """
    import copy
    result = copy.deepcopy(base)
    
    for key, value in updates.items():
        if value is None:
            # RFC 7396: null means delete
            result.pop(key, None)
        elif isinstance(value, dict) and isinstance(result.get(key), dict):
            # Recursively merge nested dicts
            result[key] = deep_merge(result[key], value)
        else:
            # Replace value
            result[key] = copy.deepcopy(value)
    
    return result


def apply_delta(target: Any, delta: DeltaUpdate) -> Any:
    """
    Apply a delta update to target.
    
    Args:
        target: Target object/value
        delta: Delta update to apply
        
    Returns:
        Updated target
    """
    if delta.format == DeltaFormat.JSON_PATCH:
        if isinstance(target, dict):
            return apply_json_patch(target, delta.operations)
        return target
    
    elif delta.format == DeltaFormat.JSON_MERGE_PATCH:
        if isinstance(target, dict):
            return apply_merge_patch(target, delta.patch)
        return target
    
    elif delta.format == DeltaFormat.TEXT_DIFF:
        if isinstance(target, str):
            return target + (delta.text_delta or "")
        return delta.text_delta or ""
    
    return target


def accumulate_deltas(
    base: Any,
    deltas: List[DeltaUpdate],
    sort_by_sequence: bool = True
) -> Any:
    """
    Accumulate multiple deltas onto a base value.
    
    Args:
        base: Base value
        deltas: List of deltas to apply
        sort_by_sequence: Sort deltas by sequence number first
        
    Returns:
        Final accumulated value
    """
    if sort_by_sequence:
        deltas = sorted(deltas, key=lambda d: d.sequence)
    
    result = base
    for delta in deltas:
        result = apply_delta(result, delta)
    
    return result


# Helper functions for JSON Patch

def _get_path_value(obj: Any, path_parts: List[str]) -> Any:
    """Get value at JSON Pointer path."""
    current = obj
    for part in path_parts:
        if not part:
            continue
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list):
            try:
                idx = int(part)
                current = current[idx] if 0 <= idx < len(current) else None
            except ValueError:
                return None
        else:
            return None
    return current


def _set_path_value(obj: Any, path_parts: List[str], value: Any):
    """Set value at JSON Pointer path."""
    if not path_parts:
        return
    
    current = obj
    for i, part in enumerate(path_parts[:-1]):
        if not part:
            continue
        if isinstance(current, dict):
            if part not in current:
                # Create intermediate objects
                next_part = path_parts[i + 1] if i + 1 < len(path_parts) else ""
                try:
                    int(next_part)
                    current[part] = []
                except ValueError:
                    current[part] = {}
            current = current[part]
        elif isinstance(current, list):
            try:
                idx = int(part)
                if 0 <= idx < len(current):
                    current = current[idx]
            except ValueError:
                return
    
    final_part = path_parts[-1]
    if isinstance(current, dict):
        current[final_part] = value
    elif isinstance(current, list):
        try:
            idx = int(final_part)
            if idx == len(current):
                current.append(value)
            elif 0 <= idx < len(current):
                current[idx] = value
        except ValueError:
            pass


def _remove_path(obj: Any, path_parts: List[str]):
    """Remove value at JSON Pointer path."""
    if not path_parts:
        return
    
    current = obj
    for part in path_parts[:-1]:
        if not part:
            continue
        if isinstance(current, dict):
            current = current.get(part)
        elif isinstance(current, list):
            try:
                idx = int(part)
                current = current[idx] if 0 <= idx < len(current) else None
            except ValueError:
                return
        if current is None:
            return
    
    final_part = path_parts[-1]
    if isinstance(current, dict) and final_part in current:
        del current[final_part]
    elif isinstance(current, list):
        try:
            idx = int(final_part)
            if 0 <= idx < len(current):
                current.pop(idx)
        except ValueError:
            pass


# =============================================================================
# Multimodal Input - Combined Content Types
# =============================================================================

@dataclass
class MultimodalPart:
    """
    A single part of a multimodal input.
    
    Represents one content item (text, image, audio, etc.) within a multimodal request.
    
    Example:
        MultimodalPart(
            type=ContentType.TEXT,
            data="Describe this image",
            mimeType="text/plain"
        )
        MultimodalPart(
            type=ContentType.IMAGE,
            data="iVBORw0KGgo...",  # base64
            mimeType="image/png",
            encoding="base64"
        )
    """
    type: ContentType
    data: Any = None
    uri: Optional[str] = None  # For external references
    mimeType: Optional[str] = None
    encoding: str = "utf-8"
    name: Optional[str] = None  # Optional name for the part
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        result = {
            "type": self.type.value if isinstance(self.type, ContentType) else self.type,
        }
        
        if self.data is not None:
            result["data"] = self.data
        if self.uri:
            result["uri"] = self.uri
        if self.mimeType:
            result["mimeType"] = self.mimeType
        if self.encoding != "utf-8":
            result["encoding"] = self.encoding
        if self.name:
            result["name"] = self.name
        if self.metadata:
            result["metadata"] = self.metadata
            
        return result
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MultimodalPart":
        """Create from dictionary."""
        type_str = data.get("type", "TEXT")
        try:
            content_type = ContentType(type_str)
        except ValueError:
            content_type = ContentType.TEXT
        
        return cls(
            type=content_type,
            data=data.get("data"),
            uri=data.get("uri"),
            mimeType=data.get("mimeType"),
            encoding=data.get("encoding", "utf-8"),
            name=data.get("name"),
            metadata=data.get("metadata", {})
        )
    
    def get_decoded_data(self) -> Any:
        """Get decoded data based on encoding."""
        if self.data is None:
            return None
        
        if self.encoding == "base64":
            if isinstance(self.data, str):
                return base64.b64decode(self.data)
            return self.data
        
        return self.data
    
    def is_binary(self) -> bool:
        """Check if this part contains binary data."""
        return self.type in [
            ContentType.IMAGE, ContentType.AUDIO, ContentType.VIDEO,
            ContentType.PDF, ContentType.BINARY_BLOB, ContentType.ARTIFACT
        ]


@dataclass
class MultimodalInput:
    """
    Container for multimodal input with multiple content types.
    
    Supports combining text, images, audio, video, and other content types
    in a single agent request. This is essential for vision-language models,
    audio transcription, and other multimodal AI capabilities.
    
    Example:
        MultimodalInput(
            parts=[
                MultimodalPart(type=ContentType.TEXT, data="What's in this image?"),
                MultimodalPart(type=ContentType.IMAGE, data="base64...", encoding="base64"),
            ],
            primaryType=ContentType.TEXT
        )
    
    Use Cases:
    - Vision-Language Models (GPT-4V, Claude Vision, Gemini)
    - Audio Transcription (Whisper)
    - Document Analysis (PDF + questions)
    - Video Understanding
    """
    parts: List[MultimodalPart] = field(default_factory=list)
    primaryType: ContentType = ContentType.TEXT  # The main content type
    context: Dict[str, Any] = field(default_factory=dict)  # Additional context
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def add_text(self, text: str, name: str = None) -> "MultimodalInput":
        """Add a text part."""
        self.parts.append(MultimodalPart(
            type=ContentType.TEXT,
            data=text,
            mimeType="text/plain",
            name=name
        ))
        return self
    
    def add_image(
        self, 
        data: Union[bytes, str], 
        mime_type: str = "image/png",
        name: str = None,
        is_base64: bool = False
    ) -> "MultimodalInput":
        """
        Add an image part.
        
        Args:
            data: Image data (bytes or base64 string)
            mime_type: MIME type of the image
            name: Optional name for the image
            is_base64: If True, data is already base64 encoded
        """
        if isinstance(data, bytes) and not is_base64:
            # Encode to base64
            encoded_data = base64.b64encode(data).decode("utf-8")
            encoding = "base64"
        else:
            encoded_data = data
            encoding = "base64" if is_base64 else "utf-8"
        
        self.parts.append(MultimodalPart(
            type=ContentType.IMAGE,
            data=encoded_data,
            mimeType=mime_type,
            encoding=encoding,
            name=name
        ))
        return self
    
    def add_image_url(self, url: str, name: str = None) -> "MultimodalInput":
        """Add an image by URL reference."""
        self.parts.append(MultimodalPart(
            type=ContentType.IMAGE,
            uri=url,
            name=name
        ))
        return self
    
    def add_audio(
        self, 
        data: Union[bytes, str], 
        mime_type: str = "audio/mpeg",
        name: str = None,
        is_base64: bool = False
    ) -> "MultimodalInput":
        """Add an audio part."""
        if isinstance(data, bytes) and not is_base64:
            encoded_data = base64.b64encode(data).decode("utf-8")
            encoding = "base64"
        else:
            encoded_data = data
            encoding = "base64" if is_base64 else "utf-8"
        
        self.parts.append(MultimodalPart(
            type=ContentType.AUDIO,
            data=encoded_data,
            mimeType=mime_type,
            encoding=encoding,
            name=name
        ))
        return self
    
    def add_video(
        self, 
        data: Union[bytes, str], 
        mime_type: str = "video/mp4",
        name: str = None,
        is_base64: bool = False
    ) -> "MultimodalInput":
        """Add a video part."""
        if isinstance(data, bytes) and not is_base64:
            encoded_data = base64.b64encode(data).decode("utf-8")
            encoding = "base64"
        else:
            encoded_data = data
            encoding = "base64" if is_base64 else "utf-8"
        
        self.parts.append(MultimodalPart(
            type=ContentType.VIDEO,
            data=encoded_data,
            mimeType=mime_type,
            encoding=encoding,
            name=name
        ))
        return self
    
    def add_pdf(
        self, 
        data: Union[bytes, str], 
        name: str = None,
        is_base64: bool = False
    ) -> "MultimodalInput":
        """Add a PDF document part."""
        if isinstance(data, bytes) and not is_base64:
            encoded_data = base64.b64encode(data).decode("utf-8")
            encoding = "base64"
        else:
            encoded_data = data
            encoding = "base64" if is_base64 else "utf-8"
        
        self.parts.append(MultimodalPart(
            type=ContentType.PDF,
            data=encoded_data,
            mimeType="application/pdf",
            encoding=encoding,
            name=name
        ))
        return self
    
    def add_json(self, data: Dict[str, Any], name: str = None) -> "MultimodalInput":
        """Add a JSON object part."""
        self.parts.append(MultimodalPart(
            type=ContentType.JSON_OBJECT,
            data=data,
            mimeType="application/json",
            name=name
        ))
        return self
    
    def add_part(self, part: MultimodalPart) -> "MultimodalInput":
        """Add a pre-constructed part."""
        self.parts.append(part)
        return self
    
    def get_text_parts(self) -> List[MultimodalPart]:
        """Get all text parts."""
        return [p for p in self.parts if p.type == ContentType.TEXT]
    
    def get_image_parts(self) -> List[MultimodalPart]:
        """Get all image parts."""
        return [p for p in self.parts if p.type == ContentType.IMAGE]
    
    def get_audio_parts(self) -> List[MultimodalPart]:
        """Get all audio parts."""
        return [p for p in self.parts if p.type == ContentType.AUDIO]
    
    def get_video_parts(self) -> List[MultimodalPart]:
        """Get all video parts."""
        return [p for p in self.parts if p.type == ContentType.VIDEO]
    
    def get_binary_parts(self) -> List[MultimodalPart]:
        """Get all binary (non-text) parts."""
        return [p for p in self.parts if p.is_binary()]
    
    def get_content_types(self) -> List[str]:
        """Get list of unique content types in this input."""
        return list(set(
            p.type.value if isinstance(p.type, ContentType) else p.type 
            for p in self.parts
        ))
    
    def get_total_size(self) -> int:
        """Estimate total size of all parts in bytes."""
        total = 0
        for part in self.parts:
            if part.data:
                if isinstance(part.data, bytes):
                    total += len(part.data)
                elif isinstance(part.data, str):
                    total += len(part.data.encode("utf-8"))
                elif isinstance(part.data, dict):
                    total += len(json.dumps(part.data).encode("utf-8"))
        return total
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary representation."""
        return {
            "multimodal": True,
            "primaryType": self.primaryType.value if isinstance(self.primaryType, ContentType) else self.primaryType,
            "parts": [p.to_dict() for p in self.parts],
            "partCount": len(self.parts),
            "contentTypes": self.get_content_types(),
            "totalSizeBytes": self.get_total_size(),
            "context": self.context,
            "metadata": self.metadata
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MultimodalInput":
        """Create from dictionary."""
        parts = []
        for part_data in data.get("parts", []):
            parts.append(MultimodalPart.from_dict(part_data))
        
        primary_type_str = data.get("primaryType", "TEXT")
        try:
            primary_type = ContentType(primary_type_str)
        except ValueError:
            primary_type = ContentType.TEXT
        
        return cls(
            parts=parts,
            primaryType=primary_type,
            context=data.get("context", {}),
            metadata=data.get("metadata", {})
        )
    
    def to_openai_format(self) -> List[Dict[str, Any]]:
        """
        Convert to OpenAI Vision API format.
        
        Returns format compatible with GPT-4V and similar models:
        [
            {"type": "text", "text": "..."},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}
        ]
        """
        content = []
        for part in self.parts:
            if part.type == ContentType.TEXT:
                content.append({
                    "type": "text",
                    "text": part.data
                })
            elif part.type == ContentType.IMAGE:
                if part.uri:
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": part.uri}
                    })
                elif part.data:
                    mime = part.mimeType or "image/png"
                    data_url = f"data:{mime};base64,{part.data}"
                    content.append({
                        "type": "image_url",
                        "image_url": {"url": data_url}
                    })
        return content
    
    def to_anthropic_format(self) -> List[Dict[str, Any]]:
        """
        Convert to Anthropic Claude Vision format.
        
        Returns format compatible with Claude 3:
        [
            {"type": "text", "text": "..."},
            {"type": "image", "source": {"type": "base64", "media_type": "...", "data": "..."}}
        ]
        """
        content = []
        for part in self.parts:
            if part.type == ContentType.TEXT:
                content.append({
                    "type": "text",
                    "text": part.data
                })
            elif part.type == ContentType.IMAGE:
                if part.uri:
                    content.append({
                        "type": "image",
                        "source": {
                            "type": "url",
                            "url": part.uri
                        }
                    })
                elif part.data:
                    content.append({
                        "type": "image",
                        "source": {
                            "type": "base64",
                            "media_type": part.mimeType or "image/png",
                            "data": part.data
                        }
                    })
        return content
    
    def to_gemini_format(self) -> List[Dict[str, Any]]:
        """
        Convert to Google Gemini format.
        
        Returns format compatible with Gemini Pro Vision:
        [
            {"text": "..."},
            {"inline_data": {"mime_type": "...", "data": "..."}}
        ]
        """
        content = []
        for part in self.parts:
            if part.type == ContentType.TEXT:
                content.append({"text": part.data})
            elif part.type == ContentType.IMAGE:
                if part.data:
                    content.append({
                        "inline_data": {
                            "mime_type": part.mimeType or "image/png",
                            "data": part.data
                        }
                    })
        return content


def is_multimodal_input(data: Any) -> bool:
    """
    Check if data is a multimodal input.
    
    Args:
        data: Input data to check
        
    Returns:
        True if data is multimodal format
    """
    if isinstance(data, MultimodalInput):
        return True
    
    if isinstance(data, dict):
        # Check for explicit multimodal flag
        if data.get("multimodal") is True:
            return True
        # Check for parts array
        if "parts" in data and isinstance(data["parts"], list):
            return True
    
    return False


def parse_multimodal_input(data: Any) -> MultimodalInput:
    """
    Parse data into MultimodalInput.
    
    Handles:
    - Already a MultimodalInput object
    - Dict with multimodal format
    - Simple text (converts to single text part)
    - Dict with single content (converts to single part)
    
    Args:
        data: Input data to parse
        
    Returns:
        MultimodalInput object
    """
    if isinstance(data, MultimodalInput):
        return data
    
    if isinstance(data, dict):
        if data.get("multimodal") is True or "parts" in data:
            return MultimodalInput.from_dict(data)
        else:
            # Single JSON object
            return MultimodalInput().add_json(data)
    
    if isinstance(data, str):
        return MultimodalInput().add_text(data)
    
    if isinstance(data, bytes):
        # Assume binary blob
        mm = MultimodalInput()
        mm.parts.append(MultimodalPart(
            type=ContentType.BINARY_BLOB,
            data=base64.b64encode(data).decode("utf-8"),
            encoding="base64"
        ))
        return mm
    
    # Default: wrap in JSON
    return MultimodalInput().add_json({"data": data})


def validate_multimodal_input(
    multimodal_input: MultimodalInput,
    allowed_types: List[str] = None,
    max_parts: int = 10,
    max_total_size: int = 50 * 1024 * 1024,  # 50MB
    image_config: Dict[str, Any] = None,
    audio_config: Dict[str, Any] = None,
    video_config: Dict[str, Any] = None
) -> Dict[str, Any]:
    """
    Validate multimodal input against configuration.
    
    Args:
        multimodal_input: The input to validate
        allowed_types: List of allowed content types
        max_parts: Maximum number of parts
        max_total_size: Maximum total size in bytes
        image_config: Image-specific validation config
        audio_config: Audio-specific validation config
        video_config: Video-specific validation config
        
    Returns:
        Dict with validation result:
        {
            "valid": bool,
            "warnings": List[str],
            "errors": List[str]
        }
    """
    result = {
        "valid": True,
        "warnings": [],
        "errors": []
    }
    
    # Check part count
    if len(multimodal_input.parts) > max_parts:
        result["errors"].append(
            f"Too many parts: {len(multimodal_input.parts)} > {max_parts}"
        )
        result["valid"] = False
    
    # Check total size
    total_size = multimodal_input.get_total_size()
    if total_size > max_total_size:
        result["errors"].append(
            f"Total size too large: {total_size} bytes > {max_total_size} bytes"
        )
        result["valid"] = False
    
    # Check allowed types
    if allowed_types:
        for part in multimodal_input.parts:
            part_type = part.type.value if isinstance(part.type, ContentType) else part.type
            if part_type not in allowed_types:
                result["errors"].append(
                    f"Content type not allowed: {part_type}. Allowed: {allowed_types}"
                )
                result["valid"] = False
    
    # Validate images
    if image_config:
        for part in multimodal_input.get_image_parts():
            # Check format
            allowed_formats = image_config.get("formats", ["png", "jpeg", "gif", "webp"])
            if part.mimeType:
                format_from_mime = part.mimeType.split("/")[-1]
                if format_from_mime not in allowed_formats:
                    result["warnings"].append(
                        f"Image format {format_from_mime} not in preferred formats: {allowed_formats}"
                    )
    
    # Validate audio
    if audio_config:
        max_duration = audio_config.get("maxDurationSeconds")
        for part in multimodal_input.get_audio_parts():
            # Check format
            allowed_formats = audio_config.get("formats", ["mp3", "wav", "ogg"])
            if part.mimeType:
                format_from_mime = part.mimeType.split("/")[-1]
                if format_from_mime not in allowed_formats:
                    result["warnings"].append(
                        f"Audio format {format_from_mime} not in preferred formats: {allowed_formats}"
                    )
    
    # Validate video
    if video_config:
        for part in multimodal_input.get_video_parts():
            # Check format
            allowed_formats = video_config.get("formats", ["mp4", "webm"])
            if part.mimeType:
                format_from_mime = part.mimeType.split("/")[-1]
                if format_from_mime not in allowed_formats:
                    result["warnings"].append(
                        f"Video format {format_from_mime} not in preferred formats: {allowed_formats}"
                    )
    
    return result


# =============================================================================
# Content Wrapping Utilities
# =============================================================================

# Maximum size for inline binary data (1MB)
MAX_INLINE_SIZE = 1 * 1024 * 1024


def wrap_content(
    data: Any,
    content_type: ContentType = None,
    mime_type: str = None,
    schema: Dict = None
) -> ContentEnvelope:
    """
    Wrap data in a ContentEnvelope with appropriate type detection.
    
    Args:
        data: The data to wrap
        content_type: Override content type (auto-detected if not provided)
        mime_type: Override MIME type
        schema: JSON Schema for validation
        
    Returns:
        ContentEnvelope with wrapped data
    """
    # Auto-detect content type if not provided
    if content_type is None:
        content_type = _detect_content_type(data)
    
    # Get default MIME type
    if mime_type is None:
        mime_type = DEFAULT_MIME_TYPES.get(content_type, "application/json")
    
    # Handle binary data
    if _is_binary_type(content_type):
        if isinstance(data, bytes):
            if len(data) <= MAX_INLINE_SIZE:
                # Encode inline as base64
                return ContentEnvelope(
                    contentType=content_type,
                    mimeType=mime_type,
                    encoding="base64",
                    data=base64.b64encode(data).decode("ascii"),
                    size=len(data),
                    schema=schema
                )
            else:
                # Too large for inline - should use artifact store
                logger.warning(f"Binary data ({len(data)} bytes) exceeds inline limit. "
                             f"Use artifact_store for large files.")
                return ContentEnvelope(
                    contentType=content_type,
                    mimeType=mime_type,
                    encoding="base64",
                    data=base64.b64encode(data).decode("ascii"),
                    size=len(data),
                    schema=schema,
                    metadata={"warning": "Large inline data - consider using artifact storage"}
                )
    
    # Handle text/structured data
    return ContentEnvelope(
        contentType=content_type,
        mimeType=mime_type,
        encoding="utf-8",
        data=data,
        schema=schema
    )


def unwrap_content(envelope: Union[ContentEnvelope, Dict[str, Any]]) -> Any:
    """
    Extract raw data from a ContentEnvelope.
    
    Args:
        envelope: ContentEnvelope or dict representation
        
    Returns:
        Decoded data
    """
    if isinstance(envelope, dict):
        envelope = ContentEnvelope.from_dict(envelope)
    
    return envelope.get_decoded_data()


def _detect_content_type(data: Any) -> ContentType:
    """
    Auto-detect content type from data.
    
    Args:
        data: The data to analyze
        
    Returns:
        Detected ContentType
    """
    if data is None:
        return ContentType.NULL
    
    if isinstance(data, bool):
        return ContentType.BOOLEAN
    
    if isinstance(data, (int, float)):
        return ContentType.NUMBER
    
    if isinstance(data, str):
        # Check for special string types
        if data.startswith("data:"):
            # Data URI
            return ContentType.BINARY_BLOB
        if data.startswith(("http://", "https://", "s3://", "gs://", "azure://")):
            return ContentType.RESOURCE_LOCATOR
        if data.startswith("#") or "**" in data or data.startswith("-"):
            # Likely markdown
            return ContentType.MARKDOWN
        if data.startswith("<") and ">" in data:
            # Likely HTML
            return ContentType.HTML
        return ContentType.TEXT
    
    if isinstance(data, bytes):
        return ContentType.BINARY_BLOB
    
    if isinstance(data, list):
        return ContentType.JSON_ARRAY
    
    if isinstance(data, dict):
        # Check for special dict types
        if "error" in data and ("code" in data or "message" in data):
            return ContentType.ERROR
        if "tool" in data or "function" in data:
            return ContentType.TOOL_CALL
        if "_artifact" in data or "artifact_uri" in data:
            return ContentType.ARTIFACT
        return ContentType.JSON_OBJECT
    
    # Default
    return ContentType.JSON_OBJECT


def _is_binary_type(content_type: ContentType) -> bool:
    """Check if content type represents binary data."""
    return content_type in [
        ContentType.BINARY_BLOB,
        ContentType.FILE_REFERENCE,
        ContentType.ARTIFACT,
        ContentType.ATTACHMENT,
        ContentType.IMAGE,
        ContentType.AUDIO,
        ContentType.VIDEO,
        ContentType.PDF
    ]


# =============================================================================
# Schema-Based Content Processing
# =============================================================================

def process_output_with_schema(
    output: Any,
    output_schema: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """
    Process agent output based on outputSchema configuration.
    
    Args:
        output: Raw agent output
        output_schema: Schema from subAgents[].outputSchema
        
    Returns:
        Processed output with content envelope if configured
    """
    if output_schema is None:
        # No schema - return as-is (backward compatible)
        return output
    
    # Extract content type configuration
    content_type_str = output_schema.get("contentType", "JSON_OBJECT")
    mime_type = output_schema.get("mimeType", "application/json")
    
    try:
        content_type = ContentType(content_type_str)
    except ValueError:
        logger.warning(f"Unknown content type '{content_type_str}', using JSON_OBJECT")
        content_type = ContentType.JSON_OBJECT
    
    # Check if schema has artifacts configuration
    artifacts_config = output_schema.get("artifacts", {})
    artifacts_enabled = artifacts_config.get("enabled", False)
    
    # Check if schema has streaming configuration
    streaming_config = output_schema.get("streaming", {})
    streaming_enabled = streaming_config.get("enabled", False)
    
    # For simple structured types, return as-is for backward compatibility
    if content_type in [ContentType.JSON_OBJECT, ContentType.JSON_ARRAY] and \
       not artifacts_enabled and not streaming_enabled:
        return output
    
    # Wrap in envelope for complex types
    if isinstance(output, dict):
        # Check if already wrapped
        if "contentType" in output and "data" in output:
            return output
        
        # Handle artifacts if present in output
        if artifacts_enabled and "artifacts" in output:
            processed_artifacts = []
            for artifact_data in output.get("artifacts", []):
                if isinstance(artifact_data, dict):
                    processed_artifacts.append(Artifact.from_dict(artifact_data).to_dict())
                else:
                    processed_artifacts.append(artifact_data)
            output["artifacts"] = processed_artifacts
        
        return output
    
    # Wrap non-dict outputs
    envelope = wrap_content(
        data=output,
        content_type=content_type,
        mime_type=mime_type,
        schema=output_schema.get("schema")
    )
    
    return envelope.to_dict()


def process_input_with_schema(
    input_data: Any,
    input_schema: Optional[Dict[str, Any]] = None
) -> Any:
    """
    Process agent input based on inputSchema configuration.
    
    Args:
        input_data: Input data to process
        input_schema: Schema from subAgents[].inputSchema
        
    Returns:
        Processed input ready for agent consumption
    """
    if input_schema is None:
        # No schema - return as-is (backward compatible)
        return input_data
    
    # If input is already a ContentEnvelope, unwrap it
    if isinstance(input_data, dict) and "contentType" in input_data and "data" in input_data:
        return input_data.get("data", input_data)
    
    # For structured types, return as-is
    content_type_str = input_schema.get("contentType", "JSON_OBJECT")
    if content_type_str in ["JSON_OBJECT", "JSON_ARRAY", "TABLE", "SCHEMA_INSTANCE"]:
        return input_data
    
    # For binary/rich content, the data should be in envelope format
    return input_data


# =============================================================================
# Validation Utilities
# =============================================================================

def validate_content_type(
    data: Any,
    expected_type: ContentType,
    strict: bool = False
) -> bool:
    """
    Validate that data matches expected content type.
    
    Args:
        data: Data to validate
        expected_type: Expected ContentType
        strict: If True, raises exception on mismatch
        
    Returns:
        True if valid, False otherwise
        
    Raises:
        ValueError: If strict=True and validation fails
    """
    detected = _detect_content_type(data)
    
    # Allow some type compatibility
    compatible_types = {
        ContentType.JSON_OBJECT: [ContentType.SCHEMA_INSTANCE, ContentType.METADATA],
        ContentType.JSON_ARRAY: [ContentType.TABLE],
        ContentType.TEXT: [ContentType.MARKDOWN, ContentType.HTML],
        ContentType.BINARY_BLOB: [ContentType.IMAGE, ContentType.AUDIO, ContentType.VIDEO, 
                                  ContentType.PDF, ContentType.ARTIFACT, ContentType.ATTACHMENT],
    }
    
    is_valid = (
        detected == expected_type or
        detected in compatible_types.get(expected_type, []) or
        expected_type in compatible_types.get(detected, [])
    )
    
    if not is_valid and strict:
        raise ValueError(
            f"Content type mismatch: expected {expected_type.value}, "
            f"got {detected.value}"
        )
    
    return is_valid


# =============================================================================
# Content Type Validation Result
# =============================================================================

@dataclass
class ContentTypeValidationResult:
    """
    Result of content type validation.
    
    Provides detailed information about validation outcome including:
    - Whether validation passed
    - Expected vs actual content type
    - Compatibility information
    - Warnings for soft mismatches
    - Suggestions for fixing issues
    """
    valid: bool
    expected_type: Optional[str] = None
    actual_type: Optional[str] = None
    expected_mime_type: Optional[str] = None
    actual_mime_type: Optional[str] = None
    is_compatible: bool = False
    compatibility_reason: Optional[str] = None
    warnings: List[str] = field(default_factory=list)
    errors: List[str] = field(default_factory=list)
    suggestions: List[str] = field(default_factory=list)
    validation_time_ms: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for logging/OTEL."""
        return {
            "valid": self.valid,
            "expected_type": self.expected_type,
            "actual_type": self.actual_type,
            "expected_mime_type": self.expected_mime_type,
            "actual_mime_type": self.actual_mime_type,
            "is_compatible": self.is_compatible,
            "compatibility_reason": self.compatibility_reason,
            "warning_count": len(self.warnings),
            "error_count": len(self.errors),
            "warnings": self.warnings,
            "errors": self.errors,
            "suggestions": self.suggestions,
            "validation_time_ms": self.validation_time_ms
        }
    
    def get_summary(self) -> str:
        """Get a human-readable summary."""
        if self.valid:
            if self.warnings:
                return f"✅ Valid with {len(self.warnings)} warning(s)"
            return "✅ Valid"
        else:
            return f"❌ Invalid: expected {self.expected_type}, got {self.actual_type}"


# =============================================================================
# Compatible Type Mappings
# =============================================================================

# Types that are considered compatible (soft validation)
COMPATIBLE_TYPES: Dict[str, List[str]] = {
    # JSON_OBJECT is compatible with other structured types
    "JSON_OBJECT": ["SCHEMA_INSTANCE", "METADATA", "TABLE", "TOOL_CALL", "TOOL_RESULT", "ERROR"],
    "SCHEMA_INSTANCE": ["JSON_OBJECT"],
    "METADATA": ["JSON_OBJECT"],
    
    # JSON_ARRAY is compatible with TABLE
    "JSON_ARRAY": ["TABLE"],
    "TABLE": ["JSON_ARRAY"],
    
    # TEXT is compatible with rich text formats
    "TEXT": ["MARKDOWN", "HTML", "CODE"],
    "MARKDOWN": ["TEXT", "HTML"],
    "HTML": ["TEXT", "MARKDOWN"],
    
    # Binary types are interchangeable
    "BINARY_BLOB": ["IMAGE", "AUDIO", "VIDEO", "PDF", "ARTIFACT", "ATTACHMENT", "FILE_REFERENCE"],
    "IMAGE": ["BINARY_BLOB", "ARTIFACT"],
    "AUDIO": ["BINARY_BLOB", "ARTIFACT"],
    "VIDEO": ["BINARY_BLOB", "ARTIFACT"],
    "PDF": ["BINARY_BLOB", "ARTIFACT", "DOCUMENT"],
    "ARTIFACT": ["BINARY_BLOB", "IMAGE", "AUDIO", "VIDEO", "PDF"],
    
    # Streaming types
    "STREAM_CHUNK": ["SSE_EVENT", "DELTA"],
    "SSE_EVENT": ["STREAM_CHUNK"],
    "DELTA": ["STREAM_CHUNK", "JSON_OBJECT"],
    
    # Reference types
    "FILE_REFERENCE": ["RESOURCE_LOCATOR", "URI"],
    "RESOURCE_LOCATOR": ["FILE_REFERENCE", "URI"],
    "URI": ["FILE_REFERENCE", "RESOURCE_LOCATOR"],
}

# MIME type compatibility mappings
COMPATIBLE_MIME_TYPES: Dict[str, List[str]] = {
    "application/json": ["text/json", "application/x-json"],
    "text/plain": ["text/markdown", "text/html", "text/csv"],
    "text/markdown": ["text/plain"],
    "text/html": ["text/plain", "application/xhtml+xml"],
    "image/png": ["image/jpeg", "image/gif", "image/webp", "image/*"],
    "image/jpeg": ["image/png", "image/gif", "image/webp", "image/*"],
    "audio/mpeg": ["audio/wav", "audio/ogg", "audio/*"],
    "video/mp4": ["video/webm", "video/ogg", "video/*"],
    "application/pdf": ["application/x-pdf"],
    "application/octet-stream": ["*/*"],  # Binary accepts anything
}


def validate_agent_output_content_type(
    agent_output: Dict[str, Any],
    output_schema: Optional[Dict[str, Any]],
    agent_name: str = "",
    strict: bool = False
) -> ContentTypeValidationResult:
    """
    Validate agent output against declared content type schema.
    
    This is the main validation function that:
    1. Checks if output matches expected contentType
    2. Validates MIME type compatibility
    3. Checks for artifacts if declared
    4. Generates warnings for soft mismatches
    5. Returns detailed validation result
    
    Args:
        agent_output: The agent's output dictionary
        output_schema: The outputSchema from agent configuration
        agent_name: Agent name for logging
        strict: If True, incompatible types are errors; if False, they're warnings
        
    Returns:
        ContentTypeValidationResult with validation details
    """
    import time
    start_time = time.time()
    
    result = ContentTypeValidationResult(valid=True)
    
    # No schema = no validation needed (backward compatible)
    if not output_schema:
        result.validation_time_ms = (time.time() - start_time) * 1000
        return result
    
    # Get expected content type from schema
    expected_type = None
    if isinstance(output_schema, dict):
        expected_type = output_schema.get("contentType")
        result.expected_mime_type = output_schema.get("mimeType")
    elif hasattr(output_schema, "contentType"):
        expected_type = output_schema.contentType
        result.expected_mime_type = getattr(output_schema, "mimeType", None)
    
    if not expected_type:
        # No contentType in schema = legacy schema, skip validation
        result.validation_time_ms = (time.time() - start_time) * 1000
        return result
    
    result.expected_type = expected_type
    
    # Detect actual content type from output
    actual_type = _detect_output_content_type(agent_output)
    result.actual_type = actual_type
    
    # Detect actual MIME type
    if isinstance(agent_output, dict):
        result.actual_mime_type = agent_output.get("mimeType")
    
    # Check for exact match
    if actual_type == expected_type:
        result.valid = True
        result.validation_time_ms = (time.time() - start_time) * 1000
        return result
    
    # Check for compatible types
    compatible_list = COMPATIBLE_TYPES.get(expected_type, [])
    if actual_type in compatible_list:
        result.valid = True
        result.is_compatible = True
        result.compatibility_reason = f"{actual_type} is compatible with {expected_type}"
        result.warnings.append(
            f"Content type soft mismatch for {agent_name}: "
            f"expected {expected_type}, got {actual_type} (compatible)"
        )
        result.validation_time_ms = (time.time() - start_time) * 1000
        return result
    
    # Check if actual type is in the same category
    expected_category = _get_content_category(expected_type)
    actual_category = _get_content_category(actual_type)
    
    if expected_category == actual_category:
        result.valid = not strict
        result.is_compatible = True
        result.compatibility_reason = f"Both types are in {expected_category} category"
        result.warnings.append(
            f"Content type category match for {agent_name}: "
            f"expected {expected_type}, got {actual_type} (same category: {expected_category})"
        )
        if strict:
            result.errors.append(
                f"Strict validation failed: expected {expected_type}, got {actual_type}"
            )
        result.validation_time_ms = (time.time() - start_time) * 1000
        return result
    
    # Type mismatch
    result.valid = not strict
    result.is_compatible = False
    
    if strict:
        result.errors.append(
            f"Content type mismatch for {agent_name}: "
            f"expected {expected_type} ({expected_category}), "
            f"got {actual_type} ({actual_category})"
        )
    else:
        result.warnings.append(
            f"Content type mismatch for {agent_name}: "
            f"expected {expected_type} ({expected_category}), "
            f"got {actual_type} ({actual_category})"
        )
    
    # Add suggestions
    result.suggestions.append(
        f"Update agent {agent_name} to return {expected_type} content type"
    )
    result.suggestions.append(
        f"Or update outputSchema.contentType to {actual_type}"
    )
    
    # Validate MIME type if both are present
    if result.expected_mime_type and result.actual_mime_type:
        if result.expected_mime_type != result.actual_mime_type:
            # Check MIME type compatibility
            compatible_mimes = COMPATIBLE_MIME_TYPES.get(result.expected_mime_type, [])
            if result.actual_mime_type not in compatible_mimes:
                result.warnings.append(
                    f"MIME type mismatch: expected {result.expected_mime_type}, "
                    f"got {result.actual_mime_type}"
                )
    
    # Validate artifacts if declared
    artifacts_config = output_schema.get("artifacts", {}) if isinstance(output_schema, dict) else None
    if artifacts_config and artifacts_config.get("enabled"):
        artifacts = agent_output.get("artifacts", []) if isinstance(agent_output, dict) else []
        if not artifacts:
            result.warnings.append(
                f"Agent {agent_name} declares artifacts but output contains none"
            )
        else:
            # Validate artifact types
            expected_artifact_types = [
                a.get("contentType") for a in artifacts_config.get("types", [])
                if isinstance(a, dict)
            ]
            for artifact in artifacts:
                if isinstance(artifact, dict):
                    art_type = artifact.get("type") or artifact.get("contentType")
                    if expected_artifact_types and art_type not in expected_artifact_types:
                        result.warnings.append(
                            f"Artifact type {art_type} not in declared types: {expected_artifact_types}"
                        )
    
    result.validation_time_ms = (time.time() - start_time) * 1000
    return result


def _detect_output_content_type(output: Any) -> str:
    """
    Detect the content type of agent output.
    
    Args:
        output: Agent output data
        
    Returns:
        Detected content type string
    """
    # Check for explicit contentType in output
    if isinstance(output, dict):
        if "contentType" in output:
            return output["contentType"]
        
        # Check for error response
        if "error" in output or "errorCode" in output:
            return "ERROR"
        
        # Check for HITL request
        if "requestId" in output and "requestType" in output:
            return "HUMAN_INPUT_REQUEST"
        
        # Check for tool call/result
        if "toolName" in output or "functionName" in output:
            return "TOOL_CALL"
        if "toolResult" in output or "functionResult" in output:
            return "TOOL_RESULT"
        
        # Check for streaming indicators
        if output.get("isStreaming") or output.get("streaming"):
            return "SSE_EVENT"
        
        # Check for artifacts (implies structured output)
        if "artifacts" in output:
            return "JSON_OBJECT"
        
        # Default to JSON_OBJECT for dicts
        return "JSON_OBJECT"
    
    elif isinstance(output, list):
        return "JSON_ARRAY"
    
    elif isinstance(output, str):
        # Check for markdown indicators
        if output.startswith("#") or "```" in output or "**" in output:
            return "MARKDOWN"
        # Check for HTML
        if output.strip().startswith("<") and output.strip().endswith(">"):
            return "HTML"
        return "TEXT"
    
    elif isinstance(output, bool):
        return "BOOLEAN"
    
    elif isinstance(output, (int, float)):
        return "NUMBER"
    
    elif output is None:
        return "NULL"
    
    elif isinstance(output, bytes):
        return "BINARY_BLOB"
    
    return "JSON_OBJECT"  # Default


def _get_content_category(content_type: str) -> str:
    """Get the category for a content type."""
    for category, types in CONTENT_CATEGORIES.items():
        type_values = [t.value if hasattr(t, 'value') else str(t) for t in types]
        if content_type in type_values:
            return category
    return "UNKNOWN"


# =============================================================================
# Helper Functions for Common Operations
# =============================================================================

def create_image_envelope(
    image_data: bytes,
    mime_type: str = "image/png",
    filename: str = None
) -> ContentEnvelope:
    """Create a ContentEnvelope for image data."""
    envelope = wrap_content(image_data, ContentType.IMAGE, mime_type)
    if filename:
        envelope.metadata["filename"] = filename
    return envelope


def create_pdf_envelope(
    pdf_data: bytes,
    filename: str = None
) -> ContentEnvelope:
    """Create a ContentEnvelope for PDF data."""
    envelope = wrap_content(pdf_data, ContentType.PDF, "application/pdf")
    if filename:
        envelope.metadata["filename"] = filename
    return envelope


def create_error_envelope(
    error_code: str,
    error_message: str,
    details: Dict[str, Any] = None
) -> ContentEnvelope:
    """Create a ContentEnvelope for an error response."""
    error_data = {
        "code": error_code,
        "message": error_message,
        "timestamp": datetime.utcnow().isoformat()
    }
    if details:
        error_data["details"] = details
    
    return ContentEnvelope(
        contentType=ContentType.ERROR,
        mimeType="application/json",
        encoding="utf-8",
        data=error_data
    )


def create_hitl_request_envelope(
    request_id: str,
    request_type: str,
    prompt: str,
    options: List[str] = None,
    metadata: Dict[str, Any] = None
) -> ContentEnvelope:
    """Create a ContentEnvelope for a Human-in-the-Loop request."""
    request_data = {
        "requestId": request_id,
        "requestType": request_type,
        "prompt": prompt,
        "options": options or ["APPROVE", "REJECT"],
        "timestamp": datetime.utcnow().isoformat()
    }
    
    return ContentEnvelope(
        contentType=ContentType.HUMAN_INPUT_REQUEST,
        mimeType="application/json",
        encoding="utf-8",
        data=request_data,
        metadata=metadata or {}
    )


# =============================================================================
# Export
# =============================================================================

__all__ = [
    # Enums
    "ContentType",
    "ContentEncoding",
    "CONTENT_CATEGORIES",
    "DEFAULT_MIME_TYPES",
    "DeltaOperation",
    "DeltaFormat",
    
    # Classes
    "ContentEnvelope",
    "Artifact",
    "StreamChunk",
    "ContentTypeValidationResult",
    "MultimodalPart",
    "MultimodalInput",
    "DeltaOperation_",
    "DeltaUpdate",
    
    # Functions
    "wrap_content",
    "unwrap_content",
    "process_output_with_schema",
    "process_input_with_schema",
    "validate_content_type",
    "validate_agent_output_content_type",
    "is_multimodal_input",
    "parse_multimodal_input",
    "validate_multimodal_input",
    "is_delta_update",
    "parse_delta_update",
    "apply_json_patch",
    "apply_merge_patch",
    "apply_delta",
    "accumulate_deltas",
    "deep_merge",
    
    # Helpers
    "create_image_envelope",
    "create_pdf_envelope",
    "create_error_envelope",
    "create_hitl_request_envelope",
    
    # Constants
    "MAX_INLINE_SIZE",
    "COMPATIBLE_TYPES",
    "COMPATIBLE_MIME_TYPES",
]

