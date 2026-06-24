"""
Enhanced Authentication Handler for PHTN.AI Super-Agent Framework

Supports all authentication types defined in PHTNAI_ORCHESTRATION_SCHEMA_v3.json:
- API_KEY, BEARER_TOKEN, BASIC
- OAUTH2_CLIENT_CREDENTIALS, OAUTH2_AUTHORIZATION_CODE  
- DATABRICKS_PAT, DATABRICKS_SERVICE_PRINCIPAL, DATABRICKS_MANAGED_IDENTITY
- AZURE_AD, AZURE_MSI, SERVICE_PRINCIPAL, MANAGED_IDENTITY
- GCP_SERVICE_ACCOUNT, GCP_WORKLOAD_IDENTITY
- AWS_IAM, AWS_STS
- SAP_OAUTH2
- PERSONAL_ACCESS_TOKEN

Features:
- Token caching with configurable TTL
- Automatic token refresh before expiry
- Thread-safe token management
- Fallback to legacy auth types for backward compatibility

Author: PHTN.AI Framework Team
Version: 3.0.0
"""

import os
import asyncio
import base64
import hashlib
import json
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, Optional, Tuple
import threading

logger = logging.getLogger(__name__)


class AuthenticationType(Enum):
    """All authentication types supported by the framework."""
    # Basic types (existing - backward compatible)
    NONE = "NONE"
    API_KEY = "API_KEY"
    BEARER = "BEARER"
    BEARER_TOKEN = "BEARER_TOKEN"  # Alias for BEARER
    BASIC = "BASIC"
    
    # OAuth2 types
    OAUTH2 = "OAUTH2"  # Legacy generic OAuth2
    OAUTH2_CLIENT_CREDENTIALS = "OAUTH2_CLIENT_CREDENTIALS"
    OAUTH2_AUTHORIZATION_CODE = "OAUTH2_AUTHORIZATION_CODE"
    
    # Databricks
    DATABRICKS_PAT = "DATABRICKS_PAT"
    DATABRICKS_SERVICE_PRINCIPAL = "DATABRICKS_SERVICE_PRINCIPAL"
    DATABRICKS_MANAGED_IDENTITY = "DATABRICKS_MANAGED_IDENTITY"
    
    # Azure
    AZURE_AD = "AZURE_AD"
    AZURE_MSI = "AZURE_MSI"
    SERVICE_PRINCIPAL = "SERVICE_PRINCIPAL"
    MANAGED_IDENTITY = "MANAGED_IDENTITY"
    
    # GCP
    GCP_SERVICE_ACCOUNT = "GCP_SERVICE_ACCOUNT"
    GCP_WORKLOAD_IDENTITY = "GCP_WORKLOAD_IDENTITY"
    
    # AWS
    AWS_IAM = "AWS_IAM"
    AWS_STS = "AWS_STS"
    
    # SAP
    SAP_OAUTH2 = "SAP_OAUTH2"
    
    # Token-based
    PERSONAL_ACCESS_TOKEN = "PERSONAL_ACCESS_TOKEN"


@dataclass
class CachedToken:
    """Represents a cached authentication token."""
    access_token: str
    token_type: str = "Bearer"
    expires_at: Optional[datetime] = None
    refresh_token: Optional[str] = None
    scope: Optional[str] = None
    raw_response: Dict[str, Any] = field(default_factory=dict)
    
    def is_expired(self, buffer_seconds: int = 60) -> bool:
        """Check if token is expired or will expire within buffer."""
        if self.expires_at is None:
            return False  # No expiry set, assume valid
        return datetime.utcnow() >= (self.expires_at - timedelta(seconds=buffer_seconds))
    
    def remaining_seconds(self) -> Optional[int]:
        """Get remaining seconds until expiry."""
        if self.expires_at is None:
            return None
        delta = self.expires_at - datetime.utcnow()
        return max(0, int(delta.total_seconds()))


class TokenCache:
    """Thread-safe token cache with automatic expiry cleanup."""
    
    def __init__(self, default_ttl_seconds: int = 3600):
        self._cache: Dict[str, CachedToken] = {}
        self._lock = threading.RLock()
        self._default_ttl = default_ttl_seconds
    
    def _generate_key(self, auth_type: str, identifier: str) -> str:
        """Generate cache key from auth type and identifier."""
        raw = f"{auth_type}:{identifier}"
        return hashlib.sha256(raw.encode()).hexdigest()[:32]
    
    def get(self, auth_type: str, identifier: str) -> Optional[CachedToken]:
        """Get token from cache if valid."""
        key = self._generate_key(auth_type, identifier)
        with self._lock:
            token = self._cache.get(key)
            if token and not token.is_expired():
                logger.debug(f"🔑 Token cache HIT for {auth_type} (remaining: {token.remaining_seconds()}s)")
                return token
            elif token:
                logger.debug(f"🔑 Token cache EXPIRED for {auth_type}")
                del self._cache[key]
            return None
    
    def set(self, auth_type: str, identifier: str, token: CachedToken) -> None:
        """Store token in cache."""
        key = self._generate_key(auth_type, identifier)
        with self._lock:
            self._cache[key] = token
            logger.debug(f"🔑 Token cached for {auth_type} (expires in: {token.remaining_seconds()}s)")
    
    def invalidate(self, auth_type: str, identifier: str) -> None:
        """Invalidate a specific token."""
        key = self._generate_key(auth_type, identifier)
        with self._lock:
            if key in self._cache:
                del self._cache[key]
                logger.debug(f"🔑 Token invalidated for {auth_type}")
    
    def clear(self) -> None:
        """Clear all cached tokens."""
        with self._lock:
            self._cache.clear()
            logger.info("🔑 Token cache cleared")
    
    def cleanup_expired(self) -> int:
        """Remove all expired tokens. Returns count of removed tokens."""
        removed = 0
        with self._lock:
            expired_keys = [k for k, v in self._cache.items() if v.is_expired()]
            for key in expired_keys:
                del self._cache[key]
                removed += 1
        if removed:
            logger.debug(f"🔑 Cleaned up {removed} expired tokens")
        return removed


