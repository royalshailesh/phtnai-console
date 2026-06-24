#!/usr/bin/env bash
# Launch every sub-agent for the given PHTNAI_PRODUCT as its own standalone
# process (Bitbucket-shape: one process per agent, each running its own
# src/run_agent.py). Replaces the old multiplexer in agents/_host/.
set -euo pipefail

PRODUCT="${PHTNAI_PRODUCT:-accessibility}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
AGENTS_DIR="$ROOT/agents/$PRODUCT/sub-agents"

if [ ! -d "$AGENTS_DIR" ]; then
  echo "[launcher] no product directory: $AGENTS_DIR" >&2
  exit 1
fi

pids=()
cleanup() {
  [ ${#pids[@]} -eq 0 ] && return
  # Graceful SIGTERM, then escalate to SIGKILL for any child still alive after 5s.
  kill -TERM "${pids[@]}" 2>/dev/null || true
  for _ in 1 2 3 4 5; do
    sleep 1
    alive=0
    for pid in "${pids[@]}"; do
      kill -0 "$pid" 2>/dev/null && alive=1 && break
    done
    [ $alive -eq 0 ] && break
  done
  kill -KILL "${pids[@]}" 2>/dev/null || true
  wait 2>/dev/null || true
}
trap cleanup EXIT TERM INT

for d in "$AGENTS_DIR"/*/; do
  [ -f "${d}src/run_agent.py" ] || continue
  agent="$(basename "$d")"
  echo "[launcher] $PRODUCT/$agent"
  python3 "${d}src/run_agent.py" &
  pids+=($!)
done

if [ ${#pids[@]} -eq 0 ]; then
  echo "[launcher] no sub-agents found under $AGENTS_DIR" >&2
  exit 1
fi

wait
