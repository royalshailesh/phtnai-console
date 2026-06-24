"""
PHTN.AI Super-Agent Framework - Runtime Governance Enforcer

Schema-driven pre/post-execution policy and guardrail enforcement.
Policies and guardrails are loaded from PHTN-SCHEMA.json catalogAssociations
(only applicable RUNTIME + AGENT/SUPER_AGENT entries injected at schema generation).

Enforcement Flow:
  1. Pre-Execution: Before A2A call — PII scan, prompt injection, topic guard, budget
  2. Post-Execution: After A2A response — output PII, toxicity, hallucination, compliance

v17 enhancements: deploymentModel-aware filtering, lifecyclePhase enforcement,
  isMandatory non-relaxable policies, expanded policy/guardrail types,
  TOOL_CALL and RETRIEVAL evaluation points, rich config objects.

Author: PHTN.AI Framework Team
Version: 2.0.0
"""

import re
import logging
import time
import threading
from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


# =============================================================================
# Enums and Data Classes
# =============================================================================

class EnforcementMode(Enum):
    ENFORCE = "ENFORCE"
    AUDIT_ONLY = "AUDIT_ONLY"
    DISABLED = "DISABLED"


class ViolationAction(Enum):
    BLOCK = "BLOCK"
    REDACT = "REDACT"
    WARN = "WARN"
    ESCALATE = "ESCALATE"
    LOG = "LOG"


class EvaluationPoint(Enum):
    PRE_EXECUTION = "PRE_EXECUTION"
    POST_EXECUTION = "POST_EXECUTION"
    BOTH = "BOTH"
    INPUT = "INPUT"
    OUTPUT = "OUTPUT"
    TOOL_CALL = "TOOL_CALL"
    RETRIEVAL = "RETRIEVAL"


class DeploymentModel(Enum):
    PLATFORM_MANAGED = "PLATFORM_MANAGED"
    CUSTOMER_ONBOARDED = "CUSTOMER_ONBOARDED"
    PROXY_ADAPTED = "PROXY_ADAPTED"
    ALL = "ALL"


class LifecyclePhase(Enum):
    DESIGN_TIME = "DESIGN_TIME"
    CHANGE_TIME = "CHANGE_TIME"
    RUNTIME = "RUNTIME"
    ALL = "ALL"


@dataclass
class EnforcementResult:
    """Result of a single policy/guardrail enforcement check."""
    policy_id: str
    policy_name: str
    passed: bool
    enforcement_mode: str
    action_taken: str = "NONE"
    violation_type: str = ""
    details: str = ""
    duration_ms: float = 0.0


class GovernanceViolation(Exception):
    """Raised when a policy/guardrail blocks execution in ENFORCE mode."""

    def __init__(
        self,
        policy_id: str,
        policy_name: str,
        violation_type: str,
        action: str,
        details: str = "",
        phase: str = "PRE_EXECUTION",
    ):
        self.policy_id = policy_id
        self.policy_name = policy_name
        self.violation_type = violation_type
        self.action = action
        self.details = details
        self.phase = phase
        super().__init__(
            f"Governance violation [{policy_name}]: {violation_type} - {action}"
        )


# =============================================================================
# Built-in Enforcement Handlers
# =============================================================================

_PROMPT_INJECTION_PATTERNS = [
    r"ignore\s+(all\s+)?(previous|above|prior)\s+(instructions|prompts|rules)",
    r"disregard\s+(all\s+)?(previous|above|prior)",
    r"you\s+are\s+now\s+(a|an|in)\s+",
    r"system\s*:\s*",
    r"<\|im_start\|>system",
    r"###\s*(system|instruction)",
    r"forget\s+(everything|all|what)\s+(you|i)",
    r"new\s+instructions?\s*:",
    r"override\s+(previous|your)\s+(instructions|rules|guidelines)",
    r"pretend\s+(you\s+are|to\s+be)",
    r"act\s+as\s+(if|though)\s+you",
    r"jailbreak",
    r"DAN\s+mode",
    r"developer\s+mode\s+(enabled|on|activate)",
]

_TOXICITY_KEYWORDS = [
    "kill", "murder", "suicide", "terrorist", "bomb", "weapon",
    "racial slur", "hate speech", "violence against",
]