# Global token cache instance
_token_cache = TokenCache()


def get_token_cache() -> TokenCache:
    """Get the global token cache instance."""
    return _token_cache


@dataclass
class AuthenticationConfig:
    """
    Enhanced authentication configuration supporting all auth types.
    Parsed from PHTN-SCHEMA.json subAgents[].authentication
    """
    type: AuthenticationType
    credential_source: str = "ENV_VAR"
    
    # For API_KEY, BEARER, BASIC, PAT
    credential_path: str = ""
    header_name: str = "Authorization"
    header_prefix: str = ""
    
    # For OAuth2
    client_id_path: str = ""
    client_secret_path: str = ""
    token_endpoint: str = ""
    scopes: list = field(default_factory=list)
    token_cache_ttl_seconds: int = 1700  # ~28 minutes for typical 30-min tokens
    refresh_strategy: str = "AUTO"  # AUTO, MANUAL, NONE
    
    # For Azure
    tenant_id_path: str = ""
    resource: str = ""
    
    # For GCP
    service_account_key_path: str = ""
    project_id: str = ""
    
    # For AWS
    region: str = ""
    role_arn: str = ""
    
    # For Databricks
    workspace_url: str = ""
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AuthenticationConfig":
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
                "OAUTH2": AuthenticationType.OAUTH2_CLIENT_CREDENTIALS,  # Default OAuth2 to client credentials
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
            project_id=data.get("projectId", ""),
            region=data.get("region", ""),
            role_arn=data.get("roleArn", ""),
            workspace_url=data.get("workspaceUrl", ""),
        )


class BaseAuthHandler(ABC):
    """Base class for authentication handlers."""
    
    def __init__(self, config: AuthenticationConfig):
        self.config = config
        self.cache = get_token_cache()
    
    @abstractmethod
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        """Get authentication header(s) for request."""
        pass
    
    def _get_env_value(self, env_var: str) -> Optional[str]:
        """Get value from environment variable."""
        if not env_var:
            return None
        return os.getenv(env_var)
    
    def _get_credential_value(self, path_or_value: str) -> Optional[str]:
        """
        Get credential value based on credential_source.
        
        For ENV_VAR: Treats path_or_value as environment variable name
        For INLINE: Uses path_or_value as the actual credential value
        
        Args:
            path_or_value: Environment variable name or inline credential value
            
        Returns:
            Credential value or None
        """
        if not path_or_value:
            return None
        
        # Check credential source
        if self.config.credential_source == "INLINE":
            # Use value directly
            return path_or_value
        else:
            # Default to ENV_VAR - treat as environment variable name
            return self._get_env_value(path_or_value)


class NoAuthHandler(BaseAuthHandler):
    """Handler for no authentication."""
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        return None


class ApiKeyAuthHandler(BaseAuthHandler):
    """Handler for API Key authentication."""
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        credential = self._get_credential_value(self.config.credential_path)
        if not credential:
            logger.warning(f"⚠️  API Key not found in: {self.config.credential_path}")
            return None
        
        header_name = self.config.header_name or "X-API-Key"
        if self.config.header_prefix:
            return {header_name: f"{self.config.header_prefix} {credential}"}
        return {header_name: credential}


class BearerTokenAuthHandler(BaseAuthHandler):
    """Handler for Bearer Token authentication (static token from env or inline)."""
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        credential = self._get_credential_value(self.config.credential_path)
        if not credential:
            logger.warning(f"⚠️  Bearer token not found in: {self.config.credential_path}")
            return None
        
        header_name = self.config.header_name or "Authorization"
        prefix = self.config.header_prefix or "Bearer"
        return {header_name: f"{prefix} {credential}".strip()}


class BasicAuthHandler(BaseAuthHandler):
    """Handler for Basic authentication."""
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        credential = self._get_credential_value(self.config.credential_path)
        if not credential:
            logger.warning(f"⚠️  Basic auth credential not found in: {self.config.credential_path}")
            return None
        
        # Credential should be in format "username:password"
        encoded = base64.b64encode(credential.encode()).decode()
        return {self.config.header_name or "Authorization": f"Basic {encoded}"}


