"""
Unit tests for V9 enterprise security hardening properties.

Verifies that AgentConfiguration, SecurityConfig, and RegulatoryConfig
correctly load all V9 schema properties without ValidationError.
"""

import pytest
from src.core.config_loader import (
    AgentConfiguration,
    SecurityConfig,
    RegulatoryConfig,
    GuardrailsConfig,
    ExecutionConfig,
    ModelConfig,
    ModelParameters,
)


MINIMAL_AGENT_CONFIG = {
    "agent_id": "test-agent-v9",
    "name": "V9 Security Test Agent",
    "version": "9.0.0",
    "owner": "security-team",
    "tenant": "test-tenant",
    "status": "draft",
    "domain": {"industry": "finance"},
    "model_config": {
        "primary_model": "gpt-4",
        "provider": "openai",
        "parameters": {"temperature": 0.7},
    },
    "prompt_config": {"system_prompt": "You are a test agent."},
    "guardrails": {"enforcement_mode": "enforce"},
    "tools": [],
    "skills": [],
    "memory_config": {},
    "context_strategy": {},
    "regulatory_profile": {},
    "risk_classification": {"level": "medium"},
    "observability_config": {},
    "deployment_metadata": {"environment": "dev"},
    "lifecycle": {},
    "security": {
        "rbac": {"enabled": True},
        "encryption_at_rest": True,
        "encryption_in_transit": True,
    },
    "evaluation": {},
    "cost_governance": {},
    "execution_config": {"pattern": "SIMPLE", "max_iterations": 10, "timeout_seconds": 300},
}


class TestSecurityConfigV9:
    """Tests for SecurityConfig V9 enhancements."""

    def test_zero_trust_as_bool(self):
        """V8 backward compat: zero_trust as boolean."""
        config = SecurityConfig(zero_trust=True)
        assert config.zero_trust is True

    def test_zero_trust_as_false(self):
        """V8 backward compat: zero_trust=False."""
        config = SecurityConfig(zero_trust=False)
        assert config.zero_trust is False

    def test_zero_trust_as_structured_object(self):
        """V9: zero_trust as rich structured object."""
        zt_config = {
            "verify_every_request": True,
            "assume_breached": True,
            "microsegmentation": {"enabled": True, "boundary": "per_agent"},
            "continuous_validation": {"enabled": True, "interval_seconds": 60},
            "least_privilege": {"enabled": True, "auto_revoke_unused_seconds": 3600},
        }
        config = SecurityConfig(zero_trust=zt_config)
        assert isinstance(config.zero_trust, dict)
        assert config.zero_trust["verify_every_request"] is True
        assert config.zero_trust["assume_breached"] is True
        assert config.zero_trust["microsegmentation"]["boundary"] == "per_agent"

    def test_extra_allow_preserves_unknown_keys(self):
        """SecurityConfig.extra='allow' preserves new sub-properties."""
        config = SecurityConfig(
            rbac={"enabled": True},
            new_future_security_property={"enabled": True, "mode": "strict"},
        )
        assert config.model_extra["new_future_security_property"]["enabled"] is True

    def test_abac_rich_model(self):
        """V9: ABAC with rich 4-category attribute model."""
        abac_config = {
            "enabled": True,
            "policy_engine": "opa",
            "attributes": {
                "agent": ["agent_id", "risk_level", "autonomy_level"],
                "request": ["action", "resource_type", "data_classification"],
                "environment": ["time_of_day", "deployment_env", "region"],
                "resource": ["sensitivity", "owner", "classification_level"],
            },
            "policies": [
                {
                    "id": "pol-1",
                    "effect": "deny",
                    "conditions": {"resource.sensitivity": "REGULATED"},
                    "priority": 1,
                }
            ],
            "default_effect": "deny",
        }
        config = SecurityConfig(abac=abac_config)
        assert config.abac["policy_engine"] == "opa"
        assert "agent" in config.abac["attributes"]

    def test_tool_sandboxing_object(self):
        """V9: tool_sandboxing as structured object."""
        sandboxing = {
            "enabled": True,
            "isolation_level": "container",
            "resource_limits": {"max_memory_mb": 512, "max_cpu_seconds": 30},
            "network_policy": "deny_all",
            "filesystem_policy": "read_only",
        }
        config = SecurityConfig(tool_sandboxing=sandboxing)
        assert config.tool_sandboxing["isolation_level"] == "container"

    def test_agent_interaction_policy(self):
        """V9: agent_interaction_policy structured object."""
        policy = {
            "trust_model": "zero_trust",
            "allowed_agents": ["agent-a", "agent-b"],
            "denied_agents": [],
            "message_signing": True,
            "max_delegation_depth": 2,
        }
        config = SecurityConfig(agent_interaction_policy=policy)
        assert config.agent_interaction_policy["trust_model"] == "zero_trust"


