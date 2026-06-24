#!/usr/bin/env python3
"""Generate per-agent Helm values files from the catalog.

For each sub-agent under `agents/<product>/<name>/`, writes
`iac/values/<product>/<name>.values.yaml` so the sub-agent template chart can
be released once per agent.
"""
from __future__ import annotations
import json
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
AGENTS_ROOT = REPO / "agents"
OUT_ROOT = REPO / "iac" / "values"


def main() -> None:
    for product_dir in sorted(p for p in AGENTS_ROOT.iterdir() if p.is_dir() and not p.name.startswith("_")):
        product = product_dir.name
        sub_agents_dir = product_dir / "sub-agents"
        if not sub_agents_dir.exists():
            continue
        for d in sorted(p for p in sub_agents_dir.iterdir() if p.is_dir()):
            # Framework layout: manifest in framework/phtnai/, fallbacks for legacy.
            m_path = d / "framework" / "phtnai" / "PHTN-AGENT.json"
            if not m_path.exists():
                m_path = d / "phtnai" / "PHTN-AGENT.json"
            if not m_path.exists():
                m_path = d / "PHTN-AGENT.json"
            if not m_path.exists():
                continue
            m = json.loads(m_path.read_text())
            port = (m.get("network") or {}).get("port") or (m.get("mcp") or {}).get("server", {}).get("port") or 7100
            agent_id = m.get("agent_id") or d.name
            out = OUT_ROOT / product / f"{d.name}.values.yaml"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(
                f"""# Auto-generated from {m_path.relative_to(REPO)} — do not edit by hand.
agent:
  id: {agent_id!r}
  product: {product!r}
  port: {port}

env:
  PHTNAI_PRODUCT: {product!r}
  AGENT_ID: {agent_id!r}
  BFF_URL: "http://phtnai-bff.phtnai.svc.cluster.local"

service:
  port: 80
  targetPort: {port}

probes:
  liveness:  {{ path: /healthz }}
  readiness: {{ path: /healthz }}
  startup:   {{ path: /healthz }}
"""
            )
            print(f"wrote {out.relative_to(REPO)}")


if __name__ == "__main__":
    main()
