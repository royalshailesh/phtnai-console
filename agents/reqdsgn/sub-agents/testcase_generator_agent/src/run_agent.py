"""Standalone runtime entrypoint for this sub-agent.

Reads .phtnai/PHTN-AGENT.json, dispatches /rpc to src/handler.py, serves the
A2A agent card on the manifest's network port. Matches Bitbucket's "one
process per agent" deployment model.
"""
from __future__ import annotations

import sys
from pathlib import Path

_AGENT_DIR = Path(__file__).resolve().parent.parent
_REPO_ROOT = _AGENT_DIR.parents[3]
_SHARED = str((_REPO_ROOT / "lib" / "agent_shared").resolve())
_AGENT_SRC = str((_AGENT_DIR / "src").resolve())

# Insert agent's own src/ first so handler.py is importable, then shared
# AFTERWARDS so it lands at index 0 — this guarantees `from llm import ...`
# in handler.py always resolves to lib/agent_shared/llm.py and is NEVER
# shadowed by any future src/llm/ module the framework copy might add.
for p in (_AGENT_SRC, _SHARED):
    if p in sys.path:
        sys.path.remove(p)
sys.path.insert(0, _AGENT_SRC)
sys.path.insert(0, _SHARED)

from runtime import serve_agent  # noqa: E402

if __name__ == "__main__":
    serve_agent(_AGENT_DIR)
