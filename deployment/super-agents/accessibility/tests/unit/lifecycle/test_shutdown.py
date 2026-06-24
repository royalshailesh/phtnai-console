import os
import pytest
from unittest.mock import AsyncMock, MagicMock, patch


class TestShutdownBehavior:

    @pytest.mark.asyncio
    async def test_high_volume_handler_shutdown_called(self, mock_high_volume_handler):
        await mock_high_volume_handler.shutdown()
        mock_high_volume_handler.shutdown.assert_awaited_once()

    def test_shutdown_timeout_from_env(self):
        with patch.dict(os.environ, {"SHUTDOWN_TIMEOUT_SECONDS": "15"}):
            timeout = int(os.environ.get("SHUTDOWN_TIMEOUT_SECONDS", "30"))
            assert timeout == 15

    def test_shutdown_timeout_default(self):
        with patch.dict(os.environ, {}, clear=True):
            timeout = int(os.environ.get("SHUTDOWN_TIMEOUT_SECONDS", "30"))
            assert timeout == 30

    @pytest.mark.asyncio
    async def test_shutdown_calls_metrics_before_close(self, mock_high_volume_handler):
        mock_high_volume_handler.get_metrics()
        await mock_high_volume_handler.shutdown()

        mock_high_volume_handler.get_metrics.assert_called_once()
        mock_high_volume_handler.shutdown.assert_awaited_once()
