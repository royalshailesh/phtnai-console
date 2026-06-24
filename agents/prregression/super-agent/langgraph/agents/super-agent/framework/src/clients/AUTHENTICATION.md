# RPC Client Authentication Implementation Guide

## Overview

The A2A (Agent-to-Agent) RPC client automatically handles authentication for all RPC calls, including `client.rpc("agent.execute", params, context=parallel_context)`. Authentication is configured declaratively in `PHTNAI_ORCHESTRATION.json` and applied transparently to every request.

## How Authentication Works

### Automatic Authentication Flow

When you call `client.rpc("agent.execute", params, context=parallel_context)`, the following happens automatically:

1. **Configuration Loading**: Authentication config is loaded from `PHTNAI_ORCHESTRATION.json` during client initialization
2. **Header Building**: The `_build_headers_async()` method is called, which:
   - Retrieves credentials based on the configured `credentialSource` (ENV_VAR, AZURE_KEY_VAULT, etc.)
   - Acquires tokens if needed (OAuth2, Azure AD, etc.)
   - Caches tokens for performance (with automatic refresh)
   - Builds the authentication header according to the auth type
3. **Request Execution**: The auth header is automatically included in the HTTP request

```python
# Authentication is automatic - you don't need to pass auth headers manually
response = await client.rpc(
    "agent.execute",
    params={"input": {...}},
    context=parallel_context
)
# Auth header is automatically included based on schema configuration
```

### Code Flow

```python
# In rpc() method (line 524-565):
async def rpc(self, method: str, params: Dict[str, Any], ...):
    # 1. Build headers (includes auth)
    headers = await self._build_headers_async(context)
    
    # 2. Execute request with auth headers
    r = await client.post(full_url, json=payload, headers=headers)

# In _build_headers_async() method (line 451-501):
async def _build_headers_async(self, context, custom_headers):
    headers = {"Content-Type": "application/json", ...}
    
    # Automatically get auth header from config
    if self.config and self.config.authentication:
        auth_header = await self.config.authentication.get_auth_header_async()
        if auth_header:
            headers.update(auth_header)  # Adds Authorization: Bearer <token>, etc.
    
    return headers
```

## Supported Authentication Types

The RPC client supports **17+ authentication types** organized into categories:

### Basic Authentication

| Type | Description | Header Format |
|------|-------------|---------------|
| `API_KEY` | Simple API key authentication | Custom header (e.g., `X-API-Key: <key>`) |
| `BEARER_TOKEN` | Bearer token authentication | `Authorization: Bearer <token>` |
| `BEARER` | Alias for BEARER_TOKEN | `Authorization: Bearer <token>` |
| `BASIC` | HTTP Basic authentication | `Authorization: Basic <base64>` |
| `PERSONAL_ACCESS_TOKEN` | Personal access token | `Authorization: Bearer <token>` |

### OAuth2 Authentication

| Type | Description | Features |
|------|-------------|----------|
| `OAUTH2_CLIENT_CREDENTIALS` | OAuth2 client credentials flow | Token caching, auto-refresh |
| `OAUTH2_AUTHORIZATION_CODE` | OAuth2 authorization code flow | Token caching, auto-refresh |
| `OAUTH2` | Generic OAuth2 | Token caching, auto-refresh |
| `SAP_OAUTH2` | SAP-specific OAuth2 | Token caching, auto-refresh |

### Azure Authentication

| Type | Description | Use Case |
|------|-------------|----------|
| `AZURE_AD` | Azure Active Directory | Enterprise Azure services |
| `AZURE_MSI` | Azure Managed Service Identity | Azure VM/app services |
| `SERVICE_PRINCIPAL` | Azure Service Principal | Automated services |
| `MANAGED_IDENTITY` | Azure Managed Identity | Containerized apps |

### GCP Authentication

| Type | Description | Use Case |
|------|-------------|----------|
| `GCP_SERVICE_ACCOUNT` | GCP Service Account | GCP services |
| `GCP_WORKLOAD_IDENTITY` | GCP Workload Identity | GKE/Kubernetes |

### AWS Authentication

| Type | Description | Use Case |
|------|-------------|----------|
| `AWS_IAM` | AWS IAM authentication | AWS services |
| `AWS_STS` | AWS Security Token Service | Cross-account access |

### Databricks Authentication

| Type | Description | Use Case |
|------|-------------|----------|
| `DATABRICKS_PAT` | Databricks Personal Access Token | Databricks API |
| `DATABRICKS_SERVICE_PRINCIPAL` | Databricks Service Principal | Automated workflows |
| `DATABRICKS_MANAGED_IDENTITY` | Databricks Managed Identity | Azure Databricks |

### No Authentication