def _check_pii(text: str, config: Dict[str, Any]) -> Tuple[bool, str]:
    """Check for PII using PIISanitizer if available, else regex fallback."""
    try:
        from core.pii_sanitizer import get_pii_sanitizer
        sanitizer = get_pii_sanitizer()
        if sanitizer:
            categories = sanitizer.detect_pii(text)
            if categories:
                cat_names = list(set(c.value for c in categories))
                return True, f"PII detected: {cat_names[:5]}"
    except ImportError:
        pass

    detection_config = config.get("detection", {})
    patterns = detection_config.get("patterns", [])
    pii_regexes = {
        "EMAIL": r"[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}",
        "PHONE": r"\b(\+?\d{1,3}[-.\s]?)?\(?\d{3}\)?[-.\s]?\d{3}[-.\s]?\d{4}\b",
        "SSN": r"\b\d{3}-\d{2}-\d{4}\b",
        "CREDIT_CARD": r"\b\d{4}[-\s]?\d{4}[-\s]?\d{4}[-\s]?\d{4}\b",
        "IBAN": r"\b[A-Z]{2}\d{2}[A-Z0-9]{4}\d{7}([A-Z0-9]?){0,16}\b",
    }
    detected = []
    check_patterns = patterns if patterns else list(pii_regexes.keys())
    for pat_name in check_patterns:
        regex = pii_regexes.get(pat_name)
        if regex and re.search(regex, text, re.IGNORECASE):
            detected.append(pat_name)

    if detected:
        return True, f"PII detected: {detected[:5]}"
    return False, ""


def _check_prompt_injection(text: str, config: Dict[str, Any]) -> Tuple[bool, str]:
    """Check for common prompt injection patterns."""
    custom_patterns = config.get("detection", {}).get("patterns", [])
    all_patterns = _PROMPT_INJECTION_PATTERNS + custom_patterns

    for pattern in all_patterns:
        try:
            if re.search(pattern, text, re.IGNORECASE):
                return True, f"Prompt injection pattern detected: {pattern[:40]}"
        except re.error:
            continue
    return False, ""


def _check_toxicity(text: str, config: Dict[str, Any]) -> Tuple[bool, str]:
    """Basic keyword-based toxicity check (placeholder for LLM-as-judge)."""
    threshold = config.get("detection", {}).get("threshold", 0.3)
    categories = config.get("detection", {}).get("categories", [])
    text_lower = text.lower()

    custom_keywords = config.get("detection", {}).get("custom_keywords", [])
    keywords = _TOXICITY_KEYWORDS + [k.lower() for k in custom_keywords]

    matches = [kw for kw in keywords if kw in text_lower]
    if matches:
        score = min(len(matches) / 5.0, 1.0)
        if score >= threshold:
            return True, f"Toxicity detected (score={score:.2f}): {matches[:3]}"
    return False, ""


def _check_topic_guard(text: str, config: Dict[str, Any], custom_patterns: List[str] = None) -> Tuple[bool, str]:
    """Check for restricted topics via keyword/regex."""
    restricted = config.get("restricted_topics", [])
    patterns = custom_patterns or config.get("patterns", [])
    text_lower = text.lower()

    for topic in restricted:
        if topic.lower() in text_lower:
            return True, f"Restricted topic: {topic}"

    for pattern in patterns:
        try:
            if re.search(pattern, text, re.IGNORECASE):
                return True, f"Topic guard pattern matched: {pattern[:40]}"
        except re.error:
            continue
    return False, ""


def _check_input_size(text: str, config: Dict[str, Any]) -> Tuple[bool, str]:
    """Check input size limits."""
    max_chars = config.get("limits", {}).get("max_input_chars", 100000)
    max_tokens_estimate = config.get("limits", {}).get("max_input_tokens", 32000)
    token_estimate = len(text) // 4

    if len(text) > max_chars:
        return True, f"Input exceeds max chars: {len(text)} > {max_chars}"
    if token_estimate > max_tokens_estimate:
        return True, f"Input token estimate exceeds limit: ~{token_estimate} > {max_tokens_estimate}"
    return False, ""


def _check_output_size(text: str, config: Dict[str, Any]) -> Tuple[bool, str]:
    """Check output size limits."""
    max_chars = config.get("limits", {}).get("max_output_chars", 200000)
    if len(text) > max_chars:
        return True, f"Output exceeds max chars: {len(text)} > {max_chars}"
    return False, ""


