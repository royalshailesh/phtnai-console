"""
X-Correlation-ID Management for Distributed Tracing

Best-in-class correlation ID implementation for tracing requests across
the super-agent and all sub-agents in the orchestration.

Features:
- UUID-based correlation ID generation
- Context propagation via contextvars (thread-safe)
- Automatic injection into HTTP headers
- Integration with OTEL trace context
- Middleware for FastAPI
- Logging filter for automatic correlation ID injection
"""

import uuid
import logging
from contextvars import ContextVar
from typing import Optional, Dict, Any
from functools import wraps

# Context variable for storing correlation ID - thread-safe and async-safe
correlation_id_var: ContextVar[Optional[str]] = ContextVar('correlation_id', default=None)

# Standard header names for correlation ID
CORRELATION_ID_HEADER = "X-Correlation-ID"
REQUEST_ID_HEADER = "X-Request-ID"
TRACE_ID_HEADER = "X-Trace-ID"
SPAN_ID_HEADER = "X-Span-ID"
PARENT_SPAN_ID_HEADER = "X-Parent-Span-ID"

# All headers we check for incoming correlation ID
CORRELATION_HEADERS = [
    CORRELATION_ID_HEADER,
    REQUEST_ID_HEADER,
    TRACE_ID_HEADER,
    SPAN_ID_HEADER,
    "X-B3-TraceId",  # Zipkin
    "traceparent",   # W3C Trace Context
]

logger = logging.getLogger(__name__)


def generate_correlation_id() -> str:
    """Generate a new correlation ID using UUID4."""
    return str(uuid.uuid4())


def generate_trace_id() -> str:
    """Generate a 32-character OpenTelemetry-compatible trace ID."""
    return uuid.uuid4().hex


def generate_span_id() -> str:
    """Generate a 16-character OpenTelemetry-compatible span ID."""
    return uuid.uuid4().hex[:16]


def get_correlation_id() -> Optional[str]:
    """Get the current correlation ID from context."""
    return correlation_id_var.get()


def set_correlation_id(correlation_id: str) -> str:
    """Set the correlation ID in context."""
    correlation_id_var.set(correlation_id)
    return correlation_id


def clear_correlation_id() -> None:
    """Clear the correlation ID from context."""
    correlation_id_var.set(None)


def get_or_create_correlation_id(headers: Optional[Dict[str, str]] = None) -> str:
    """
    Get correlation ID from headers or create a new one.
    
    Checks multiple standard header names for correlation ID.
    If none found, generates a new UUID.
    
    Args:
        headers: Optional dictionary of HTTP headers
        
    Returns:
        Correlation ID string
    """
    # First check if we already have one in context
    existing = get_correlation_id()
    if existing:
        return existing
    
    # Check headers for existing correlation ID
    if headers:
        # Normalize header names to lowercase for comparison
        normalized_headers = {k.lower(): v for k, v in headers.items()}
        
        for header in CORRELATION_HEADERS:
            header_lower = header.lower()
            if header_lower in normalized_headers:
                correlation_id = normalized_headers[header_lower]
                if correlation_id:
                    set_correlation_id(correlation_id)
                    logger.debug(f"Using correlation ID from header {header}: {correlation_id}")
                    return correlation_id
    
    # Generate new correlation ID
    correlation_id = generate_correlation_id()
    set_correlation_id(correlation_id)
    logger.debug(f"Generated new correlation ID: {correlation_id}")
    return correlation_id


def get_or_create_trace_id(headers: Optional[Dict[str, str]] = None) -> str:
    """Get trace ID from headers or create a new one."""
    if headers:
        normalized_headers = {k.lower(): v for k, v in headers.items()}
        for header in (TRACE_ID_HEADER, "traceparent", "x-b3-traceid"):
            header_lower = header.lower()
            if header_lower in normalized_headers and normalized_headers[header_lower]:
                trace_id = normalized_headers[header_lower]
                if header_lower == "traceparent":
                    parts = trace_id.split("-")
                    if len(parts) >= 4 and parts[1]:
                        trace_id = parts[1]
                return trace_id
    return generate_trace_id()


def get_or_create_span_id(headers: Optional[Dict[str, str]] = None) -> str:
    """Get span ID from headers or create a new one."""
    if headers:
        normalized_headers = {k.lower(): v for k, v in headers.items()}
        for header in (SPAN_ID_HEADER, "x-b3-spanid"):
            header_lower = header.lower()
            if header_lower in normalized_headers and normalized_headers[header_lower]:
                return normalized_headers[header_lower]
    return generate_span_id()