| Type | Description |
|------|-------------|
| `NONE` | No authentication (public endpoints) |

## Configuration in PHTNAI_ORCHESTRATION.json

Authentication is configured in the `subAgents[].authentication` section of your schema:

### Basic Configuration Structure

```json
{
  "subAgents": [
    {
      "id": "agent-triage-001",
      "name": "incident_triage_agent",
      "endpoint": {
        "url": "https://agents.acme.com/triage",
        "path": "/api/v1/classify"
      },
      "authentication": {
        "type": "API_KEY",
        "credentialSource": "ENV_VAR",
        "credentialPath": "TRIAGE_API_KEY",
        "headerName": "X-API-Key",
        "headerPrefix": ""
      }
    }
  ]
}
```

### Configuration Fields

| Field | Type | Required | Description |
|-------|------|----------|-------------|
| `type` | string | Yes | Authentication type (see supported types above) |
| `credentialSource` | string | No | Where to get credentials: `ENV_VAR`, `AZURE_KEY_VAULT`, `FILE`, `SECRETS_MANAGER` |
| `credentialPath` | string | Conditional | Environment variable name or secret path |
| `headerName` | string | No | Custom header name (default: `Authorization`) |
| `headerPrefix` | string | No | Header prefix (e.g., `Bearer`, empty for API keys) |

### OAuth2-Specific Fields

```json
{
  "authentication": {
    "type": "OAUTH2_CLIENT_CREDENTIALS",
    "credentialSource": "ENV_VAR",
    "clientIdPath": "AMADEUS_CLIENT_ID",
    "clientSecretPath": "AMADEUS_CLIENT_SECRET",
    "tokenEndpoint": "https://api.example.com/oauth2/token",
    "scopes": ["read", "write"],
    "refreshStrategy": "AUTO",
    "tokenCacheTtlSeconds": 1700
  }
}
```

| Field | Description |
|-------|-------------|
| `clientIdPath` | Environment variable or path for OAuth2 client ID |
| `clientSecretPath` | Environment variable or path for OAuth2 client secret |
| `tokenEndpoint` | OAuth2 token endpoint URL |
| `scopes` | Array of OAuth2 scopes |
| `refreshStrategy` | `AUTO` (refresh before expiry) or `MANUAL` |
| `tokenCacheTtlSeconds` | Token cache TTL in seconds (default: 1700 = ~28 min) |

### Azure-Specific Fields

```json
{
  "authentication": {
    "type": "AZURE_AD",
    "credentialSource": "ENV_VAR",
    "tenantIdPath": "AZURE_TENANT_ID",
    "resource": "https://management.azure.com/"
  }
}
```

### GCP-Specific Fields

```json
{
  "authentication": {
    "type": "GCP_SERVICE_ACCOUNT",
    "credentialSource": "FILE",
    "serviceAccountKeyPath": "/path/to/service-account-key.json"
  }
}
```

### AWS-Specific Fields

```json
{
  "authentication": {
    "type": "AWS_IAM",
    "region": "us-east-1",
    "roleArn": "arn:aws:iam::123456789012:role/MyRole"
  }
}
```

### Databricks-Specific Fields

```json
{
  "authentication": {
    "type": "DATABRICKS_PAT",
    "credentialSource": "ENV_VAR",
    "credentialPath": "DATABRICKS_TOKEN",
    "workspaceUrl": "https://workspace.cloud.databricks.com"
  }
}
```

## Credential Sources

### ENV_VAR (Environment Variables)

Most common for local development and containerized deployments:

```json
{
  "credentialSource": "ENV_VAR",
  "credentialPath": "MY_API_KEY"
}
```

**Environment Setup:**
```bash
export MY_API_KEY="your-api-key-here"
```

### AZURE_KEY_VAULT

Retrieve secrets from Azure Key Vault:

```json
{
  "credentialSource": "AZURE_KEY_VAULT",
  "credentialPath": "secrets/agents/triage-api-key"
}
```

**Requirements:**
- Azure identity configured (Managed Identity, Service Principal, or Azure CLI login)
- Proper RBAC permissions to read secrets

### FILE

Read credentials from a file:

```json
{
  "credentialSource": "FILE",
  "credentialPath": "/path/to/credentials.json"
}
```

### SECRETS_MANAGER (AWS)

Retrieve secrets from AWS Secrets Manager:

```json
{
  "credentialSource": "SECRETS_MANAGER",
  "credentialPath": "arn:aws:secretsmanager:us-east-1:123456789012:secret:MySecret"
}
```

## Token Caching and Refresh

### Automatic Token Caching

