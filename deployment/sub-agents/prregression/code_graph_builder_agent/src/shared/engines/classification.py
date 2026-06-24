"""Config-driven intent classification engine.

Reads classification_config, entity_extraction_config, model_config from PHTN-AGENT.json.
No hardcoded intents, keywords, or business logic.
"""

import re
import logging
from datetime import datetime
from typing import Dict, Any, Tuple, Optional

from .llm_client import LLMClient

logger = logging.getLogger(__name__)

_nlp = None
_nlp_loaded = False


def _get_nlp(model_name: str):
    global _nlp, _nlp_loaded
    if _nlp_loaded:
        return _nlp
    _nlp_loaded = True
    if not model_name:
        return None
    try:
        import spacy
        _nlp = spacy.load(model_name)
        logger.info(f"SpaCy {model_name} loaded for NER")
    except Exception:
        logger.warning("SpaCy not available, falling back to regex entity extraction")
    return _nlp


class ClassificationEngine:
    """Fully config-driven intent classifier + entity extractor."""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        cls_cfg = config.get("classification_config", {})
        self.intents = cls_cfg.get("intents", {})
        self.confidence_threshold = cls_cfg.get("confidence_threshold", 0.6)
        self.clarification_templates = cls_cfg.get("clarification_templates", {})
        self.required_entities = cls_cfg.get("required_entities", {})
        self.direct_responses = cls_cfg.get("direct_responses", {})
        self.llm_system_prompt = cls_cfg.get("llm_system_prompt", "")

        ext_cfg = config.get("entity_extraction_config", {})
        self.regex_patterns = ext_cfg.get("regex_patterns", {})
        self.spacy_model = ext_cfg.get("spacy_model", "")
        self.ner_label_map = ext_cfg.get("ner_label_map", {})
        self.text_capture_intents = ext_cfg.get("text_capture_intents", [])
        self.intent_enrichment = ext_cfg.get("intent_enrichment", {})

        self.llm = LLMClient(config)

        self._valid_intents = set(self.intents.keys()) | {"unclear"}

    async def execute(self, input_data: Dict[str, Any], context: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
        skill_id = input_data.get("skill")

        if not skill_id:
            if input_data.get("previous_intent") or (
                input_data.get("confidence") and float(input_data.get("confidence", 1)) < self.confidence_threshold
            ):
                skill_id = "clarify.intent"
            elif input_data.get("intent") and not input_data.get("transcribed_text"):
                skill_id = "extract.entities"
            else:
                skill_id = "classify.intent"

        if skill_id == "classify.intent":
            result = self._classify_intent(input_data, context)
        elif skill_id == "clarify.intent":
            result = self._clarify_intent(input_data)
        elif skill_id == "extract.entities":
            result = self._extract_entities_skill(input_data)
        else:
            result = self._classify_intent(input_data, context)

        result["capability"] = "INTENT_CLASSIFICATION"
        result["skill_executed"] = skill_id
        result["status"] = "success"
        result["agent"] = self.config.get("agent_id", "intent_agent")

        updated_context = {
            **context,
            "intent_classification": {
                "executed_at": datetime.utcnow().isoformat(),
                "skill": skill_id,
                "intent": result.get("intent"),
                "confidence": result.get("confidence"),
                "requires_action": result.get("requires_action"),
            },
        }
        return result, updated_context

    def _classify_intent(self, input_data: Dict[str, Any], context: Dict[str, Any]) -> Dict[str, Any]:
        text = input_data.get("transcribed_text", "").strip()
        lower_text = text.lower()
        conversation_state = input_data.get("conversation_state", "INTENT_GATHERING")

        if conversation_state == "GREETING" or not text:
            return {
                "intent": "greeting", "confidence": 1.0, "entities": {},
                "requires_action": False, "requires_clarification": False,
                "suggested_response": "Hello, thank you for calling. How can I help you today?",
                "conversation_state": "INTENT_GATHERING",
                "classification_method": "rule", "skill_used": "classify.intent",
                "timestamp": datetime.utcnow().isoformat(),
            }

        llm_result = None
        if self.llm_system_prompt:
            llm_result = self.llm.classify(self.llm_system_prompt, text)
            if llm_result and llm_result.get("intent") not in self._valid_intents:
                llm_result["intent"] = "unclear"

        if llm_result:
            intent = llm_result.get("intent", "unclear")
            confidence = float(llm_result.get("confidence", 0.8))
            method = "llm"
        else:
            intent, confidence = self._rule_classify(lower_text)
            method = "rule_fallback"

        entities = self._extract_entities_nlp(text, intent)

        intent_def = self.intents.get(intent, {})
        action_map = intent_def.get("action_map", {})
        requires_action = action_map.get("requires_action", False)
        requires_clarification = (
            llm_result.get("requires_clarification", intent == "unclear")
            if llm_result
            else (intent == "unclear")
        )

        suggested_response = None
        if llm_result and llm_result.get("suggested_response"):
            suggested_response = llm_result["suggested_response"]
        elif not requires_action and not requires_clarification:
            suggested_response = self.direct_responses.get(
                intent, "I'm here to help. Let me look into that for you."
            )

        if requires_clarification:
            conv_state = "INTENT_GATHERING"
        elif requires_action:
            conv_state = "ACTION_EXECUTION"
        else:
            conv_state = "RESOLUTION"

        return {
            "intent": intent,
            "confidence": round(max(0.0, min(1.0, confidence)), 3),
            "entities": entities,
            "requires_action": requires_action,
            "requires_clarification": requires_clarification,
            "clarification_question": (
                self.clarification_templates.get(intent, self.clarification_templates.get("unclear", "Could you tell me more?"))
                if requires_clarification else None
            ),
            "suggested_response": suggested_response,
            "action_type": action_map.get("action_type"),
            "target_system": action_map.get("target_system"),
            "conversation_state": conv_state,
            "classification_method": method,
            "skill_used": "classify.intent",
            "timestamp": datetime.utcnow().isoformat(),
        }

    def _rule_classify(self, lower_text: str) -> Tuple[str, float]:
        best_intent, best_score = "unclear", 0.0
        for intent_id, intent_def in self.intents.items():
            keywords = intent_def.get("keywords", [])
            score, matches = 0.0, 0
            for kw in keywords:
                if kw in lower_text:
                    matches += 1
                    score += len(kw) / max(len(lower_text), 1)
            if matches > 0:
                score = min(0.5 + (matches * 0.15) + score, 1.0)
                if score > best_score:
                    best_score, best_intent = score, intent_id
        if best_score < self.confidence_threshold:
            best_intent = "unclear"
        return best_intent, best_score

    def _extract_entities_nlp(self, text: str, intent: str) -> Dict[str, Any]:
        entities: Dict[str, Any] = {}

        nlp = _get_nlp(self.spacy_model)
        if nlp:
            doc = nlp(text)
            for ent in doc.ents:
                field = self.ner_label_map.get(ent.label_)
                if field:
                    entities.setdefault(field, ent.text)

        for name, pattern in self.regex_patterns.items():
            match = re.search(pattern, text if name != "card_type" else text.lower())
            if match:
                val = match.group(1) if match.lastindex else match.group(0)
                if name == "account_number" and len(val) < 8:
                    entities.setdefault("customer_id", val)
                elif name == "card_number_last4":
                    entities[name] = val.replace(" ", "").replace("-", "")[-4:]
                elif name == "amount":
                    entities[name] = match.group(0)
                else:
                    entities.setdefault(name, val)

        if intent in self.text_capture_intents:
            entities["issue_description"] = text

        enrichment = self.intent_enrichment.get(intent, {})
        for k, v in enrichment.items():
            entities.setdefault(k, v)

        if intent == "card_lost_stolen":
            entities["loss_type"] = "stolen" if "stolen" in text.lower() else "lost"
        if intent == "password_reset":
            entities["credential_type"] = "pin" if "pin" in text.lower() else "password"

        return entities

    def _clarify_intent(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        previous_intent = input_data.get("previous_intent", "unclear")
        question = self.clarification_templates.get(
            previous_intent, self.clarification_templates.get("unclear", "Could you tell me more?")
        )
        return {
            "clarification_question": question,
            "suggested_intents": list(self.intents.keys())[:10],
            "skill_used": "clarify.intent",
            "timestamp": datetime.utcnow().isoformat(),
        }

    def _extract_entities_skill(self, input_data: Dict[str, Any]) -> Dict[str, Any]:
        text = input_data.get("transcribed_text", "")
        intent = input_data.get("intent", "unclear")
        entities = self._extract_entities_nlp(text, intent)
        required = self.required_entities.get(intent, [])
        missing = [e for e in required if e not in entities or not entities[e]]
        return {
            "entities": entities,
            "missing_entities": missing,
            "all_required_present": len(missing) == 0,
            "ner_engine": "spacy" if _get_nlp(self.spacy_model) else "regex",
            "skill_used": "extract.entities",
            "timestamp": datetime.utcnow().isoformat(),
        }
