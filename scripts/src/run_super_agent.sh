#!/usr/bin/env bash
# Run the per-product super-agent runtime.
# PHTNAI_PRODUCT selects which product this process serves (accessibility|reqdsgn|prregression).
# PHTNAI_SUPER_AGENT_PORT overrides the default port if needed.
set -euo pipefail

PRODUCT="${PHTNAI_PRODUCT:?PHTNAI_PRODUCT must be set}"

case "$PRODUCT" in
  accessibility) DEFAULT_PORT=7100 ;;
  reqdsgn)       DEFAULT_PORT=7200 ;;
  prregression)  DEFAULT_PORT=7300 ;;
  *) echo "[super-agent] unknown product: $PRODUCT" >&2; exit 1 ;;
esac

PORT="${PHTNAI_SUPER_AGENT_PORT:-$DEFAULT_PORT}"

exec python3 -m uvicorn super_agent:app \
  --host 0.0.0.0 --port "$PORT" \
  --app-dir lib/super_agent_runtime
