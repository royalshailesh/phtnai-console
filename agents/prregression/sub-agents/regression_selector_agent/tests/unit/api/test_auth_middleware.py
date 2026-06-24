"""Tests for AuthenticationMiddleware EXEMPT_PATHS."""

from src.api.middleware import AuthenticationMiddleware


class TestAuthMiddlewareExemptPaths:

    def test_exempt_paths_include_rpc(self):
        assert "/rpc" in AuthenticationMiddleware.EXEMPT_PATHS

    def test_exempt_paths_include_health(self):
        assert "/health" in AuthenticationMiddleware.EXEMPT_PATHS

    def test_exempt_paths_include_agent_info(self):
        assert "/agent/info" in AuthenticationMiddleware.EXEMPT_PATHS

    def test_exempt_paths_include_readyz(self):
        assert "/readyz" in AuthenticationMiddleware.EXEMPT_PATHS

    def test_exempt_paths_include_livez(self):
        assert "/livez" in AuthenticationMiddleware.EXEMPT_PATHS

    def test_exempt_paths_include_startupz(self):
        assert "/startupz" in AuthenticationMiddleware.EXEMPT_PATHS

    def test_exempt_paths_include_agent_execute(self):
        assert "/agent/execute" in AuthenticationMiddleware.EXEMPT_PATHS

    def test_exempt_paths_include_docs(self):
        assert "/docs" in AuthenticationMiddleware.EXEMPT_PATHS

    def test_exempt_paths_include_well_known_agent_card(self):
        assert "/.well-known/agent-card.json" in AuthenticationMiddleware.EXEMPT_PATHS