class TestRegulatoryConfigV9:
    """Tests for RegulatoryConfig V9 enhancements."""

    def test_gdpr_as_bool_backward_compat(self):
        """V8 backward compat: gdpr as boolean."""
        config = RegulatoryConfig(gdpr=True)
        assert config.gdpr is True

    def test_gdpr_as_structured_object(self):
        """V9: gdpr as structured object with sub-properties."""
        gdpr_config = {
            "enabled": True,
            "data_subject_access_request": True,
            "right_to_erasure": True,
            "consent_management": {"enabled": True, "granularity": "purpose"},
            "data_portability": True,
        }
        config = RegulatoryConfig(gdpr=gdpr_config)
        assert isinstance(config.gdpr, dict)
        assert config.gdpr["enabled"] is True
        assert config.gdpr["right_to_erasure"] is True

    def test_hipaa_as_bool_backward_compat(self):
        """V8 backward compat: hipaa as boolean."""
        config = RegulatoryConfig(hipaa=False)
        assert config.hipaa is False

    def test_hipaa_as_structured_object(self):
        """V9: hipaa as structured object."""
        hipaa_config = {
            "enabled": True,
            "phi_handling": "encrypt_at_rest_and_transit",
            "minimum_necessary": True,
            "audit_controls": {"enabled": True, "retention_days": 2555},
            "breach_notification": {"enabled": True, "within_hours": 72},
        }
        config = RegulatoryConfig(hipaa=hipaa_config)
        assert isinstance(config.hipaa, dict)
        assert config.hipaa["phi_handling"] == "encrypt_at_rest_and_transit"

    def test_sox_as_bool_backward_compat(self):
        """V8 backward compat: sox as boolean."""
        config = RegulatoryConfig(sox=True)
        assert config.sox is True

    def test_sox_as_structured_object(self):
        """V9: sox as structured object."""
        sox_config = {
            "enabled": True,
            "financial_data_controls": True,
            "change_management": {"approval_required": True, "audit_trail": True},
            "audit_trail": {"retention_years": 7, "immutable": True},
        }
        config = RegulatoryConfig(sox=sox_config)
        assert isinstance(config.sox, dict)
        assert config.sox["audit_trail"]["retention_years"] == 7

    def test_pcidss_new_property(self):
        """V9: pcidss is a new property."""
        pcidss_config = {
            "enabled": True,
            "level": 1,
            "cardholder_data_environment": True,
            "network_segmentation": True,
            "encryption_standard": "AES-256",
        }
        config = RegulatoryConfig(pcidss=pcidss_config)
        assert config.pcidss["level"] == 1
        assert config.pcidss["encryption_standard"] == "AES-256"

    def test_audit_logging_enriched(self):
        """V9: audit_logging with tamper_detection and export_destinations."""
        audit_config = {
            "enabled": True,
            "retention_days": 365,
            "tamper_detection": {"enabled": True, "algorithm": "SHA-256", "chain_validation": True},
            "export_destinations": [
                {"type": "S3", "bucket": "audit-logs", "region": "us-east-1"},
                {"type": "splunk", "endpoint": "https://splunk.corp.io"},
            ],
        }
        config = RegulatoryConfig(audit_logging=audit_config)
        assert config.audit_logging["tamper_detection"]["algorithm"] == "SHA-256"
        assert len(config.audit_logging["export_destinations"]) == 2


