"""LLM test package — provides a pre-loaded router module that bypasses the
broken llm/__init__.py (ollama.py has a missing 'Message' import)."""

import importlib.util
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock

# tests/unit/llm/__init__.py → parents[3] = framework/ → framework/src/llm/router.py
_ROUTER_FILE = Path(__file__).resolve().parents[3] / "src" / "llm" / "router.py"
_PKG = "src.llm"
_MOD = f"{_PKG}.router"


def _ensure_router_loaded():
    if _MOD in sys.modules and hasattr(sys.modules[_MOD], "LLMRouter"):
        return sys.modules[_MOD]

    if _PKG not in sys.modules:
        pkg = types.ModuleType(_PKG)
        pkg.__path__ = [str(_ROUTER_FILE.parent)]
        pkg.__package__ = _PKG
        sys.modules[_PKG] = pkg

    base_key = f"{_PKG}.base"
    if base_key not in sys.modules:
        base_mod = MagicMock()
        base_mod.BaseLLMProvider = type("BaseLLMProvider", (), {})
        base_mod.LLMResponse = type("LLMResponse", (), {"to_dict": lambda s: {}})
        base_mod.StreamChunk = type("StreamChunk", (), {})
        sys.modules[base_key] = base_mod

    spec = importlib.util.spec_from_file_location(_MOD, _ROUTER_FILE)
    mod = importlib.util.module_from_spec(spec)
    mod.__package__ = _PKG
    sys.modules[_MOD] = mod
    spec.loader.exec_module(mod)
    return mod


router_module = _ensure_router_loaded()
