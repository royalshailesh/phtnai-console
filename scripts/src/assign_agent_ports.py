#!/usr/bin/env python3
"""Assign unique ports to each sub-agent's PHTN-AGENT.json across the catalog.

Ports are deterministically allocated per product so they don't collide:
  accessibility : 7101..
  reqdsgn       : 7201..
  prregression  : 7301..

Writes the port to BOTH `.mcp.server.port` (template's canonical slot)
and a top-level `network.endpoint` field so the sub-agent host can find it
without reaching into product-specific paths.
"""
from __future__ import annotations
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
AGENTS_ROOT = REPO / "agents"

PRODUCT_PORT_BASES = {
    "accessibility": 7100,
    "reqdsgn": 7200,
    "prregression": 7300,
}


def main() -> None:
    for product, base in PRODUCT_PORT_BASES.items():
        sa_dir = AGENTS_ROOT / product / "sub-agents"
        if not sa_dir.exists():
            continue
        for i, d in enumerate(sorted(p for p in sa_dir.iterdir() if p.is_dir() and not p.name.startswith("_")), start=1):
            # Bitbucket layout: manifest in framework/phtnai/. Legacy fallbacks kept.
            mpath = d / "framework" / "phtnai" / "PHTN-AGENT.json"
            if not mpath.exists():
                mpath = d / "phtnai" / "PHTN-AGENT.json"
            if not mpath.exists():
                mpath = d / "PHTN-AGENT.json"
            if not mpath.exists():
                continue
            m = json.loads(mpath.read_text())
            port = base + i
            m.setdefault("mcp", {}).setdefault("server", {})["port"] = port
            m["network"] = {"endpoint": f"http://0.0.0.0:{port}", "port": port, "host": "0.0.0.0"}
            # Refresh test_config target URLs that referenced the template port (7011).
            tc = m.get("test_config")
            if isinstance(tc, dict):
                for sc in tc.get("scenarios", []) or []:
                    if isinstance(sc, dict) and (sc.get("target_url") or "").startswith("http://localhost:"):
                        sc["target_url"] = f"http://localhost:{port}/rpc"
            mpath.write_text(json.dumps(m, indent=2) + "\n")
            print(f"{product}/{d.name} -> {port}")


if __name__ == "__main__":
    main()
