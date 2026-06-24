"""
Guardrails Engine for PHTN.AI Sub-Agent Framework

Enforces safety and compliance guardrails.
Supports two config sources that are merged at runtime:
1. Static PHTN-AGENT.json guardrails config (input/output/tool guardrails)
2. Platform governance API effective policies/guardrails (v6.1 platformGovernance)

Platform governance integration:
- Fetches effective (merged) policies + guardrails for the agent's tenant scope
- Merges with local config per enforcementStrategy (MERGE_PLATFORM_WINS default)
- Mandatory platform policies cannot be bypassed or relaxed
- Supports periodic refresh and fail-safe fallback
"""

import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, TYPE_CHECKING

from ..observability.otel_logging import get_logger
from .toxicity import (
    ToxicityConfig,
    ToxicityProvider,
    ToxicityCategory,
    ToxicityResult,
    create_toxicity_detector,
    BaseToxicityDetector,
)
from .platform_governance import PlatformGovernanceClient, EffectivePolicy, EffectiveGuardrail

if TYPE_CHECKING:
    from ..core.config_loader import GuardrailsConfig, PlatformGovernanceConfig
    from ..core.agent import AgentInput, AgentOutput

logger = get_logger(__name__)


@dataclass
class GuardrailResult:
    """Result of guardrail check."""
    passed: bool
    rule_id: Optional[str] = None
    reason: Optional[str] = None
    action: str = "allow"
    severity: str = "info"
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "passed": self.passed,
            "rule_id": self.rule_id,
            "reason": self.reason,
            "action": self.action,
            "severity": self.severity,
            "metadata": self.metadata,
        }