def get_correlation_headers() -> Dict[str, str]:
    """
    Get headers dict with correlation ID for outgoing requests.
    
    Returns headers with X-Correlation-ID, X-Request-ID, and X-Trace-ID
    all set to the current correlation ID for maximum compatibility.
    """
    correlation_id = get_correlation_id()
    if not correlation_id:
        correlation_id = generate_correlation_id()
        set_correlation_id(correlation_id)
    
    return {
        CORRELATION_ID_HEADER: correlation_id,
        REQUEST_ID_HEADER: correlation_id,
        TRACE_ID_HEADER: correlation_id,
    }


class CorrelationIdFilter(logging.Filter):
    """
    Logging filter that adds correlation_id to log records.
    
    Usage:
        handler.addFilter(CorrelationIdFilter())
        
    Then in your log format:
        "%(correlation_id)s - %(message)s"
    """
    
    def filter(self, record: logging.LogRecord) -> bool:
        record.correlation_id = get_correlation_id() or generate_correlation_id()
        return True


class TraceContextFilter(logging.Filter):
    """Ensure trace/span context always exists on log records."""

    def filter(self, record: logging.LogRecord) -> bool:
        try:
            record.trace_id = get_or_create_trace_id() or generate_trace_id()
        except Exception:
            record.trace_id = generate_trace_id()
        try:
            record.span_id = get_or_create_span_id() or generate_span_id()
        except Exception:
            record.span_id = generate_span_id()
        return True


class CorrelationIdMiddleware:
    """
    FastAPI/Starlette middleware for correlation ID and app name management.
    
    - Extracts correlation ID from incoming request headers
    - Generates new correlation ID if not present
    - Extracts app name from configurable header (default: X-App-Name)
    - Adds correlation ID to response headers
    - Sets correlation ID and app name in context for the duration of the request
    
    Usage:
        app.add_middleware(CorrelationIdMiddleware)
    """
    
    def __init__(self, app):
        self.app = app
        # Import here to avoid circular imports
        import os
        self.app_name_header = os.getenv("PHTN_APP_NAME_HEADER", "X-App-Name")
    
    async def __call__(self, scope, receive, send):
        if scope["type"] not in ("http", "websocket"):
            await self.app(scope, receive, send)
            return
        
        # Extract headers from scope
        headers = dict(scope.get("headers", []))
        # Decode header names and values
        decoded_headers = {
            k.decode() if isinstance(k, bytes) else k: 
            v.decode() if isinstance(v, bytes) else v 
            for k, v in headers.items()
        }
        
        # Get or create correlation ID
        correlation_id = get_or_create_correlation_id(decoded_headers)
        
        # Extract app name from configurable header (v7)
        app_name = None
        app_name_header_lower = self.app_name_header.lower()
        normalized_headers = {k.lower(): v for k, v in decoded_headers.items()}
        if app_name_header_lower in normalized_headers:
            app_name = normalized_headers[app_name_header_lower]
            # Import and set app name in context
            try:
                from .phtn_agent_id import set_app_name
                if app_name:
                    set_app_name(app_name)
                    logger.debug(f"App name from header {self.app_name_header}: {app_name}")
            except ImportError:
                pass
        
        # Wrapper to add correlation ID to response headers
        async def send_wrapper(message):
            if message["type"] == "http.response.start":
                headers = list(message.get("headers", []))
                # Add correlation ID headers to response
                headers.append((CORRELATION_ID_HEADER.encode(), correlation_id.encode()))
                headers.append((REQUEST_ID_HEADER.encode(), correlation_id.encode()))
                message["headers"] = headers
            await send(message)
        
        try:
            await self.app(scope, receive, send_wrapper)
        finally:
            # Clear correlation ID after request
            clear_correlation_id()
            # Clear app name after request
            try:
                from .phtn_agent_id import set_app_name
                set_app_name("")
            except ImportError:
                pass


def with_correlation_id(func):
    """
    Decorator to ensure a correlation ID exists for the duration of the function.
    
    Usage:
        @with_correlation_id
        async def my_function():
            # correlation_id is available via get_correlation_id()
            pass
    """
    @wraps(func)
    async def async_wrapper(*args, **kwargs):
        # Ensure we have a correlation ID
        if not get_correlation_id():
            set_correlation_id(generate_correlation_id())
        return await func(*args, **kwargs)
    
    @wraps(func)
    def sync_wrapper(*args, **kwargs):
        # Ensure we have a correlation ID
        if not get_correlation_id():
            set_correlation_id(generate_correlation_id())
        return func(*args, **kwargs)
    
    import asyncio
    if asyncio.iscoroutinefunction(func):
        return async_wrapper
    return sync_wrapper


# Convenience function for httpx client
def inject_correlation_headers(headers: Optional[Dict[str, str]] = None) -> Dict[str, str]:
    """
    Inject correlation ID headers into an existing headers dict.
    
    Args:
        headers: Existing headers dict (optional)
        
    Returns:
        Headers dict with correlation ID headers added
    """
    result = dict(headers) if headers else {}
    result.update(get_correlation_headers())
    return result