class TestAgentConfigurationV9RootProperties:
    """Tests for V9 root-level properties on AgentConfiguration."""

    def test_threat_model_loads(self):
        """V9: threat_model root property loads correctly."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "threat_model": {
                "version": "1.0",
                "last_reviewed": "2026-05-01T00:00:00Z",
                "trust_boundaries": [
                    {"id": "tb-1", "name": "Agent-to-LLM", "protocol": "HTTPS/TLS1.3"}
                ],
                "scenarios": [
                    {
                        "id": "ts-1",
                        "threat": "Prompt injection via user input",
                        "likelihood": "high",
                        "impact": "high",
                        "mitigation": "Input guardrails + sandboxing",
                    }
                ],
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.threat_model is not None
        assert config.threat_model["version"] == "1.0"
        assert len(config.threat_model["trust_boundaries"]) == 1

    def test_autonomy_level_loads(self):
        """V9: autonomy_level root property loads correctly."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "autonomy_level": {
                "current_level": "LEVEL_1_SUPERVISED",
                "max_level": "LEVEL_2_SEMI_AUTONOMOUS",
                "high_risk_actions": ["financial_transaction", "data_deletion"],
                "escalation_policy": {"target": "human_reviewer", "timeout_seconds": 300},
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.autonomy_level["current_level"] == "LEVEL_1_SUPERVISED"
        assert "financial_transaction" in config.autonomy_level["high_risk_actions"]

    def test_plan_verify_execute_loads(self):
        """V9: plan_verify_execute root property loads correctly."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "plan_verify_execute": {
                "enabled": True,
                "verification_gates": [
                    {"gate_id": "policy_check", "type": "policy", "blocking": True},
                    {"gate_id": "consensus", "type": "multi_agent", "min_agreement": 0.8},
                ],
                "max_plan_steps": 10,
                "require_human_approval_above_risk": "high",
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.plan_verify_execute["enabled"] is True
        assert len(config.plan_verify_execute["verification_gates"]) == 2

    def test_data_classification_loads(self):
        """V9: data_classification root property loads correctly."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "data_classification": {
                "default_level": "INTERNAL",
                "levels": {
                    "PUBLIC": {"model_restrictions": []},
                    "INTERNAL": {"model_restrictions": ["no_external_models"]},
                    "CONFIDENTIAL": {"model_restrictions": ["approved_models_only"]},
                    "RESTRICTED": {"model_restrictions": ["on_prem_only"]},
                    "REGULATED": {"regulation_types": ["PCI", "PII", "PHI"]},
                },
                "dlp_integration": {
                    "enabled": True,
                    "provider": "microsoft_purview",
                },
                "data_minimization": {"enabled": True, "retention_hours": 24},
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.data_classification["default_level"] == "INTERNAL"
        assert "REGULATED" in config.data_classification["levels"]

    def test_prompt_integrity_loads(self):
        """V9: prompt_integrity root property loads correctly."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "prompt_integrity": {
                "system_prompt_immutable": True,
                "signature_verification": {
                    "enabled": True,
                    "algorithm": "HMAC-SHA256",
                    "key_rotation_days": 30,
                },
                "meta_instruction_defense": True,
                "version_control": {
                    "enabled": True,
                    "require_approval": True,
                    "approval_roles": ["prompt_engineer", "security_lead"],
                },
                "external_content_policy": "sanitize_and_quote",
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.prompt_integrity["system_prompt_immutable"] is True
        assert config.prompt_integrity["signature_verification"]["algorithm"] == "HMAC-SHA256"

    def test_model_gateway_loads(self):
        """V9: model_gateway root property loads correctly."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "model_gateway": {
                "enabled": True,
                "gateway_url": "https://llm-gateway.internal.corp",
                "pii_redaction": {"before_model": True, "after_model": True},
                "model_allowlist": ["gpt-4", "gpt-4-turbo", "claude-3-opus"],
                "per_model_rate_limits": {"gpt-4": {"rpm": 60, "tpm": 100000}},
                "tls_enforcement": {"min_version": "1.3", "verify_certificates": True},
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.model_gateway["gateway_url"] == "https://llm-gateway.internal.corp"
        assert config.model_gateway["pii_redaction"]["before_model"] is True

    def test_network_security_loads(self):
        """V9: network_security root property loads correctly."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "network_security": {
                "egress_policy": "deny_by_default",
                "allowed_hosts": ["api.openai.com", "llm-gateway.internal.corp"],
                "denied_hosts": ["*.malicious.com"],
                "mtls": {"enabled": True, "cert_rotation_days": 90},
                "dns_policy": "internal_only",
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.network_security["egress_policy"] == "deny_by_default"
        assert "api.openai.com" in config.network_security["allowed_hosts"]

    def test_incident_response_loads(self):
        """V9: incident_response root property loads correctly."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "incident_response": {
                "anomaly_detection": {
                    "enabled": True,
                    "monitors": [
                        {"type": "unusual_tool_usage", "threshold_std_dev": 3.0},
                        {"type": "cost_spike", "threshold_percent": 200},
                        {"type": "data_access_anomaly", "lookback_hours": 24},
                    ],
                },
                "auto_remediation": {
                    "enabled": True,
                    "actions": ["revoke_credentials", "isolate_agent", "rollback_prompt"],
                },
                "escalation_contacts": [
                    {"role": "security_oncall", "channel": "pagerduty"},
                ],
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.incident_response["anomaly_detection"]["enabled"] is True
        assert len(config.incident_response["anomaly_detection"]["monitors"]) == 3

    def test_secure_sdlc_loads(self):
        """V9: secure_sdlc root property loads correctly."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "secure_sdlc": {
                "pre_production_gates": {
                    "threat_model_required": True,
                    "security_review_required": True,
                    "red_team_required": True,
                    "pen_test_signoff": True,
                    "prompt_review_required": True,
                    "tool_review_required": True,
                },
                "last_security_review": "2026-04-15T00:00:00Z",
                "review_frequency_days": 90,
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.secure_sdlc["pre_production_gates"]["threat_model_required"] is True

    def test_cross_agent_validation_loads(self):
        """V9: cross_agent_validation root property loads correctly."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "cross_agent_validation": {
                "enabled": True,
                "strategy": "SECONDARY_AGENT",
                "validation_agents": ["validator-agent-1"],
                "agreement_threshold": 0.8,
                "timeout_seconds": 30,
                "fallback_on_timeout": "proceed_with_warning",
                "critical_actions_only": True,
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.cross_agent_validation["strategy"] == "SECONDARY_AGENT"
        assert config.cross_agent_validation["agreement_threshold"] == 0.8

    def test_all_v9_properties_together(self):
        """V9: All new properties load simultaneously without conflict."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "security": {
                "rbac": {"enabled": True},
                "abac": {"enabled": True, "policy_engine": "opa"},
                "encryption_at_rest": True,
                "encryption_in_transit": True,
                "zero_trust": {
                    "verify_every_request": True,
                    "assume_breached": True,
                    "microsegmentation": {"enabled": True},
                    "continuous_validation": {"enabled": True},
                    "least_privilege": {"enabled": True},
                },
                "tool_sandboxing": {"enabled": True, "isolation_level": "container"},
                "agent_interaction_policy": {"trust_model": "zero_trust"},
            },
            "regulatory_profile": {
                "gdpr": {"enabled": True, "right_to_erasure": True},
                "hipaa": {"enabled": True, "phi_handling": "encrypt"},
                "sox": {"enabled": True, "change_management": {"approval_required": True}},
                "pcidss": {"enabled": True, "level": 1},
                "audit_logging": {
                    "enabled": True,
                    "tamper_detection": {"enabled": True},
                    "export_destinations": [{"type": "S3"}],
                },
            },
            "threat_model": {"version": "1.0", "scenarios": []},
            "autonomy_level": {"current_level": "LEVEL_1_SUPERVISED"},
            "plan_verify_execute": {"enabled": True},
            "data_classification": {"default_level": "INTERNAL"},
            "prompt_integrity": {"system_prompt_immutable": True},
            "model_gateway": {"enabled": True},
            "network_security": {"egress_policy": "deny_by_default"},
            "incident_response": {"anomaly_detection": {"enabled": True}},
            "secure_sdlc": {"pre_production_gates": {"threat_model_required": True}},
            "cross_agent_validation": {"enabled": True, "strategy": "CONSENSUS"},
        }
        config = AgentConfiguration(**cfg)

        assert isinstance(config.security.zero_trust, dict)
        assert config.security.zero_trust["verify_every_request"] is True
        assert isinstance(config.regulatory_profile.gdpr, dict)
        assert isinstance(config.regulatory_profile.hipaa, dict)
        assert isinstance(config.regulatory_profile.sox, dict)
        assert config.regulatory_profile.pcidss["level"] == 1
        assert config.threat_model["version"] == "1.0"
        assert config.autonomy_level["current_level"] == "LEVEL_1_SUPERVISED"
        assert config.plan_verify_execute["enabled"] is True
        assert config.data_classification["default_level"] == "INTERNAL"
        assert config.prompt_integrity["system_prompt_immutable"] is True
        assert config.model_gateway["enabled"] is True
        assert config.network_security["egress_policy"] == "deny_by_default"
        assert config.incident_response["anomaly_detection"]["enabled"] is True
        assert config.secure_sdlc["pre_production_gates"]["threat_model_required"] is True
        assert config.cross_agent_validation["strategy"] == "CONSENSUS"


class TestBackwardCompatibility:
    """Ensure V8-style configs still load without issues."""

    def test_v8_style_booleans_still_work(self):
        """V8 configs with boolean regulatory fields still load."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "security": {
                "rbac": {"enabled": True},
                "zero_trust": True,
                "encryption_at_rest": True,
                "encryption_in_transit": True,
            },
            "regulatory_profile": {
                "gdpr": True,
                "hipaa": False,
                "sox": True,
                "eu_ai_act": False,
            },
        }
        config = AgentConfiguration(**cfg)
        assert config.security.zero_trust is True
        assert config.regulatory_profile.gdpr is True
        assert config.regulatory_profile.hipaa is False
        assert config.regulatory_profile.sox is True

    def test_minimal_config_no_v9_properties(self):
        """Minimal V8 config without any V9 properties still loads."""
        config = AgentConfiguration(**MINIMAL_AGENT_CONFIG)
        assert config.agent_id == "test-agent-v9"
        assert config.threat_model is None
        assert config.autonomy_level is None
        assert config.plan_verify_execute is None
        assert config.data_classification is None
        assert config.prompt_integrity is None
        assert config.model_gateway is None
        assert config.network_security is None
        assert config.incident_response is None
        assert config.secure_sdlc is None
        assert config.cross_agent_validation is None

    def test_extra_unknown_root_properties_preserved(self):
        """Unknown root properties are preserved via extra='allow'."""
        cfg = {
            **MINIMAL_AGENT_CONFIG,
            "completely_new_future_property": {"enabled": True, "mode": "experimental"},
        }
        config = AgentConfiguration(**cfg)
        assert config.model_extra["completely_new_future_property"]["enabled"] is True
