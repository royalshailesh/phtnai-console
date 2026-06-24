"""Tests for semaphore-based concurrency limits."""

import asyncio

import pytest

from src.api.app import _AppResources, MAX_CONCURRENT_REQUESTS


class TestSemaphoreGating:

    @pytest.mark.asyncio
    async def test_semaphore_limits_max_concurrent(self):
        res = _AppResources()
        await res.start()

        max_concurrent = 0
        current = 0
        lock = asyncio.Lock()

        async def worker():
            nonlocal max_concurrent, current
            async with res.request_semaphore:
                async with lock:
                    current += 1
                    max_concurrent = max(max_concurrent, current)
                await asyncio.sleep(0.01)
                async with lock:
                    current -= 1

        tasks = [asyncio.create_task(worker()) for _ in range(MAX_CONCURRENT_REQUESTS + 10)]
        await asyncio.gather(*tasks)

        assert max_concurrent <= MAX_CONCURRENT_REQUESTS
        await res.stop()

    @pytest.mark.asyncio
    async def test_semaphore_allows_sequential(self):
        res = _AppResources()
        await res.start()

        results = []
        for i in range(5):
            async with res.request_semaphore:
                results.append(i)

        assert results == [0, 1, 2, 3, 4]
        await res.stop()

    @pytest.mark.asyncio
    async def test_semaphore_releases_after_exception(self):
        res = _AppResources()
        await res.start()

        initial_value = res.request_semaphore._value

        with pytest.raises(ValueError):
            async with res.request_semaphore:
                raise ValueError("boom")

        assert res.request_semaphore._value == initial_value
        await res.stop()
