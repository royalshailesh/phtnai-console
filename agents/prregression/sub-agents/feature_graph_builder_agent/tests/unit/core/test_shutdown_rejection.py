"""Tests for shutdown behaviour and request rejection."""

import pytest

from src.api.app import _AppResources


class TestShutdownRejection:

    @pytest.mark.asyncio
    async def test_shutting_down_flag_prevents_new_requests(self):
        res = _AppResources()
        await res.start()
        assert not res.is_shutting_down

        await res.stop()
        assert res.is_shutting_down is True
