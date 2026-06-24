"""Tests for environment variable configuration defaults."""

from src.api.app import (
    MAX_CONCURRENT_REQUESTS,
    HTTPX_MAX_CONNECTIONS,
    IO_THREAD_POOL_SIZE,
    SHUTDOWN_TIMEOUT_SECONDS,
)


class TestEnvConfiguration:

    def test_max_concurrent_requests_default(self):
        assert isinstance(MAX_CONCURRENT_REQUESTS, int)
        assert MAX_CONCURRENT_REQUESTS > 0

    def test_httpx_max_connections_default(self):
        assert isinstance(HTTPX_MAX_CONNECTIONS, int)
        assert HTTPX_MAX_CONNECTIONS > 0

    def test_io_thread_pool_size_default(self):
        assert isinstance(IO_THREAD_POOL_SIZE, int)
        assert IO_THREAD_POOL_SIZE > 0

    def test_shutdown_timeout_default(self):
        assert isinstance(SHUTDOWN_TIMEOUT_SECONDS, int)
        assert SHUTDOWN_TIMEOUT_SECONDS > 0
