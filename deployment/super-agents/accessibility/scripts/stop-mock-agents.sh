#!/bin/bash

# Stop Mock Sub-Agents

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PID_DIR="$SCRIPT_DIR/.pids"

echo "🛑 Stopping Mock Sub-Agents..."

for port in 5002 5003 5004; do
    PID_FILE="$PID_DIR/mock-agent-$port.pid"
    if [ -f "$PID_FILE" ]; then
        PID=$(cat "$PID_FILE")
        if kill -0 "$PID" 2>/dev/null; then
            echo "   Stopping agent on port $port (PID: $PID)..."
            kill "$PID"
            rm "$PID_FILE"
        else
            echo "   Agent on port $port not running (stale PID file)"
            rm "$PID_FILE"
        fi
    else
        echo "   No PID file for agent on port $port"
    fi
done

echo ""
echo "✅ Mock agents stopped!"
