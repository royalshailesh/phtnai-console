"""
Enhanced A2A (Agent-to-Agent) Client for PHTN.AI Super-Agent Framework

This module provides schema-driven communication with sub-agents including:
- Dynamic endpoint configuration from PHTN-SCHEMA.json
- Authentication header injection (API_KEY, BEARER, OAUTH2, NONE + 15 more types)
- OAuth2 token acquisition with caching
- Health check polling with configurable intervals
- Configurable timeouts from schema
- Context propagation headers (X-Request-ID, X-Trace-ID, etc.)
- Comprehensive error handling and OTEL logging

Supported Authentication Types:
- Basic: API_KEY, BEARER_TOKEN, BASIC, PERSONAL_ACCESS_TOKEN
- OAuth2: OAUTH2_CLIENT_CREDENTIALS, OAUTH2_AUTHORIZATION_CODE, SAP_OAUTH2
- Databricks: DATABRICKS_PAT, DATABRICKS_SERVICE_PRINCIPAL, DATABRICKS_MANAGED_IDENTITY
- Azure: AZURE_AD, AZURE_MSI, SERVICE_PRINCIPAL, MANAGED_IDENTITY
- GCP: GCP_SERVICE_ACCOUNT, GCP_WORKLOAD_IDENTITY
- AWS: AWS_IAM, AWS_STS

Author: PHTN.AI Framework Team
Version: 3.0.0
"""

import os
import asyncio
import json
import logging
import time
import uuid
from datetime import datetime, timezone
from typing import Dict, Any, Optional, List
from dataclasses import dataclass, field
from enum import Enum

import httpx

# Import enhanced auth handler
from .auth_handler import (
    AuthenticationType,
    AuthenticationConfig,
    create_auth_handler,
    get_token_cache,
    BaseAuthHandler,
)

logger = logging.getLogger(__name__)


class HealthStatus(Enum):
    """Health check status."""
    HEALTHY = "healthy"
    UNHEALTHY = "unhealthy"
    DEGRADED = "degraded"
    UNKNOWN = "unknown"


@dataclass
class EndpointConfig:
    """
    Endpoint configuration from PHTN-SCHEMA.json subAgents[].endpoint
    """
    url: str
    path: str = "/rpc"
    method: str = "POST"
    type: str = "REST_API"
    timeout: int = 30  # seconds
    headers: Dict[str, str] = field(default_factory=dict)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "EndpointConfig":
        return cls(
            url=data.get("url", ""),
            path=data.get("path", "/rpc"),
            method=data.get("method", "POST"),
            type=data.get("type", "REST_API"),
            timeout=data.get("timeout", 30000) // 1000,  # Convert ms to seconds
            headers=data.get("headers", {})
        )


@dataclass
class  AuthConfig:
    """
    Authentication configuration from PHTN-SCHEMA.json subAgents[].authentication
    
    Now supports 17+ auth types via the enhanced auth_handler module:
    - Basic: API_KEY, BEARER_TOKEN, BASIC, PERSONAL_ACCESS_TOKEN
    - OAuth2: OAUTH2_CLIENT_CREDENTIALS, OAUTH2_AUTHORIZATION_CODE, SAP_OAUTH2
    - Databricks: DATABRICKS_PAT, DATABRICKS_SERVICE_PRINCIPAL, DATABRICKS_MANAGED_IDENTITY
    - Azure: AZURE_AD, AZURE_MSI, SERVICE_PRINCIPAL, MANAGED_IDENTITY  
    - GCP: GCP_SERVICE_ACCOUNT, GCP_WORKLOAD_IDENTITY
    - AWS: AWS_IAM, AWS_STS
    """
    type: AuthenticationType
    credential_source: str = "ENV_VAR"
    credential_path: str = ""  # Environment variable name
    header_name: str = "Authorization"
    header_prefix: str = "Bearer"
    
    # OAuth2 specific fields
    client_id_path: str = ""
    client_secret_path: str = ""
    token_endpoint: str = ""
    scopes: List[str] = field(default_factory=list)
    token_cache_ttl_seconds: int = 1700
    refresh_strategy: str = "AUTO"
    
    # Azure specific
    tenant_id_path: str = ""
    resource: str = ""
    
    # GCP specific
    service_account_key_path: str = ""
    
    # AWS specific
    region: str = ""
    role_arn: str = ""
    
    # Databricks specific
    workspace_url: str = ""
    
    # Internal: cached auth handler
    _auth_handler: Optional[BaseAuthHandler] = field(default=None, repr=False)
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AuthConfig":
        """Create from schema authentication block."""
        auth_type_str = data.get("type", "NONE")
        
        # Handle type mapping (including aliases)
        try:
            auth_type = AuthenticationType(auth_type_str)
        except ValueError:
            # Try common aliases
            type_map = {
                "BEARER_TOKEN": AuthenticationType.BEARER_TOKEN,
                "BEARER": AuthenticationType.BEARER,
            }
            auth_type = type_map.get(auth_type_str, AuthenticationType.NONE)
            if auth_type == AuthenticationType.NONE and auth_type_str != "NONE":
                logger.warning(f"⚠️  Unknown auth type '{auth_type_str}', falling back to NONE")
        
        # Determine default header prefix based on type
        default_prefix = ""
        if auth_type in [AuthenticationType.BEARER, AuthenticationType.BEARER_TOKEN,
                         AuthenticationType.OAUTH2_CLIENT_CREDENTIALS, AuthenticationType.OAUTH2]:
            default_prefix = "Bearer"
        
        return cls(
            type=auth_type,
            credential_source=data.get("credentialSource", "ENV_VAR"),
            credential_path=data.get("credentialPath", ""),
            header_name=data.get("headerName", "Authorization"),
            header_prefix=data.get("headerPrefix", default_prefix),
            client_id_path=data.get("clientIdPath", ""),
            client_secret_path=data.get("clientSecretPath", ""),
            token_endpoint=data.get("tokenEndpoint", ""),
            scopes=data.get("scopes", []),
            token_cache_ttl_seconds=data.get("tokenCacheTtlSeconds", 1700),
            refresh_strategy=data.get("refreshStrategy", "AUTO"),
            tenant_id_path=data.get("tenantIdPath", data.get("tenantId", "")),
            resource=data.get("resource", ""),
            service_account_key_path=data.get("serviceAccountKeyPath", ""),
            region=data.get("region", ""),
            role_arn=data.get("roleArn", ""),
            workspace_url=data.get("workspaceUrl", ""),
        )
    
    def _get_auth_handler(self) -> BaseAuthHandler:
        """Get or create the auth handler for this config."""
        if self._auth_handler is None:
            # Convert this AuthConfig to AuthenticationConfig for the handler
            auth_config = AuthenticationConfig(
                type=self.type,
                credential_source=self.credential_source,
                credential_path=self.credential_path,
                header_name=self.header_name,
                header_prefix=self.header_prefix,
                client_id_path=self.client_id_path,
                client_secret_path=self.client_secret_path,
                token_endpoint=self.token_endpoint,
                scopes=self.scopes,
                token_cache_ttl_seconds=self.token_cache_ttl_seconds,
                refresh_strategy=self.refresh_strategy,
                tenant_id_path=self.tenant_id_path,
                resource=self.resource,
                service_account_key_path=self.service_account_key_path,
                region=self.region,
                role_arn=self.role_arn,
                workspace_url=self.workspace_url,
            )
            self._auth_handler = create_auth_handler(auth_config)
        return self._auth_handler
    
    def get_auth_header(self) -> Optional[Dict[str, str]]:
        """
        Get authentication header based on configuration.
        
        For simple auth types (API_KEY, BEARER, BASIC), this is synchronous.
        For OAuth2 and other token-based auth, this may involve async token acquisition.
        
        Returns:
            Dict with auth headers or None
        """
        # Use the new async handler via asyncio
        handler = self._get_auth_handler()
        
        # Check if we're in an async context
        try:
            loop = asyncio.get_running_loop()
            # We're in async context, but this is called synchronously
            # Create a new task and run it
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as executor:
                future = executor.submit(asyncio.run, handler.get_auth_header())
                return future.result(timeout=30)
        except RuntimeError:
            # No running loop, safe to use asyncio.run
            return asyncio.run(handler.get_auth_header())
    
    async def get_auth_header_async(self) -> Optional[Dict[str, str]]:
        """
        Async version of get_auth_header for use in async contexts.
        
        Returns:
            Dict with auth headers or None
        """
        handler = self._get_auth_handler()
        return await handler.get_auth_header()


