"""Tests for CircuitBreakerState open/closed/half-open transitions."""

from datetime import datetime, timedelta, timezone

import pytest

from . import router_module

CircuitBreakerState = router_module.CircuitBreakerState


class TestCircuitBreaker:

    def test_initial_state_is_closed(self):
        cb = CircuitBreakerState()
        assert cb.state == "closed"
        assert cb.failures == 0

    def test_record_failure_increments_count(self):
        cb = CircuitBreakerState()
        cb.record_failure()
        assert cb.failures == 1
        assert cb.last_failure is not None

    def test_opens_at_threshold(self):
        cb = CircuitBreakerState()
        threshold = 3
        for _ in range(threshold):
            cb.record_failure()

        assert cb.is_open(threshold=threshold, cooldown_seconds=60) is True
        assert cb.state == "open"

    def test_half_open_after_cooldown(self):
        cb = CircuitBreakerState()
        cb.failures = 5
        cb.state = "open"
        cb.last_failure = datetime.now(timezone.utc) - timedelta(seconds=120)

        assert cb.is_open(threshold=3, cooldown_seconds=60) is False
        assert cb.state == "half-open"

    def test_record_success_resets(self):
        cb = CircuitBreakerState()
        cb.failures = 5
        cb.state = "open"
        cb.record_success()

        assert cb.failures == 0
        assert cb.state == "closed"

    def test_stays_closed_below_threshold(self):
        cb = CircuitBreakerState()
        cb.record_failure()
        cb.record_failure()

        assert cb.is_open(threshold=5, cooldown_seconds=60) is False
        assert cb.state == "closed"