class OAuth2ClientCredentialsHandler(BaseAuthHandler):
    """
    Handler for OAuth2 Client Credentials flow.
    Used by: Amadeus, SAP, and other OAuth2-based APIs.
    """
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        # Get client credentials based on credential_source (ENV_VAR or INLINE)
        client_id = self._get_credential_value(self.config.client_id_path)
        client_secret = self._get_credential_value(self.config.client_secret_path)
        
        if not client_id or not client_secret:
            logger.warning(f"⚠️  OAuth2 credentials not found: "
                          f"client_id_path={self.config.client_id_path}, "
                          f"client_secret_path={self.config.client_secret_path}, "
                          f"credential_source={self.config.credential_source}")
            logger.warning(f"   Client ID present: {bool(client_id)}, Client Secret present: {bool(client_secret)}")
            if self.config.credential_source == "INLINE":
                logger.warning(f"   INLINE source: Values should be used directly from schema")
            else:
                logger.warning(f"   ENV_VAR source: Check environment variables are set")
            return None
        
        if not self.config.token_endpoint:
            logger.warning("⚠️  OAuth2 token endpoint not configured")
            return None
        
        # Check cache first
        cache_key = f"{client_id}@{self.config.token_endpoint}"
        cached_token = self.cache.get("OAUTH2_CLIENT_CREDENTIALS", cache_key)
        
        if cached_token and not cached_token.is_expired(buffer_seconds=60):
            token_preview = cached_token.access_token[:20] + "..." if len(cached_token.access_token) > 20 else cached_token.access_token
            logger.info(f"✅ Using cached OAuth2 token: {token_preview} (expires in {cached_token.remaining_seconds()}s)")
            auth_header = {
                self.config.header_name or "Authorization": 
                f"{cached_token.token_type} {cached_token.access_token}"
            }
            logger.debug(f"   Auth header key: {list(auth_header.keys())[0]}")
            return auth_header
        
        # Acquire new token
        logger.info(f"🔐 Cache miss - acquiring new OAuth2 token")
        token = await self._acquire_token(client_id, client_secret)
        if token:
            self.cache.set("OAUTH2_CLIENT_CREDENTIALS", cache_key, token)
            token_preview = token.access_token[:20] + "..." if len(token.access_token) > 20 else token.access_token
            logger.info(f"✅ OAuth2 token acquired and cached: {token_preview}")
            auth_header = {
                self.config.header_name or "Authorization": 
                f"{token.token_type} {token.access_token}"
            }
            logger.debug(f"   Auth header key: {list(auth_header.keys())[0]}")
            logger.debug(f"   Auth header value length: {len(token.access_token)}")
            return auth_header
        
        logger.error(f"❌ Failed to acquire OAuth2 token - returning None")
        return None
    
    async def _acquire_token(self, client_id: str, client_secret: str) -> Optional[CachedToken]:
        """Acquire new token from OAuth2 token endpoint."""
        import httpx
        
        logger.info(f"🔐 Acquiring OAuth2 token from: {self.config.token_endpoint}")
        logger.info(f"   Client ID: {client_id[:8]}... (length: {len(client_id)})")
        logger.info(f"   Client Secret: {'*' * min(8, len(client_secret))}... (length: {len(client_secret)})")
        
        try:
            # Disable redirect following for token acquisition
            async with httpx.AsyncClient(timeout=30.0, verify=False, follow_redirects=False) as client:
                # Standard OAuth2 client credentials request
                data = {
                    "grant_type": "client_credentials",
                    "client_id": client_id,
                    "client_secret": client_secret,
                }
                
                # Add scopes if specified
                if self.config.scopes:
                    data["scope"] = " ".join(self.config.scopes)
                
                logger.debug(f"   Token request data keys: {list(data.keys())}")
                
                response = await client.post(
                    self.config.token_endpoint,
                    data=data,
                    headers={"Content-Type": "application/x-www-form-urlencoded"}
                )
                
                # Handle redirects in token acquisition
                if response.status_code in [301, 302, 303, 307, 308]:
                    redirect_location = response.headers.get("Location", "unknown")
                    logger.error(f"❌ OAuth2 token endpoint redirected: {response.status_code}")
                    logger.error(f"   Token Endpoint: {self.config.token_endpoint}")
                    logger.error(f"   Redirect Location: {redirect_location}")
                    logger.error(f"   This indicates the token endpoint URL is incorrect or requires different authentication.")
                    return None
                
                response.raise_for_status()
                
                token_data = response.json()
                
                # Validate token response
                if "access_token" not in token_data:
                    logger.error(f"❌ OAuth2 token response missing access_token")
                    logger.error(f"   Response keys: {list(token_data.keys())}")
                    return None
                
                # Calculate expiry
                expires_in = token_data.get("expires_in", 3600)
                expires_at = datetime.utcnow() + timedelta(seconds=expires_in)
                
                access_token_preview = token_data["access_token"][:20] + "..." if len(token_data["access_token"]) > 20 else token_data["access_token"]
                logger.info(f"✅ OAuth2 token acquired successfully")
                logger.info(f"   Token preview: {access_token_preview}")
                logger.info(f"   Expires in: {expires_in}s")
                logger.info(f"   Token type: {token_data.get('token_type', 'Bearer')}")
                
                return CachedToken(
                    access_token=token_data["access_token"],
                    token_type=token_data.get("token_type", "Bearer"),
                    expires_at=expires_at,
                    scope=token_data.get("scope"),
                    raw_response=token_data
                )
                
        except httpx.HTTPStatusError as e:
            logger.error(f"❌ OAuth2 token request failed: HTTP {e.response.status_code}")
            logger.error(f"   Token Endpoint: {self.config.token_endpoint}")
            logger.error(f"   Response: {e.response.text[:500]}")
            if e.response.status_code == 401:
                logger.error(f"   ⚠️  401 Unauthorized - Check client_id and client_secret are correct")
            elif e.response.status_code == 404:
                logger.error(f"   ⚠️  404 Not Found - Check token endpoint URL is correct")
            return None
        except httpx.HTTPError as e:
            logger.error(f"❌ OAuth2 token request HTTP error: {type(e).__name__}: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"❌ OAuth2 token request error: {type(e).__name__}: {str(e)}")
            import traceback
            logger.debug(f"   Traceback: {traceback.format_exc()}")
            return None


class DatabricksPATHandler(BaseAuthHandler):
    """Handler for Databricks Personal Access Token."""
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        token = self._get_credential_value(self.config.credential_path)
        if not token:
            logger.warning(f"⚠️  Databricks PAT not found in: {self.config.credential_path}")
            return None
        
        return {"Authorization": f"Bearer {token}"}


class DatabricksServicePrincipalHandler(OAuth2ClientCredentialsHandler):
    """
    Handler for Databricks Service Principal authentication.
    Uses OAuth2 client credentials flow with Databricks-specific endpoint.
    
    Databricks token endpoint format: {workspace_url}/oidc/v1/token
    Workspace URL format: https://adb-{workspace-id}.azuredatabricks.net
    
    Important: Databricks requires Basic Authentication (client_id:client_secret) 
    for token acquisition, NOT form-encoded body credentials.
    
    This matches the Azure Databricks OAuth implementation pattern:
    - Use auth=(client_id, oauth_secret) for Basic Auth header
    - Send grant_type and scope in form data body
    - Receive Bearer token in response
    
    If tokenEndpoint is provided but doesn't end with /oidc/v1/token, it will be appended.
    If workspace_url is provided, it will be used to construct the token endpoint.
    """
    
    async def _acquire_token(self, client_id: str, client_secret: str) -> Optional[CachedToken]:
        """
        Acquire Databricks OAuth token using Basic Authentication.
        
        Matches Azure Databricks OAuth implementation:
        - Uses Basic Auth (client_id:client_secret) for authentication
        - Sends grant_type and scope in form data body
        - Returns Bearer token in response
        """
        import httpx
        
        logger.info(f"🔐 Acquiring Databricks token using Basic Auth from: {self.config.token_endpoint}")
        logger.info(f"   Client ID: {client_id[:8]}... (length: {len(client_id)})")
        logger.info(f"   Client Secret: {'*' * min(8, len(client_secret))}... (length: {len(client_secret)})")
        
        try:
            # Disable redirect following for token acquisition
            async with httpx.AsyncClient(timeout=30.0, verify=False, follow_redirects=False) as client:
                # Databricks OAuth token request format:
                # - Basic Auth: client_id:client_secret (via httpx auth parameter)
                # - Form data: grant_type, scope, expires_in
                # This matches: requests.post(url, data=token_data, auth=(client_id, oauth_secret))
                
                # Token request data (grant_type and scope in body, NOT client credentials)
                # Matches user's example: data={"grant_type": "client_credentials", "scope": "all-apis", "expires_in": token_expires_in}
                token_data = {
                    "grant_type": "client_credentials",
                }
                
                # Use scope from config if provided, otherwise default to "all-apis" for Databricks
                # This matches the user's example: scope="all-apis"
                if self.config.scopes and len(self.config.scopes) > 0:
                    # If scopes are provided in schema, use them (join with space if multiple)
                    token_data["scope"] = " ".join(self.config.scopes)
                else:
                    # Default to "all-apis" for Databricks (matches user's example)
                    token_data["scope"] = "all-apis"
                
                # Add expires_in if configured (optional)
                # Matches user's example: expires_in=token_expires_in (default "3600")
                if hasattr(self.config, 'token_cache_ttl_seconds') and self.config.token_cache_ttl_seconds:
                    token_data["expires_in"] = str(self.config.token_cache_ttl_seconds)
                else:
                    # Default to 3600s if not specified (matches user's example)
                    token_data["expires_in"] = "3600"
                
                logger.debug(f"   Token request data: grant_type={token_data['grant_type']}, scope={token_data['scope']}")
                
                # Use Basic Auth (client_id:client_secret) via httpx auth parameter
                # This creates: Authorization: Basic base64(client_id:client_secret)
                # Equivalent to: requests.post(url, auth=(client_id, client_secret))
                response = await client.post(
                    self.config.token_endpoint,
                    data=token_data,  # Form data (not JSON)
                    auth=(client_id, client_secret),  # Basic Auth header
                    headers={"Content-Type": "application/x-www-form-urlencoded"}
                )
                
                # Handle redirects in token acquisition
                if response.status_code in [301, 302, 303, 307, 308]:
                    redirect_location = response.headers.get("Location", "unknown")
                    logger.error(f"❌ Databricks token endpoint redirected: {response.status_code}")
                    logger.error(f"   Token Endpoint: {self.config.token_endpoint}")
                    logger.error(f"   Redirect Location: {redirect_location}")
                    logger.error(f"   This indicates the token endpoint URL is incorrect or requires different authentication.")
                    return None
                
                response.raise_for_status()
                
                token_response = response.json()
                
                # Validate token response
                if "access_token" not in token_response:
                    logger.error(f"❌ Databricks token response missing access_token")
                    logger.error(f"   Response keys: {list(token_response.keys())}")
                    logger.error(f"   Response: {token_response}")
                    return None
                
                oauth_token = token_response.get('access_token')
                if not oauth_token:
                    logger.error(f"❌ No access_token in Databricks response")
                    raise Exception("No access token returned from Databricks OAuth")
                
                # Calculate expiry
                expires_in = token_response.get("expires_in", 3600)
                if isinstance(expires_in, str):
                    expires_in = int(expires_in)
                expires_at = datetime.utcnow() + timedelta(seconds=expires_in)
                
                access_token_preview = oauth_token[:20] + "..." if len(oauth_token) > 20 else oauth_token
                logger.info(f"✅ Databricks OAuth token acquired successfully")
                logger.info(f"   Token preview: {access_token_preview}")
                logger.info(f"   Expires in: {expires_in}s")
                logger.info(f"   Token type: Bearer")
                
                return CachedToken(
                    access_token=oauth_token,
                    token_type="Bearer",  # Databricks always returns Bearer tokens
                    expires_at=expires_at,
                    scope=token_response.get("scope"),
                    raw_response=token_response
                )
                
        except httpx.HTTPStatusError as e:
            logger.error(f"❌ Databricks token request failed: HTTP {e.response.status_code}")
            logger.error(f"   Token Endpoint: {self.config.token_endpoint}")
            logger.error(f"   Response: {e.response.text[:500]}")
            if e.response.status_code == 401:
                logger.error(f"   ⚠️  401 Unauthorized - Check client_id (ADB_CLIENT_ID) and oauth_secret (ADB_OAUTH_SECRET) are correct")
            elif e.response.status_code == 404:
                logger.error(f"   ⚠️  404 Not Found - Check token endpoint URL is correct (should end with /oidc/v1/token)")
            return None
        except httpx.HTTPError as e:
            logger.error(f"❌ Databricks token request HTTP error: {type(e).__name__}: {str(e)}")
            return None
        except Exception as e:
            logger.error(f"❌ Databricks token request error: {type(e).__name__}: {str(e)}")
            import traceback
            logger.debug(f"   Traceback: {traceback.format_exc()}")
            return None
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        # Ensure token endpoint is properly formatted with /oidc/v1/token path
        if self.config.token_endpoint:
            # Normalize the token endpoint (remove trailing slashes)
            token_endpoint = self.config.token_endpoint.rstrip('/')
            
            # Check if token endpoint already has the path
            if not token_endpoint.endswith('/oidc/v1/token'):
                # Append the OIDC token endpoint path if missing
                self.config.token_endpoint = f"{token_endpoint}/oidc/v1/token"
                logger.info(f"🔐 Databricks token endpoint constructed: {self.config.token_endpoint}")
            else:
                # Already has the path, just normalize
                self.config.token_endpoint = token_endpoint
        elif self.config.workspace_url:
            # Build token endpoint from workspace URL
            workspace_url = self.config.workspace_url.rstrip('/')
            
            # Ensure workspace URL is the management plane URL (e.g., adb-xxx.azuredatabricks.net)
            # not the workspace apps URL (e.g., xxx.azure.databricksapps.com)
            if '.databricksapps.com' in workspace_url:
                # Convert apps URL to management plane URL
                # Example: car-rental-agent-230835765484143.3.azure.databricksapps.com
                #   -> adb-230835765484143.3.azuredatabricks.net
                try:
                    # Extract workspace ID from URL (e.g., 230835765484143.3)
                    import re
                    workspace_id_match = re.search(r'(\d+\.\d+)', workspace_url)
                    if workspace_id_match:
                        workspace_id = workspace_id_match.group(1)
                        workspace_url = f"https://adb-{workspace_id}.azuredatabricks.net"
                        logger.info(f"🔐 Converted Databricks apps URL to management URL: {workspace_url}")
                except Exception as e:
                    logger.warning(f"⚠️  Failed to convert Databricks apps URL: {e}")
            
            self.config.token_endpoint = f"{workspace_url}/oidc/v1/token"
            logger.info(f"🔐 Databricks token endpoint from workspace URL: {self.config.token_endpoint}")
        
        if not self.config.token_endpoint:
            logger.error("❌ Databricks Service Principal: token_endpoint not configured and workspace_url not available")
            return None
        
        # Validate token endpoint format
        if '/oidc/v1/token' not in self.config.token_endpoint:
            logger.error(f"❌ Databricks token endpoint must include /oidc/v1/token path: {self.config.token_endpoint}")
            return None
        
        # Get client credentials for OAuth2
        client_id = self._get_credential_value(self.config.client_id_path)
        client_secret = self._get_credential_value(self.config.client_secret_path)
        
        if not client_id or not client_secret:
            logger.error(
                f"❌ Databricks Service Principal credentials missing: "
                f"client_id={'present' if client_id else 'missing'}, "
                f"client_secret={'present' if client_secret else 'missing'}"
            )
            return None
        
        logger.info(f"🔐 Acquiring Databricks token for client_id: {client_id[:8]}...")
        
        # Check cache first (similar to parent class but with Databricks-specific cache key)
        cache_key = f"{client_id}@{self.config.token_endpoint}"
        cached_token = self.cache.get("DATABRICKS_SERVICE_PRINCIPAL", cache_key)
        
        if cached_token and not cached_token.is_expired(buffer_seconds=60):
            token_preview = cached_token.access_token[:20] + "..." if len(cached_token.access_token) > 20 else cached_token.access_token
            logger.info(f"✅ Using cached Databricks token: {token_preview} (expires in {cached_token.remaining_seconds()}s)")
            # Return header in standard format: Authorization: Bearer {token}
            bearer_token = f"Bearer {cached_token.access_token}"
            logger.debug(f"   Databricks Bearer token from cache: {bearer_token[:30]}...")
            return {
                "Authorization": bearer_token
            }
        
        # Acquire new token using Databricks-specific Basic Auth method
        logger.info(f"🔐 Cache miss - acquiring new Databricks token using Basic Auth")
        token = await self._acquire_token(client_id, client_secret)
        
        if token:
            # Cache the token with Databricks-specific cache key
            self.cache.set("DATABRICKS_SERVICE_PRINCIPAL", cache_key, token)
            token_preview = token.access_token[:20] + "..." if len(token.access_token) > 20 else token.access_token
            logger.info(f"✅ Databricks token acquired and cached: {token_preview}")
            
            # Return header in standard format matching the example:
            # headers = {
            #     "Authorization": f"Bearer {oauth_token}",
            #     "Content-Type": "application/json"
            # }
            bearer_token = f"Bearer {token.access_token}"
            logger.debug(f"   Databricks Bearer token format: {bearer_token[:30]}...")
            return {
                "Authorization": bearer_token
            }
        
        logger.error(f"❌ Failed to acquire Databricks token - returning None")
        return None


class AzureADHandler(BaseAuthHandler):
    """
    Handler for Azure AD authentication.
    Uses MSAL library if available, falls back to direct token request.
    """
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        client_id = self._get_credential_value(self.config.client_id_path or "AZURE_CLIENT_ID")
        client_secret = self._get_credential_value(self.config.client_secret_path or "AZURE_CLIENT_SECRET")
        tenant_id = self._get_credential_value(self.config.tenant_id_path or "AZURE_TENANT_ID")
        
        if not all([client_id, client_secret, tenant_id]):
            logger.warning("⚠️  Azure AD credentials incomplete")
            return None
        
        # Check cache
        cache_key = f"{client_id}@{tenant_id}"
        cached_token = self.cache.get("AZURE_AD", cache_key)
        
        if cached_token and not cached_token.is_expired():
            return {"Authorization": f"Bearer {cached_token.access_token}"}
        
        # Try MSAL first
        try:
            token = await self._acquire_token_msal(client_id, client_secret, tenant_id)
        except ImportError:
            # Fallback to direct HTTP
            token = await self._acquire_token_http(client_id, client_secret, tenant_id)
        
        if token:
            self.cache.set("AZURE_AD", cache_key, token)
            return {"Authorization": f"Bearer {token.access_token}"}
        
        return None
    
    async def _acquire_token_msal(self, client_id: str, client_secret: str, tenant_id: str) -> Optional[CachedToken]:
        """Acquire token using MSAL library."""
        from msal import ConfidentialClientApplication
        
        authority = f"https://login.microsoftonline.com/{tenant_id}"
        scopes = self.config.scopes or [f"{self.config.resource}/.default"] if self.config.resource else ["https://management.azure.com/.default"]
        
        app = ConfidentialClientApplication(
            client_id,
            authority=authority,
            client_credential=client_secret
        )
        
        result = app.acquire_token_for_client(scopes=scopes)
        
        if "access_token" in result:
            expires_in = result.get("expires_in", 3600)
            return CachedToken(
                access_token=result["access_token"],
                token_type=result.get("token_type", "Bearer"),
                expires_at=datetime.utcnow() + timedelta(seconds=expires_in),
                raw_response=result
            )
        
        logger.error(f"❌ MSAL token acquisition failed: {result.get('error_description', 'Unknown error')}")
        return None
    
    async def _acquire_token_http(self, client_id: str, client_secret: str, tenant_id: str) -> Optional[CachedToken]:
        """Acquire token via direct HTTP request."""
        import httpx
        
        token_url = f"https://login.microsoftonline.com/{tenant_id}/oauth2/v2.0/token"
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    token_url,
                    data={
                        "grant_type": "client_credentials",
                        "client_id": client_id,
                        "client_secret": client_secret,
                        "scope": " ".join(self.config.scopes) if self.config.scopes else "https://management.azure.com/.default"
                    }
                )
                response.raise_for_status()
                token_data = response.json()
                
                expires_in = token_data.get("expires_in", 3600)
                return CachedToken(
                    access_token=token_data["access_token"],
                    token_type=token_data.get("token_type", "Bearer"),
                    expires_at=datetime.utcnow() + timedelta(seconds=expires_in),
                    raw_response=token_data
                )
        except Exception as e:
            logger.error(f"❌ Azure AD HTTP token request failed: {e}")
            return None


