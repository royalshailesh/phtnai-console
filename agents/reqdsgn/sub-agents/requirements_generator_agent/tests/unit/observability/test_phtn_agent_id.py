"""Tests for PHtnAgentIdParts from_header/to_header round-trip."""

import pytest

from src.observability.otel_logging import PHtnAgentIdParts


class TestPHtnAgentIdParts:

    def test_to_header_produces_18_parts(self):
        parts = PHtnAgentIdParts()
        header = parts.to_header()
        segments = header.split("|")
        assert len(segments) == 18

    def test_from_header_round_trip(self):
        original = PHtnAgentIdParts(
            tenant_group="grp",
            tenant="tnt",
            domain="fin",
            team="alpha",
            project="proj-1",
            user="usr-42",
            agent_type="SUB_AGENT",
            super_agent_id="sa-001",
            agent_id="sub-002",
            agent_instance_id="inst-003",
            agent_name="TestBot",
            environment="staging",
            correlation_id="corr-abc",
            trace_id="trace-xyz",
            span_id="span-123",
            hop_count="3",
            capability_id="cap-a",
            skill_id="skill-b",
        )
        header_str = original.to_header()
        parsed = PHtnAgentIdParts.from_header(header_str)
        assert parsed.to_header() == header_str

    def test_from_header_with_all_fields(self):
        raw = "g|t|d|tm|p|u|SUB|sa|sub|inst|name|prod|corr|tr|sp|5|cap|sk"
        parts = PHtnAgentIdParts.from_header(raw)
        assert parts.tenant_group == "g"
        assert parts.tenant == "t"
        assert parts.domain == "d"
        assert parts.team == "tm"
        assert parts.project == "p"
        assert parts.user == "u"
        assert parts.agent_type == "SUB"
        assert parts.super_agent_id == "sa"
        assert parts.agent_id == "sub"
        assert parts.agent_instance_id == "inst"
        assert parts.agent_name == "name"
        assert parts.environment == "prod"
        assert parts.correlation_id == "corr"
        assert parts.trace_id == "tr"
        assert parts.span_id == "sp"
        assert parts.hop_count == "5"
        assert parts.capability_id == "cap"
        assert parts.skill_id == "sk"

    def test_from_header_with_short_string(self):
        raw = "grp|tnt|dom"
        parts = PHtnAgentIdParts.from_header(raw)
        assert parts.tenant_group == "grp"
        assert parts.tenant == "tnt"
        assert parts.domain == "dom"
        assert parts.team == ""
        assert parts.skill_id == ""

    def test_from_config_uses_config_fields(self, fake_config):
        parts = PHtnAgentIdParts.from_config(
            config=fake_config,
            correlation_id="c-1",
            trace_id="t-1",
            span_id="s-1",
        )
        assert parts.tenant == fake_config.tenant
        assert parts.agent_id == fake_config.agent_id
        assert parts.agent_name == fake_config.name
        assert parts.correlation_id == "c-1"
        assert parts.environment == fake_config.deployment_metadata.environment
