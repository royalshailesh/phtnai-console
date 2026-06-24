import asyncio
import pytest
from unittest.mock import patch, AsyncMock, MagicMock

from core.concurrency import ConnectionPoolManager, ConcurrencyConfig


def _make_mock_client():
    """Build a plain AsyncMock that acts like httpx.AsyncClient."""
    m = AsyncMock()
    m.aclose = AsyncMock()
    return m


@pytest.fixture(autouse=True)
def reset_singleton():
    ConnectionPoolManager._instance = None
    yield
    ConnectionPoolManager._instance = None


@pytest.fixture
def config():
    return ConcurrencyConfig(
        max_connections_per_agent=5,
        connection_keepalive=10,
        default_timeout=15.0,
    )


@pytest.fixture
def pool_manager(config):
    return ConnectionPoolManager(config)


def _patch_httpx():
    """Patch both AsyncHTTPTransport and AsyncClient to avoid h2 import."""
    transport_patch = patch("core.concurrency.httpx.AsyncHTTPTransport", return_value=MagicMock())
    client_patch = patch("core.concurrency.httpx.AsyncClient", side_effect=lambda **kw: _make_mock_client())
    return transport_patch, client_patch


class TestConnectionPoolManager:

    @pytest.mark.asyncio
    async def test_get_client_creates_pool(self, pool_manager):
        tp, cp = _patch_httpx()
        with tp, cp:
            client = await pool_manager.get_client("http://agent1:5000")
            assert "http://agent1:5000" in pool_manager._pools
            assert client is not None
            await pool_manager.close_all()

    @pytest.mark.asyncio
    async def test_get_client_reuses_pool(self, pool_manager):
        tp, cp = _patch_httpx()
        with tp, cp as mock_cls:
            client1 = await pool_manager.get_client("http://agent1:5000")
            client2 = await pool_manager.get_client("http://agent1:5000")
            assert client1 is client2
            mock_cls.assert_called_once()
            await pool_manager.close_all()

    @pytest.mark.asyncio
    async def test_get_client_normalizes_url(self, pool_manager):
        tp, cp = _patch_httpx()
        with tp, cp:
            client1 = await pool_manager.get_client("http://agent1:5000/")
            client2 = await pool_manager.get_client("http://agent1:5000")
            assert client1 is client2
            assert "http://agent1:5000" in pool_manager._pools
            assert "http://agent1:5000/" not in pool_manager._pools
            await pool_manager.close_all()

    @pytest.mark.asyncio
    async def test_close_all_closes_clients(self, pool_manager):
        tp, _ = _patch_httpx()
        mock_client1 = _make_mock_client()
        mock_client2 = _make_mock_client()
        cp = patch("core.concurrency.httpx.AsyncClient", side_effect=[mock_client1, mock_client2])
        with tp, cp:
            await pool_manager.get_client("http://agent1:5000")
            await pool_manager.get_client("http://agent2:5001")
            assert len(pool_manager._pools) == 2

            await pool_manager.close_all()
            assert len(pool_manager._pools) == 0
            mock_client1.aclose.assert_awaited_once()
            mock_client2.aclose.assert_awaited_once()

    def test_stats_initially_empty(self, pool_manager):
        stats = pool_manager.get_stats()
        assert stats == {}

    @pytest.mark.asyncio
    async def test_singleton_get_instance(self, config):
        instance1 = await ConnectionPoolManager.get_instance(config)
        instance2 = await ConnectionPoolManager.get_instance(config)
        assert instance1 is instance2
