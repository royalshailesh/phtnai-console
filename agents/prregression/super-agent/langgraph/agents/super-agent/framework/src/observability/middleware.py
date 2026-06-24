#!/usr/bin/env python3
"""
PHTN Observability Middleware for Super Agent
Automatically logs all FastAPI requests to PHTN Observability Platform
"""

import time
import uuid
import logging
from typing import Callable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from .phtn_logger import get_phtn_logger
from core.phtn_agent_id import PHTN_AGENT_ID_HEADER, parse_phtn_agent_id

logger = logging.getLogger(__name__)


class PHTNObservabilityMiddleware(BaseHTTPMiddleware):
    """
    FastAPI middleware that automatically logs all requests to PHTN Observability
    
    Features:
    - Automatic request/response logging
    - System metrics capture (CPU, memory, network)
    - Trace context propagation
    - LLM cost tracking (if model info in response)
    """
    
    def __init__(
        self,
        app: ASGIApp,
        es_url: str = "http://localhost:9200",
        customer_id: str = "gsk",
        agent_name: str = "super-agent",
        enabled: bool = True
    ):
        """
        Initialize PHTN Observability Middleware
        
        Args:
            app: FastAPI application
            es_url: Elasticsearch URL
            customer_id: Customer ID
            agent_name: Agent name
            enabled: Enable/disable logging (default: True)
        """
        super().__init__(app)
        self.enabled = enabled
        
        if self.enabled:
            try:
                self.logger = get_phtn_logger(
                    es_url=es_url,
                    customer_id=customer_id,
                    agent_name=agent_name
                )
                logger.info(f"✅ PHTN Observability Middleware initialized for {agent_name}")
            except Exception as e:
                logger.error(f"❌ Failed to initialize PHTN logger: {e}")
                self.enabled = False
        else:
            logger.info("⏸️  PHTN Observability Middleware disabled")
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Process request and log to PHTN Observability"""
        
        # Skip if disabled
        if not self.enabled:
            return await call_next(request)
        
        # Skip health check and static files
        if request.url.path in ["/health", "/metrics", "/favicon.ico"] or \
           request.url.path.startswith("/static/") or \
           request.url.path.startswith("/dashboard/"):
            return await call_next(request)
        
        # Generate request ID
        request_id = str(uuid.uuid4())
        
        # Get trace context from headers
        trace_id = request.headers.get("X-Trace-Id") or \
                   request.headers.get("X-Correlation-Id") or \
                   request_id
        
        span_id = f"span-{request_id}"
        parent_span_id = request.headers.get("X-Parent-Span-Id")
        
        # Get X-PHTN-Agent-ID from headers and parse all 18 fields
        x_phtnai_id = request.headers.get(PHTN_AGENT_ID_HEADER) or \
                      "unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown|unknown"
        
        # Parse the 18-field X-PHTN-Agent-ID header
        parsed_phtn_id = parse_phtn_agent_id(x_phtnai_id)
        
        # Start timing
        start_time = time.time()
        
        # Process request
        try:
            response = await call_next(request)
            status = response.status_code
            error = None
        except Exception as e:
            status = 500
            error = str(e)
            # Re-raise to let FastAPI handle it
            raise
        finally:
            # Calculate latency
            latency_ms = (time.time() - start_time) * 1000
            
            # Extract metadata from request
            metadata = {
                "path": request.url.path,
                "query_params": dict(request.query_params),
                "client_host": request.client.host if request.client else "unknown",
                "user_agent": request.headers.get("user-agent", "unknown"),
                # Include all 18 X-PHTN-Agent-ID fields
                "tenant_group": parsed_phtn_id.get("tenant_group", ""),
                "tenant": parsed_phtn_id.get("tenant", ""),
                "domain": parsed_phtn_id.get("domain", ""),
                "team": parsed_phtn_id.get("team", ""),
                "project": parsed_phtn_id.get("project", ""),
                "user": parsed_phtn_id.get("user", ""),
                "agent_type": parsed_phtn_id.get("agent_type", "SUPER-AGENT"),
                "super_agent_id": parsed_phtn_id.get("super_agent_id", ""),
                "sub_agent_id": parsed_phtn_id.get("sub_agent_id", ""),
                "super_agent_instance_id": parsed_phtn_id.get("super_agent_instance_id", ""),
                "sub_agent_instance_id": parsed_phtn_id.get("sub_agent_instance_id", ""),
                "app_name": parsed_phtn_id.get("app_name", ""),
                "environment": parsed_phtn_id.get("environment", ""),
                "capability_id": parsed_phtn_id.get("capability_id", ""),
                "skill_id": parsed_phtn_id.get("skill_id", "")
            }
            
            # Check if this is an LLM request (look for model in path or headers)
            model = None
            prompt_tokens = None
            completion_tokens = None
            total_tokens = None
            cost = None
            input_cost = None
            output_cost = None
            input_data = None
            output_data = None
            
            # Try to extract LLM info from path
            if "/chat/completions" in request.url.path or "/completions" in request.url.path or "/test-llm" in request.url.path:
                # This is likely an LLM request
                # You can extract model from request body if needed
                # For now, we'll mark it as LLM request
                metadata["request_type"] = "llm"
            
            # Log to PHTN Observability
            try:
                self.logger.log_agent_request(
                    request_id=request_id,
                    method=request.method,
                    endpoint=request.url.path,
                    status=status,
                    latency_ms=latency_ms,
                    agent_type=parsed_phtn_id.get("agent_type", "SUPER-AGENT"),
                    model=model,
                    prompt_tokens=prompt_tokens,
                    completion_tokens=completion_tokens,
                    total_tokens=total_tokens,
                    cost=cost,
                    input_cost=input_cost,
                    output_cost=output_cost,
                    input_data=input_data,
                    output_data=output_data,
                    error=error,
                    metadata=metadata,
                    trace_id=trace_id,
                    span_id=span_id,
                    parent_span_id=parent_span_id,
                    x_phtnai_id=x_phtnai_id
                )
            except Exception as e:
                logger.error(f"❌ Failed to log request to PHTN: {e}")
        
        return response

