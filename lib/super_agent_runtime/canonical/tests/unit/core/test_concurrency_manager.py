import asyncio
import pytest

from core.concurrency import ConcurrencyManager, ConcurrencyConfig


@pytest.fixture(autouse=True)
def reset_singleton():
    ConcurrencyManager._instance = None
    yield
    ConcurrencyManager._instance = None


@pytest.fixture
def config():
    return ConcurrencyConfig(
        max_concurrent_orchestrations=3,
        max_concurrent_agent_calls=5,
    )


@pytest.fixture
def manager(config):
    return ConcurrencyManager(config)


class TestConcurrencyManager:

    @pytest.mark.asyncio
    async def test_orchestration_context_limits(self, config):
        manager = ConcurrencyManager(config)
        active_counts = []

        async def run_orch(orch_id, delay=0.05):
            async with manager.orchestration_context(orch_id):
                active_counts.append(manager._active_orchestrations)
                await asyncio.sleep(delay)

        tasks = [asyncio.create_task(run_orch(f"o-{i}")) for i in range(6)]
        await asyncio.gather(*tasks)

        assert max(active_counts) <= config.max_concurrent_orchestrations

    @pytest.mark.asyncio
    async def test_orchestration_context_tracks_count(self, manager):
        assert manager._active_orchestrations == 0

        async with manager.orchestration_context("test-1"):
            assert manager._active_orchestrations == 1

        assert manager._active_orchestrations == 0

    @pytest.mark.asyncio
    async def test_agent_call_context_limits(self, config):
        manager = ConcurrencyManager(config)
        active_counts = []

        async def call_agent(name):
            async with manager.agent_call_context(name):
                active_counts.append(manager._active_agent_calls)
                await asyncio.sleep(0.02)

        tasks = [asyncio.create_task(call_agent(f"agent-{i}")) for i in range(10)]
        await asyncio.gather(*tasks)

        assert max(active_counts) <= config.max_concurrent_agent_calls

    @pytest.mark.asyncio
    async def test_metrics_reflect_state(self, manager):
        metrics = manager.get_metrics()
        assert metrics["active_orchestrations"] == 0
        assert metrics["active_agent_calls"] == 0

        async with manager.orchestration_context("m-1"):
            metrics = manager.get_metrics()
            assert metrics["active_orchestrations"] == 1
            assert metrics["total_orchestrations"] == 1

    def test_singleton_get_instance(self, config):
        instance1 = ConcurrencyManager.get_instance(config)
        instance2 = ConcurrencyManager.get_instance(config)
        assert instance1 is instance2
