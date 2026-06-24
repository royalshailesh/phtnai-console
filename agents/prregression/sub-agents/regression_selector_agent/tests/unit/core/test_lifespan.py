"""Tests for FastAPI lifespan startup/shutdown ordering."""

from unittest.mock import AsyncMock, MagicMock, patch

import pytest


class TestLifespan:

    @pytest.mark.asyncio
    async def test_lifespan_starts_resources(self):
        with patch("src.api.app.app_resources") as mock_res, \
             patch("src.api.app.health_checker", None):
            mock_res.start = AsyncMock()
            mock_res.stop = AsyncMock()

            from src.api.app import create_app
            app = create_app(title="test", version="0.0.1")

            async with app.router.lifespan_context(app):
                mock_res.start.assert_awaited_once()

    @pytest.mark.asyncio
    async def test_lifespan_wires_health_components(self):
        mock_hc = MagicMock()
        mock_hc.mark_startup_complete = MagicMock()
        mock_hc.create_router = MagicMock(return_value=MagicMock())

        with patch("src.api.app.app_resources") as mock_res, \
             patch("src.api.app.health_checker", mock_hc), \
             patch("src.api.app._wire_health_components") as mock_wire, \
             patch("src.api.app._cleanup_agent_resources", new_callable=AsyncMock), \
             patch("src.api.app._cancel_straggler_tasks"):
            mock_res.start = AsyncMock()
            mock_res.stop = AsyncMock()

            from src.api.app import create_app
            app = create_app(title="test", version="0.0.1")

            async with app.router.lifespan_context(app):
                mock_wire.assert_called_once()

    @pytest.mark.asyncio
    async def test_lifespan_marks_startup_complete(self):
        """Verify that after lifespan startup, the health_checker is marked complete.

        create_app creates its own HealthChecker and calls mark_startup_complete on it,
        so we verify via app.state.health_checker rather than mocking the global.
        """
        with patch("src.api.app.app_resources") as mock_res:
            mock_res.start = AsyncMock()
            mock_res.stop = AsyncMock()

            from src.api.app import create_app
            app = create_app(title="test", version="0.0.1")

            async with app.router.lifespan_context(app):
                hc = app.state.health_checker
                assert hc._startup_complete is True
