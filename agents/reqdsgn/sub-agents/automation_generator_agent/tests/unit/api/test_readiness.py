"""Tests for readiness logic including the dict-status fix."""

from unittest.mock import AsyncMock

import pytest

from src.api.health import HealthChecker, HealthCheckConfig


@pytest.fixture
def hc():
    return HealthChecker(
        config=HealthCheckConfig(enabled=True, check_llm=True, readiness_enabled=True),
        version="1.0.0",
    )


class TestCheckReadiness:

    @pytest.mark.asyncio
    async def test_not_ready_before_startup(self, hc):
        assert await hc.check_readiness() is False

    @pytest.mark.asyncio
    async def test_ready_without_llm_router(self, hc):
        hc.mark_startup_complete()
        assert await hc.check_readiness() is True

    @pytest.mark.asyncio
    async def test_ready_when_llm_healthy(self, hc, mock_llm_router):
        hc.mark_startup_complete()
        mock_llm_router.health_check = AsyncMock(return_value={"status": "healthy"})
        hc.set_components(llm_router=mock_llm_router)
        assert await hc.check_readiness() is True

    @pytest.mark.asyncio
    async def test_not_ready_when_llm_unhealthy(self, hc, mock_llm_router):
        hc.mark_startup_complete()
        mock_llm_router.health_check = AsyncMock(return_value={"status": "unhealthy"})
        hc.set_components(llm_router=mock_llm_router)
        assert await hc.check_readiness() is False

    @pytest.mark.asyncio
    async def test_not_ready_when_llm_down(self, hc, mock_llm_router):
        hc.mark_startup_complete()
        mock_llm_router.health_check = AsyncMock(return_value={"status": "down"})
        hc.set_components(llm_router=mock_llm_router)
        assert await hc.check_readiness() is False

    @pytest.mark.asyncio
    async def test_not_ready_when_llm_raises(self, hc, mock_llm_router):
        hc.mark_startup_complete()
        mock_llm_router.health_check = AsyncMock(side_effect=RuntimeError("boom"))
        hc.set_components(llm_router=mock_llm_router)
        assert await hc.check_readiness() is False


class TestIsReadySync:

    def test_is_ready_sync_false_before_startup(self, hc):
        assert hc.is_ready() is False

    def test_is_ready_sync_true_after_startup(self, hc):
        hc.mark_startup_complete()
        assert hc.is_ready() is True
