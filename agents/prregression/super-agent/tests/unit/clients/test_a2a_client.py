import pytest
from unittest.mock import MagicMock, patch, AsyncMock
import httpx

from clients.a2a_client import A2AClient, HealthStatus, SubAgentClientConfig, EndpointConfig, AuthConfig


@pytest.fixture
def mock_auth_config():
    config = MagicMock(spec=AuthConfig)
    config.type = MagicMock()
    config.type.value = "NONE"
    return config


@pytest.fixture
def mock_endpoint_config():
    return EndpointConfig(url="http://agent:5000", path="/rpc", timeout=45)


@pytest.fixture
def mock_sub_agent_config(mock_endpoint_config, mock_auth_config):
    config = MagicMock(spec=SubAgentClientConfig)
    config.agent_id = "agent-1"
    config.agent_name = "TestAgent"
    config.endpoint = mock_endpoint_config
    config.authentication = mock_auth_config
    config.endpoint.headers = {}
    return config


class TestA2AClient:

    @patch("clients.a2a_client.create_auth_handler")
    def test_init_default_timeout(self, mock_auth):
        client = A2AClient(base_url="http://agent:5000")
        assert client.timeout == 60

    @patch("clients.a2a_client.create_auth_handler")
    def test_init_with_config_timeout(self, mock_auth, mock_sub_agent_config):
        client = A2AClient(
            base_url="http://agent:5000",
            config=mock_sub_agent_config,
        )
        assert client.timeout == 45

    @patch("clients.a2a_client.create_auth_handler")
    def test_init_with_explicit_timeout(self, mock_auth, mock_sub_agent_config):
        client = A2AClient(
            base_url="http://agent:5000",
            config=mock_sub_agent_config,
            timeout=120,
        )
        assert client.timeout == 120

    @patch("clients.a2a_client.create_auth_handler")
    def test_shared_client_stored(self, mock_auth):
        shared = MagicMock(spec=httpx.AsyncClient)
        client = A2AClient(base_url="http://agent:5000", shared_client=shared)
        assert client._shared_client is shared

    @patch("clients.a2a_client.create_auth_handler")
    def test_health_status_initially_unknown(self, mock_auth):
        client = A2AClient(base_url="http://agent:5000")
        assert client._health_status == HealthStatus.UNKNOWN

    @patch("clients.a2a_client.create_auth_handler")
    def test_is_healthy_false_initially(self, mock_auth):
        client = A2AClient(base_url="http://agent:5000")
        assert client._health_status != HealthStatus.HEALTHY
