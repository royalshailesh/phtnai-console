"""Tests for TracingMiddleware X-PHTN-Agent-ID parsing, hop count, ASCII encoding."""

import pytest
from dataclasses import dataclass
from fastapi import FastAPI
from fastapi.testclient import TestClient

from src.api.middleware import TracingMiddleware, ErrorHandlerMiddleware
from src.observability.otel_logging import PHtnAgentIdParts


@dataclass
class _MinConfig:
    """Minimal config to satisfy PHtnAgentIdParts.from_config."""
    tenant: str = "test-tenant"
    agent_id: str = "test-agent"
    instance_id: str = "inst-001"
    name: str = "TestBot"

    @dataclass
    class _Domain:
        industry: str = "test"

    @dataclass
    class _Meta:
        labels: dict = None
        def __post_init__(self):
            if self.labels is None:
                self.labels = {}

    @dataclass
    class _Deploy:
        environment: str = "test"

    @dataclass
    class _Obs:
        x_phtn_agent_id: dict = None
        def __post_init__(self):
            if self.x_phtn_agent_id is None:
                self.x_phtn_agent_id = {"agent_type": "SUB_AGENT"}

    domain: _Domain = None
    metadata: _Meta = None
    deployment_metadata: _Deploy = None
    observability_config: _Obs = None

    def __post_init__(self):
        if self.domain is None:
            self.domain = self._Domain()
        if self.metadata is None:
            self.metadata = self._Meta()
        if self.deployment_metadata is None:
            self.deployment_metadata = self._Deploy()
        if self.observability_config is None:
            self.observability_config = self._Obs()

    @dataclass
    class _Llm:
        primary_model: str = "gpt-4o-mini"

    llm_config: _Llm = None

    def __post_init__(self):
        if self.domain is None:
            self.domain = self._Domain()
        if self.metadata is None:
            self.metadata = self._Meta()
        if self.deployment_metadata is None:
            self.deployment_metadata = self._Deploy()
        if self.observability_config is None:
            self.observability_config = self._Obs()
        if self.llm_config is None:
            self.llm_config = self._Llm()


def _create_tracing_app(with_config=True):
    app = FastAPI()
    app.add_middleware(ErrorHandlerMiddleware)
    app.add_middleware(TracingMiddleware)

    if with_config:
        app.state.config = _MinConfig()
    else:
        app.state.config = None

    @app.get("/ping")
    async def ping():
        return {"ok": True}

    return app


class TestTracingMiddleware:

    def test_parses_incoming_phtn_header(self):
        app = _create_tracing_app()
        client = TestClient(app)

        header_val = PHtnAgentIdParts(
            tenant_group="grp", tenant="tnt", hop_count="1"
        ).to_header()

        resp = client.get("/ping", headers={"X-PHTN-Agent-ID": header_val})
        assert resp.status_code == 200
        assert "X-PHTN-Agent-ID" in resp.headers

    def test_increments_hop_count(self):
        app = _create_tracing_app()
        client = TestClient(app)

        parts = PHtnAgentIdParts(hop_count="1")
        header_val = parts.to_header()

        resp = client.get("/ping", headers={"X-PHTN-Agent-ID": header_val})
        returned_header = resp.headers["X-PHTN-Agent-ID"]
        returned_parts = PHtnAgentIdParts.from_header(returned_header)
        assert returned_parts.hop_count == "2"

    def test_generates_header_without_incoming(self):
        app = _create_tracing_app(with_config=True)
        client = TestClient(app)

        resp = client.get("/ping")
        assert resp.status_code == 200
        assert "X-PHTN-Agent-ID" in resp.headers
        assert resp.headers["X-PHTN-Agent-ID"] != ""

    def test_response_has_ascii_safe_header(self):
        app = _create_tracing_app()
        client = TestClient(app)

        parts = PHtnAgentIdParts(agent_name="Agent-ASCII", hop_count="1")
        header_val = parts.to_header()

        resp = client.get("/ping", headers={"X-PHTN-Agent-ID": header_val})
        returned = resp.headers["X-PHTN-Agent-ID"]
        assert returned.isascii()
