"""
Unit tests for V19 enterprise security configuration loading.

Verifies that OrchestrationConfig and SecurityConfig correctly load
all V19 security-hardening properties without dropping them.
"""

import sys
from pathlib import Path

import pytest

framework_root = Path(__file__).parent.parent.parent.parent
sys.path.insert(0, str(framework_root / "src"))
sys.path.insert(0, str(framework_root))

from core.config_loader import OrchestrationConfig, SecurityConfig


MINIMAL_ORCHESTRATION = {
    "schemaVersion": "19.0.0",
    "workflowId": "test-workflow-001",
    "orchestrationMetadata": {
        "id": "test-orch-001",
        "name": "V19 Security Test Orchestration",
        "version": "1.0.0",
        "createdBy": "test",
        "createdAt": "2026-05-09T00:00:00Z",
        "tags": ["test"],
    },
    "superAgent": {
        "id": "super-agent-001",
        "name": "Test Super Agent",
        "type": "ORCHESTRATOR",
        "orchestrationPattern": "PARALLEL_SEQUENTIAL",
        "phtnAgentId": "test-phtn-id",
        "runtime": {
            "framework": "langgraph",
            "language": "python",
            "version": "3.12",
            "entrypoint": "src/app.py",
        },
        "authentication": {"type": "NONE"},
    },
    "subAgents": [],
    "workflow": {
        "startNode": "start",
        "endNode": "end",
        "nodes": [
            {"id": "start", "type": "START"},
            {"id": "end", "type": "END"},
        ],
        "edges": [{"id": "edge-1", "source": "start", "target": "end"}],
    },
    "handoffStrategy": {
        "type": "SEQUENTIAL",
        "messageFormat": "JSON_RPC",
        "communicationProtocol": "A2A",
        "dataFlow": "PUSH",
    },
    "stateManagement": {
        "persistenceStrategy": "CHECKPOINT",
        "storageBackend": "REDIS",
        "checkpointInterval": 30,
        "stateRetentionDays": 7,
        "compressionEnabled": True,
        "encryptionEnabled": False,
    },
}


V19_SECURITY_SECTION = {
    "rbac": {"enabled": True, "roles": [{"role": "admin", "permissions": ["*"]}]},
    "dataProtection": {
        "enabled": True,
        "piiHandling": "MASKED",
        "noPiiLogging": True,
        "encryptionAtRest": True,
        "encryptionInTransit": True,
    },
    "auditLogging": {
        "enabled": True,
        "retentionDays": 365,
        "immutable": True,
        "includePromptVersions": True,
        "includeModelVersions": True,
        "includeToolCalls": True,
        "tamperDetection": True,
        "exportDestinations": ["OTEL", "SIEM"],
    },
    "rateLimiting": {"enabled": True, "maxRequestsPerMinute": 100},
    "abac": {
        "enabled": True,
        "policies": [
            {
                "id": "restrict-regulated-data",
                "name": "Restrict Regulated Data Access",
                "effect": "DENY",
                "conditions": {
                    "agentAttributes": {"clearanceLevel": "TOP_SECRET"},
                    "requestAttributes": {"dataClassification": "REGULATED"},
                },
                "priority": 10,
            }
        ],
        "defaultEffect": "DENY",
    },
    "zeroTrust": {
        "enabled": True,
        "verifyEveryRequest": True,
        "assumeBreached": True,
        "microsegmentation": False,
        "continuousValidation": True,
        "leastPrivilege": True,
    },
    "toolSandboxing": {
        "enabled": True,
        "executionMode": "CONTAINER",
        "networkPolicy": "ALLOW_LISTED",
        "allowedDomains": ["api.internal.com"],
        "maxExecutionTimeMs": 30000,
        "maxMemoryMb": 512,
        "filesystemPolicy": "READ_ONLY",
    },
    "agentInteractionPolicy": {
        "allowedAgents": ["data-fetcher-agent", "validator-agent"],
        "crossAgentMemorySharing": "SCOPED",
        "propagateRiskLevel": True,
        "requireMutualAuth": True,
        "delegationPolicy": "REDUCED_PRIVILEGE",
    },
}


