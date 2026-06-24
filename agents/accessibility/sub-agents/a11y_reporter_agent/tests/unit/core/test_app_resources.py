"""Tests for _AppResources start/stop/semaphore/httpx/threadpool."""

import pytest

from src.api.app import _AppResources, MAX_CONCURRENT_REQUESTS


class TestAppResourcesStart:

    @pytest.mark.asyncio
    async def test_start_creates_semaphore(self):
        res = _AppResources()
        await res.start()
        assert res.request_semaphore is not None
        assert res.request_semaphore._value == MAX_CONCURRENT_REQUESTS
        await res.stop()

    @pytest.mark.asyncio
    async def test_start_creates_httpx_client(self):
        res = _AppResources()
        await res.start()
        assert res.httpx_client is not None
        assert not res.httpx_client.is_closed
        await res.stop()

    @pytest.mark.asyncio
    async def test_start_creates_thread_pool(self):
        res = _AppResources()
        await res.start()
        assert res.io_thread_pool is not None
        assert not res.io_thread_pool._shutdown
        await res.stop()


class TestAppResourcesStop:

    @pytest.mark.asyncio
    async def test_stop_closes_httpx_client(self):
        res = _AppResources()
        await res.start()
        client = res.httpx_client
        await res.stop()
        assert client.is_closed

    @pytest.mark.asyncio
    async def test_stop_shuts_down_thread_pool(self):
        res = _AppResources()
        await res.start()
        pool = res.io_thread_pool
        await res.stop()
        assert pool._shutdown

    @pytest.mark.asyncio
    async def test_stop_sets_shutting_down_flag(self):
        res = _AppResources()
        await res.start()
        assert not res.is_shutting_down
        await res.stop()
        assert res.is_shutting_down

    @pytest.mark.asyncio
    async def test_double_stop_is_safe(self):
        res = _AppResources()
        await res.start()
        await res.stop()
        await res.stop()

    @pytest.mark.asyncio
    async def test_is_shutting_down_false_initially(self):
        res = _AppResources()
        assert not res.is_shutting_down