For OAuth2 and token-based authentication types, the client automatically:
- **Caches tokens** in memory for the duration specified by `tokenCacheTtlSeconds`
- **Refreshes tokens** automatically before expiry (when `refreshStrategy: "AUTO"`)
- **Shares cached tokens** across multiple requests to the same agent

### Refresh Strategies

| Strategy | Behavior |
|----------|----------|
| `AUTO` | Automatically refresh token before it expires (recommended) |
| `MANUAL` | Use cached token until it expires, then refresh |

### Token Cache TTL

Default: `1700` seconds (~28 minutes)

Most OAuth2 tokens expire in 30-60 minutes. Setting TTL to 1700 seconds ensures:
- Token is refreshed before expiry
- Reduces unnecessary token acquisition requests
- Maintains authentication continuity

## Usage Examples

### Example 1: API Key Authentication

**Schema Configuration:**
```json
{
  "authentication": {
    "type": "API_KEY",
    "credentialSource": "ENV_VAR",
    "credentialPath": "TRIAGE_API_KEY",
    "headerName": "X-API-Key",
    "headerPrefix": ""
  }
}
```

**Code Usage:**
```python
from clients.a2a_client import A2AClientFactory

# Create factory with schema
factory = A2AClientFactory(orchestration_config)

# Get client for agent
client = factory.get_client("agent-triage-001")

# Execute RPC - auth header automatically included
params = {
    "input": {
        "incident_id": "INC-001",
        "description": "Server outage in production"
    }
}

response = await client.rpc(
    "agent.execute",
    params,
    context=parallel_context
)
# Request automatically includes: X-API-Key: <value-from-env>
```

### Example 2: OAuth2 Client Credentials

**Schema Configuration:**
```json
{
  "authentication": {
    "type": "OAUTH2_CLIENT_CREDENTIALS",
    "credentialSource": "ENV_VAR",
    "clientIdPath": "AMADEUS_CLIENT_ID",
    "clientSecretPath": "AMADEUS_CLIENT_SECRET",
    "tokenEndpoint": "https://test.api.amadeus.com/v1/security/oauth2/token",
    "scopes": [],
    "refreshStrategy": "AUTO",
    "tokenCacheTtlSeconds": 1700
  }
}
```

**Environment Setup:**
```bash
export AMADEUS_CLIENT_ID="your-client-id"
export AMADEUS_CLIENT_SECRET="your-client-secret"
```

**Code Usage:**
```python
client = factory.get_client("flight_search_agent")

response = await client.rpc(
    "agent.execute",
    params={"input": {...}},
    context=parallel_context
)
# First call: Acquires OAuth2 token and caches it
# Subsequent calls: Uses cached token (auto-refreshed before expiry)
# Request automatically includes: Authorization: Bearer <oauth2-token>
```

### Example 3: Bearer Token

**Schema Configuration:**
```json
{
  "authentication": {
    "type": "BEARER_TOKEN",
    "credentialSource": "ENV_VAR",
    "credentialPath": "MY_BEARER_TOKEN",
    "headerName": "Authorization",
    "headerPrefix": "Bearer"
  }
}
```

**Code Usage:**
```python
# Same as Example 1 - auth is automatic
response = await client.rpc("agent.execute", params, context=parallel_context)
# Request includes: Authorization: Bearer <token-from-env>
```

### Example 4: Azure Key Vault

**Schema Configuration:**
```json
{
  "authentication": {
    "type": "API_KEY",
    "credentialSource": "AZURE_KEY_VAULT",
    "credentialPath": "secrets/agents/triage-api-key",
    "headerName": "X-API-Key"
  }
}
```

**Code Usage:**
```python
# Same code - credential retrieval is handled automatically
response = await client.rpc("agent.execute", params, context=parallel_context)
# Secret is retrieved from Azure Key Vault automatically
```

### Example 5: No Authentication (Public Endpoint)

**Schema Configuration:**
```json
{
  "authentication": {
    "type": "NONE"
  }
}
```

**Code Usage:**
```python
# No auth headers added
response = await client.rpc("agent.execute", params, context=parallel_context)
```

## Authentication Header Format Examples

Based on configuration, headers are formatted as follows:

### API Key
```
X-API-Key: abc123xyz789
```

### Bearer Token
```
Authorization: Bearer eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...
```

### Basic Auth
```
Authorization: Basic dXNlcm5hbWU6cGFzc3dvcmQ=
```

### Custom Header
```json
{
  "headerName": "X-Custom-Auth",
  "headerPrefix": "Token"
}
```
Results in:
```
X-Custom-Auth: Token abc123xyz789
```

## Error Handling

Authentication errors are handled automatically:

