"""Tiny OpenAI client wrapper used by reqdsgn LLM-backed agents.

Reads OPENAI_API_KEY from env. Falls back to a structured error when missing so
the run still completes and the operator can see exactly why.
"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from openai import AsyncOpenAI

DEFAULT_MODEL = os.environ.get("PHTNAI_OPENAI_MODEL", "gpt-4o-mini")
_SPECS_ROOT = Path(__file__).resolve().parent / "specs"


def load_spec(name: str) -> str:
    """Load a spec/template file from lib/agent_shared/specs/."""
    p = _SPECS_ROOT / name
    if not p.exists():
        return f"[spec {name} not found at {p}]"
    return p.read_text()


def _clean_key(raw: str) -> str:
    """If the secret was accidentally stored multiple times concatenated, extract
    only the first valid copy (everything up to the second sk- prefix)."""
    import re
    m = re.search(r"(sk-[A-Za-z0-9_\-]+)", raw)
    if not m:
        return raw
    first = m.group(1)
    # Find a second occurrence — if present, truncate there
    second = re.search(r"sk-[A-Za-z0-9_\-]+", raw[m.start() + 1:])
    if second:
        return raw[m.start(): m.start() + 1 + second.start()]
    return first


def _client() -> AsyncOpenAI | None:
    key = os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    key = _clean_key(key)
    return AsyncOpenAI(api_key=key)


async def complete(system: str, user: str, max_tokens: int = 4096, model: str | None = None) -> dict[str, Any]:
    """Run a single chat completion. Returns {ok, text|error, model, usage}."""
    cli = _client()
    if cli is None:
        return {"ok": False, "error": "OPENAI_API_KEY is not set", "text": ""}
    try:
        resp = await cli.chat.completions.create(
            model=model or DEFAULT_MODEL,
            max_tokens=max_tokens,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        choice = resp.choices[0]
        return {
            "ok": True,
            "text": (choice.message.content or "").strip(),
            "model": resp.model,
            "usage": {
                "prompt_tokens": getattr(resp.usage, "prompt_tokens", None),
                "completion_tokens": getattr(resp.usage, "completion_tokens", None),
                "total_tokens": getattr(resp.usage, "total_tokens", None),
            },
        }
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"{type(e).__name__}: {e}", "text": ""}
