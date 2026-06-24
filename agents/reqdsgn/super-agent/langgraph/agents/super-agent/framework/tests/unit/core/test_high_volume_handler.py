import asyncio
import pytest
from unittest.mock import patch, AsyncMock

from core.concurrency import (
    HighVolumeRequestHandler,
    ConcurrencyConfig,
    ConcurrencyManager,
    ConnectionPoolManager,
)


@pytest.fixture(autouse=True)
def reset_singletons():
    HighVolumeRequestHandler._instance = None
    ConcurrencyManager._instance = None
    ConnectionPoolManager._instance = None
    yield
    HighVolumeRequestHandler._instance = None
    ConcurrencyManager._instance = None
    ConnectionPoolManager._instance = None


@pytest.fixture
def config():
    return ConcurrencyConfig(
        max_concurrent_orchestrations=5,
        max_concurrent_agent_calls=20,
        max_connections_per_agent=3,
    )


class TestHighVolumeRequestHandler:

    @pytest.mark.asyncio
    async def test_initialize_creates_singleton(self, config):
        handler = await HighVolumeRequestHandler.initialize(config)
        handler2 = await HighVolumeRequestHandler.initialize(config)
        assert handler is handler2
        await handler.shutdown()

    @pytest.mark.asyncio
    async def test_execute_orchestration_context(self, config):
        handler = await HighVolumeRequestHandler.initialize(config)

        async with handler.execute_orchestration("orch-1") as ctx:
            assert "connection_pool" in ctx
            assert "tracker" in ctx
            assert "orchestration_id" in ctx
            assert ctx["orchestration_id"] == "orch-1"

        await handler.shutdown()

    @pytest.mark.asyncio
    async def test_get_metrics_returns_dict(self, config):
        handler = await HighVolumeRequestHandler.initialize(config)
        metrics = handler.get_metrics()

        assert "concurrency" in metrics
        assert "connection_pools" in metrics
        assert "orchestrations" in metrics
        await handler.shutdown()

    @pytest.mark.asyncio
    async def test_shutdown_closes_pools(self, config):
        handler = await HighVolumeRequestHandler.initialize(config)
        assert handler.connection_pool is not None

        await handler.shutdown()
        assert len(handler.connection_pool._pools) == 0