1. **Invalid Credentials**: Raises `AuthenticationError` with details
2. **Token Acquisition Failure**: Raises `AuthenticationError` (OAuth2)
3. **Credential Not Found**: Raises `CredentialNotFoundError` if env var or secret doesn't exist
4. **Token Expiry**: Automatically refreshes token (if `refreshStrategy: "AUTO"`)

### Common Errors

```python
# Invalid credential source
CredentialNotFoundError: Environment variable 'MY_API_KEY' not found

# OAuth2 token acquisition failure
AuthenticationError: Failed to acquire OAuth2 token: invalid_client

# Azure Key Vault access denied
AuthenticationError: Access denied to Azure Key Vault secret
```

## Best Practices

### 1. Use Environment Variables for Development
```json
{
  "credentialSource": "ENV_VAR",
  "credentialPath": "MY_API_KEY"
}
```

### 2. Use Azure Key Vault for Production
```json
{
  "credentialSource": "AZURE_KEY_VAULT",
  "credentialPath": "secrets/agents/my-agent-key"
}
```

### 3. Enable Token Caching for OAuth2
```json
{
  "refreshStrategy": "AUTO",
  "tokenCacheTtlSeconds": 1700
}
```

### 4. Use Specific Auth Types
- Prefer `BEARER_TOKEN` over generic `BEARER` for clarity
- Use `OAUTH2_CLIENT_CREDENTIALS` explicitly instead of generic `OAUTH2`

### 5. Never Hardcode Credentials
❌ **Don't:**
```json
{
  "credentialPath": "hardcoded-api-key-12345"
}
```

✅ **Do:**
```json
{
  "credentialSource": "ENV_VAR",
  "credentialPath": "MY_API_KEY"
}
```

## Implementation Details

### Internal Flow

1. **Client Initialization** (`A2AClient.__init__`):
   - Loads `SubAgentClientConfig` from schema
   - Creates `AuthConfig` with authentication settings
   - No credentials are fetched at this stage

2. **First RPC Call** (`rpc()` method):
   - Calls `_build_headers_async()`
   - Calls `auth_config.get_auth_header_async()`
   - Creates `AuthHandler` via `create_auth_handler()` (lazy initialization)
   - Fetches credentials based on `credentialSource`
   - For OAuth2: Acquires token and caches it
   - Returns auth header dictionary

3. **Subsequent Calls**:
   - Uses cached `AuthHandler` instance
   - For OAuth2: Checks token expiry, refreshes if needed
   - Returns cached auth header (faster)

### Performance Considerations

- **Token Caching**: Reduces OAuth2 token acquisition overhead (avoids 1 HTTP request per RPC call)
- **Lazy Initialization**: Auth handler created only when needed
- **Async Token Acquisition**: Non-blocking for OAuth2 token requests
- **Header Reuse**: Same header instance reused across calls

## Debugging Authentication Issues

### Enable Debug Logging

```python
import logging
logging.getLogger("clients.a2a_client").setLevel(logging.DEBUG)
logging.getLogger("clients.auth_handler").setLevel(logging.DEBUG)
```

### Check Auth Header (Development Only)

Add temporary logging in `_build_headers_async()`:

```python
auth_header = await self.config.authentication.get_auth_header_async()
if auth_header:
    logger.debug(f"Auth header keys: {list(auth_header.keys())}")
    # Never log header values in production (security risk)
```

### Verify Configuration

```python
client = factory.get_client("agent-id")
print(f"Auth type: {client.config.authentication.type.value}")
print(f"Credential source: {client.config.authentication.credential_source}")
print(f"Credential path: {client.config.authentication.credential_path}")
```

### Test Credential Retrieval

```python
# Test if credentials can be retrieved
import os
cred_path = client.config.authentication.credential_path
if client.config.authentication.credential_source == "ENV_VAR":
    if cred_path in os.environ:
        print(f"✅ Environment variable {cred_path} is set")
    else:
        print(f"❌ Environment variable {cred_path} not found")
```

## Security Considerations

1. **Never Log Credentials**: The implementation never logs credential values or tokens
2. **Environment Variables**: Use `.env` files (not committed to git) for local development
3. **Azure Key Vault**: Preferred for production secrets management
4. **Token TTL**: Set appropriate TTL to balance security and performance
5. **HTTPS Only**: Always use HTTPS endpoints (not HTTP) for production
6. **Credential Rotation**: Support credential rotation via environment variables or key vault updates

## Summary

Authentication in the RPC client is **completely automatic**. You simply:

1. ✅ Configure authentication in `PHTNAI_ORCHESTRATION.json`
2. ✅ Set environment variables or configure secret sources
3. ✅ Call `client.rpc("agent.execute", params, context=parallel_context)`
4. ✅ Authentication headers are automatically included

No manual header management, token acquisition, or refresh logic needed! 🚀
