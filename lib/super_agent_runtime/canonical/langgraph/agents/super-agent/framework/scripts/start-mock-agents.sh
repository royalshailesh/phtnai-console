#!/bin/bash

# Start Mock Sub-Agents for Super Agent Framework
# This script starts 3 mock agents on ports 5002, 5003, 5004

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
MOCK_DIR="$SCRIPT_DIR/mock-agents"
PID_DIR="$SCRIPT_DIR/.pids"

# Create PID directory
mkdir -p "$PID_DIR"

echo "🚀 Starting Mock Sub-Agents..."

# Activate virtual environment
if [ -d "$SCRIPT_DIR/venv" ]; then
    source "$SCRIPT_DIR/venv/bin/activate"
fi

# Start Data Fetcher Agent (Port 5002)
echo "   Starting Data Fetcher Agent on port 5002..."
python3 "$MOCK_DIR/mock_agent.py" 5002 "Data_Fetcher_Agent" > "$SCRIPT_DIR/mock-agent-5002.log" 2>&1 &
echo $! > "$PID_DIR/mock-agent-5002.pid"

# Start Data Validator Agent (Port 5003)
echo "   Starting Data Validator Agent on port 5003..."
python3 "$MOCK_DIR/mock_agent.py" 5003 "Data_Validator_Agent" > "$SCRIPT_DIR/mock-agent-5003.log" 2>&1 &
echo $! > "$PID_DIR/mock-agent-5003.pid"

# Start Data Processor Agent (Port 5004)
echo "   Starting Data Processor Agent on port 5004..."
python3 "$MOCK_DIR/mock_agent.py" 5004 "Data_Processor_Agent" > "$SCRIPT_DIR/mock-agent-5004.log" 2>&1 &
echo $! > "$PID_DIR/mock-agent-5004.pid"

# Wait a bit for agents to start
sleep 2

# Check if agents are running
echo ""
echo "📊 Checking agent status..."
for port in 5002 5003 5004; do
    if curl -s "http://localhost:$port/health" > /dev/null 2>&1; then
        echo "   ✅ Agent on port $port is UP"
    else
        echo "   ❌ Agent on port $port is DOWN"
    fi
done

echo ""
echo "✅ Mock agents started!"
echo ""
echo "📋 Logs:"
echo "   Data Fetcher:  tail -f mock-agent-5002.log"
echo "   Data Validator: tail -f mock-agent-5003.log"
echo "   Data Processor: tail -f mock-agent-5004.log"
echo ""
