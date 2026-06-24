"""Generic LLM client that reads model_config + llm_providers from PHTN-AGENT.json.

v3: Added generate(), synthesize(), _ollama_generate_raw() methods.
    Increased timeout to 15s, max_tokens default to 500, generic prompt format.
"""

import json as _json
import logging
from typing import Dict, Any, Optional

logger = logging.getLogger(__name__)

try:
    import httpx as _httpx
except ImportError:
    _httpx = None


class LLMClient:
    """Config-driven LLM client supporting Ollama and OpenAI-compatible APIs."""

    def __init__(self, config: Dict[str, Any]):
        model_cfg = config.get("model_config", {})
        providers = config.get("llm_providers", {})

        self.provider = model_cfg.get("provider", "none")
        self.model = model_cfg.get("primary_model", "")
        self.params = model_cfg.get("parameters", {})

        self.base_url = ""
        if self.provider == "ollama":
            ollama_cfg = providers.get("ollama", {})
            self.base_url = ollama_cfg.get("base_url", "http://localhost:11434")
        elif self.provider == "openai":
            openai_cfg = providers.get("openai", {})
            self.base_url = openai_cfg.get("base_url", "https://api.openai.com/v1")
            self.api_key = openai_cfg.get("api_key", "")

        self.enabled = self.provider not in ("none", "custom", "") and self.model not in ("none", "")

    def generate(self, system_prompt: str, user_text: str) -> Optional[Dict[str, Any]]:
        """Call LLM for generation. Returns parsed JSON or None on failure."""
        if not self.enabled or not _httpx:
            return None

        try:
            if self.provider == "ollama":
                return self._ollama_generate(system_prompt, user_text)
            return None
        except Exception as e:
            logger.warning(f"LLM generation failed ({e}), falling back to rules")
            return None

    def classify(self, system_prompt: str, user_text: str) -> Optional[Dict[str, Any]]:
        """Alias for generate(), kept for backward compatibility with classification tasks."""
        return self.generate(system_prompt, user_text)

    def synthesize(self, system_prompt: str, context_text: str) -> Optional[str]:
        """Call LLM for text synthesis. Returns raw text or None."""
        if not self.enabled or not _httpx:
            return None

        try:
            if self.provider == "ollama":
                return self._ollama_generate_raw(system_prompt, context_text)
            return None
        except Exception as e:
            logger.warning(f"LLM synthesis failed ({e})")
            return None

    def _ollama_generate(self, system_prompt: str, user_text: str) -> Optional[Dict[str, Any]]:
        url = f"{self.base_url}/api/generate"
        with _httpx.Client(timeout=15) as client:
            resp = client.post(url, json={
                "model": self.model,
                "system": system_prompt,
                "prompt": user_text,
                "stream": False,
                "options": {
                    "temperature": self.params.get("temperature", 0.1),
                    "num_predict": self.params.get("max_tokens", 500),
                },
            })
            resp.raise_for_status()
            raw = resp.json().get("response", "").strip()
            if raw.startswith("```"):
                raw = raw.split("\n", 1)[-1]
                if raw.endswith("```"):
                    raw = raw[:-3]
                raw = raw.strip()
            return _json.loads(raw)

    def _ollama_generate_raw(self, system_prompt: str, user_text: str) -> Optional[str]:
        """Raw text generation without JSON parsing — for synthesis tasks."""
        url = f"{self.base_url}/api/generate"
        with _httpx.Client(timeout=15) as client:
            resp = client.post(url, json={
                "model": self.model,
                "system": system_prompt,
                "prompt": user_text,
                "stream": False,
                "options": {
                    "temperature": self.params.get("temperature", 0.3),
                    "num_predict": self.params.get("max_tokens", 500),
                },
            })
            resp.raise_for_status()
            return resp.json().get("response", "").strip()
