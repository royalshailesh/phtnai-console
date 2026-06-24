"""Config-driven governance engine.

Reads governance_config from PHTN-AGENT.json for toxicity, PII, protocol, kill switch.
No hardcoded keywords, patterns, or thresholds.

v3: Robust PII input handling (dict/string), audit log event data filtering,
    retention_days support.
"""

import re
import uuid
import logging
from datetime import datetime
from typing import Dict, Any, Tuple, List

logger = logging.getLogger(__name__)

_detoxify_model = None
_detoxify_loaded = False


def _get_detoxify():
    global _detoxify_model, _detoxify_loaded
    if _detoxify_loaded:
        return _detoxify_model
    _detoxify_loaded = True
    try:
        from detoxify import Detoxify
        _detoxify_model = Detoxify("original")
        logger.info("Detoxify model loaded")
    except Exception:
        logger.warning("Detoxify not available, falling back to keyword toxicity")
    return _detoxify_model


class GovernanceEngine:
    """Fully config-driven governance: toxicity, PII, protocol, kill switch, audit."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        gov = config.get("governance_config", {})

        tox = gov.get("toxicity_detection", {})
        self.tox_enabled = tox.get("enabled", False)
        self.tox_provider = tox.get("provider", "keyword")
        self.tox_threshold = tox.get("threshold", 0.5)
        self.severe_keywords = tox.get("severe_keywords", [])
        self.mild_keywords = tox.get("mild_keywords", [])
        self.severe_score = tox.get("severe_score", 0.95)
        self.mild_score = tox.get("mild_score", 0.6)

        pii = gov.get("pii_detection", {})
        self.pii_enabled = pii.get("enabled", False)
        self.pii_patterns = pii.get("patterns", {})
        self.pii_action = pii.get("action", "mask")

        proto = gov.get("protocol_enforcement", {})
        self.proto_enabled = proto.get("enabled", False)
        self.proto_rules = proto.get("rules", [])

        ks = gov.get("kill_switch", {})
        self.ks_enabled = ks.get("enabled", False)
        self.ks_max_violations = ks.get("max_violations", 3)
        self.ks_tox_threshold = ks.get("toxicity_threshold", 0.9)
        self.ks_action = ks.get("action", "redirect_supervisor")
        self.ks_threat_keywords = ks.get("threat_keywords", [])

        audit = gov.get("audit_trail", {})
        if isinstance(audit, bool):
            self.audit_enabled = audit
            self.retention_days = 365
        else:
            self.audit_enabled = audit.get("enabled", False)
            self.retention_days = audit.get("retention_days", 365)

    async def execute(self, input_data: Dict[str, Any], context: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        skill_id = input_data.get("skill")

        if not skill_id:
            check_type = input_data.get("check_type")
            event_type = input_data.get("event_type")
            reason = input_data.get("reason")
            if reason:
                skill_id = "kill.switch"
            elif event_type:
                skill_id = "audit.log"
            elif check_type == "output":
                skill_id = "validate.protocol"
            else:
                skill_id = "check.toxicity"

        if skill_id == "check.toxicity":
            result = self._check_toxicity(input_data)
        elif skill_id == "check.pii":
            result = self._check_pii(input_data)
        elif skill_id == "validate.protocol":
            result = self._validate_protocol(input_data)
        elif skill_id == "audit.log":
            result = self._audit_log(input_data)
        elif skill_id == "kill.switch":
            result = self._kill_switch(input_data)
        else:
            result = self._check_toxicity(input_data)

        result["capability"] = "GOVERNANCE"
        result["skill_executed"] = skill_id
        result["status"] = "success"
        result["agent"] = self.config.get("agent_id", "governance_agent")

        updated_context = {
            **context,
            "governance": {
                "executed_at": datetime.utcnow().isoformat(),
                "skill": skill_id,
                "toxicity_ok": result.get("toxicity_ok", True),
                "pii_ok": result.get("pii_ok", True),
                "protocol_ok": result.get("protocol_ok", True),
                "kill_switch": result.get("kill_switch", False),
                "violation_count": result.get("violation_count", 0),
            },
        }
        return result, updated_context

    def _check_toxicity(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        text = input_data.get("text", "")
        check_type = input_data.get("check_type", "input")

        toxicity_score = 0.0
        toxic_matches: List[str] = []
        detection_method = "keyword"

        model = _get_detoxify() if self.tox_provider == "detoxify" else None
        if model:
            detection_method = "detoxify_ml"
            predictions = model.predict(text)
            toxicity_score = float(predictions.get("toxicity", 0.0))
            for label in ("severe_toxicity", "obscene", "threat", "insult", "identity_attack", "sexual_explicit"):
                val = float(predictions.get(label, 0))
                if val > 0.3:
                    toxic_matches.append(f"{label}:{val:.2f}")

        kw_score, kw_matches = self._keyword_toxicity(text)
        if kw_score > toxicity_score:
            toxicity_score = kw_score
        toxic_matches.extend(kw_matches)

        toxicity_ok = bool(toxicity_score < self.tox_threshold)
        kill_switch = bool(toxicity_score >= self.ks_tox_threshold) if self.ks_enabled else False

        deflection = None
        if not toxicity_ok:
            deflection = "I understand you're frustrated. Let me help you with your concern."

        return {
            "toxicity_ok": toxicity_ok,
            "toxicity_score": round(toxicity_score, 3),
            "toxic_matches": toxic_matches,
            "kill_switch": kill_switch,
            "kill_reason": "High toxicity score" if kill_switch else None,
            "deflection_response": deflection,
            "check_type": check_type,
            "violation_count": 0 if toxicity_ok else 1,
            "detection_method": detection_method,
            "skill_used": "check.toxicity",
            "timestamp": datetime.utcnow().isoformat(),
        }

    def _keyword_toxicity(self, text: str) -> Tuple[float, List[str]]:
        lower = text.lower()
        matches = []
        score = 0.0
        for kw in self.severe_keywords:
            if re.search(rf"\b{re.escape(kw)}\b", lower):
                score = max(score, self.severe_score)
                matches.append(f"severe:{kw}")
        for kw in self.mild_keywords:
            if re.search(rf"\b{re.escape(kw)}\b", lower):
                score = max(score, self.mild_score)
                matches.append(f"mild:{kw}")
        return score, matches

    def _check_pii(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        raw = input_data.get("text") or input_data.get("content", "")
        text = str(raw) if isinstance(raw, dict) else str(raw)
        detected: List[str] = []
        masked_text = text

        for pii_type, pattern in self.pii_patterns.items():
            if re.search(pattern, text):
                detected.append(pii_type)
                masked_text = re.sub(pattern, f"[{pii_type}_MASKED]", masked_text)

        return {
            "pii_ok": len(detected) == 0,
            "pii_detected": detected,
            "pii_masked_text": masked_text if detected else text,
            "skill_used": "check.pii",
            "timestamp": datetime.utcnow().isoformat(),
        }

    def _validate_protocol(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        text = input_data.get("text", "")
        violations: List[str] = []

        for rule in self.proto_rules:
            pattern = rule.get("pattern", "")
            if pattern and re.search(pattern, text):
                violations.append(rule.get("message", rule.get("id", "unknown")))

        return {
            "protocol_ok": len(violations) == 0,
            "protocol_violations": violations,
            "skill_used": "validate.protocol",
            "timestamp": datetime.utcnow().isoformat(),
        }

    _AUDIT_FILTER_KEYS = {"content", "recommendations", "text"}

    def _audit_log(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        audit_id = f"audit-{uuid.uuid4().hex[:8]}"
        event_data = input_data.get("event_data", {})
        if not event_data:
            event_data = {k: v for k, v in input_data.items() if k not in self._AUDIT_FILTER_KEYS}
        return {
            "audit_log_id": audit_id,
            "event_type": input_data.get("event_type", "conversation_turn"),
            "event_data": event_data,
            "logged": True,
            "retention_days": self.retention_days,
            "skill_used": "audit.log",
            "timestamp": datetime.utcnow().isoformat(),
        }

    def _kill_switch(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        reason = input_data.get("reason", "")
        violation_count = input_data.get("violation_count", 0)

        activated = False
        action = None

        for kw in self.ks_threat_keywords:
            if kw in reason.lower():
                activated = True
                action = "terminate"
                break

        if not activated and violation_count >= self.ks_max_violations:
            activated = True
            action = self.ks_action

        redirect_msg = None
        if activated and action != "terminate":
            redirect_msg = "I'm going to transfer you to a supervisor who can better assist you."

        return {
            "kill_switch": activated,
            "kill_reason": reason if activated else None,
            "action": action,
            "redirect_message": redirect_msg,
            "violation_count": violation_count,
            "skill_used": "kill.switch",
            "timestamp": datetime.utcnow().isoformat(),
        }
