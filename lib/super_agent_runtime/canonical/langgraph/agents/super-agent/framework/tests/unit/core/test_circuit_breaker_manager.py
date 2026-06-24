import pytest

from core.circuit_breaker import (
    CircuitBreakerManager,
    CircuitBreakerConfig,
    AgentCircuitBreaker,
    CircuitState,
)


@pytest.fixture(autouse=True)
def reset_singleton():
    CircuitBreakerManager._instance = None
    yield
    CircuitBreakerManager._instance = None


@pytest.fixture
def config():
    return CircuitBreakerConfig(
        enabled=True,
        failure_threshold=3,
        success_threshold=2,
        timeout_seconds=5,
    )


@pytest.fixture
def manager(config):
    return CircuitBreakerManager(config)


class TestCircuitBreakerManager:

    def test_get_or_create_returns_same_breaker(self, manager):
        breaker1 = manager.get_breaker("agent-1", "Agent1")
        breaker2 = manager.get_breaker("agent-1", "Agent1")
        assert breaker1 is breaker2

    def test_different_agents_different_breakers(self, manager):
        breaker1 = manager.get_breaker("agent-1", "Agent1")
        breaker2 = manager.get_breaker("agent-2", "Agent2")
        assert breaker1 is not breaker2

    def test_allow_request_delegates(self, manager):
        result = manager.allow_request("agent-1", "Agent1")
        assert result is True

    def test_record_success_delegates(self, manager):
        manager.record_success("agent-1", "Agent1")
        breaker = manager.get_breaker("agent-1")
        metrics = breaker.get_metrics()
        assert metrics.successful_requests == 1

    def test_record_failure_delegates(self, manager):
        error = TimeoutError("timed out")
        manager.record_failure("agent-1", error, "Agent1")
        breaker = manager.get_breaker("agent-1")
        metrics = breaker.get_metrics()
        assert metrics.failed_requests == 1

    def test_get_all_states_returns_dict(self, manager):
        manager.get_breaker("agent-1", "Agent1")
        manager.get_breaker("agent-2", "Agent2")

        status = manager.get_all_status()
        assert status["total_agents"] == 2
        assert "agent-1" in status["agents"]
        assert "agent-2" in status["agents"]

    def test_singleton_get_instance(self, config):
        instance1 = CircuitBreakerManager.get_instance(config)
        instance2 = CircuitBreakerManager.get_instance(config)
        assert instance1 is instance2
