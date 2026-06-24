#!/usr/bin/env python3
"""
PHTN Observability Logger for Super Agent Framework
Sends logs directly to Elasticsearch in OTEL format for:
- System metrics → Prometheus
- Cost/usage metrics → InfluxDB  
- Logs & traces → Elasticsearch
- Azure File Share for centralized log storage
"""

import json
import logging
import psutil
import socket
from datetime import datetime
from typing import Dict, Any, Optional
from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────
# Per-1K-token pricing table (USD). Keep in sync with the sub-agents'
# observability/otel_logging.py (PRs #19-26). Used to split a single LLM
# call's cost into `input_cost` and `output_cost` for FinOps dashboards.
# ──────────────────────────────────────────────────────────────────────────
DEFAULT_PRICING_PER_1K_TOKENS: Dict[str, Dict[str, float]] = {
    # OpenAI
    "gpt-4o":              {"input": 0.0025,   "output": 0.01},
    "gpt-4o-mini":         {"input": 0.00015,  "output": 0.0006},
    "gpt-4o-2024-08-06":   {"input": 0.0025,   "output": 0.01},
    "gpt-4-turbo":         {"input": 0.01,     "output": 0.03},
    "gpt-4":               {"input": 0.03,     "output": 0.06},
    "gpt-3.5-turbo":       {"input": 0.0005,   "output": 0.0015},
    "gpt-5":               {"input": 0.0025,   "output": 0.01},
    "gpt-5-mini":          {"input": 0.00025,  "output": 0.002},
    "o1":                  {"input": 0.015,    "output": 0.06},
    "o1-mini":             {"input": 0.003,    "output": 0.012},
    # Anthropic
    "claude-3-5-sonnet-20240620": {"input": 0.003,   "output": 0.015},
    "claude-3-opus-20240229":     {"input": 0.015,   "output": 0.075},
    "claude-3-sonnet-20240229":   {"input": 0.003,   "output": 0.015},
    "claude-3-haiku-20240307":    {"input": 0.00025, "output": 0.00125},
    # Gemini
    "gemini-1.5-pro":      {"input": 0.00125,  "output": 0.005},
    "gemini-1.5-flash":    {"input": 0.000075, "output": 0.0003},
    # Default fallback
    "default":             {"input": 0.0005,   "output": 0.0015},
}


def _calculate_token_cost_components_usd(
    *,
    model: str,
    prompt_tokens: int,
    completion_tokens: int,
    pricing: "Optional[Dict[str, Dict[str, float]]]" = None,
) -> "Dict[str, float]":
    """Split an LLM call's cost into input_cost / output_cost (USD).

    Mirrors sub-agents' otel_logging.py:_calculate_token_cost_components_usd
    (PRs #19-26). Uses exact model match -> prefix match -> default fallback.
    """
    if not model:
        return {"input_cost": 0.0, "output_cost": 0.0}
    table = pricing or DEFAULT_PRICING_PER_1K_TOKENS
    rates = table.get(model)
    if rates is None:
        for k, v in table.items():
            if k != "default" and (model.startswith(k) or k.startswith(model.split("-")[0])):
                rates = v
                break
    if rates is None:
        rates = table.get("default", {"input": 0.0, "output": 0.0})
    pt = max(int(prompt_tokens or 0), 0)
    ct = max(int(completion_tokens or 0), 0)
    input_cost = (pt / 1000.0) * float(rates.get("input", 0.0))
    output_cost = (ct / 1000.0) * float(rates.get("output", 0.0))
    return {"input_cost": float(input_cost), "output_cost": float(output_cost)}