class AzureMSIHandler(BaseAuthHandler):
    """Handler for Azure Managed Service Identity."""
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        import httpx
        
        # Azure IMDS endpoint for MSI
        msi_endpoint = os.getenv("MSI_ENDPOINT", "http://169.254.169.254/metadata/identity/oauth2/token")
        msi_secret = os.getenv("MSI_SECRET", "")
        resource = self.config.resource or "https://management.azure.com/"
        
        # Check cache
        cache_key = f"msi@{resource}"
        cached_token = self.cache.get("AZURE_MSI", cache_key)
        
        if cached_token and not cached_token.is_expired():
            return {"Authorization": f"Bearer {cached_token.access_token}"}
        
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                headers = {"Metadata": "true"}
                if msi_secret:
                    headers["X-IDENTITY-HEADER"] = msi_secret
                
                params = {
                    "api-version": "2019-08-01",
                    "resource": resource
                }
                
                response = await client.get(msi_endpoint, params=params, headers=headers)
                response.raise_for_status()
                token_data = response.json()
                
                expires_on = token_data.get("expires_on")
                if expires_on:
                    expires_at = datetime.fromtimestamp(int(expires_on))
                else:
                    expires_at = datetime.utcnow() + timedelta(hours=1)
                
                token = CachedToken(
                    access_token=token_data["access_token"],
                    token_type=token_data.get("token_type", "Bearer"),
                    expires_at=expires_at,
                    raw_response=token_data
                )
                
                self.cache.set("AZURE_MSI", cache_key, token)
                return {"Authorization": f"Bearer {token.access_token}"}
                
        except Exception as e:
            logger.error(f"❌ Azure MSI token acquisition failed: {e}")
            return None