V19_ROOT_PROPERTIES = {
    "threatModel": {
        "documentRef": "https://confluence.internal.com/threat-model/orch-001",
        "lastReviewedAt": "2026-04-15T10:00:00Z",
        "reviewedBy": "security-team",
        "trustBoundaries": [
            {
                "name": "super-to-sub",
                "from": "super-agent",
                "to": "data-fetcher",
                "protocol": "A2A_JSONRPC",
                "authRequired": True,
                "tlsRequired": True,
            }
        ],
        "scenarios": ["PROMPT_INJECTION", "DATA_EXFILTRATION", "COMPROMISED_AGENT"],
        "status": "APPROVED",
        "expiryDays": 90,
    },
    "autonomyLevels": {
        "defaultLevel": "LEVEL_1_LOW_RISK_AUTO",
        "perAgentOverrides": [
            {
                "agentId": "fund-transfer-agent",
                "level": "LEVEL_2_HIGH_RISK_HITL",
                "justification": "Handles monetary transactions",
            }
        ],
        "highRiskActions": ["FUND_TRANSFER", "DATA_DELETE"],
        "maxAutoApprovedAmount": 10000,
        "escalationPolicy": {
            "action": "ESCALATE_TO_HUMAN",
            "notificationChannel": "SLACK",
            "timeoutMs": 300000,
            "fallbackOnTimeout": "DENY",
        },
    },
    "planVerifyExecute": {
        "enabled": True,
        "verificationMode": "POLICY_CHECK",
        "planMaxActions": 5,
        "requiredForActions": ["TOOL_CALL", "DATA_MUTATION"],
    },
    "dataClassification": {
        "enabled": True,
        "defaultLevel": "INTERNAL",
        "classificationRules": [
            {"dataPattern": "CREDIT_CARD", "classification": "REGULATED", "regulationType": "PCI"},
        ],
        "dlpIntegration": {"provider": "MICROSOFT_PURVIEW", "scanInputs": True, "scanOutputs": True},
    },
    "promptIntegrity": {
        "immutableSystemPrompts": True,
        "promptSignatureVerification": True,
        "externalContentPolicy": "TREAT_AS_DATA",
    },
    "modelGateway": {
        "enabled": True,
        "gatewayUrl": "https://llm-gateway.internal.com",
        "policies": {"redactPiiBeforeModel": True, "enforceModelAllowlist": True},
        "providerAllowlist": ["AZURE_OPENAI", "ANTHROPIC"],
    },
    "networkSecurity": {
        "egressPolicy": "ALLOW_LISTED",
        "allowedEgressHosts": ["api.openai.com", "api.anthropic.com"],
        "mtlsRequired": True,
        "subAgentNetworkPolicy": "SERVICE_MESH",
    },
    "incidentResponse": {
        "enabled": True,
        "anomalyDetection": {
            "alertOnUnusualToolUsage": True,
            "alertOnCostSpike": True,
            "alertWebhook": "https://alerts.internal.com/webhook",
        },
        "autoRemediation": {"isolateCompromisedAgent": True, "killSwitchOnBreach": False},
    },
    "secureSDLC": {
        "requireThreatModel": True,
        "requireSecurityReview": True,
        "promptReviewRequired": True,
        "toolReviewRequired": True,
        "signoffRoles": ["SECURITY_ENGINEER", "PLATFORM_OWNER"],
    },
    "crossAgentValidation": {
        "enabled": True,
        "criticalDecisionPatterns": ["APPROVE_LOAN", "FUND_TRANSFER"],
        "validationStrategy": "SECONDARY_AGENT",
        "secondaryAgentId": "validator-agent",
        "minimumAgreement": 0.9,
        "fallbackOnDisagreement": "BLOCK",
    },
    "riskClassification": {
        "level": "HIGH",
        "justification": "Handles financial transactions",
        "mitigation": "HITL for all high-value operations",
        "reviewCadenceDays": 30,
    },
    "regulatoryProfile": {
        "gdpr": {"applicable": True, "lawfulBasis": "CONTRACT", "dpiaConducted": True},
        "pcidss": {"applicable": True, "cardDataHandling": "TOKENIZED_ONLY", "pciScope": "SAQ_A"},
        "dataResidency": {"required": True, "allowedRegions": ["EU", "UK"]},
    },
    "accessControl": {
        "enabled": True,
        "defaultTier": "READ_ONLY",
        "humanGateConfig": {
            "enabled": True,
            "privilegedOperations": ["KB_DELETE", "MEMORY_DELETE"],
            "approvalTimeoutMs": 300000,
            "fallbackOnTimeout": "DENY",
            "approvalWorkflow": {
                "type": "MULTI_APPROVER",
                "requiredApprovers": 2,
                "approverRoles": ["SECURITY_ADMIN", "COMPLIANCE_OFFICER"],
                "requireJustification": True,
            },
        },
    },
    "identityFederation": {
        "enabled": True,
        "vaultConfig": {"provider": "HASHICORP_VAULT", "authMethod": "KUBERNETES"},
        "workloadIdentity": {"enabled": True, "provider": "SPIFFE", "mtlsEnforced": True},
    },
}


