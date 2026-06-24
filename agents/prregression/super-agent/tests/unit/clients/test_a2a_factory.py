import pytest
from unittest.mock import MagicMock, patch, AsyncMock
import httpx

from clients.a2a_client import A2AClient, SubAgentClientConfig, EndpointConfig


class TestA2AClientFactory:

    @patch("clients.a2a_client.create_auth_handler")
    def test_factory_stores_shared_client(self, mock_auth):
        shared = MagicMock(spec=httpx.AsyncClient)
        client = A2AClient(base_url="http://agent:5000", shared_client=shared)
        assert client._shared_client is shared

    @patch("clients.a2a_client.create_auth_handler")
    def test_create_client_passes_shared_client(self, mock_auth):
        shared = MagicMock(spec=httpx.AsyncClient)

        client1 = A2AClient(base_url="http://a1:5000", shared_client=shared)
        client2 = A2AClient(base_url="http://a2:5001", shared_client=shared)

        assert client1._shared_client is shared
        assert client2._shared_client is shared
        assert client1._shared_client is client2._shared_client