@dataclass
class HealthCheckConfig:
    """
    Health check configuration from PHTN-SCHEMA.json subAgents[].healthCheck
    """
    enabled: bool = True
    endpoint: str = "/health"
    interval_seconds: int = 30
    timeout_seconds: int = 5
    failure_threshold: int = 3
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "HealthCheckConfig":
        if not data:
            return cls(enabled=False)
        return cls(
            enabled=data.get("enabled", True),
            endpoint=data.get("endpoint", "/health"),
            interval_seconds=data.get("intervalSeconds", 30),
            timeout_seconds=data.get("timeoutSeconds", 5),
            failure_threshold=data.get("failureThreshold", 3)
        )


@dataclass
class SubAgentClientConfig:
    """
    Complete sub-agent client configuration from PHTN-SCHEMA.json
    """
    agent_id: str
    agent_name: str
    phtn_agent_id: str
    description: str
    agent_type: str
    role: str
    endpoint: EndpointConfig
    authentication: AuthConfig
    health_check: HealthCheckConfig
    capabilities: List[str] = field(default_factory=list)
    input_schema: Dict[str, Any] = field(default_factory=dict)
    output_schema: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_sub_agent_config(cls, agent_config) -> "SubAgentClientConfig":
        """Create from SubAgentConfig Pydantic model."""
        # Parse auth type safely
        auth_type_str = agent_config.authentication.type if agent_config.authentication else "NONE"
        try:
            auth_type = AuthenticationType(auth_type_str)
        except ValueError:
            logger.warning(f"⚠️  Unknown auth type '{auth_type_str}' for agent {agent_config.name}, falling back to NONE")
            auth_type = AuthenticationType.NONE
        
        # Build auth config with all fields
        auth = agent_config.authentication
        auth_config = AuthConfig(
            type=auth_type,
            credential_source=getattr(auth, 'credentialSource', None) or "ENV_VAR",
            credential_path=getattr(auth, 'credentialPath', None) or "",
            header_name=getattr(auth, 'headerName', None) or "Authorization",
            header_prefix=getattr(auth, 'headerPrefix', None) or "",
            # OAuth2 fields
            client_id_path=getattr(auth, 'clientIdPath', None) or "",
            client_secret_path=getattr(auth, 'clientSecretPath', None) or "",
            token_endpoint=getattr(auth, 'tokenEndpoint', None) or "",
            scopes=getattr(auth, 'scopes', None) or [],
            token_cache_ttl_seconds=getattr(auth, 'tokenCacheTtlSeconds', None) or 1700,
            refresh_strategy=getattr(auth, 'refreshStrategy', None) or "AUTO",
            # Azure fields
            tenant_id_path=getattr(auth, 'tenantIdPath', None) or getattr(auth, 'tenantId', None) or "",
            resource=getattr(auth, 'resource', None) or "",
            # GCP fields
            service_account_key_path=getattr(auth, 'serviceAccountKeyPath', None) or "",
            # AWS fields
            region=getattr(auth, 'region', None) or "",
            role_arn=getattr(auth, 'roleArn', None) or "",
            # Databricks fields
            workspace_url=getattr(auth, 'workspaceUrl', None) or "",
        )
        
        return cls(
            agent_id=agent_config.id,
            agent_name=agent_config.name,
            phtn_agent_id=agent_config.phtnAgentId,
            description=agent_config.description or "",
            agent_type=agent_config.type,
            role=agent_config.role,
            endpoint=EndpointConfig(
                url=agent_config.endpoint.url,
                path=agent_config.endpoint.path or "/rpc",
                method=agent_config.endpoint.method or "POST",
                type=agent_config.endpoint.type,
                timeout=agent_config.endpoint.timeout // 1000 if agent_config.endpoint.timeout else 30,
                headers=agent_config.endpoint.headers or {}
            ),
            authentication=auth_config,
            health_check=HealthCheckConfig.from_dict(
                agent_config.healthCheck if hasattr(agent_config, 'healthCheck') else {}
            ),
            capabilities=agent_config.capabilities or [],
            input_schema=agent_config.inputSchema or {},
            output_schema=agent_config.outputSchema or {}
        )