class TestSecurityConfigV19:
    """Tests for SecurityConfig loading V19 properties."""

    def test_security_config_loads_all_v19_properties(self):
        """All V19 security sub-properties are preserved, not dropped."""
        config = SecurityConfig(**V19_SECURITY_SECTION)

        assert config.rbac is not None
        assert config.rbac["enabled"] is True
        assert config.dataProtection is not None
        assert config.dataProtection["piiHandling"] == "MASKED"
        assert config.auditLogging is not None
        assert config.auditLogging["immutable"] is True
        assert config.auditLogging["tamperDetection"] is True
        assert config.auditLogging["exportDestinations"] == ["OTEL", "SIEM"]
        assert config.rateLimiting is not None
        assert config.rateLimiting["maxRequestsPerMinute"] == 100

    def test_security_config_loads_abac(self):
        """ABAC with rich attribute model is not dropped."""
        config = SecurityConfig(**V19_SECURITY_SECTION)

        assert config.abac is not None
        assert config.abac["enabled"] is True
        assert len(config.abac["policies"]) == 1
        policy = config.abac["policies"][0]
        assert policy["effect"] == "DENY"
        assert "agentAttributes" in policy["conditions"]
        assert policy["priority"] == 10
        assert config.abac["defaultEffect"] == "DENY"

    def test_security_config_loads_zero_trust(self):
        """Zero trust structured object is not dropped."""
        config = SecurityConfig(**V19_SECURITY_SECTION)

        assert config.zeroTrust is not None
        assert config.zeroTrust["enabled"] is True
        assert config.zeroTrust["verifyEveryRequest"] is True
        assert config.zeroTrust["assumeBreached"] is True
        assert config.zeroTrust["continuousValidation"] is True
        assert config.zeroTrust["leastPrivilege"] is True

    def test_security_config_loads_tool_sandboxing(self):
        """Tool sandboxing config is not dropped."""
        config = SecurityConfig(**V19_SECURITY_SECTION)

        assert config.toolSandboxing is not None
        assert config.toolSandboxing["executionMode"] == "CONTAINER"
        assert config.toolSandboxing["networkPolicy"] == "ALLOW_LISTED"
        assert config.toolSandboxing["maxMemoryMb"] == 512

    def test_security_config_loads_agent_interaction_policy(self):
        """Agent interaction policy is not dropped."""
        config = SecurityConfig(**V19_SECURITY_SECTION)

        assert config.agentInteractionPolicy is not None
        assert "data-fetcher-agent" in config.agentInteractionPolicy["allowedAgents"]
        assert config.agentInteractionPolicy["delegationPolicy"] == "REDUCED_PRIVILEGE"

    def test_security_config_extra_allow_unknown_keys(self):
        """SecurityConfig accepts unknown keys via extra='allow'."""
        data = {**V19_SECURITY_SECTION, "futureSecurityFeature": {"enabled": True}}
        config = SecurityConfig(**data)
        assert config.model_dump().get("futureSecurityFeature") == {"enabled": True}


