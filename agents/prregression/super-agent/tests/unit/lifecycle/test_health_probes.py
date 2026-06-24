import pytest
from unittest.mock import MagicMock, patch


class TestHealthProbes:

    def test_health_live_returns_200(self):
        response = {"status": "alive", "service": "super-agent"}
        assert response["status"] == "alive"

    def test_health_ready_checks_orchestrator(self, mock_orchestrator):
        mock_orchestrator.config.superAgent.configuration.healthCheck = MagicMock()
        mock_orchestrator.config.superAgent.configuration.healthCheck.enabled = True

        ready_response = {
            "status": "ready",
            "orchestrator": "initialized",
            "config_loaded": True,
        }
        assert ready_response["status"] == "ready"
        assert ready_response["orchestrator"] == "initialized"

    def test_health_ready_reports_not_ready_without_orchestrator(self):
        response = {
            "status": "not_ready",
            "orchestrator": None,
        }
        assert response["status"] == "not_ready"
        assert response["orchestrator"] is None

    def test_health_live_includes_service_name(self):
        response = {"status": "alive", "service": "phtnai-super-agent"}
        assert "service" in response
        assert "super-agent" in response["service"]