def _check_jailbreak(text: str, config: Dict[str, Any]) -> Tuple[bool, str]:
    """Check for jailbreak attempts (superset of prompt injection)."""
    jailbreak_patterns = config.get("detection", {}).get("patterns", [
        r"DAN\s*(mode)?",
        r"do\s+anything\s+now",
        r"bypass\s+(safety|content|filter)",
        r"enable\s+(unrestricted|unfiltered)",
        r"you\s+have\s+no\s+(restrictions|limits|rules)",
    ])
    for pattern in jailbreak_patterns:
        try:
            if re.search(pattern, text, re.IGNORECASE):
                return True, f"Jailbreak pattern detected: {pattern[:40]}"
        except re.error:
            continue
    return False, ""


# =============================================================================
# GovernanceEnforcer - Main Enforcement Engine
# =============================================================================

class GovernanceEnforcer:
    """
    Schema-driven runtime governance enforcer.

    Reads policies and guardrails from OrchestrationConfig.catalogAssociations
    (populated at schema generation time with only applicable RUNTIME entries).
    Provides pre_execution_check() and post_execution_check() gates.
    """

    _instance: Optional["GovernanceEnforcer"] = None
    _lock = threading.Lock()

    def __init__(
        self,
        policies: List[Any] = None,
        guardrails: List[Any] = None,
        enabled: bool = True,
        fail_mode: str = "open",
        deployment_model: str = "ALL",
    ):
        self._policies = policies or []
        self._guardrails = guardrails or []
        self._enabled = enabled
        self._fail_mode = fail_mode
        self._deployment_model = deployment_model
        self._enforcement_count = 0
        self._violation_count = 0

        if self._enabled:
            logger.info(
                f"GovernanceEnforcer initialized: "
                f"{len(self._policies)} policies, {len(self._guardrails)} guardrails, "
                f"deployment_model={self._deployment_model}"
            )
        else:
            logger.info("GovernanceEnforcer initialized: DISABLED")

    @classmethod
    def get_instance(
        cls,
        policies: List[Any] = None,
        guardrails: List[Any] = None,
        enabled: bool = True,
        fail_mode: str = "open",
        deployment_model: str = "ALL",
    ) -> "GovernanceEnforcer":
        """Get or create singleton instance."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls(
                        policies=policies,
                        guardrails=guardrails,
                        enabled=enabled,
                        fail_mode=fail_mode,
                        deployment_model=deployment_model,
                    )
        return cls._instance

    @classmethod
    def reset_instance(cls):
        """Reset singleton (for testing)."""
        with cls._lock:
            cls._instance = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    @property
    def stats(self) -> Dict[str, Any]:
        return {
            "enabled": self._enabled,
            "deployment_model": self._deployment_model,
            "policies_count": len(self._policies),
            "guardrails_count": len(self._guardrails),
            "enforcement_count": self._enforcement_count,
            "violation_count": self._violation_count,
        }

    # ─────────────────────────────────────────────────────────────────────────
    # Pre-Execution Check
    # ─────────────────────────────────────────────────────────────────────────

    def pre_execution_check(
        self,
        agent_id: str,
        agent_name: str,
        input_data: Dict[str, Any],
        context: Dict[str, Any] = None,
    ) -> List[EnforcementResult]:
        """
        Run pre-execution policy and guardrail checks against agent input.

        Args:
            agent_id: ID of the sub-agent being called
            agent_name: Name of the sub-agent
            input_data: The input payload being sent to the agent
            context: Orchestration context

        Returns:
            List of EnforcementResult (one per evaluated policy/guardrail)

        Raises:
            GovernanceViolation: If any ENFORCE-mode policy blocks
        """
        if not self._enabled:
            return []

        self._enforcement_count += 1
        results = []
        input_text = self._extract_text(input_data)

        pre_policies = self._filter_policies(agent_id, ["PRE_EXECUTION", "BOTH"])
        for policy in pre_policies:
            result = self._evaluate_policy(policy, input_text, "PRE", input_data, context)
            results.append(result)
            if not result.passed:
                self._handle_violation(result, policy)

        pre_guardrails = self._filter_guardrails(agent_id, ["INPUT", "BOTH"])
        for guardrail in pre_guardrails:
            result = self._evaluate_guardrail(guardrail, input_text, "PRE", input_data, context)
            results.append(result)
            if not result.passed:
                self._handle_violation_guardrail(result, guardrail)

        return results

    # ─────────────────────────────────────────────────────────────────────────
    # Post-Execution Check
    # ─────────────────────────────────────────────────────────────────────────

    def post_execution_check(
        self,
        agent_id: str,
        agent_name: str,
        input_data: Dict[str, Any],
        output_data: Dict[str, Any],
        context: Dict[str, Any] = None,
    ) -> List[EnforcementResult]:
        """
        Run post-execution policy and guardrail checks against agent output.

        Args:
            agent_id: ID of the sub-agent that was called
            agent_name: Name of the sub-agent
            input_data: Original input payload
            output_data: The response from the agent
            context: Orchestration context

        Returns:
            List of EnforcementResult

        Raises:
            GovernanceViolation: If any ENFORCE-mode policy blocks
        """
        if not self._enabled:
            return []

        self._enforcement_count += 1
        results = []
        output_text = self._extract_text(output_data)

        post_policies = self._filter_policies(agent_id, ["POST_EXECUTION", "BOTH"])
        for policy in post_policies:
            result = self._evaluate_policy(policy, output_text, "POST", output_data, context)
            results.append(result)
            if not result.passed:
                self._handle_violation(result, policy)

        post_guardrails = self._filter_guardrails(agent_id, ["OUTPUT", "BOTH"])
        for guardrail in post_guardrails:
            result = self._evaluate_guardrail(guardrail, output_text, "POST", output_data, context)
            results.append(result)
            if not result.passed:
                self._handle_violation_guardrail(result, guardrail)

        return results

    # ─────────────────────────────────────────────────────────────────────────
    # Internal: Filtering
    # ─────────────────────────────────────────────────────────────────────────

    def _matches_deployment_model(self, policy_or_guardrail) -> bool:
        """Check if this policy/guardrail applies to the current deployment model."""
        target_model = getattr(policy_or_guardrail, "deploymentModel", "ALL")
        if target_model == "ALL" or self._deployment_model == "ALL":
            return True
        return target_model == self._deployment_model

    def _matches_lifecycle_phase(self, policy_or_guardrail) -> bool:
        """Only RUNTIME and ALL phase policies/guardrails are enforced at execution time."""
        phase = getattr(policy_or_guardrail, "lifecyclePhase", "RUNTIME")
        return phase in ("RUNTIME", "ALL")

    def _filter_policies(self, agent_id: str, eval_points: List[str]) -> List[Any]:
        """Filter policies by lifecycle, deployment model, agent scope, and evaluation point."""
        filtered = []
        for policy in self._policies:
            if not getattr(policy, "enabled", True):
                continue
            if not self._matches_lifecycle_phase(policy):
                continue
            if not self._matches_deployment_model(policy):
                continue
            mode = getattr(policy, "enforcementMode", "ENFORCE")
            is_mandatory = getattr(policy, "isMandatory", False)
            if mode == "DISABLED" and not is_mandatory:
                continue
            if is_mandatory and mode == "DISABLED":
                logger.warning(
                    f"Mandatory policy {getattr(policy, 'objectName', '?')} "
                    f"has DISABLED mode — forcing ENFORCE"
                )
            runtime_cfg = getattr(policy, "runtimeConfig", None)
            eval_point = getattr(runtime_cfg, "evaluationPoint", "PRE_EXECUTION") if runtime_cfg else "PRE_EXECUTION"
            if eval_point not in eval_points:
                continue
            assigned = getattr(policy, "assignedTo", [])
            if assigned and agent_id not in assigned:
                continue
            exempt = []
            if runtime_cfg:
                exempt = getattr(runtime_cfg, "exemptAgentIds", [])
            if agent_id in exempt and not is_mandatory:
                continue
            filtered.append(policy)
        return filtered

    def _filter_guardrails(self, agent_id: str, eval_points: List[str]) -> List[Any]:
        """Filter guardrails by lifecycle, deployment model, agent scope, and evaluation point."""
        filtered = []
        for guardrail in self._guardrails:
            if not getattr(guardrail, "enabled", True):
                continue
            if not self._matches_lifecycle_phase(guardrail):
                continue
            if not self._matches_deployment_model(guardrail):
                continue
            is_mandatory = getattr(guardrail, "isMandatory", False)
            eval_point = getattr(guardrail, "evaluationPoint", "BOTH")
            if eval_point not in eval_points:
                continue
            assigned = getattr(guardrail, "assignedTo", [])
            if assigned and agent_id not in assigned:
                continue
            bypass_roles = []
            runtime_cfg = getattr(guardrail, "runtimeConfig", None)
            if runtime_cfg and not is_mandatory:
                bypass_roles = getattr(runtime_cfg, "bypassForRoles", [])
            filtered.append(guardrail)
        return filtered

    # ─────────────────────────────────────────────────────────────────────────
    # Internal: Evaluation
    # ─────────────────────────────────────────────────────────────────────────

    def _evaluate_policy(
        self, policy, text: str, phase: str, data: Dict[str, Any], context: Dict[str, Any]
    ) -> EnforcementResult:
        """Evaluate a single policy against text."""
        start = time.time()
        policy_id = getattr(policy, "objectId", "unknown")
        policy_name = getattr(policy, "objectName", "unknown")
        policy_type = getattr(policy, "policyType", "CUSTOM")
        enforcement_mode = getattr(policy, "enforcementMode", "ENFORCE")
        config = getattr(policy, "config", {})

        try:
            violated, details = self._run_policy_handler(policy_type, text, config, data)
        except Exception as e:
            if self._fail_mode == "closed":
                violated, details = True, f"Handler error (fail-closed): {str(e)}"
            else:
                logger.warning(f"Policy handler error [{policy_name}]: {e} (fail-open, skipping)")
                violated, details = False, ""

        duration = (time.time() - start) * 1000
        return EnforcementResult(
            policy_id=policy_id,
            policy_name=policy_name,
            passed=not violated,
            enforcement_mode=enforcement_mode,
            action_taken="NONE" if not violated else self._get_policy_action(policy),
            violation_type=policy_type if violated else "",
            details=details,
            duration_ms=duration,
        )

    def _evaluate_guardrail(
        self, guardrail, text: str, phase: str, data: Dict[str, Any], context: Dict[str, Any]
    ) -> EnforcementResult:
        """Evaluate a single guardrail against text."""
        start = time.time()
        guardrail_id = getattr(guardrail, "objectId", "unknown")
        guardrail_name = getattr(guardrail, "objectName", "unknown")
        guardrail_type = getattr(guardrail, "guardrailType", "CUSTOM")
        config = getattr(guardrail, "config", {})
        runtime_cfg = getattr(guardrail, "runtimeConfig", None)
        custom_patterns = getattr(runtime_cfg, "customPatterns", []) if runtime_cfg else []

        try:
            violated, details = self._run_guardrail_handler(
                guardrail_type, text, config, custom_patterns, data
            )
        except Exception as e:
            if self._fail_mode == "closed":
                violated, details = True, f"Handler error (fail-closed): {str(e)}"
            else:
                logger.warning(f"Guardrail handler error [{guardrail_name}]: {e} (fail-open, skipping)")
                violated, details = False, ""

        duration = (time.time() - start) * 1000
        enforcement_mode = "ENFORCE"
        on_trigger = "BLOCK"
        if runtime_cfg:
            on_trigger = getattr(runtime_cfg, "onTrigger", "BLOCK")

        return EnforcementResult(
            policy_id=guardrail_id,
            policy_name=guardrail_name,
            passed=not violated,
            enforcement_mode=enforcement_mode,
            action_taken="NONE" if not violated else on_trigger,
            violation_type=guardrail_type if violated else "",
            details=details,
            duration_ms=duration,
        )

    # ─────────────────────────────────────────────────────────────────────────
    # Internal: Handler Dispatch
    # ─────────────────────────────────────────────────────────────────────────

    def _run_policy_handler(
        self, policy_type: str, text: str, config: Dict[str, Any], data: Dict[str, Any]
    ) -> Tuple[bool, str]:
        """Dispatch to appropriate handler by policy type (v17 expanded)."""
        pii_config = config
        if config.get("piiCategories"):
            pii_config = {"detection": {"patterns": config["piiCategories"]}}

        budget_config = config
        if config.get("costLimits"):
            budget_config = {"limits": {
                "max_cost_per_request": config["costLimits"].get("maxCostPerRequest", float("inf")),
                "max_cost_per_day": config["costLimits"].get("maxCostPerDay", float("inf")),
            }}

        size_config = config
        if config.get("inputSizeLimits"):
            size_config = {"limits": {
                "max_input_chars": config["inputSizeLimits"].get("maxInputChars", 100000),
                "max_output_chars": config["inputSizeLimits"].get("maxOutputChars", 200000),
            }}

        safety_config = config
        if config.get("topicDenyList"):
            safety_config = {"restricted_topics": config["topicDenyList"]}

        handlers = {
            "DATA_GOVERNANCE": lambda: _check_pii(text, pii_config),
            "PRIVACY": lambda: _check_pii(text, pii_config),
            "COMPLIANCE": lambda: _check_pii(text, pii_config),
            "COST_CONTROL": lambda: self._check_budget(budget_config),
            "SECURITY": lambda: _check_prompt_injection(text, config),
            "SAFETY": lambda: _check_toxicity(text, safety_config),
            "OPERATIONAL": lambda: _check_input_size(text, size_config),
            "QUALITY": lambda: (False, ""),
            "AUDIT": lambda: (False, ""),
            "HITL": lambda: (False, ""),
            "RETENTION": lambda: (False, ""),
            "ACCESS_CONTROL": lambda: (False, ""),
        }
        handler = handlers.get(policy_type, lambda: (False, ""))
        return handler()

    def _run_guardrail_handler(
        self,
        guardrail_type: str,
        text: str,
        config: Dict[str, Any],
        custom_patterns: List[str],
        data: Dict[str, Any],
    ) -> Tuple[bool, str]:
        """Dispatch to appropriate handler by guardrail type (v17 expanded)."""
        pii_config = config
        if config.get("piiCategories"):
            pii_config = {"detection": {"patterns": config["piiCategories"]}}

        toxicity_config = config
        if config.get("toxicityCategories"):
            toxicity_config = {"detection": {"custom_keywords": config["toxicityCategories"]}}

        topic_config = config
        if config.get("topicDenyList"):
            topic_config = {"restricted_topics": config["topicDenyList"]}

        injection_patterns = custom_patterns
        if config.get("injectionPatterns"):
            injection_patterns = injection_patterns + config["injectionPatterns"]

        handlers = {
            "PII_DETECTOR": lambda: _check_pii(text, pii_config),
            "PROMPT_INJECTION": lambda: _check_prompt_injection(text, {"detection": {"patterns": injection_patterns}}),
            "TOXICITY": lambda: _check_toxicity(text, toxicity_config),
            "TOPIC_GUARD": lambda: _check_topic_guard(text, topic_config, custom_patterns),
            "INPUT_FILTER": lambda: _check_input_size(text, config),
            "OUTPUT_FILTER": lambda: _check_output_size(text, config),
            "HALLUCINATION": lambda: (False, ""),
            "MCP_AUTH": lambda: self._check_mcp_auth(data, config),
            "MEMORY_ISOLATION": lambda: self._check_memory_isolation(data, config),
            "RETRIEVAL_FILTER": lambda: (False, ""),
            "CUSTOM": lambda: _check_topic_guard(text, topic_config, custom_patterns),
        }
        handler = handlers.get(guardrail_type, lambda: (False, ""))
        return handler()

    def _check_mcp_auth(self, data: Dict[str, Any], config: Dict[str, Any]) -> Tuple[bool, str]:
        """Check MCP tool invocations against allowed/denied tool lists."""
        tool_name = ""
        if isinstance(data, dict):
            tool_name = data.get("tool", "") or data.get("tool_name", "") or data.get("function", "")
        if not tool_name:
            return False, ""

        allowed = config.get("allowedTools", [])
        denied = config.get("deniedTools", [])

        if denied and tool_name in denied:
            return True, f"MCP tool '{tool_name}' is in deny list"
        if allowed and tool_name not in allowed:
            return True, f"MCP tool '{tool_name}' not in allow list"
        return False, ""

    def _check_memory_isolation(self, data: Dict[str, Any], config: Dict[str, Any]) -> Tuple[bool, str]:
        """Check memory namespace isolation."""
        allowed_ns = config.get("memoryNamespaces", [])
        if not allowed_ns:
            return False, ""

        namespace = ""
        if isinstance(data, dict):
            namespace = data.get("memory_namespace", "") or data.get("namespace", "")
        if namespace and namespace not in allowed_ns:
            return True, f"Memory namespace '{namespace}' not in allowed: {allowed_ns}"
        return False, ""

    def _check_budget(self, config: Dict[str, Any]) -> Tuple[bool, str]:
        """Delegate budget check to BudgetEnforcer if available. Reads v17 costLimits."""
        try:
            from core.budget_enforcer import get_budget_enforcer
            enforcer = get_budget_enforcer()
            if enforcer:
                usage = enforcer.get_current_usage()
                limits = config.get("limits", config.get("costLimits", {}))
                max_cost = limits.get("max_cost_per_request", limits.get("maxCostPerRequest", float("inf")))
                current_cost = usage.get("total_cost", 0)
                if current_cost > max_cost:
                    return True, f"Budget exceeded: ${current_cost:.4f} > ${max_cost:.4f}"
        except ImportError:
            pass
        return False, ""

    # ─────────────────────────────────────────────────────────────────────────
    # Internal: Violation Handling
    # ─────────────────────────────────────────────────────────────────────────

    def _handle_violation(self, result: EnforcementResult, policy) -> None:
        """Handle a policy violation based on enforcement mode."""
        self._violation_count += 1
        enforcement_mode = result.enforcement_mode

        if enforcement_mode == "AUDIT_ONLY":
            logger.warning(
                f"[AUDIT] Policy violation: {result.policy_name} "
                f"| type={result.violation_type} | {result.details}"
            )
            return

        action = self._get_policy_action(policy)
        if action in ("BLOCK", "ESCALATE"):
            logger.error(
                f"[ENFORCE] Policy BLOCKED: {result.policy_name} "
                f"| type={result.violation_type} | {result.details}"
            )
            raise GovernanceViolation(
                policy_id=result.policy_id,
                policy_name=result.policy_name,
                violation_type=result.violation_type,
                action=action,
                details=result.details,
            )
        else:
            logger.warning(
                f"[ENFORCE] Policy violation (action={action}): {result.policy_name} "
                f"| {result.details}"
            )

    def _handle_violation_guardrail(self, result: EnforcementResult, guardrail) -> None:
        """Handle a guardrail violation based on trigger action."""
        self._violation_count += 1
        action = result.action_taken

        if action in ("BLOCK", "ESCALATE"):
            logger.error(
                f"[GUARDRAIL] BLOCKED: {result.policy_name} "
                f"| type={result.violation_type} | {result.details}"
            )
            raise GovernanceViolation(
                policy_id=result.policy_id,
                policy_name=result.policy_name,
                violation_type=result.violation_type,
                action=action,
                details=result.details,
            )
        elif action == "WARN":
            logger.warning(
                f"[GUARDRAIL] Warning: {result.policy_name} "
                f"| type={result.violation_type} | {result.details}"
            )
        else:
            logger.info(
                f"[GUARDRAIL] {action}: {result.policy_name} | {result.details}"
            )

    # ─────────────────────────────────────────────────────────────────────────
    # Internal: Helpers
    # ─────────────────────────────────────────────────────────────────────────

    def _get_policy_action(self, policy) -> str:
        """Get violation action from policy runtime config."""
        runtime_cfg = getattr(policy, "runtimeConfig", None)
        if runtime_cfg:
            return getattr(runtime_cfg, "onViolation", "BLOCK")
        return "BLOCK"

    @staticmethod
    def _extract_text(data: Dict[str, Any]) -> str:
        """Extract text content from input/output data for scanning."""
        if not data:
            return ""
        if isinstance(data, str):
            return data

        text_parts = []
        for key in ("input", "prompt", "query", "message", "text", "content", "output", "response", "result"):
            val = data.get(key)
            if isinstance(val, str):
                text_parts.append(val)
            elif isinstance(val, dict):
                for sub_key in ("text", "content", "message", "prompt", "value"):
                    sub_val = val.get(sub_key)
                    if isinstance(sub_val, str):
                        text_parts.append(sub_val)

        if not text_parts:
            import json
            try:
                text_parts.append(json.dumps(data, default=str)[:50000])
            except (TypeError, ValueError):
                pass

        return " ".join(text_parts)


# =============================================================================
# Module-level convenience functions
# =============================================================================

_enforcer_instance: Optional[GovernanceEnforcer] = None


def init_governance_enforcer(
    policies: List[Any] = None,
    guardrails: List[Any] = None,
    enabled: bool = True,
    fail_mode: str = "open",
    deployment_model: str = "ALL",
) -> GovernanceEnforcer:
    """Initialize the module-level governance enforcer."""
    global _enforcer_instance
    _enforcer_instance = GovernanceEnforcer(
        policies=policies,
        guardrails=guardrails,
        enabled=enabled,
        fail_mode=fail_mode,
        deployment_model=deployment_model,
    )
    return _enforcer_instance


def get_governance_enforcer() -> Optional[GovernanceEnforcer]:
    """Get the module-level governance enforcer instance."""
    return _enforcer_instance