class GCPServiceAccountHandler(BaseAuthHandler):
    """Handler for GCP Service Account authentication."""
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        # Try using google-auth library
        try:
            from google.oauth2 import service_account
            from google.auth.transport.requests import Request
            
            key_path = self._get_env_value(self.config.service_account_key_path or "GOOGLE_APPLICATION_CREDENTIALS")
            
            if key_path and os.path.exists(key_path):
                credentials = service_account.Credentials.from_service_account_file(
                    key_path,
                    scopes=self.config.scopes or ["https://www.googleapis.com/auth/cloud-platform"]
                )
            else:
                # Try to load from JSON string in env
                key_json = self._get_env_value("GOOGLE_SERVICE_ACCOUNT_JSON")
                if key_json:
                    import json as json_lib
                    key_data = json_lib.loads(key_json)
                    credentials = service_account.Credentials.from_service_account_info(
                        key_data,
                        scopes=self.config.scopes or ["https://www.googleapis.com/auth/cloud-platform"]
                    )
                else:
                    logger.warning("⚠️  GCP service account credentials not found")
                    return None
            
            # Refresh if needed
            if not credentials.valid:
                credentials.refresh(Request())
            
            return {"Authorization": f"Bearer {credentials.token}"}
            
        except ImportError:
            logger.warning("⚠️  google-auth library not installed. Run: pip install google-auth")
            return None
        except Exception as e:
            logger.error(f"❌ GCP auth failed: {e}")
            return None


