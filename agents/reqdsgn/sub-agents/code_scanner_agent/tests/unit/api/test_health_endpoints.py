"""Tests for K8s probe endpoints via HealthChecker.create_router()."""

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.health import HealthChecker, HealthCheckConfig


@pytest.fixture
def health_app():
    """Minimal FastAPI app with health router for endpoint testing."""
    hc = HealthChecker(
        config=HealthCheckConfig(
            enabled=True,
            liveness_enabled=True,
            readiness_enabled=True,
            startup_enabled=True,
            check_llm=False,
            check_tools=False,
            check_memory=False,
            check_mcp=False,
        ),
        version="1.0.0-test",
    )
    app = FastAPI()
    app.include_router(hc.create_router())
    app.state.health_checker = hc
    return app, hc


class TestHealthEndpoints:

    def test_health_returns_200(self, health_app):
        app, _ = health_app
        client = TestClient(app)
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"

    def test_livez_returns_200(self, health_app):
        app, _ = health_app
        client = TestClient(app)
        resp = client.get("/livez")
        assert resp.status_code == 200
        assert resp.json()["status"] == "live"

    def test_readyz_returns_503_before_startup(self, health_app):
        app, _ = health_app
        client = TestClient(app)
        resp = client.get("/readyz")
        assert resp.status_code == 503
        assert resp.json()["status"] == "not_ready"

    def test_readyz_returns_200_after_startup(self, health_app):
        app, hc = health_app
        hc.mark_startup_complete()
        client = TestClient(app)
        resp = client.get("/readyz")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ready"

    def test_startupz_returns_503_before_startup(self, health_app):
        app, _ = health_app
        client = TestClient(app)
        resp = client.get("/startupz")
        assert resp.status_code == 503
        assert resp.json()["status"] == "starting"

    def test_startupz_returns_200_after_startup(self, health_app):
        app, hc = health_app
        hc.mark_startup_complete()
        client = TestClient(app)
        resp = client.get("/startupz")
        assert resp.status_code == 200
        assert resp.json()["status"] == "started"

    def test_ready_legacy_returns_200_after_startup(self, health_app):
        app, hc = health_app
        hc.mark_startup_complete()
        client = TestClient(app)
        resp = client.get("/ready")
        assert resp.status_code == 200
        assert resp.json()["status"] == "ready"