class TestOrchestrationConfigV19:
    """Tests for OrchestrationConfig loading V19 root properties."""

    def _build_config(self, **extra_props):
        data = {**MINIMAL_ORCHESTRATION, **extra_props}
        return OrchestrationConfig(**data)

    def test_loads_threat_model(self):
        config = self._build_config(threatModel=V19_ROOT_PROPERTIES["threatModel"])
        assert config.threatModel is not None
        assert config.threatModel["status"] == "APPROVED"
        assert len(config.threatModel["trustBoundaries"]) == 1
        assert "PROMPT_INJECTION" in config.threatModel["scenarios"]

    def test_loads_autonomy_levels(self):
        config = self._build_config(autonomyLevels=V19_ROOT_PROPERTIES["autonomyLevels"])
        assert config.autonomyLevels is not None
        assert config.autonomyLevels["defaultLevel"] == "LEVEL_1_LOW_RISK_AUTO"
        assert config.autonomyLevels["maxAutoApprovedAmount"] == 10000
        assert len(config.autonomyLevels["perAgentOverrides"]) == 1

    def test_loads_plan_verify_execute(self):
        config = self._build_config(planVerifyExecute=V19_ROOT_PROPERTIES["planVerifyExecute"])
        assert config.planVerifyExecute is not None
        assert config.planVerifyExecute["enabled"] is True
        assert config.planVerifyExecute["verificationMode"] == "POLICY_CHECK"

    def test_loads_data_classification(self):
        config = self._build_config(dataClassification=V19_ROOT_PROPERTIES["dataClassification"])
        assert config.dataClassification is not None
        assert config.dataClassification["defaultLevel"] == "INTERNAL"
        assert config.dataClassification["dlpIntegration"]["provider"] == "MICROSOFT_PURVIEW"

    def test_loads_prompt_integrity(self):
        config = self._build_config(promptIntegrity=V19_ROOT_PROPERTIES["promptIntegrity"])
        assert config.promptIntegrity is not None
        assert config.promptIntegrity["immutableSystemPrompts"] is True
        assert config.promptIntegrity["promptSignatureVerification"] is True

    def test_loads_model_gateway(self):
        config = self._build_config(modelGateway=V19_ROOT_PROPERTIES["modelGateway"])
        assert config.modelGateway is not None
        assert config.modelGateway["gatewayUrl"] == "https://llm-gateway.internal.com"
        assert "AZURE_OPENAI" in config.modelGateway["providerAllowlist"]

    def test_loads_network_security(self):
        config = self._build_config(networkSecurity=V19_ROOT_PROPERTIES["networkSecurity"])
        assert config.networkSecurity is not None
        assert config.networkSecurity["egressPolicy"] == "ALLOW_LISTED"
        assert config.networkSecurity["mtlsRequired"] is True
        assert config.networkSecurity["subAgentNetworkPolicy"] == "SERVICE_MESH"

    def test_loads_incident_response(self):
        config = self._build_config(incidentResponse=V19_ROOT_PROPERTIES["incidentResponse"])
        assert config.incidentResponse is not None
        assert config.incidentResponse["enabled"] is True
        assert config.incidentResponse["anomalyDetection"]["alertOnCostSpike"] is True

    def test_loads_secure_sdlc(self):
        config = self._build_config(secureSDLC=V19_ROOT_PROPERTIES["secureSDLC"])
        assert config.secureSDLC is not None
        assert config.secureSDLC["requireThreatModel"] is True
        assert "SECURITY_ENGINEER" in config.secureSDLC["signoffRoles"]

    def test_loads_cross_agent_validation(self):
        config = self._build_config(crossAgentValidation=V19_ROOT_PROPERTIES["crossAgentValidation"])
        assert config.crossAgentValidation is not None
        assert config.crossAgentValidation["validationStrategy"] == "SECONDARY_AGENT"
        assert config.crossAgentValidation["minimumAgreement"] == 0.9

    def test_loads_risk_classification(self):
        config = self._build_config(riskClassification=V19_ROOT_PROPERTIES["riskClassification"])
        assert config.riskClassification is not None
        assert config.riskClassification["level"] == "HIGH"

    def test_loads_regulatory_profile(self):
        config = self._build_config(regulatoryProfile=V19_ROOT_PROPERTIES["regulatoryProfile"])
        assert config.regulatoryProfile is not None
        assert config.regulatoryProfile["gdpr"]["applicable"] is True
        assert config.regulatoryProfile["pcidss"]["cardDataHandling"] == "TOKENIZED_ONLY"

    def test_loads_access_control(self):
        config = self._build_config(accessControl=V19_ROOT_PROPERTIES["accessControl"])
        assert config.accessControl is not None
        assert config.accessControl["humanGateConfig"]["approvalWorkflow"]["type"] == "MULTI_APPROVER"
        assert config.accessControl["humanGateConfig"]["approvalWorkflow"]["requiredApprovers"] == 2

    def test_loads_identity_federation(self):
        config = self._build_config(identityFederation=V19_ROOT_PROPERTIES["identityFederation"])
        assert config.identityFederation is not None
        assert config.identityFederation["vaultConfig"]["provider"] == "HASHICORP_VAULT"
        assert config.identityFederation["workloadIdentity"]["mtlsEnforced"] is True

    def test_loads_all_v19_properties_together(self):
        """Full V19 schema object with all security sections loads without error."""
        config = self._build_config(
            security=V19_SECURITY_SECTION,
            **V19_ROOT_PROPERTIES,
        )
        assert config.security is not None
        assert config.security.abac is not None
        assert config.security.zeroTrust is not None
        assert config.security.toolSandboxing is not None
        assert config.security.agentInteractionPolicy is not None
        assert config.threatModel is not None
        assert config.autonomyLevels is not None
        assert config.planVerifyExecute is not None
        assert config.dataClassification is not None
        assert config.promptIntegrity is not None
        assert config.modelGateway is not None
        assert config.networkSecurity is not None
        assert config.incidentResponse is not None
        assert config.secureSDLC is not None
        assert config.crossAgentValidation is not None
        assert config.riskClassification is not None
        assert config.regulatoryProfile is not None
        assert config.accessControl is not None
        assert config.identityFederation is not None

    def test_backward_compatible_without_v19_properties(self):
        """V18-style config (no V19 properties) still loads fine."""
        config = OrchestrationConfig(**MINIMAL_ORCHESTRATION)
        assert config.threatModel is None
        assert config.autonomyLevels is None
        assert config.planVerifyExecute is None
        assert config.dataClassification is None
        assert config.promptIntegrity is None
        assert config.modelGateway is None
        assert config.networkSecurity is None
        assert config.incidentResponse is None
        assert config.secureSDLC is None
        assert config.crossAgentValidation is None
        assert config.riskClassification is None
        assert config.regulatoryProfile is None
        assert config.accessControl is None
        assert config.identityFederation is None

    def test_security_none_when_absent(self):
        """Security section is None when not provided (backward compat)."""
        config = OrchestrationConfig(**MINIMAL_ORCHESTRATION)
        assert config.security is None

    def test_model_dump_preserves_all_v19(self):
        """model_dump() includes all V19 properties for serialization."""
        config = self._build_config(
            security=V19_SECURITY_SECTION,
            threatModel=V19_ROOT_PROPERTIES["threatModel"],
            autonomyLevels=V19_ROOT_PROPERTIES["autonomyLevels"],
        )
        dumped = config.model_dump(exclude_none=True)
        assert "threatModel" in dumped
        assert "autonomyLevels" in dumped
        assert "security" in dumped
        assert "abac" in dumped["security"]
        assert "zeroTrust" in dumped["security"]