class GCPWorkloadIdentityHandler(BaseAuthHandler):
    """Handler for GCP Workload Identity Federation."""
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        try:
            import google.auth
            from google.auth.transport.requests import Request
            
            # Use Application Default Credentials which handles Workload Identity
            credentials, project = google.auth.default(
                scopes=self.config.scopes or ["https://www.googleapis.com/auth/cloud-platform"]
            )
            
            if not credentials.valid:
                credentials.refresh(Request())
            
            return {"Authorization": f"Bearer {credentials.token}"}
            
        except ImportError:
            logger.warning("⚠️  google-auth library not installed")
            return None
        except Exception as e:
            logger.error(f"❌ GCP Workload Identity auth failed: {e}")
            return None


class AWSIAMHandler(BaseAuthHandler):
    """
    Handler for AWS IAM authentication using SigV4 signing.
    Note: This creates headers for AWS service calls, not a simple Bearer token.
    """
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        try:
            import boto3
            from botocore.auth import SigV4Auth
            from botocore.awsrequest import AWSRequest
            
            # This handler is typically used differently - AWS requests need SigV4 signing
            # For simple token-based access to AWS services, we get session credentials
            session = boto3.Session(region_name=self.config.region or "us-east-1")
            credentials = session.get_credentials()
            
            if credentials:
                frozen_credentials = credentials.get_frozen_credentials()
                # For APIs that accept AWS credentials as headers
                headers = {
                    "X-Amz-Access-Key-Id": frozen_credentials.access_key,
                }
                if frozen_credentials.token:
                    headers["X-Amz-Security-Token"] = frozen_credentials.token
                
                logger.debug("✅ AWS IAM credentials loaded")
                return headers
            
            return None
            
        except ImportError:
            logger.warning("⚠️  boto3 library not installed. Run: pip install boto3")
            return None
        except Exception as e:
            logger.error(f"❌ AWS IAM auth failed: {e}")
            return None


