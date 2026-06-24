import time
import pytest
from unittest.mock import patch
from datetime import datetime, timedelta, timezone

from core.circuit_breaker import (
    AgentCircuitBreaker,
    CircuitBreakerConfig,
    CircuitState,
    CircuitBreakerOpenError,
)


@pytest.fixture
def config():
    return CircuitBreakerConfig(
        enabled=True,
        failure_threshold=3,
        success_threshold=2,
        timeout_seconds=1,
        half_open_requests=2,
        failure_window_seconds=60,
    )


@pytest.fixture
def breaker(config):
    return AgentCircuitBreaker(
        agent_id="agent-1",
        agent_name="TestAgent",
        config=config,
    )


class TestCircuitBreaker:

    def test_initial_state_closed(self, breaker):
        assert breaker.state == CircuitState.CLOSED

    def test_allow_request_when_closed(self, breaker):
        assert breaker.allow_request() is True

    def test_opens_after_failure_threshold(self, breaker, config):
        for _ in range(config.failure_threshold):
            breaker.record_failure(TimeoutError("timed out"))

        assert breaker.state == CircuitState.OPEN

    def test_rejects_when_open(self, breaker, config):
        for _ in range(config.failure_threshold):
            breaker.record_failure(TimeoutError("timed out"))

        with pytest.raises(CircuitBreakerOpenError):
            breaker.allow_request()

    def test_transitions_to_half_open(self, breaker, config):
        for _ in range(config.failure_threshold):
            breaker.record_failure(TimeoutError("timed out"))

        assert breaker.state == CircuitState.OPEN

        breaker._opened_at = datetime.now(timezone.utc) - timedelta(seconds=config.timeout_seconds + 1)
        assert breaker.state == CircuitState.HALF_OPEN

    def test_closes_after_success_threshold(self, breaker, config):
        for _ in range(config.failure_threshold):
            breaker.record_failure(TimeoutError("timed out"))

        breaker._opened_at = datetime.now(timezone.utc) - timedelta(seconds=config.timeout_seconds + 1)
        _ = breaker.state

        for _ in range(config.success_threshold):
            breaker.record_success()

        assert breaker.state == CircuitState.CLOSED

    def test_reopens_on_failure_in_half_open(self, breaker, config):
        for _ in range(config.failure_threshold):
            breaker.record_failure(TimeoutError("timed out"))

        breaker._opened_at = datetime.now(timezone.utc) - timedelta(seconds=config.timeout_seconds + 1)
        _ = breaker.state
        assert breaker.state == CircuitState.HALF_OPEN

        breaker.record_failure(ConnectionError("refused"))
        assert breaker.state == CircuitState.OPEN

    def test_config_from_dict(self):
        data = {
            "enabled": True,
            "failureThreshold": 10,
            "successThreshold": 3,
            "timeout": 60,
            "halfOpenRequests": 5,
            "failureWindowSeconds": 120,
        }
        config = CircuitBreakerConfig.from_dict(data)
        assert config.enabled is True
        assert config.failure_threshold == 10
        assert config.success_threshold == 3
        assert config.timeout_seconds == 60
        assert config.half_open_requests == 5
        assert config.failure_window_seconds == 120

    def test_config_from_empty_dict(self):
        config = CircuitBreakerConfig.from_dict({})
        assert config.enabled is False
