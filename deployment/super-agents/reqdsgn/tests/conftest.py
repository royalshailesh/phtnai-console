import pytest
from unittest.mock import AsyncMock, MagicMock
from core.concurrency import ConcurrencyConfig


@pytest.fixture
def concurrency_config():
    return ConcurrencyConfig(
        max_concurrent_orchestrations=10,
        max_concurrent_agent_calls=50,
        max_connections_per_agent=5,
        connection_keepalive=10,
        requests_per_second_per_agent=20,
        burst_allowance=10,
    )


@pytest.fixture
def mock_high_volume_handler():
    handler = MagicMock()
    handler.get_metrics.return_value = {
        "concurrency": {"active_orchestrations": 0, "active_agent_calls": 0},
        "connection_pools": {},
        "orchestrations": {"active": 0, "total": 0},
    }
    handler.shutdown = AsyncMock()
    return handler


@pytest.fixture
def mock_orchestrator():
    orchestrator = MagicMock()
    orchestrator.config = MagicMock()
    orchestrator.config.superAgent = MagicMock()
    orchestrator.config.superAgent.configuration = MagicMock()
    return orchestrator
