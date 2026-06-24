"""Standalone runtime entrypoint for site_crawler_agent."""
from __future__ import annotations

import sys
from pathlib import Path

_AGENT_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _AGENT_DIR.parents[3]
_SHARED = str((_REPO_ROOT / "lib" / "agent_shared").resolve())
_AGENT_SRC = str((_AGENT_DIR / "src").resolve())

for p in (_AGENT_SRC, _SHARED):
    if p in sys.path:
        sys.path.remove(p)
sys.path.insert(0, _AGENT_SRC)
sys.path.insert(0, _SHARED)

from runtime import serve_agent  # noqa: E402

if __name__ == "__main__":
    serve_agent(_AGENT_DIR)