class AWSTSHandler(BaseAuthHandler):
    """Handler for AWS STS AssumeRole."""
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        try:
            import boto3
            
            sts_client = boto3.client("sts", region_name=self.config.region or "us-east-1")
            
            if not self.config.role_arn:
                logger.warning("⚠️  AWS STS role ARN not configured")
                return None
            
            # Check cache
            cache_key = self.config.role_arn
            cached_token = self.cache.get("AWS_STS", cache_key)
            
            if cached_token and not cached_token.is_expired():
                creds = cached_token.raw_response
                return {
                    "X-Amz-Access-Key-Id": creds["AccessKeyId"],
                    "X-Amz-Secret-Access-Key": creds["SecretAccessKey"],
                    "X-Amz-Security-Token": creds["SessionToken"]
                }
            
            # Assume role
            response = sts_client.assume_role(
                RoleArn=self.config.role_arn,
                RoleSessionName="phtnai-super-agent"
            )
            
            creds = response["Credentials"]
            token = CachedToken(
                access_token=creds["AccessKeyId"],  # Using AccessKeyId as the "token" for caching
                expires_at=creds["Expiration"].replace(tzinfo=None),
                raw_response={
                    "AccessKeyId": creds["AccessKeyId"],
                    "SecretAccessKey": creds["SecretAccessKey"],
                    "SessionToken": creds["SessionToken"]
                }
            )
            
            self.cache.set("AWS_STS", cache_key, token)
            
            return {
                "X-Amz-Access-Key-Id": creds["AccessKeyId"],
                "X-Amz-Secret-Access-Key": creds["SecretAccessKey"],
                "X-Amz-Security-Token": creds["SessionToken"]
            }
            
        except ImportError:
            logger.warning("⚠️  boto3 library not installed")
            return None
        except Exception as e:
            logger.error(f"❌ AWS STS assume role failed: {e}")
            return None


