#!/bin/bash

echo "🔄 Restarting Super Agent Framework Service..."
echo ""

# Kill existing process
echo "1️⃣  Stopping existing service..."
pkill -f "uvicorn.*app:app" || echo "   No existing process found"
sleep 2

# Start new process
echo ""
echo "2️⃣  Starting service..."
cd "$(dirname "$0")"

# Activate virtual environment if it exists
if [ -d "venv" ]; then
    echo "   Using virtual environment..."
    source venv/bin/activate
fi

nohup python -m uvicorn app:app --host 0.0.0.0 --port 5001 > service.log 2>&1 &
NEW_PID=$!

echo "   Service started with PID: $NEW_PID"
echo ""

# Wait for service to be ready
echo "3️⃣  Waiting for service to be ready..."
for i in {1..30}; do
    if curl -s http://localhost:5001/health > /dev/null 2>&1; then
        echo "   ✅ Service is ready!"
        break
    fi
    sleep 1
    echo -n "."
done

echo ""
echo ""
echo "4️⃣  Checking orchestrator type..."
ORCH_TYPE=$(curl -s http://localhost:5001/api/orchestration/config | python3 -c "import sys, json; print(json.load(sys.stdin).get('orchestrator_type', 'unknown'))" 2>/dev/null)
echo "   Orchestrator type: $ORCH_TYPE"

if [ "$ORCH_TYPE" = "dynamic" ]; then
    echo "   ✅ Using schema-driven Dynamic Orchestrator"
elif [ "$ORCH_TYPE" = "legacy" ]; then
    echo "   ⚠️  Using Legacy Orchestrator (schema not loaded)"
    echo ""
    echo "   📋 Check service.log for errors:"
    echo "   tail -50 service.log | grep -A 5 'Dynamic orchestrator'"
else
    echo "   ❌ Could not determine orchestrator type"
fi

echo ""
echo "✅ Service restart complete!"
echo ""
echo "📊 Dashboard: http://localhost:5001/dashboard"
echo "📋 Logs: tail -f service.log"
echo ""
