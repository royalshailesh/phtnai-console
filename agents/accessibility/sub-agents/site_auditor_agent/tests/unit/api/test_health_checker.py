"""Tests for HealthChecker init, set_components, uptime, and startup."""

import time

import pytest

from src.api.health import HealthChecker, HealthCheckConfig


@pytest.fixture
def hc():
    return HealthChecker(
        config=HealthCheckConfig(enabled=True, startup_enabled=True),
        version="2.0.0",
    )


class TestHealthCheckerInit:

    def test_init_defaults(self, hc):
        assert hc.version == "2.0.0"
        assert hc._startup_complete is False
        assert hc._llm_router is None
        assert hc._tool_registry is None
        assert hc._memory_manager is None
        assert hc._mcp_manager is None

    def test_set_components_stores_references(self, hc, mock_llm_router, mock_mcp_manager):
        hc.set_components(
            llm_router=mock_llm_router,
            mcp_manager=mock_mcp_manager,
        )
        assert hc._llm_router is mock_llm_router
        assert hc._mcp_manager is mock_mcp_manager

    def test_uptime_is_positive(self, hc):
        time.sleep(0.01)
        assert hc.uptime_seconds > 0

    def test_mark_startup_complete(self, hc):
        assert not hc._startup_complete
        hc.mark_startup_complete()
        assert hc._startup_complete is True