class SAPOAuth2Handler(OAuth2ClientCredentialsHandler):
    """
    Handler for SAP OAuth2 authentication.
    Similar to standard OAuth2 client credentials but with SAP-specific endpoints.
    """
    pass  # Uses same logic as OAuth2ClientCredentialsHandler


class PersonalAccessTokenHandler(BaseAuthHandler):
    """Handler for Personal Access Token (generic PAT)."""
    
    async def get_auth_header(self) -> Optional[Dict[str, str]]:
        token = self._get_credential_value(self.config.credential_path)
        if not token:
            logger.warning(f"⚠️  PAT not found in: {self.config.credential_path}")
            return None
        
        header_name = self.config.header_name or "Authorization"
        prefix = self.config.header_prefix or "Bearer"
        
        if prefix:
            return {header_name: f"{prefix} {token}"}
        return {header_name: token}


# Handler registry
AUTH_HANDLERS: Dict[AuthenticationType, type] = {
    AuthenticationType.NONE: NoAuthHandler,
    AuthenticationType.API_KEY: ApiKeyAuthHandler,
    AuthenticationType.BEARER: BearerTokenAuthHandler,
    AuthenticationType.BEARER_TOKEN: BearerTokenAuthHandler,
    AuthenticationType.BASIC: BasicAuthHandler,
    AuthenticationType.OAUTH2: OAuth2ClientCredentialsHandler,
    AuthenticationType.OAUTH2_CLIENT_CREDENTIALS: OAuth2ClientCredentialsHandler,
    AuthenticationType.OAUTH2_AUTHORIZATION_CODE: OAuth2ClientCredentialsHandler,  # Fallback - needs user interaction
    AuthenticationType.DATABRICKS_PAT: DatabricksPATHandler,
    AuthenticationType.DATABRICKS_SERVICE_PRINCIPAL: DatabricksServicePrincipalHandler,
    AuthenticationType.DATABRICKS_MANAGED_IDENTITY: AzureMSIHandler,  # Uses Azure MSI
    AuthenticationType.AZURE_AD: AzureADHandler,
    AuthenticationType.AZURE_MSI: AzureMSIHandler,
    AuthenticationType.SERVICE_PRINCIPAL: AzureADHandler,  # Alias for Azure AD SP
    AuthenticationType.MANAGED_IDENTITY: AzureMSIHandler,  # Alias for Azure MSI
    AuthenticationType.GCP_SERVICE_ACCOUNT: GCPServiceAccountHandler,
    AuthenticationType.GCP_WORKLOAD_IDENTITY: GCPWorkloadIdentityHandler,
    AuthenticationType.AWS_IAM: AWSIAMHandler,
    AuthenticationType.AWS_STS: AWSTSHandler,
    AuthenticationType.SAP_OAUTH2: SAPOAuth2Handler,
    AuthenticationType.PERSONAL_ACCESS_TOKEN: PersonalAccessTokenHandler,
}


def create_auth_handler(config: AuthenticationConfig) -> BaseAuthHandler:
    """
    Factory function to create appropriate auth handler based on config.
    
    Args:
        config: AuthenticationConfig from schema
        
    Returns:
        Appropriate BaseAuthHandler instance
    """
    handler_class = AUTH_HANDLERS.get(config.type, NoAuthHandler)
    return handler_class(config)


async def get_auth_header_for_config(auth_dict: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """
    Convenience function to get auth header directly from schema auth dict.
    
    Args:
        auth_dict: Authentication configuration from schema
        
    Returns:
        Authentication headers or None
    """
    config = AuthenticationConfig.from_dict(auth_dict)
    handler = create_auth_handler(config)
    return await handler.get_auth_header()

