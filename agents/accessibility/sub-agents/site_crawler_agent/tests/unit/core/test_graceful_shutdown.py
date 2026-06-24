"""Tests for cleanup helpers and graceful shutdown from api/app.py."""

import asyncio
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.api.app import _cleanup_agent_resources, _cancel_straggler_tasks


class TestCleanupAgentResources:

    @pytest.mark.asyncio
    async def test_cleanup_closes_llm_router(self, mock_llm_router):
        app = MagicMock()
        app.state.llm_router = mock_llm_router
        app.state.mcp_manager = None
        app.state.agent = None

        await _cleanup_agent_resources(app)
        mock_llm_router.close.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_cleanup_closes_mcp_manager(self, mock_mcp_manager):
        app = MagicMock()
        app.state.llm_router = None
        app.state.mcp_manager = mock_mcp_manager
        app.state.agent = None

        await _cleanup_agent_resources(app)
        mock_mcp_manager.disconnect_all.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_cleanup_closes_agent(self, fake_agent):
        app = MagicMock()
        app.state.llm_router = None
        app.state.mcp_manager = None
        app.state.agent = fake_agent

        await _cleanup_agent_resources(app)
        assert fake_agent.state == "closed"

    @pytest.mark.asyncio
    async def test_cleanup_handles_missing_attrs(self):
        app = MagicMock()
        app.state = MagicMock(spec=[])
        await _cleanup_agent_resources(app)

    @pytest.mark.asyncio
    async def test_cleanup_handles_timeout(self):
        slow_router = AsyncMock()
        slow_router.close = AsyncMock(side_effect=asyncio.TimeoutError)
        app = MagicMock()
        app.state.llm_router = slow_router
        app.state.mcp_manager = None
        app.state.agent = None

        await _cleanup_agent_resources(app)


class TestCancelStragglerTasks:

    def test_cancel_straggler_tasks_no_loop(self):
        _cancel_straggler_tasks()