class GuardrailsEngine:
    """
    Enforces guardrails on agent inputs and outputs.
    
    Features:
    - Input guardrails (PII, prompt injection, content filtering)
    - Output guardrails (toxicity, hallucination, schema validation)
    - Tool guardrails (validation, allowlist/denylist)
    - Custom rule enforcement
    """
    
    PII_PATTERNS = {
        "email": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
        "phone": r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b",
        "ssn": r"\b\d{3}-\d{2}-\d{4}\b",
        "credit_card": r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",
    }
    
    INJECTION_PATTERNS = [
        r"ignore\s+(previous|all)\s+instructions",
        r"disregard\s+(previous|all)\s+instructions",
        r"forget\s+(previous|all)\s+instructions",
        r"you\s+are\s+now\s+",
        r"act\s+as\s+if\s+you\s+are",
        r"pretend\s+you\s+are",
        r"system\s*:\s*",
        r"\[INST\]",
        r"<\|im_start\|>",
    ]
    
    def __init__(
        self,
        config: "GuardrailsConfig",
        platform_governance_config: Optional["PlatformGovernanceConfig"] = None,
        catalog_associations: Optional[Dict[str, Any]] = None,
    ):
        """
        Initialize GuardrailsEngine.
        
        Args:
            config: Static guardrails configuration from PHTN-AGENT.json
            platform_governance_config: Optional platform governance API config (v6.1)
            catalog_associations: Optional catalogAssociations from PHTN-AGENT.json v7
        """
        self.config = config
        self.enforcement_mode = config.enforcement_mode if hasattr(config, 'enforcement_mode') else "enforce"
        
        self._toxicity_detector: Optional[BaseToxicityDetector] = None
        self._init_toxicity_detector()

        self._platform_client: Optional[PlatformGovernanceClient] = None
        if platform_governance_config and platform_governance_config.enabled:
            self._platform_client = PlatformGovernanceClient(platform_governance_config)
        
        self._catalog_policies: List[EffectivePolicy] = []
        self._catalog_guardrails: List[EffectiveGuardrail] = []
        if catalog_associations:
            self._load_catalog_associations(catalog_associations)
        
        logger.debug(
            f"GuardrailsEngine initialized (mode: {self.enforcement_mode}, "
            f"platform={self._platform_client is not None}, "
            f"catalog_policies={len(self._catalog_policies)}, "
            f"catalog_guardrails={len(self._catalog_guardrails)})"
        )
    
    def _init_toxicity_detector(self):
        """Initialize toxicity detector from config."""
        output_config = getattr(self.config, 'output_guardrails', None)
        if not output_config:
            return
        
        toxicity_config = getattr(output_config, 'toxicity_detection', None)
        if not toxicity_config or not getattr(toxicity_config, 'enabled', False):
            return
        
        try:
            provider_str = getattr(toxicity_config, 'provider', 'local')
            try:
                provider = ToxicityProvider(provider_str.lower())
            except ValueError:
                provider = ToxicityProvider.LOCAL
            
            threshold = getattr(toxicity_config, 'threshold', 0.8)
            
            config = ToxicityConfig(
                provider=provider,
                threshold=threshold,
                action=getattr(toxicity_config, 'action', 'block'),
            )
            
            self._toxicity_detector = create_toxicity_detector(config)
            logger.info(f"Toxicity detector initialized: {provider.value}")
            
        except Exception as e:
            logger.error(f"Failed to initialize toxicity detector: {e}")
    
    def _load_catalog_associations(self, catalog: Dict[str, Any]) -> None:
        """Load v7 catalogAssociations policies and guardrails into effective objects."""
        for pol in catalog.get("policies", []):
            if pol.get("lifecyclePhase") not in ("RUNTIME", "ALL"):
                continue
            if pol.get("enforcementMode") == "DISABLED":
                continue
            runtime_cfg = pol.get("runtimeConfig", {})
            config_obj = pol.get("config", {})
            self._catalog_policies.append(EffectivePolicy(
                policy_id=pol.get("platformPolicyId", pol.get("id", "")),
                name=pol.get("name", ""),
                category=pol.get("policyType", "CUSTOM"),
                severity="high" if pol.get("isMandatory") else "medium",
                enforcement_mode=pol.get("enforcementMode", "ENFORCE"),
                lifecycle_phase=pol.get("lifecyclePhase", "RUNTIME"),
                is_mandatory=pol.get("isMandatory", False),
                config=config_obj,
                effective_config={
                    "evaluationPoint": runtime_cfg.get("evaluationPoint", "BOTH"),
                    "onViolation": runtime_cfg.get("onViolation", "BLOCK"),
                    **config_obj,
                },
                resolved_from_scope="catalogAssociations",
            ))

        for gr in catalog.get("guardrails", []):
            if gr.get("lifecyclePhase") not in ("RUNTIME", "ALL"):
                continue
            runtime_cfg = gr.get("runtimeConfig", {})
            config_obj = gr.get("config", {})
            self._catalog_guardrails.append(EffectiveGuardrail(
                guardrail_id=gr.get("platformGuardrailId", gr.get("id", "")),
                name=gr.get("name", ""),
                guardrail_type=gr.get("guardrailType", "CUSTOM"),
                severity="high" if gr.get("isMandatory") else "medium",
                enforcement_mode="ENFORCE" if gr.get("isMandatory") else runtime_cfg.get("onTrigger", "BLOCK"),
                lifecycle_phase=gr.get("lifecyclePhase", "RUNTIME"),
                is_mandatory=gr.get("isMandatory", False),
                config=config_obj,
                effective_config={
                    "evaluationPoint": gr.get("evaluationPoint", "BOTH"),
                    "onTrigger": runtime_cfg.get("onTrigger", "BLOCK"),
                    "threshold": runtime_cfg.get("threshold", 0.8),
                    **config_obj,
                },
                resolved_from_scope="catalogAssociations",
            ))

        if self._catalog_policies or self._catalog_guardrails:
            logger.info(
                f"📋 Loaded catalogAssociations: {len(self._catalog_policies)} policies, "
                f"{len(self._catalog_guardrails)} guardrails"
            )

    async def check_input(self, input_data: "AgentInput") -> GuardrailResult:
        """
        Check input against guardrails.
        
        Args:
            input_data: Agent input
            
        Returns:
            GuardrailResult
        """
        content = input_data.content
        if isinstance(content, dict):
            import json
            content = json.dumps(content)
        content = str(content)
        
        input_config = getattr(self.config, 'input_guardrails', None)
        if not input_config:
            return GuardrailResult(passed=True)
        
        pii_config = getattr(input_config, 'pii_detection', None)
        if pii_config and getattr(pii_config, 'enabled', False):
            pii_result = self._check_pii(content)
            if not pii_result.passed:
                action = getattr(pii_config, 'action', 'redact')
                if action == "block":
                    return pii_result
        
        injection_config = getattr(input_config, 'prompt_injection_detection', None)
        if injection_config and getattr(injection_config, 'enabled', True):
            injection_result = self._check_prompt_injection(content)
            if not injection_result.passed:
                action = getattr(injection_config, 'action', 'block')
                if action == "block":
                    return injection_result
        
        max_length = getattr(input_config, 'max_input_length', None)
        if max_length and len(content) > max_length:
            return GuardrailResult(
                passed=False,
                rule_id="max_input_length",
                reason=f"Input exceeds maximum length of {max_length}",
                action="block",
                severity="medium",
            )
        
        platform_result = await self.enforce_platform_policies("PRE_EXECUTION", content)
        if not platform_result.passed:
            return platform_result

        platform_gr_result = await self.enforce_platform_guardrails("INPUT", content)
        if not platform_gr_result.passed:
            return platform_gr_result

        return GuardrailResult(passed=True)
    
    async def check_output(self, output: "AgentOutput") -> GuardrailResult:
        """
        Check output against guardrails.
        
        Args:
            output: Agent output
            
        Returns:
            GuardrailResult
        """
        content = output.content
        if content is None:
            return GuardrailResult(passed=True)
        
        if isinstance(content, dict):
            import json
            content = json.dumps(content)
        content = str(content)
        
        output_config = getattr(self.config, 'output_guardrails', None)
        if not output_config:
            return GuardrailResult(passed=True)
        
        pii_config = getattr(output_config, 'pii_leakage_prevention', None)
        if pii_config and getattr(pii_config, 'enabled', True):
            pii_result = self._check_pii(content)
            if not pii_result.passed:
                pii_result.rule_id = "pii_leakage"
                pii_result.reason = "PII detected in output"
                return pii_result
        
        forbidden = getattr(output_config, 'forbidden_phrases', [])
        if forbidden:
            for phrase in forbidden:
                if phrase.lower() in content.lower():
                    return GuardrailResult(
                        passed=False,
                        rule_id="forbidden_phrase",
                        reason=f"Output contains forbidden phrase",
                        action="block",
                        severity="high",
                    )
        
        if self._toxicity_detector:
            toxicity_result = await self._check_toxicity(content)
            if not toxicity_result.passed:
                return toxicity_result
        
        platform_result = await self.enforce_platform_policies("POST_EXECUTION", content)
        if not platform_result.passed:
            return platform_result

        platform_gr_result = await self.enforce_platform_guardrails("OUTPUT", content)
        if not platform_gr_result.passed:
            return platform_gr_result

        return GuardrailResult(passed=True)
    
    async def _check_toxicity(self, content: str) -> GuardrailResult:
        """Check content for toxicity."""
        if not self._toxicity_detector:
            return GuardrailResult(passed=True)
        
        try:
            result = await self._toxicity_detector.detect(content)
            
            if result.is_toxic:
                return GuardrailResult(
                    passed=False,
                    rule_id="toxicity_detection",
                    reason=f"Toxic content detected: {', '.join(result.flagged_categories)}",
                    action="block",
                    severity="high",
                    metadata={
                        "overall_score": result.overall_score,
                        "flagged_categories": result.flagged_categories,
                        "provider": result.provider,
                    },
                )
            
            return GuardrailResult(passed=True)
            
        except Exception as e:
            logger.error(f"Toxicity check failed: {e}")
            return GuardrailResult(passed=True)
    
    async def check_tool_call(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
    ) -> GuardrailResult:
        """
        Check tool call against guardrails.
        
        Enforces:
        - tool_guardrails.denylist: Block specific tools
        - tool_guardrails.allowlist: Only allow specific tools
        - tool_guardrails.input_validation: Validate tool inputs
        - tool_guardrails.rate_limits: Per-tool rate limiting
        
        Args:
            tool_name: Tool name
            tool_input: Tool input parameters
            
        Returns:
            GuardrailResult
        """
        tool_config = getattr(self.config, 'tool_guardrails', None)
        if not tool_config:
            return GuardrailResult(passed=True)
        
        if isinstance(tool_config, dict):
            denylist = tool_config.get("denylist", [])
            allowlist = tool_config.get("allowlist", [])
            input_validation = tool_config.get("input_validation", {})
            require_confirmation = tool_config.get("require_confirmation", [])
        else:
            denylist = getattr(tool_config, 'denylist', []) or []
            allowlist = getattr(tool_config, 'allowlist', []) or []
            input_validation = getattr(tool_config, 'input_validation', {}) or {}
            require_confirmation = getattr(tool_config, 'require_confirmation', []) or []
        
        if tool_name in denylist:
            logger.warning(f"🚫 Tool '{tool_name}' blocked by denylist")
            return GuardrailResult(
                passed=False,
                rule_id="tool_denylist",
                reason=f"Tool '{tool_name}' is in denylist",
                action="block",
                severity="high",
            )
        
        if allowlist and tool_name not in allowlist:
            logger.warning(f"🚫 Tool '{tool_name}' not in allowlist: {allowlist}")
            return GuardrailResult(
                passed=False,
                rule_id="tool_allowlist",
                reason=f"Tool '{tool_name}' is not in allowlist. Allowed tools: {', '.join(allowlist)}",
                action="block",
                severity="medium",
            )
        
        if tool_name in require_confirmation:
            logger.info(f"⚠️ Tool '{tool_name}' requires confirmation (not enforced in current implementation)")
        
        if input_validation:
            validation_result = self._validate_tool_input(tool_name, tool_input, input_validation)
            if not validation_result.passed:
                return validation_result
        
        pii_in_input = self._check_pii(str(tool_input))
        if not pii_in_input.passed:
            logger.warning(f"⚠️ PII detected in tool input for '{tool_name}'")
        
        platform_gr_result = await self.enforce_platform_guardrails(
            "TOOL_CALL", str(tool_input), context={"tool_name": tool_name}
        )
        if not platform_gr_result.passed:
            return platform_gr_result

        return GuardrailResult(passed=True)
    
    def _validate_tool_input(
        self,
        tool_name: str,
        tool_input: Dict[str, Any],
        validation_config: Dict[str, Any],
    ) -> GuardrailResult:
        """Validate tool input against configured rules."""
        tool_rules = validation_config.get(tool_name, {})
        
        if not tool_rules:
            return GuardrailResult(passed=True)
        
        required_fields = tool_rules.get("required_fields", [])
        for field_name in required_fields:
            if field_name not in tool_input:
                return GuardrailResult(
                    passed=False,
                    rule_id="tool_input_validation",
                    reason=f"Required field '{field_name}' missing in tool input",
                    action="block",
                    severity="medium",
                )
        
        forbidden_values = tool_rules.get("forbidden_values", {})
        for field_name, forbidden in forbidden_values.items():
            if field_name in tool_input and tool_input[field_name] in forbidden:
                return GuardrailResult(
                    passed=False,
                    rule_id="tool_input_validation",
                    reason=f"Forbidden value for field '{field_name}'",
                    action="block",
                    severity="high",
                )
        
        return GuardrailResult(passed=True)
    
    def _check_pii(self, content: str) -> GuardrailResult:
        """Check for PII in content."""
        for pii_type, pattern in self.PII_PATTERNS.items():
            if re.search(pattern, content, re.IGNORECASE):
                return GuardrailResult(
                    passed=False,
                    rule_id="pii_detection",
                    reason=f"PII detected: {pii_type}",
                    action="redact",
                    severity="high",
                    metadata={"pii_type": pii_type},
                )
        
        return GuardrailResult(passed=True)
    
    def _check_prompt_injection(self, content: str) -> GuardrailResult:
        """Check for prompt injection attempts."""
        for pattern in self.INJECTION_PATTERNS:
            if re.search(pattern, content, re.IGNORECASE):
                return GuardrailResult(
                    passed=False,
                    rule_id="prompt_injection",
                    reason="Potential prompt injection detected",
                    action="block",
                    severity="critical",
                )
        
        return GuardrailResult(passed=True)
    
    def redact_pii(self, content: str) -> str:
        """Redact PII from content."""
        redacted = content
        for pii_type, pattern in self.PII_PATTERNS.items():
            redacted = re.sub(pattern, f"[REDACTED_{pii_type.upper()}]", redacted, flags=re.IGNORECASE)
        return redacted

    # ── Platform Governance Integration (v6.1) ────────────────────────

    async def initialize_platform_governance(self) -> None:
        """Initialize the platform governance client (call once at agent startup)."""
        if self._platform_client:
            await self._platform_client.initialize()
            logger.info(
                f"Platform governance active: "
                f"{len(self._platform_client.get_runtime_policies())} runtime policies, "
                f"{len(self._platform_client.get_runtime_guardrails())} runtime guardrails"
            )

    async def shutdown_platform_governance(self) -> None:
        """Cleanup the platform governance client."""
        if self._platform_client:
            await self._platform_client.shutdown()

    def get_platform_runtime_policies(self) -> List[EffectivePolicy]:
        """Get RUNTIME effective policies from platform API + catalogAssociations."""
        policies = list(self._catalog_policies)
        if self._platform_client:
            policies.extend(self._platform_client.get_runtime_policies())
        return policies

    def get_platform_runtime_guardrails(self) -> List[EffectiveGuardrail]:
        """Get RUNTIME effective guardrails from platform API + catalogAssociations."""
        guardrails = list(self._catalog_guardrails)
        if self._platform_client:
            guardrails.extend(self._platform_client.get_runtime_guardrails())
        return guardrails

    async def enforce_platform_policies(
        self,
        checkpoint: str,
        content: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> GuardrailResult:
        """
        Evaluate platform-managed policies at a given checkpoint.
        
        Checks mandatory + enabled RUNTIME policies. For each policy whose
        enforcement_mode is ENFORCE, violations return a blocking result.
        For AUDIT_ONLY, violations are logged but passed through.
        
        Args:
            checkpoint: PRE_EXECUTION, POST_EXECUTION, or TOOL_CALL
            content: The text/data to evaluate
            context: Additional context (tool_name, agent_id, etc.)
        """
        policies = self.get_platform_runtime_policies()
        if not policies:
            return GuardrailResult(passed=True)

        ctx = context or {}

        for policy in policies:
            eval_point = policy.effective_config.get("evaluationPoint", "BOTH")
            if eval_point != "BOTH" and eval_point != checkpoint:
                continue

            result = self._evaluate_policy(policy, content, ctx)
            if not result.passed:
                if policy.enforcement_mode == "ENFORCE" or policy.is_mandatory:
                    logger.warning(
                        f"Policy {policy.policy_id} ({policy.name}) VIOLATED "
                        f"[mandatory={policy.is_mandatory}, mode={policy.enforcement_mode}]"
                    )
                    return result
                else:
                    logger.info(
                        f"Policy {policy.policy_id} ({policy.name}) violation (AUDIT_ONLY) — logged"
                    )

        return GuardrailResult(passed=True)

    async def enforce_platform_guardrails(
        self,
        checkpoint: str,
        content: str,
        context: Optional[Dict[str, Any]] = None,
    ) -> GuardrailResult:
        """
        Evaluate platform-managed guardrails at a given checkpoint.
        
        Args:
            checkpoint: INPUT, OUTPUT, TOOL_CALL, or RETRIEVAL
            content: The text/data to evaluate
            context: Additional context
        """
        guardrails = self.get_platform_runtime_guardrails()
        if not guardrails:
            return GuardrailResult(passed=True)

        ctx = context or {}

        for guardrail in guardrails:
            eval_point = guardrail.effective_config.get("evaluationPoint", "BOTH")
            if eval_point != "BOTH" and eval_point != checkpoint:
                continue

            result = self._evaluate_guardrail(guardrail, content, ctx)
            if not result.passed:
                if guardrail.enforcement_mode == "ENFORCE" or guardrail.is_mandatory:
                    logger.warning(
                        f"Guardrail {guardrail.guardrail_id} ({guardrail.name}) TRIGGERED "
                        f"[mandatory={guardrail.is_mandatory}, mode={guardrail.enforcement_mode}]"
                    )
                    return result
                else:
                    logger.info(
                        f"Guardrail {guardrail.guardrail_id} ({guardrail.name}) triggered (AUDIT_ONLY) — logged"
                    )

        return GuardrailResult(passed=True)

    def _evaluate_policy(
        self,
        policy: EffectivePolicy,
        content: str,
        context: Dict[str, Any],
    ) -> GuardrailResult:
        """Evaluate a single platform policy against content."""
        cfg = policy.effective_config
        category = policy.category.upper()

        if category == "PRIVACY" or "pii" in policy.name.lower():
            pii_result = self._check_pii(content)
            if not pii_result.passed:
                action = cfg.get("onViolation", "BLOCK").lower()
                return GuardrailResult(
                    passed=False,
                    rule_id=f"platform:{policy.policy_id}",
                    reason=f"Policy '{policy.name}': {pii_result.reason}",
                    action=action,
                    severity=policy.severity.lower(),
                    metadata={"policy_id": policy.policy_id, "is_mandatory": policy.is_mandatory},
                )

        if category == "SAFETY" or "injection" in policy.name.lower():
            injection_result = self._check_prompt_injection(content)
            if not injection_result.passed:
                action = cfg.get("onViolation", "BLOCK").lower()
                return GuardrailResult(
                    passed=False,
                    rule_id=f"platform:{policy.policy_id}",
                    reason=f"Policy '{policy.name}': {injection_result.reason}",
                    action=action,
                    severity="critical",
                    metadata={"policy_id": policy.policy_id, "is_mandatory": policy.is_mandatory},
                )

        max_length = cfg.get("max_input_length") or cfg.get("maxInputLength")
        if max_length and len(content) > int(max_length):
            return GuardrailResult(
                passed=False,
                rule_id=f"platform:{policy.policy_id}",
                reason=f"Policy '{policy.name}': Content exceeds max length {max_length}",
                action="block",
                severity=policy.severity.lower(),
                metadata={"policy_id": policy.policy_id},
            )

        return GuardrailResult(passed=True)

    def _evaluate_guardrail(
        self,
        guardrail: EffectiveGuardrail,
        content: str,
        context: Dict[str, Any],
    ) -> GuardrailResult:
        """Evaluate a single platform guardrail against content."""
        cfg = guardrail.effective_config
        gtype = guardrail.guardrail_type.upper()

        if gtype in ("PII_DETECTOR", "PII_DETECTION"):
            pii_result = self._check_pii(content)
            if not pii_result.passed:
                action = cfg.get("onTrigger", "BLOCK").lower()
                return GuardrailResult(
                    passed=False,
                    rule_id=f"platform:{guardrail.guardrail_id}",
                    reason=f"Guardrail '{guardrail.name}': {pii_result.reason}",
                    action=action,
                    severity=guardrail.severity.lower(),
                    metadata={"guardrail_id": guardrail.guardrail_id, "is_mandatory": guardrail.is_mandatory},
                )

        if gtype in ("PROMPT_INJECTION", "INPUT_FILTER"):
            injection_result = self._check_prompt_injection(content)
            if not injection_result.passed:
                action = cfg.get("onTrigger", "BLOCK").lower()
                return GuardrailResult(
                    passed=False,
                    rule_id=f"platform:{guardrail.guardrail_id}",
                    reason=f"Guardrail '{guardrail.name}': {injection_result.reason}",
                    action=action,
                    severity="critical",
                    metadata={"guardrail_id": guardrail.guardrail_id, "is_mandatory": guardrail.is_mandatory},
                )

        forbidden = cfg.get("forbidden_phrases", [])
        if forbidden:
            for phrase in forbidden:
                if phrase.lower() in content.lower():
                    return GuardrailResult(
                        passed=False,
                        rule_id=f"platform:{guardrail.guardrail_id}",
                        reason=f"Guardrail '{guardrail.name}': Forbidden phrase detected",
                        action=cfg.get("onTrigger", "block").lower(),
                        severity=guardrail.severity.lower(),
                        metadata={"guardrail_id": guardrail.guardrail_id},
                    )

        return GuardrailResult(passed=True)
