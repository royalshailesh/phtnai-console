"""
PHTN.AI Super-Agent Framework - Clients Module

Provides A2A (Agent-to-Agent) communication and authentication handling.
"""

from .a2a_client import (
    A2AClient,
    A2AClientFactory,
    AuthConfig,
    EndpointConfig,
    HealthCheckConfig,
    HealthStatus,
    SubAgentClientConfig,
)

from .auth_handler import (
    AuthenticationType,
    AuthenticationConfig,
    BaseAuthHandler,
    CachedToken,
    TokenCache,
    create_auth_handler,
    get_auth_header_for_config,
    get_token_cache,
    # Individual handlers for advanced use
    ApiKeyAuthHandler,
    BearerTokenAuthHandler,
    BasicAuthHandler,
    OAuth2ClientCredentialsHandler,
    AzureADHandler,
    AzureMSIHandler,
    GCPServiceAccountHandler,
    AWSIAMHandler,
    DatabricksPATHandler,
)

__all__ = [
    # A2A Client
    "A2AClient",
    "A2AClientFactory",
    "AuthConfig",
    "EndpointConfig",
    "HealthCheckConfig",
    "HealthStatus",
    "SubAgentClientConfig",
    # Auth Handler
    "AuthenticationType",
    "AuthenticationConfig",
    "BaseAuthHandler",
    "CachedToken",
    "TokenCache",
    "create_auth_handler",
    "get_auth_header_for_config",
    "get_token_cache",
    # Individual handlers
    "ApiKeyAuthHandler",
    "BearerTokenAuthHandler",
    "BasicAuthHandler",
    "OAuth2ClientCredentialsHandler",
    "AzureADHandler",
    "AzureMSIHandler",
    "GCPServiceAccountHandler",
    "AWSIAMHandler",
    "DatabricksPATHandler",
]

