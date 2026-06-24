"""Standalone runtime entrypoint (self-contained — no shared lib outside this pod)."""
from __future__ import annotations

import sys
from pathlib import Path

_AGENT_DIR = Path(__file__).resolve().parent.parent
_SHARED = str((_AGENT_DIR / "shared").resolve())
_AGENT_SRC = str((_AGENT_DIR / "src").resolve())

for p in (_AGENT_SRC, _SHARED):
    if p in sys.path:
        sys.path.remove(p)
sys.path.insert(0, _AGENT_SRC)
sys.path.insert(0, _SHARED)

# --- startup env-var validation ---
import sys as _sys
_REQUIRED_ENV = ["OPENAI_API_KEY"]
_missing = [v for v in _REQUIRED_ENV if not __import__('os').environ.get(v)]
if _missing:
    print(f"[FATAL] Missing required environment variables: {', '.join(_missing)}", flush=True)
    _sys.exit(1)
# --- end validation ---

from runtime import serve_agent  # noqa: E402

if __name__ == "__main__":
    serve_agent(_AGENT_DIR)