class PHTNObservabilityLogger:
    """
    Logger that sends Super Agent logs to PHTN Observability Platform
    
    Features:
    - Logs → Elasticsearch (phtn-agent-logs-*)
    - System metrics (CPU, memory, disk, network) for Prometheus
    - Cost/usage metrics (tokens, cost) for InfluxDB
    - Trace context for distributed tracing
    """
    
    def __init__(
        self,
        es_url: str = "http://localhost:9200",
        customer_id: str = "gsk",
        agent_name: str = "super-agent",
        agent_id: str = None,
        tenant_id: str = "gsk",
        environment: str = "production",
        buffer_size: int = 100,
        azure_fileshare_enabled: bool = False,
        azure_connection_string: str = None,
        azure_share_name: str = None,
        azure_directory_name: str = "",
        azure_file_name: str = "trace.log",
        azure_buffer_size: int = 10,
        azure_log_format: str = "json",
        azure_ssl_verify: bool = True
    ):
        """
        Initialize PHTN Observability Logger
        
        Args:
            es_url: Elasticsearch URL
            customer_id: Customer ID (e.g., 'gsk')
            agent_name: Agent name (e.g., 'super-agent')
            agent_id: Unique agent ID (auto-generated if None)
            tenant_id: Tenant ID for multi-tenancy
            environment: Environment (production, staging, dev)
            buffer_size: Number of logs to buffer before bulk send
            azure_fileshare_enabled: Enable Azure File Share logging
            azure_connection_string: Azure Storage connection string
            azure_share_name: Azure File Share name
            azure_directory_name: Directory path in file share
            azure_file_name: Log file name
            azure_buffer_size: Buffer size for Azure File Share
            azure_log_format: Log format for Azure ('json' or 'text')
            azure_ssl_verify: Whether to verify SSL certificates
        """
        self.es = Elasticsearch([es_url])
        self.customer_id = customer_id
        self.agent_name = agent_name
        self.agent_id = agent_id or f"{agent_name}-{socket.gethostname()}"
        self.tenant_id = tenant_id
        self.environment = environment
        self.buffer_size = buffer_size
        self.buffer = []
        
        # Azure File Share configuration
        self.azure_fileshare_enabled = azure_fileshare_enabled
        self.azure_handler = None
        
        # Get process for system metrics
        try:
            self.process = psutil.Process()
        except Exception as e:
            logger.warning(f"⚠️  Could not initialize psutil: {e}")
            self.process = None
        
        # Test connection
        try:
            if self.es.ping():
                logger.info(f"✅ Connected to Elasticsearch: {es_url}")
            else:
                logger.error(f"❌ Cannot ping Elasticsearch: {es_url}")
        except Exception as e:
            logger.error(f"❌ Failed to connect to Elasticsearch: {e}")
            raise
        
        # Initialize Azure File Share handler if enabled
        if azure_fileshare_enabled and azure_connection_string and azure_share_name:
            try:
                from observability.azure_fileshare_handler import get_azure_fileshare_handler
                
                self.azure_handler = get_azure_fileshare_handler(
                    connection_string=azure_connection_string,
                    share_name=azure_share_name,
                    directory_name=azure_directory_name,
                    file_name=azure_file_name,
                    buffer_size=azure_buffer_size,
                    log_format=azure_log_format,
                    ssl_verify=azure_ssl_verify
                )
                
                # Add handler to root logger
                logging.getLogger().addHandler(self.azure_handler)
                logger.info(f"✅ Azure File Share logging enabled: {azure_share_name}/{azure_directory_name}/{azure_file_name}")
            except Exception as e:
                logger.error(f"❌ Failed to initialize Azure File Share handler: {e}")
                self.azure_fileshare_enabled = False
    
    def get_system_metrics(self) -> Dict[str, Any]:
        """
        Get current system metrics for Prometheus
        
        Returns:
            Dict with CPU, memory, disk, network metrics
        """
        if not self.process:
            return {}
        
        try:
            # CPU metrics
            cpu_percent = self.process.cpu_percent(interval=0.1)
            
            # Memory metrics
            memory_info = self.process.memory_info()
            memory_percent = self.process.memory_percent()
            
            # Disk I/O
            try:
                disk_io = psutil.disk_io_counters()
                disk_read_bytes = disk_io.read_bytes if disk_io else 0
                disk_write_bytes = disk_io.write_bytes if disk_io else 0
            except:
                disk_read_bytes = 0
                disk_write_bytes = 0
            
            # Network I/O
            try:
                net_io = psutil.net_io_counters()
                net_rx_bytes = net_io.bytes_recv if net_io else 0
                net_tx_bytes = net_io.bytes_sent if net_io else 0
            except:
                net_rx_bytes = 0
                net_tx_bytes = 0
            
            # Active connections
            try:
                active_connections = len(self.process.connections())
            except:
                active_connections = 0
            
            return {
                "agent_cpu_usage": cpu_percent,
                "agent_memory_usage_mb": memory_info.rss / (1024 * 1024),
                "agent_memory_usage_percent": memory_percent,
                "agent_disk_read_bytes": disk_read_bytes,
                "agent_disk_write_bytes": disk_write_bytes,
                "agent_network_rx_bytes": net_rx_bytes,
                "agent_network_tx_bytes": net_tx_bytes,
                "agent_active_connections": active_connections,
            }
        except Exception as e:
            logger.error(f"Error getting system metrics: {e}")
            return {}
    
    def log_agent_request(
        self,
        request_id: str,
        method: str,
        endpoint: str,
        status: int,
        latency_ms: float,
        agent_type: str = "super-agent",
        model: Optional[str] = None,
        prompt_tokens: Optional[int] = None,
        completion_tokens: Optional[int] = None,
        total_tokens: Optional[int] = None,
        cost: Optional[float] = None,
        input_cost: Optional[float] = None,
        output_cost: Optional[float] = None,
        input_data: Optional[str] = None,
        output_data: Optional[str] = None,
        error: Optional[str] = None,
        metadata: Optional[Dict] = None,
        trace_id: Optional[str] = None,
        span_id: Optional[str] = None,
        parent_span_id: Optional[str] = None,
        x_phtnai_id: Optional[str] = None,
    ):
        """
        Log a Super Agent request to Elasticsearch in OTEL format
        
        Args:
            request_id: Unique request ID
            method: HTTP method (GET, POST, etc.) or agent action
            endpoint: API endpoint or agent task
            status: HTTP status code or agent status (200=success, 500=error)
            latency_ms: Request latency in milliseconds
            agent_type: Type of agent (super-agent, sub-agent, etc.)
            model: LLM model name (if LLM was used)
            prompt_tokens: Number of prompt tokens (for LLM)
            completion_tokens: Number of completion tokens (for LLM)
            total_tokens: Total tokens (for LLM)
            cost: Total request cost in USD (for LLM)
            input_cost: Input/prompt cost in USD (for LLM)
            output_cost: Output/completion cost in USD (for LLM)
            input_data: Input/prompt data (for LLM)
            output_data: Output/completion data (for LLM)
            error: Error message if any
            metadata: Additional metadata (e.g., task details, inputs, outputs)
            trace_id: Distributed trace ID
            span_id: Span ID
            parent_span_id: Parent span ID (for nested operations)
            x_phtnai_id: X-PHTN-Agent-ID header value (18 pipe-separated fields)
        """
        timestamp = datetime.utcnow().isoformat() + "Z"
        
        # Get system metrics
        system_metrics = self.get_system_metrics()
        
        # Determine log type
        log_type = "llm_gateway" if model else "api_gateway"
        
        # Parse X-PHTN-Agent-ID (v8 format: 18 fields)
        phtnai_fields = {}
        if x_phtnai_id:
            from core.phtn_agent_id import parse_phtn_agent_id
            parsed = parse_phtn_agent_id(x_phtnai_id)
            phtnai_fields = {
                "phtnai_tenant_group_id": parsed.get("tenant_group", ""),
                "phtnai_tenant_id": parsed.get("tenant", ""),
                "phtnai_domain_id": parsed.get("domain", ""),
                "phtnai_team_id": parsed.get("team", ""),
                "phtnai_project_id": parsed.get("project", ""),
                "phtnai_user_id": parsed.get("user", ""),
                "phtnai_agent_type": parsed.get("agent_type", ""),
                "phtnai_super_agent_id": parsed.get("super_agent_id", ""),
                "phtnai_sub_agent_id": parsed.get("sub_agent_id", ""),
                "phtnai_agent_id": parsed.get("agent_id", ""),
                "phtnai_agent_instance_id": parsed.get("agent_instance_id", ""),
                "phtnai_super_agent_instance_id": parsed.get("super_agent_instance_id", ""),
                "phtnai_sub_agent_instance_id": parsed.get("sub_agent_instance_id", ""),
                "phtnai_agent_name": parsed.get("agent_name", ""),
                "phtnai_app_name": parsed.get("app_name", ""),
                "phtnai_environment": parsed.get("environment", ""),
                "phtnai_correlation_id": parsed.get("correlation_id", ""),
                "phtnai_trace_id": parsed.get("trace_id", ""),
                "phtnai_span_id": parsed.get("span_id", ""),
                "phtnai_hop_count": parsed.get("hop_count", "1"),
                "phtnai_capability_id": parsed.get("capability_id", ""),
                "phtnai_skill_id": parsed.get("skill_id", ""),
            }
        
        # Build OTEL log document
        log_doc = {
            "@timestamp": timestamp,
            "customer_id": self.customer_id,
            "log_type": log_type,
            "service_name": self.agent_name,
            "agent_name": self.agent_name,
            "agent_id": self.agent_id,
            "agent_type": agent_type,
            
            # Request details
            "request_id": request_id,
            "method": method,
            "endpoint": endpoint,
            "status": status,
            "latency_ms": latency_ms,
            
            # Trace context
            "trace_id": trace_id or request_id,
            "span_id": span_id or f"span-{request_id}",
            "parent_span_id": parent_span_id,
            
            # X-Phtnai-ID fields
            **phtnai_fields,
            
            # System metrics (for Prometheus)
            **system_metrics,
            
            # Error handling
            "error": error,
            "has_error": error is not None,
            
            # Metadata
            "metadata": metadata or {},
        }
        
        # ──────────────────────────────────────────────────────────────
        # Canonical FinOps log shape (matches web_face_detection_agent +
        # sub-agents PRs #19-26). For llm_gateway: real tokens + split
        # input/output cost + raw input/output payloads. For api_gateway:
        # explicit zeros so non-LLM HTTP traffic never bleeds stale tokens
        # from a previous LLM call (Issue #2 — token bleed).
        # ──────────────────────────────────────────────────────────────
        if log_type == "llm_gateway" and model:
            pt = int(prompt_tokens or 0)
            ct = int(completion_tokens or 0)
            tt = int(total_tokens or (pt + ct))

            # Compute split costs from per-1K pricing if caller didn't pass them
            ic = input_cost
            oc = output_cost
            if ic is None or oc is None:
                split = _calculate_token_cost_components_usd(
                    model=model, prompt_tokens=pt, completion_tokens=ct,
                )
                if ic is None:
                    ic = split["input_cost"]
                if oc is None:
                    oc = split["output_cost"]

            total_cost = cost if cost is not None else (float(ic or 0.0) + float(oc or 0.0))

            log_doc.update({
                "model": model,
                "prompt_tokens": pt,
                "completion_tokens": ct,
                "total_tokens": tt,
                "input_cost": float(ic or 0.0),
                "output_cost": float(oc or 0.0),
                "cost": float(total_cost or 0.0),
                "input": input_data,
                "output": output_data,
            })
        else:
            log_doc.update({
                "prompt_tokens": 0,
                "completion_tokens": 0,
                "total_tokens": 0,
                "input_cost": 0.0,
                "output_cost": 0.0,
                "cost": 0.0,
                "input": input_data,
                "output": output_data,
            })
        
        # Add to buffer
        self.buffer.append({
            "_index": f"phtn-agent-logs-{self.customer_id}",
            "_source": log_doc
        })
        
        logger.debug(f"📝 Buffered log: {request_id} (buffer size: {len(self.buffer)})")
        
        # Flush if buffer is full
        if len(self.buffer) >= self.buffer_size:
            self.flush()
    
    def flush(self):
        """Flush buffered logs to Elasticsearch"""
        if not self.buffer:
            return
        
        try:
            success, failed = bulk(self.es, self.buffer, raise_on_error=False)
            logger.info(f"📤 Flushed {success} logs to Elasticsearch")
            if failed:
                logger.warning(f"⚠️  {len(failed)} logs failed to index")
            self.buffer = []
        except Exception as e:
            logger.error(f"❌ Failed to flush logs: {e}")
            # Keep buffer for retry
    
    def close(self):
        """Close logger and flush remaining logs"""
        self.flush()
        
        # Close Azure File Share handler if enabled
        if self.azure_handler:
            try:
                self.azure_handler.close()
                logger.info("✅ Azure File Share handler closed")
            except Exception as e:
                logger.error(f"❌ Failed to close Azure File Share handler: {e}")
        
        logger.info("✅ PHTN Observability Logger closed")
    
    def __enter__(self):
        """Context manager entry"""
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        """Context manager exit"""
        self.close()


# Singleton instance
_logger_instance: Optional[PHTNObservabilityLogger] = None


def get_phtn_logger(**kwargs) -> PHTNObservabilityLogger:
    """
    Get or create singleton PHTN logger instance
    
    Usage:
        logger = get_phtn_logger(
            es_url="http://localhost:9200",
            customer_id="gsk",
            agent_name="super-agent"
        )
    """
    global _logger_instance
    if _logger_instance is None:
        _logger_instance = PHTNObservabilityLogger(**kwargs)
    return _logger_instance

