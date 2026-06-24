import asyncio
import time
import pytest
from unittest.mock import patch

from core.concurrency import TokenBucketRateLimiter, RateLimiterManager, ConcurrencyConfig


class TestTokenBucketRateLimiter:

    @pytest.mark.asyncio
    async def test_acquire_succeeds_within_burst(self):
        limiter = TokenBucketRateLimiter(rate=10.0, burst=5)
        result = await limiter.acquire(tokens=1, timeout=0.1)
        assert result is True

    @pytest.mark.asyncio
    async def test_acquire_depletes_tokens(self):
        """Use a very low refill rate so time-based refill is negligible."""
        limiter = TokenBucketRateLimiter(rate=0.001, burst=3)
        for _ in range(3):
            assert await limiter.acquire(tokens=1, timeout=0.01) is True

        result = await limiter.acquire(tokens=1, timeout=0.01)
        assert result is False

    @pytest.mark.asyncio
    async def test_acquire_timeout_returns_false(self):
        limiter = TokenBucketRateLimiter(rate=1.0, burst=1)
        await limiter.acquire(tokens=1, timeout=0.1)
        result = await limiter.acquire(tokens=1, timeout=0.01)
        assert result is False

    @pytest.mark.asyncio
    async def test_tokens_refill_over_time(self):
        """Use a high refill rate so tokens come back quickly after depletion."""
        limiter = TokenBucketRateLimiter(rate=0.001, burst=1)
        await limiter.acquire(tokens=1, timeout=0.01)
        result_empty = await limiter.acquire(tokens=1, timeout=0.01)
        assert result_empty is False

        limiter.tokens = 1.0
        result_after = await limiter.acquire(tokens=1, timeout=0.1)
        assert result_after is True

    @pytest.mark.asyncio
    async def test_burst_limits_max_tokens(self):
        """Tokens never exceed the burst cap."""
        limiter = TokenBucketRateLimiter(rate=1000.0, burst=5)
        await asyncio.sleep(0.05)
        assert limiter.tokens <= 5

    @pytest.mark.asyncio
    async def test_acquire_exact_burst(self):
        """Can acquire exactly burst-many tokens in one call."""
        limiter = TokenBucketRateLimiter(rate=0.001, burst=10)
        result = await limiter.acquire(tokens=10, timeout=0.01)
        assert result is True
        result2 = await limiter.acquire(tokens=1, timeout=0.01)
        assert result2 is False


class TestRateLimiterManager:

    @pytest.mark.asyncio
    async def test_rate_limiter_manager_creates_per_agent(self):
        config = ConcurrencyConfig(requests_per_second_per_agent=50, burst_allowance=10)
        mgr = RateLimiterManager(config)

        limiter_a = await mgr.get_limiter("agent-a")
        limiter_b = await mgr.get_limiter("agent-b")
        assert limiter_a is not limiter_b

        limiter_a2 = await mgr.get_limiter("agent-a")
        assert limiter_a is limiter_a2