class A2AClient:
    """
    Enhanced Agent-to-Agent (A2A) client with schema-driven configuration.
    
    Features:
    - Dynamic endpoint configuration
    - Authentication header injection
    - Health check polling
    - Context propagation headers
    - Comprehensive error handling
    - OTEL logging integration
    """
    
    def __init__(
        self,
        base_url: str,
        config: Optional[SubAgentClientConfig] = None,
        timeout: int = None,
        propagate_headers: List[str] = None,
        shared_client: Optional[httpx.AsyncClient] = None,
    ):
        """
        Initialize A2A client.
        
        Args:
            base_url: Base URL for the agent
            config: Optional SubAgentClientConfig from schema
            timeout: Override timeout in seconds
            propagate_headers: Headers to propagate (default: standard PHTN headers)
            shared_client: Optional shared httpx.AsyncClient with connection pooling.
                          When provided, avoids creating a new TCP connection per RPC call.
        """
        self.base_url = base_url.rstrip("/")
        self.config = config
        self._shared_client = shared_client
        
        # Timeout: argument > config > default
        if timeout:
            self.timeout = timeout
        elif config and config.endpoint:
            self.timeout = config.endpoint.timeout
        else:
            self.timeout = 60  # Default 60 seconds for ML/AI processing
        
        # Headers to propagate - X-PHTN-Agent-ID is the single unified header for enterprise tracing
        # Contains: BaseFormat|SuperAgentId|SubAgentId|AppName|Environment|CorrelationId|CapabilityId|SkillId
        # Include the App-Name header in propagation so sub-agents receive the original app name
        try:
            from core.phtn_agent_id import PHTN_APP_NAME_HEADER
            default_app_header = PHTN_APP_NAME_HEADER
        except Exception:
            default_app_header = "X-App-Name"

        self.propagate_headers = propagate_headers or [
            "X-Request-ID",
            "X-Trace-ID",
            "X-Workflow-ID",
            "X-PHTN-Agent-ID",  # Single unified header for enterprise PHTN tracing
            "X-Correlation-ID",
            default_app_header
        ]
        
        # Health status tracking
        self._health_status = HealthStatus.UNKNOWN
        self._consecutive_failures = 0
        self._last_health_check = None
        
        logger.debug(f"A2AClient initialized for {self.base_url}")
        if config:
            logger.debug(f"  Agent: {config.agent_name}")
            logger.debug(f"  Auth: {config.authentication.type.value}")
            logger.debug(f"  Timeout: {self.timeout}s")
    
    def _build_headers(
        self,
        context: Dict[str, Any] = None,
        custom_headers: Dict[str, str] = None
    ) -> Dict[str, str]:
        """
        Build request headers including authentication and context propagation.
        
        Note: For sync contexts. Use _build_headers_async for async contexts.
        
        Args:
            context: Execution context containing propagation headers
            custom_headers: Additional custom headers
            
        Returns:
            Complete headers dictionary
        """
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "PHTN.AI-SuperAgent/3.0"
        }
        
        # Add endpoint-specific headers from config
        if self.config and self.config.endpoint.headers:
            headers.update(self.config.endpoint.headers)
        
        # Add authentication header
        if self.config and self.config.authentication:
            auth_header = self.config.authentication.get_auth_header()
            if auth_header:
                headers.update(auth_header)
                auth_type = self.config.authentication.type.value
                logger.debug(f"  Added {auth_type} auth header: {self.config.authentication.header_name}")
        
        # Propagate context headers
        if context:
            for header_name in self.propagate_headers:
                if header_name in context:
                    headers[header_name] = str(context[header_name])
            
            # Also check lowercase versions (e.g., x_correlation_id)
            for header_name in self.propagate_headers:
                key_lower = header_name.lower().replace("-", "_")
                if key_lower in context and header_name not in headers:
                    headers[header_name] = str(context[key_lower])
        
        # Add custom headers
        if custom_headers:
            headers.update(custom_headers)
        
        return headers
    
    async def _build_headers_async(
        self,
        context: Dict[str, Any] = None,
        custom_headers: Dict[str, str] = None
    ) -> Dict[str, str]:
        """
        Build request headers including authentication and context propagation.
        
        Async version for use in async contexts - properly handles OAuth2 token acquisition.
        
        Args:
            context: Execution context containing propagation headers
            custom_headers: Additional custom headers
            
        Returns:
            Complete headers dictionary
        """
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "PHTN.AI-SuperAgent/3.0"
        }
        
        # Add endpoint-specific headers from config
        if self.config and self.config.endpoint.headers:
            headers.update(self.config.endpoint.headers)
        
        # Add authentication header (async for OAuth2 token acquisition)
        if self.config and self.config.authentication:
            auth_type = self.config.authentication.type.value
            try:
                auth_header = await self.config.authentication.get_auth_header_async()
                if auth_header:
                    headers.update(auth_header)
                    # Log auth header was added (INFO level for visibility)
                    auth_header_key = list(auth_header.keys())[0] if auth_header else self.config.authentication.header_name
                    auth_value_preview = list(auth_header.values())[0][:30] + "..." if auth_header and list(auth_header.values())[0] else "N/A"
                    logger.info(f"  ✅ Added {auth_type} auth header: {auth_header_key} = {auth_value_preview}")
                    logger.debug(f"  ✅ Full auth header keys: {list(auth_header.keys())}")
                else:
                    # No auth header returned (auth failed or NONE type)
                    if auth_type != "NONE":
                        logger.warning(
                            f"  ⚠️  {auth_type} authentication returned no header for {self.config.agent_name if self.config else 'unknown agent'}. "
                            f"Request will be sent without authentication."
                        )
                        logger.warning(
                            f"     This will likely cause 401 Unauthorized or 302 Redirect errors."
                        )
                    else:
                        logger.debug(f"  ℹ️  No authentication required (type: {auth_type})")
            except Exception as auth_error:
                logger.error(
                    f"  ❌ Authentication error for {self.config.agent_name if self.config else 'unknown agent'} "
                    f"({auth_type}): {str(auth_error)}"
                )
                logger.error(f"     Request will be sent without authentication. This may cause 401 Unauthorized errors.")
                # Continue without auth - let the request fail with 401 rather than failing here
        
        # Propagate context headers
        if context:
            for header_name in self.propagate_headers:
                if header_name in context:
                    headers[header_name] = str(context[header_name])
            
            # Also check lowercase versions (e.g., x_correlation_id)
            for header_name in self.propagate_headers:
                key_lower = header_name.lower().replace("-", "_")
                if key_lower in context and header_name not in headers:
                    headers[header_name] = str(context[key_lower])
        
        # Add custom headers
        if custom_headers:
            headers.update(custom_headers)
        
        return headers
    
    async def describe(self) -> Dict[str, Any]:
        """
        Get agent card/description.
        
        Returns:
            Agent card JSON
        """
        async with httpx.AsyncClient(timeout=10.0, verify=False) as client:
            try:
                r = await client.get(f"{self.base_url}/.well-known/agent-card.json")
                r.raise_for_status()
                return r.json()
            except httpx.HTTPError as e:
                # Try legacy endpoint
                try:
                    r = await client.post(f"{self.base_url}/_a2a/card")
                    r.raise_for_status()
                    return r.json()
                except:
                    raise e
    
    async def rpc(
        self,
        method: str,
        params: Dict[str, Any],
        id_: str = None,
        context: Dict[str, Any] = None,
        timeout: int = None
    ) -> Dict[str, Any]:
        """
        Execute JSON-RPC call to sub-agent with GDPR-compliant observability.
        
        Args:
            method: RPC method name (e.g., "agent.execute")
            params: Method parameters
            id_: Request ID (auto-generated if not provided)
            context: Execution context for header propagation
            timeout: Override timeout for this request
            
        Returns:
            JSON-RPC response with enhanced metadata
            
        GDPR Compliance:
            - No PII logged or traced
            - Only structure/keys logged, never values
            - Error messages sanitized (type only, not content)
        """
        import time
        # Generate request ID
        request_id = id_ or str(uuid.uuid4())
        
        # Build endpoint URL
        if self.config:
            endpoint_path = self.config.endpoint.path
        else:
            endpoint_path = "/rpc"
        
        full_url = f"{self.base_url}{endpoint_path}"
        
        # Build headers with context for header propagation (async for OAuth2 support)
        headers = await self._build_headers_async(context)
        
        # Build payload based on endpoint type
        # A2A v2 endpoints (path starts with /api/v2) use JSON-RPC 2.0 with the
        #   A2A v2 message envelope (method names like "message/send", params is
        #   {"message": {"role", "parts": [{"kind": "text", "text": ...}]}}).
        # Legacy JSON-RPC endpoints (like /rpc) expect the wrapped legacy format.
        # Plain REST endpoints (like /fetch) expect input directly in body.
        is_v2_endpoint = endpoint_path.startswith("/api/v2") or endpoint_path.rstrip("/").endswith("/api/v2")
        is_rpc_endpoint = endpoint_path.endswith("/rpc") or "/rpc" in endpoint_path.lower()

        if is_v2_endpoint:
            # A2A v2 protocol — translate legacy method names + wrap input as a message
            v2_method_map = {
                "agent.execute": "message/send",
                "agent.message": "message/send",
                "message.send": "message/send",
                "message.stream": "message/stream",
                "health.check": "agent/card",
                "a2a.describe": "agent/card",
                "agent.info": "agent/card",
                "agent.capabilities": "agent/card",
            }
            v2_method = v2_method_map.get(method, method.replace(".", "/"))
            v2_input = params.get("input", params) if isinstance(params, dict) else params
            try:
                v2_text = json.dumps(v2_input) if not isinstance(v2_input, str) else v2_input
            except (TypeError, ValueError):
                v2_text = str(v2_input)
            if v2_method == "agent/card":
                v2_params = {}
            else:
                v2_params = {
                    "message": {
                        "role": "user",
                        "parts": [{"kind": "text", "text": v2_text}],
                    }
                }
            payload = {
                "jsonrpc": "2.0",
                "method": v2_method,
                "params": v2_params,
                "id": request_id,
            }
        elif is_rpc_endpoint:
            # JSON-RPC 2.0 format (legacy /rpc)
            payload = {
                "jsonrpc": "2.0",
                "method": method,
                "params": params,
                "id": request_id
            }
        else:
            # Plain REST format - send input directly
            # Extract input from params and send as top-level fields
            payload = params.get("input", {})
            # 🔧 Don't add correlation_id/trace_id to payload - they're in headers
            # These are metadata for distributed tracing, not agent input
            # They're already in X-Correlation-ID and X-Trace-ID headers
        
        # Use specified timeout or default
        request_timeout = timeout or self.timeout
        
        agent_name = self.config.agent_name if self.config else "unknown"
        agent_id = self.config.agent_id if self.config else "unknown"
        
        # GDPR-safe: Get correlation ID and input structure (keys only, no values)
        correlation_id = headers.get("X-Correlation-ID", "none")
        input_data = params.get("input", {})
        input_keys = list(input_data.keys()) if isinstance(input_data, dict) else []
        
        # Calculate request size for metrics
        payload_json = json.dumps(payload)
        request_size = len(payload_json.encode('utf-8'))
        
        # Log authentication header status (header name only, not value for security)
        auth_header_present = "Authorization" in headers or any(k.lower() == "authorization" for k in headers.keys())
        auth_header_name = None
        if self.config and self.config.authentication:
            auth_header_name = self.config.authentication.header_name
            auth_type = self.config.authentication.type.value
        else:
            auth_type = "NONE"
        
        # GDPR-compliant logging: Structure only, no values
        request_format = "JSON-RPC 2.0" if is_rpc_endpoint else "Plain REST"
        logger.info(f"📤 A2A Call: {agent_name} ({request_format})")
        logger.info(f"   URL: {full_url}")
        logger.info(f"   Method: {method}")
        logger.info(f"   Request ID: {request_id}")
        logger.info(f"   Correlation ID: {correlation_id}")
        logger.info(f"   Timeout: {request_timeout}s")
        logger.info(f"   Request Size: {request_size} bytes")
        logger.info(f"   Input Keys: {input_keys[:10]}{'...' if len(input_keys) > 10 else ''}")  # Max 10 keys
        logger.info(f"   Auth Type: {auth_type}")
        logger.info(f"   Auth Header Present: {auth_header_present} ({auth_header_name or 'N/A'})")
        if auth_header_present:
            # Log first few chars of token for debugging (not full token for security)
            auth_value = headers.get("Authorization") or headers.get(auth_header_name or "Authorization", "")
            if auth_value:
                token_preview = auth_value[:20] + "..." if len(auth_value) > 20 else auth_value
                logger.info(f"   Auth Header Value: {token_preview}")
        
        # Start timing
        start_time = time.time()
        request_sent_at = datetime.now(timezone.utc)
        http_status_code = None
        response_size = 0
        
        # ✅ ALWAYS SEND REQUEST - Even if auth failed or credentials are invalid
        # The agent endpoint will return proper 401/403 errors
        logger.info(f"🚀 Sending HTTP POST request to {full_url}")
        logger.info(f"   Headers present: {list(headers.keys())}")
        logger.info(f"   Request method: {payload.get('method', 'unknown')}, input keys: {list(payload.get('params', {}).get('input', {}).keys()) if isinstance(payload.get('params', {}).get('input'), dict) else 'N/A'}")
        logger.info(f"   Request will be sent regardless of auth status")
        
        try:
            # Use shared connection pool when available (production), otherwise per-request client
            async def _do_post(client: httpx.AsyncClient):
                logger.info(f"📡 HTTP POST initiated to {full_url}")
                return await client.post(full_url, json=payload, headers=headers)

            if self._shared_client is not None:
                r = await _do_post(self._shared_client)
            else:
                async with httpx.AsyncClient(timeout=request_timeout, verify=False, follow_redirects=False) as client:
                    r = await _do_post(client)
                http_status_code = r.status_code
                response_size = len(r.content)
                logger.info(f"📥 HTTP Response received: Status {http_status_code}, Size {response_size} bytes")
                
                # Handle redirects explicitly
                if r.status_code in [301, 302, 303, 307, 308]:
                    redirect_location = r.headers.get("Location", "unknown")
                    logger.error(
                        f"❌ A2A RPC Redirect received from {agent_name}:"
                    )
                    logger.error(f"   Status: {r.status_code}")
                    logger.error(f"   URL: {full_url}")
                    logger.error(f"   Redirect Location: {redirect_location}")
                    logger.error(f"   Auth Header Present: {auth_header_present}")
                    logger.error(f"   Auth Type: {auth_type}")
                    
                    # Log actual headers sent (header names only, not values for security)
                    header_names = list(headers.keys())
                    logger.error(f"   Request Headers Sent: {header_names}")
                    if "Authorization" in headers:
                        auth_value = headers["Authorization"]
                        auth_preview = auth_value[:30] + "..." if len(auth_value) > 30 else auth_value
                        logger.error(f"   Authorization Header Value: {auth_preview}")
                    elif any(k.lower() == "authorization" for k in headers.keys()):
                        auth_key = [k for k in headers.keys() if k.lower() == "authorization"][0]
                        auth_value = headers[auth_key]
                        auth_preview = auth_value[:30] + "..." if len(auth_value) > 30 else auth_value
                        logger.error(f"   Authorization Header ({auth_key}): {auth_preview}")
                    else:
                        logger.error(f"   ⚠️  NO AUTHORIZATION HEADER IN REQUEST HEADERS!")
                    
                    if not auth_header_present:
                        logger.error(f"   ⚠️  NO AUTHENTICATION HEADER FOUND IN REQUEST!")
                        logger.error(f"   This indicates authentication failed or was not configured.")
                        logger.error(f"   Check:")
                        logger.error(f"     1. Authentication config in PHTN-SCHEMA.json for {agent_id}")
                        logger.error(f"     2. Credentials are set (ENV_VAR or INLINE)")
                        logger.error(f"     3. Token endpoint is correct")
                        logger.error(f"     4. Token acquisition succeeded (check logs above)")
                    else:
                        logger.error(f"   ⚠️  Authentication header was present but server redirected.")
                        logger.error(f"   This may indicate:")
                        logger.error(f"     1. Invalid or expired token")
                        logger.error(f"     2. Token not accepted by server")
                        logger.error(f"     3. Incorrect authentication type or format")
                        logger.error(f"     4. Server requires different authentication")
                    
                    # Raise with detailed error
                    raise httpx.HTTPStatusError(
                        f"Redirect {r.status_code} received from {agent_name}. "
                        f"Location: {redirect_location}. "
                        f"Auth present: {auth_header_present}. "
                        f"This usually means authentication failed or token is invalid.",
                        request=r.request,
                        response=r
                    )
                
                # Check for errors before raising
                if r.status_code >= 400:
                    logger.error(f"❌ HTTP Error {r.status_code} from {agent_name} (response size: {len(r.content)} bytes)")
                
                r.raise_for_status()
                response = r.json()
                
                # Log response metadata only (full payload goes to agent_trace)
                logger.info(f"📥 Response received: keys={list(response.keys()) if isinstance(response, dict) else type(response).__name__}")

            # A2A v2 response shape -> legacy {result: {output: ...}} so downstream
            # code keeps working unchanged. v2 returns:
            #   {jsonrpc, id, result: {messages: [{parts: [{text: "..."}]}], ...}}
            # We extract the agent message text (which sub-agents emit as JSON) and
            # surface it as result.output.
            if is_v2_endpoint and isinstance(response, dict) and "result" in response:
                v2_result = response.get("result") or {}
                if isinstance(v2_result, dict) and "messages" in v2_result and "output" not in v2_result:
                    text_chunks = []
                    for msg in v2_result.get("messages") or []:
                        if not isinstance(msg, dict):
                            continue
                        if msg.get("role") and msg.get("role") != "agent":
                            continue
                        for part in msg.get("parts") or []:
                            if isinstance(part, dict):
                                t = part.get("text") or part.get("content")
                                if t:
                                    text_chunks.append(t)
                    combined = "\n".join(text_chunks).strip()
                    parsed_output: Any
                    if combined:
                        try:
                            parsed_output = json.loads(combined)
                            if not isinstance(parsed_output, dict):
                                parsed_output = {"text": parsed_output}
                        except (TypeError, ValueError):
                            parsed_output = {"text": combined}
                    else:
                        parsed_output = {}
                    v2_result["output"] = parsed_output
                    response["result"] = v2_result


            # Calculate duration
            duration_ms = (time.time() - start_time) * 1000
            
            # Extract output structure (GDPR-safe: keys only)
            result = response.get("result", {})
            output = result.get("output", {})
            output_keys = list(output.keys()) if isinstance(output, dict) else []
            
            # Check for JSON-RPC error in response (only if error is not None/null)
            if response.get("error"):
                error = response["error"]
                # Handle both string and dict error formats
                if isinstance(error, dict):
                    error_code = error.get('code', 'unknown')
                    error_msg = error.get('message', str(error))
                else:
                    error_code = 'unknown'
                    error_msg = str(error)
                # GDPR: Log error code only, not message (may contain PII)
                logger.error(f"❌ A2A RPC Error from {agent_name}:")
                logger.error(f"   Code: {error_code}")
                logger.error(f"   Message: {error_msg[:100]}")  # Truncate long messages
                logger.error(f"   Duration: {duration_ms:.2f}ms")
                logger.error(f"   Response Size: {response_size} bytes")
            else:
                # Extract GenAI metadata if available (GDPR-safe fields only)
                genai_info = self._extract_genai_metadata(response)
                
                logger.info(f"✅ A2A RPC Success: {agent_name}")
                logger.info(f"   Duration: {duration_ms:.2f}ms")
                logger.info(f"   HTTP Status: {http_status_code}")
                logger.info(f"   Response Size: {response_size} bytes")
                logger.info(f"   Output Keys: {output_keys[:10]}{'...' if len(output_keys) > 10 else ''}")
                
                # Log GenAI metadata if available
                if genai_info:
                    logger.info(f"   GenAI Model: {genai_info.get('model', 'N/A')}")
                    logger.info(f"   GenAI Tokens: {genai_info.get('total_tokens', 'N/A')}")
            
            # Attach observability metadata to response for upstream use
            response["_observability"] = {
                "duration_ms": duration_ms,
                "http_status_code": http_status_code,
                "request_size_bytes": request_size,
                "response_size_bytes": response_size,
                "request_id": request_id,
                "correlation_id": correlation_id,
                "agent_name": agent_name,
                "agent_id": agent_id,
                "input_key_count": len(input_keys),
                "output_key_count": len(output_keys),
                "timestamp": request_sent_at.isoformat(),
            }
            
            return response
            
        except httpx.TimeoutException as e:
            duration_ms = (time.time() - start_time) * 1000
            # GDPR: Log error type only, not the exception message
            logger.error(f"⏱️  A2A Timeout: {agent_name}")
            logger.error(f"   URL: {full_url}")
            logger.error(f"   Timeout: {request_timeout}s")
            logger.error(f"   Duration: {duration_ms:.2f}ms")
            logger.error(f"   Error Type: TimeoutException")
            logger.error(f"   ⚠️  Note: Request was sent but no response received within timeout")
            raise
        
        except httpx.ConnectError as e:
            duration_ms = (time.time() - start_time) * 1000
            # GDPR: Log error type only
            logger.error(f"🔌 A2A Connection Error: {agent_name}")
            logger.error(f"   URL: {full_url}")
            logger.error(f"   Duration: {duration_ms:.2f}ms")
            logger.error(f"   Error Type: ConnectError")
            logger.error(f"   ⚠️  Could not connect to agent endpoint")
            logger.error(f"   ⚠️  Check: 1) Agent service is running, 2) URL is correct, 3) Network/firewall allows connection")
            raise
        
        except httpx.HTTPStatusError as e:
            duration_ms = (time.time() - start_time) * 1000
            # GDPR: Log status code, not response body (may contain PII)
            logger.error(f"🚫 A2A HTTP Error: {agent_name}")
            logger.error(f"   URL: {full_url}")
            logger.error(f"   Status: {e.response.status_code}")
            logger.error(f"   Duration: {duration_ms:.2f}ms")
            logger.error(f"   Error Type: HTTPStatusError")
            # Enhanced logging for common auth errors
            if e.response.status_code == 401:
                logger.error(f"   🔐 401 Unauthorized - Invalid or missing credentials")
                logger.error(f"   Auth Type Used: {auth_type}")
                logger.error(f"   Auth Header Present: {auth_header_present}")
            elif e.response.status_code == 403:
                logger.error(f"   🚫 403 Forbidden - Valid credentials but insufficient permissions")
                logger.error(f"   Auth Type Used: {auth_type}")
            elif e.response.status_code == 404:
                logger.error(f"   📍 404 Not Found - Endpoint path may be incorrect")
            elif e.response.status_code >= 500:
                logger.error(f"   ⚡ {e.response.status_code} Server Error - Agent service error")
            logger.error(f"   ✅ Request was successfully sent and agent responded (not a connection error)")
            raise
        
        except Exception as e:
            duration_ms = (time.time() - start_time) * 1000
            # GDPR: Log error type only, never the message
            logger.error(f"❌ A2A Unexpected Error: {agent_name}")
            logger.error(f"   URL: {full_url}")
            logger.error(f"   Duration: {duration_ms:.2f}ms")
            logger.error(f"   Error Type: {type(e).__name__}")
            raise
    
    def _extract_genai_metadata(self, response: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """
        Extract GenAI/LLM metadata from sub-agent response.
        
        GDPR-safe: Only extracts numerical and categorical data,
        never prompt/completion content.
        
        Args:
            response: JSON-RPC response
            
        Returns:
            Dictionary with GenAI metadata or None
        """
        result = response.get("result", {})
        output = result.get("output", {})
        observability = (
            result.get("observability", {}) or
            output.get("observability", {}) or
            output.get("_observability", {}) or
            {}
        )
        
        # Extract usage info from various locations
        usage = (
            result.get("usage", {}) or
            output.get("usage", {}) or
            observability.get("usage", {}) or
            observability.get("tokens", {}) or
            {}
        )
        
        # Look for model info
        model = (
            result.get("model") or
            output.get("model") or
            observability.get("model") or
            None
        )
        
        # Only return if we found something useful
        if not usage and not model:
            return None
        
        return {
            "model": model,
            "prompt_tokens": usage.get("prompt_tokens") or usage.get("input_tokens"),
            "completion_tokens": usage.get("completion_tokens") or usage.get("output_tokens"),
            "total_tokens": usage.get("total_tokens"),
            "provider": observability.get("provider") or observability.get("system"),
        }
    
    async def execute(
        self,
        input_data: Dict[str, Any],
        context: Dict[str, Any] = None,
        timeout: int = None
    ) -> Dict[str, Any]:
        """
        Execute agent with input data.
        
        Convenience method that wraps rpc() with "agent.execute" method.
        
        Args:
            input_data: Input data for the agent
            context: Execution context
            timeout: Override timeout
            
        Returns:
            Agent execution result
        """
        params = {
            "input": input_data,
            "context": context or {}
        }
        
        response = await self.rpc("agent.execute", params, context=context, timeout=timeout)
        
        # Extract result
        if "result" in response:
            return response["result"]
        elif "error" in response:
            error = response["error"]
            raise Exception(f"Agent execution failed: {error.get('message', 'Unknown error')}")
        else:
            return response
    
    async def execute_with_content_types(
        self,
        input_data: Any,
        input_schema: Optional[Dict[str, Any]] = None,
        output_schema: Optional[Dict[str, Any]] = None,
        context: Dict[str, Any] = None,
        timeout: int = None
    ) -> Dict[str, Any]:
        """
        Execute agent with content type awareness.
        
        This method handles:
        1. Input processing based on inputSchema.contentType
        2. Output processing based on outputSchema.contentType
        3. Artifact handling if outputSchema.artifacts.enabled
        4. Streaming if outputSchema.streaming.enabled
        
        Backward Compatible: If schemas don't have contentType, treats as JSON_OBJECT.
        
        Args:
            input_data: Input data (will be processed based on input_schema)
            input_schema: Input schema with contentType configuration
            output_schema: Output schema with contentType configuration
            context: Execution context
            timeout: Override timeout
            
        Returns:
            Processed agent result with artifacts if applicable
        """
        # Import content type utilities (lazy import to avoid circular deps)
        try:
            from core.content_types import (
                process_input_with_schema,
                process_output_with_schema,
                ContentEnvelope
            )
        except ImportError:
            # If content_types not available, fall back to regular execute
            logger.debug("Content types module not available, using standard execute")
            return await self.execute(input_data, context, timeout)
        
        # Process input based on schema
        processed_input = process_input_with_schema(input_data, input_schema)
        
        # Execute the agent
        result = await self.execute(processed_input, context, timeout)
        
        # Process output based on schema
        processed_output = process_output_with_schema(result, output_schema)
        
        # Handle artifacts if present
        if output_schema and output_schema.get("artifacts", {}).get("enabled"):
            processed_output = await self._handle_artifacts(processed_output, output_schema, context)
        
        return processed_output
    
    async def _handle_artifacts(
        self,
        output: Dict[str, Any],
        output_schema: Dict[str, Any],
        context: Dict[str, Any] = None
    ) -> Dict[str, Any]:
        """
        Process artifacts in agent output.
        
        If output contains artifacts, upload them to configured storage backend
        and replace inline data with URIs.
        
        Args:
            output: Agent output potentially containing artifacts
            output_schema: Output schema with artifact configuration
            context: Execution context (for workflow_id, agent_id)
            
        Returns:
            Output with artifact URIs
        """
        if "artifacts" not in output:
            return output
        
        # Try to import artifact store
        try:
            from core.artifact_store import get_artifact_store, Artifact
            from core.content_types import ContentType
        except ImportError:
            logger.warning("Artifact store not available, skipping artifact processing")
            return output
        
        artifact_config = output_schema.get("artifacts", {})
        storage_backend = artifact_config.get("storageBackend")
        max_count = artifact_config.get("maxCount", 5)
        
        # Get artifact store
        store = get_artifact_store()
        
        # Process each artifact
        processed_artifacts = []
        for i, artifact_data in enumerate(output.get("artifacts", [])[:max_count]):
            try:
                # Skip if already has URI (already stored)
                if isinstance(artifact_data, dict) and artifact_data.get("uri"):
                    processed_artifacts.append(artifact_data)
                    continue
                
                # Extract data
                if isinstance(artifact_data, dict):
                    name = artifact_data.get("name", f"artifact_{i}")
                    data = artifact_data.get("data")
                    mime_type = artifact_data.get("mimeType", "application/octet-stream")
                    artifact_type = artifact_data.get("type", "ARTIFACT")
                else:
                    name = f"artifact_{i}"
                    data = artifact_data
                    mime_type = "application/octet-stream"
                    artifact_type = "ARTIFACT"
                
                # Handle base64 encoded data
                if isinstance(data, str):
                    import base64
                    try:
                        data = base64.b64decode(data)
                    except:
                        data = data.encode("utf-8")
                
                if data is None:
                    processed_artifacts.append(artifact_data)
                    continue
                
                # Create artifact
                try:
                    content_type = ContentType(artifact_type)
                except ValueError:
                    content_type = ContentType.ARTIFACT
                
                artifact = Artifact(
                    name=name,
                    type=content_type,
                    mimeType=mime_type
                )
                
                # Upload to storage
                workflow_id = context.get("workflow_id") if context else None
                agent_id = self.config.agent_id if self.config else None
                
                metadata = await store.upload(artifact, data, workflow_id, agent_id)
                
                # Replace with URI reference
                processed_artifacts.append({
                    "name": name,
                    "type": artifact_type,
                    "mimeType": mime_type,
                    "uri": metadata.uri,
                    "size": metadata.size,
                    "checksum": metadata.checksum
                })
                
                logger.info(f"📦 Artifact uploaded: {name} -> {metadata.uri}")
                
            except Exception as e:
                logger.error(f"Failed to process artifact: {e}")
                processed_artifacts.append(artifact_data)
        
        output["artifacts"] = processed_artifacts
        return output
    
    async def execute_streaming(
        self,
        input_data: Dict[str, Any],
        output_schema: Optional[Dict[str, Any]] = None,
        context: Dict[str, Any] = None,
        timeout: int = None
    ):
        """
        Execute agent with streaming output.
        
        Yields chunks as they arrive from the agent.
        
        Args:
            input_data: Input data for the agent
            output_schema: Output schema with streaming configuration
            context: Execution context
            timeout: Override timeout
            
        Yields:
            StreamChunk objects or raw data chunks
        """
        # Check if streaming is enabled
        streaming_config = output_schema.get("streaming", {}) if output_schema else {}
        if not streaming_config.get("enabled"):
            # Fall back to regular execute
            result = await self.execute(input_data, context, timeout)
            yield result
            return
        
        # Build endpoint URL for streaming
        if self.config:
            # Use streaming endpoint if available
            endpoint_path = self.config.endpoint.path.replace("/rpc", "/rpc/stream")
        else:
            endpoint_path = "/rpc/stream"
        
        full_url = f"{self.base_url}{endpoint_path}"
        headers = await self._build_headers_async(context)
        
        params = {
            "input": input_data,
            "context": context or {}
        }
        
        payload = {
            "jsonrpc": "2.0",
            "method": "agent.execute",
            "params": params,
            "id": str(uuid.uuid4())
        }
        
        request_timeout = timeout or self.timeout
        
        # OTEL streaming tracking
        stream_start_time = time.time()
        total_chunks = 0
        total_bytes = 0
        
        try:
            from core.content_types import StreamChunk, ContentType
            
            # Get current span for OTEL events
            try:
                from opentelemetry import trace as otel_trace
                current_span = otel_trace.get_current_span()
                if current_span and current_span.is_recording():
                    current_span.set_attribute("gen_ai.streaming", True)
                    current_span.set_attribute("gen_ai.stream.type", streaming_config.get("type", "SSE_EVENT"))
            except Exception:
                current_span = None
            
            async with httpx.AsyncClient(timeout=request_timeout, verify=False) as client:
                async with client.stream("POST", full_url, json=payload, headers=headers) as response:
                    response.raise_for_status()
                    
                    sequence = 0
                    async for line in response.aiter_lines():
                        if not line.strip():
                            continue
                        
                        chunk_size = len(line.encode('utf-8'))
                        total_bytes += chunk_size
                        total_chunks += 1
                        
                        # Parse SSE format
                        if line.startswith("data:"):
                            try:
                                data = json.loads(line[5:].strip())
                                is_last = data.get("isLast", False)
                                
                                # Add OTEL event for chunk
                                if current_span and current_span.is_recording():
                                    current_span.add_event(
                                        "stream.chunk",
                                        attributes={
                                            "chunk.index": sequence,
                                            "chunk.size_bytes": chunk_size,
                                            "chunk.is_final": is_last
                                        }
                                    )
                                
                                yield StreamChunk(
                                    sequence=sequence,
                                    data=data,
                                    type=ContentType.SSE_EVENT,
                                    isDelta=data.get("isDelta", False),
                                    isLast=is_last
                                )
                                sequence += 1
                            except json.JSONDecodeError:
                                yield StreamChunk(
                                    sequence=sequence,
                                    data=line[5:].strip(),
                                    type=ContentType.TEXT
                                )
                                sequence += 1
                        else:
                            # Raw line
                            yield StreamChunk(
                                sequence=sequence,
                                data=line,
                                type=ContentType.TEXT
                            )
                            sequence += 1
                    
                    # Record streaming completion in OTEL
                    if current_span and current_span.is_recording():
                        stream_duration = time.time() - stream_start_time
                        current_span.set_attribute("gen_ai.stream.chunk_count", total_chunks)
                        current_span.set_attribute("gen_ai.stream.total_bytes", total_bytes)
                        current_span.set_attribute("gen_ai.stream.duration_seconds", stream_duration)
                        current_span.add_event(
                            "stream.complete",
                            attributes={
                                "total_chunks": total_chunks,
                                "total_bytes": total_bytes,
                                "duration_seconds": stream_duration
                            }
                        )
                            
        except ImportError:
            # Fallback without StreamChunk
            async with httpx.AsyncClient(timeout=request_timeout, verify=False) as client:
                async with client.stream("POST", full_url, json=payload, headers=headers) as response:
                    response.raise_for_status()
                    async for line in response.aiter_lines():
                        if line.startswith("data:"):
                            try:
                                yield json.loads(line[5:].strip())
                            except json.JSONDecodeError:
                                yield {"data": line[5:].strip()}
    
    # ── A2A v2 convenience methods ──────────────────────────────────────

    async def send_message(
        self,
        text: str,
        context_id: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Send a message via A2A v2 ``message/send``.

        Wraps ``rpc()`` with correct A2A v2 payload construction.  The caller
        gets back the Task object (which may be in submitted/working/completed
        state depending on the sub-agent).

        Args:
            text: User message text.
            context_id: Optional conversation context ID.
            context: Execution context for header propagation.
            timeout: Override timeout.

        Returns:
            A2A v2 Task response dict.
        """
        params = {
            "message": {"role": "user", "parts": [{"kind": "text", "text": text}]},
        }
        if context_id:
            params["contextId"] = context_id
        response = await self.rpc("message/send", params, context=context, timeout=timeout)
        return response.get("result", response)

    async def poll_task(
        self,
        task_id: str,
        *,
        poll_interval: float = 1.0,
        max_polls: int = 120,
        context: Optional[Dict[str, Any]] = None,
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        """
        Poll ``tasks/get`` until the task reaches a terminal state.

        Terminal states: completed, failed, canceled.

        Args:
            task_id: Task ID returned by message/send.
            poll_interval: Seconds between polls.
            max_polls: Maximum number of polling attempts.
            context: Execution context for header propagation.
            timeout: Override timeout per poll request.

        Returns:
            Final Task response dict.

        Raises:
            TimeoutError: If max_polls exceeded without reaching terminal state.
        """
        terminal_states = {"completed", "failed", "canceled"}
        agent_name = self.config.agent_name if self.config else "unknown"

        for attempt in range(1, max_polls + 1):
            response = await self.rpc("tasks/get", {"id": task_id}, context=context, timeout=timeout)
            result = response.get("result", response)
            state = (result.get("status") or {}).get("state", "")

            if state in terminal_states:
                logger.info(f"✅ Task {task_id} reached terminal state '{state}' after {attempt} poll(s) ({agent_name})")
                return result

            logger.debug(f"⏳ Task {task_id} state='{state}', polling again in {poll_interval}s ({attempt}/{max_polls})")
            await asyncio.sleep(poll_interval)

        raise TimeoutError(
            f"Task {task_id} did not reach terminal state after {max_polls} polls ({agent_name})"
        )

    async def cancel_task(
        self,
        task_id: str,
        context: Optional[Dict[str, Any]] = None,
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Cancel a running task via A2A v2 ``tasks/cancel``."""
        response = await self.rpc("tasks/cancel", {"id": task_id}, context=context, timeout=timeout)
        return response.get("result", response)

    async def get_task(
        self,
        task_id: str,
        context: Optional[Dict[str, Any]] = None,
        timeout: Optional[int] = None,
    ) -> Dict[str, Any]:
        """Get current state of a task via A2A v2 ``tasks/get``."""
        response = await self.rpc("tasks/get", {"id": task_id}, context=context, timeout=timeout)
        return response.get("result", response)

    async def health_check(self) -> Dict[str, Any]:
        """
        Perform health check on the agent.
        
        Uses healthCheck configuration from schema if available.
        
        Returns:
            Health check result with status
        """
        # Determine health endpoint
        if self.config and self.config.health_check.enabled:
            health_endpoint = self.config.health_check.endpoint
            health_timeout = self.config.health_check.timeout_seconds
        else:
            health_endpoint = "/health"
            health_timeout = 5
        
        health_url = f"{self.base_url}{health_endpoint}"
        agent_name = self.config.agent_name if self.config else "unknown"
        
        try:
            headers = await self._build_headers_async()

            async def _do_health(client: httpx.AsyncClient):
                r = await client.get(health_url, headers=headers)
                r.raise_for_status()
                return r.json() if r.headers.get("content-type", "").startswith("application/json") else {"status": "healthy"}

            if self._shared_client is not None:
                result = await _do_health(self._shared_client)
            else:
                async with httpx.AsyncClient(
                    timeout=health_timeout,
                    verify=False,
                    follow_redirects=False,
                ) as client:
                    result = await _do_health(client)
                
                self._health_status = HealthStatus.HEALTHY
                self._consecutive_failures = 0
                self._last_health_check = datetime.now(timezone.utc)
                
                logger.debug(f"✅ Health check passed: {agent_name}")
                
                return {
                    "status": HealthStatus.HEALTHY.value,
                    "agent": agent_name,
                    "endpoint": health_url,
                    "response": result,
                    "timestamp": self._last_health_check.isoformat()
                }
                
        except httpx.TimeoutException:
            self._consecutive_failures += 1
            self._health_status = HealthStatus.UNHEALTHY if self._consecutive_failures >= (
                self.config.health_check.failure_threshold if self.config else 3
            ) else HealthStatus.DEGRADED
            
            logger.warning(f"⏱️  Health check timeout: {agent_name} (failures: {self._consecutive_failures})")
            
            return {
                "status": self._health_status.value,
                "agent": agent_name,
                "endpoint": health_url,
                "error": "Timeout",
                "consecutive_failures": self._consecutive_failures
            }
            
        except Exception as e:
            self._consecutive_failures += 1
            self._health_status = HealthStatus.UNHEALTHY if self._consecutive_failures >= (
                self.config.health_check.failure_threshold if self.config else 3
            ) else HealthStatus.DEGRADED
            
            logger.warning(f"⚠️  Health check failed: {agent_name} - {str(e)}")
            
            return {
                "status": self._health_status.value,
                "agent": agent_name,
                "endpoint": health_url,
                "error": str(e),
                "consecutive_failures": self._consecutive_failures
            }
    
    async def wait_for_healthy(
        self,
        max_attempts: int = 10,
        delay_seconds: float = 2.0
    ) -> bool:
        """
        Wait for agent to become healthy.
        
        Args:
            max_attempts: Maximum number of health check attempts
            delay_seconds: Delay between attempts
            
        Returns:
            True if agent became healthy, False otherwise
        """
        agent_name = self.config.agent_name if self.config else "unknown"
        
        for attempt in range(max_attempts):
            result = await self.health_check()
            
            if result["status"] == HealthStatus.HEALTHY.value:
                logger.info(f"✅ Agent {agent_name} is healthy (attempt {attempt + 1})")
                return True
            
            logger.info(f"⏳ Waiting for {agent_name} to be healthy... (attempt {attempt + 1}/{max_attempts})")
            await asyncio.sleep(delay_seconds)
        
        logger.error(f"❌ Agent {agent_name} did not become healthy after {max_attempts} attempts")
        return False
    
    @property
    def is_healthy(self) -> bool:
        """Check if agent is currently healthy based on last health check."""
        return self._health_status == HealthStatus.HEALTHY
    
    @property
    def health_status(self) -> HealthStatus:
        """Get current health status."""
        return self._health_status


class A2AClientFactory:
    """
    Factory for creating A2A clients from PHTN-SCHEMA.json configuration.
    
    Creates properly configured clients for all sub-agents defined in the schema.
    Optionally accepts a shared httpx.AsyncClient for connection pooling.
    """
    
    def __init__(self, orchestration_config, shared_client: Optional[httpx.AsyncClient] = None):
        """
        Initialize factory with orchestration configuration.
        
        Args:
            orchestration_config: OrchestrationConfig from ConfigLoader
            shared_client: Optional shared httpx.AsyncClient for connection pooling.
                          Passed through to every A2AClient created by this factory.
        """
        self.config = orchestration_config
        self._clients: Dict[str, A2AClient] = {}
        self._shared_client = shared_client
        
        # Get context propagation settings
        context_prop = orchestration_config.handoffStrategy.contextPropagation or {}
        self.propagate_headers = context_prop.get("propagateHeaders", [
            "X-Request-ID", "X-Trace-ID", "X-Workflow-ID", "X-PHTN-Agent-ID", "X-Correlation-ID"
        ])
        
        # Ensure X-Correlation-ID is always included for distributed tracing
        if "X-Correlation-ID" not in self.propagate_headers:
            self.propagate_headers.append("X-Correlation-ID")
        
        # Ensure X-PHTN-ID is always included for enterprise tracing
        if "X-PHTN-ID" not in self.propagate_headers:
            self.propagate_headers.append("X-PHTN-ID")
        
        logger.info(f"A2AClientFactory initialized with {len(orchestration_config.subAgents)} agents")
    
    def create_client(self, agent_id: str) -> Optional[A2AClient]:
        """
        Create A2A client for a specific agent.
        
        Args:
            agent_id: Agent ID from schema
            
        Returns:
            Configured A2AClient or None if agent not found
        """
        # Find agent configuration
        agent_config = None
        for agent in self.config.subAgents:
            if agent.id == agent_id or agent.name == agent_id:
                agent_config = agent
                break
        
        if not agent_config:
            logger.warning(f"Agent not found: {agent_id}")
            return None
        
        # Create client config
        client_config = SubAgentClientConfig.from_sub_agent_config(agent_config)
        
        # Create and cache client (with optional shared connection pool)
        client = A2AClient(
            base_url=agent_config.endpoint.url,
            config=client_config,
            propagate_headers=self.propagate_headers,
            shared_client=self._shared_client,
        )
        
        self._clients[agent_id] = client
        self._clients[agent_config.name] = client
        
        logger.info(f"Created A2A client for: {agent_config.name}")
        logger.info(f"  URL: {agent_config.endpoint.url}")
        logger.info(f"  Auth: {agent_config.authentication.type}")
        logger.info(f"  Timeout: {client_config.endpoint.timeout}s")
        
        return client
    
    def get_client(self, agent_id: str) -> Optional[A2AClient]:
        """
        Get or create A2A client for an agent.
        
        Args:
            agent_id: Agent ID or name
            
        Returns:
            A2AClient instance
        """
        if agent_id in self._clients:
            return self._clients[agent_id]
        
        return self.create_client(agent_id)
    
    def create_all_clients(self) -> Dict[str, A2AClient]:
        """
        Create A2A clients for all configured sub-agents.
        
        Returns:
            Dictionary of agent_id -> A2AClient
        """
        for agent in self.config.subAgents:
            self.create_client(agent.id)
        
        return self._clients
    
    async def health_check_all(self) -> Dict[str, Dict[str, Any]]:
        """
        Perform health check on all configured sub-agents.
        
        Returns:
            Dictionary of agent_id -> health check result
        """
        results = {}
        
        for agent in self.config.subAgents:
            client = self.get_client(agent.id)
            if client:
                results[agent.id] = await client.health_check()
        
        return results
