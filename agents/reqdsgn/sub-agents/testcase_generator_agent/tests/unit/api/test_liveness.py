"""Tests for liveness and startup probes."""

import pytest

from src.api.health import HealthChecker, HealthCheckConfig


@pytest.fixture
def hc():
    return HealthChecker(
        config=HealthCheckConfig(
            enabled=True,
            liveness_enabled=True,
            startup_enabled=True,
        ),
        version="1.0.0",
    )


class TestLiveness:

    @pytest.mark.asyncio
    async def test_liveness_always_true(self, hc):
        assert await hc.check_liveness() is True


class TestStartup:

    @pytest.mark.asyncio
    async def test_startup_false_initially(self, hc):
        assert await hc.check_startup() is False

    @pytest.mark.asyncio
    async def test_startup_true_after_mark(self, hc):
        hc.mark_startup_complete()
        assert await hc.check_startup() is True
