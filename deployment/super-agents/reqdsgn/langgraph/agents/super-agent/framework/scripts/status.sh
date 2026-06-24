#!/bin/bash

###############################################################################
# PHTN.AI Super-Agent Framework - Status Script
###############################################################################

# Color codes for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m' # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FRAMEWORK_DIR="$(dirname "$SCRIPT_DIR")"
PID_FILE="$FRAMEWORK_DIR/.super-agent.pid"
LOG_FILE="$FRAMEWORK_DIR/logs/super-agent.log"
PORT=5001

echo -e "${BLUE}╔════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                                                                ║${NC}"
echo -e "${BLUE}║         📊  PHTN.AI Super-Agent Framework Status  📊          ║${NC}"
echo -e "${BLUE}║                                                                ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check if PID file exists
if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if ps -p "$PID" > /dev/null 2>&1; then
        echo -e "${GREEN}✅ Status: RUNNING${NC}"
        echo -e "${GREEN}   PID: $PID${NC}"
        
        # Get process info
        CPU_MEM=$(ps -p "$PID" -o %cpu,%mem | tail -1)
        echo -e "${BLUE}   CPU/Memory: $CPU_MEM${NC}"
        
        # Get uptime
        START_TIME=$(ps -p "$PID" -o lstart= 2>/dev/null)
        if [ -n "$START_TIME" ]; then
            echo -e "${BLUE}   Started: $START_TIME${NC}"
        fi
    else
        echo -e "${RED}❌ Status: NOT RUNNING${NC}"
        echo -e "${YELLOW}   (Stale PID file found: $PID)${NC}"
        exit 1
    fi
else
    # Check by port
    PORT_PID=$(lsof -ti:$PORT 2>/dev/null)
    if [ -n "$PORT_PID" ]; then
        echo -e "${YELLOW}⚠️  Status: RUNNING (no PID file)${NC}"
        echo -e "${YELLOW}   PID: $PORT_PID${NC}"
        echo -e "${YELLOW}   Note: Process not started by start.sh script${NC}"
    else
        echo -e "${RED}❌ Status: NOT RUNNING${NC}"
        exit 1
    fi
fi

echo ""
echo -e "${BLUE}🌐 Server Information:${NC}"
echo -e "   Port: $PORT"
echo -e "   URL: http://localhost:$PORT"
echo ""

# Try to get configuration from API
if command -v curl >/dev/null 2>&1; then
    CONFIG_RESPONSE=$(curl -s http://localhost:$PORT/api/orchestration/config 2>/dev/null)
    
    if [ $? -eq 0 ] && [ -n "$CONFIG_RESPONSE" ]; then
        echo -e "${GREEN}✅ API: RESPONDING${NC}"
        echo ""
        
        # Parse configuration
        ORCH_NAME=$(echo "$CONFIG_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('config', {}).get('orchestration_name', 'N/A'))" 2>/dev/null)
        ORCH_VERSION=$(echo "$CONFIG_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('config', {}).get('orchestration_version', 'N/A'))" 2>/dev/null)
        SUPER_AGENT=$(echo "$CONFIG_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('config', {}).get('super_agent', {}).get('name', 'N/A'))" 2>/dev/null)
        PATTERN=$(echo "$CONFIG_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('config', {}).get('super_agent', {}).get('pattern', 'N/A'))" 2>/dev/null)
        SUB_AGENTS=$(echo "$CONFIG_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(len(data.get('config', {}).get('sub_agents', [])))" 2>/dev/null)
        NODES=$(echo "$CONFIG_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('config', {}).get('workflow', {}).get('total_nodes', 'N/A'))" 2>/dev/null)
        EDGES=$(echo "$CONFIG_RESPONSE" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('config', {}).get('workflow', {}).get('total_edges', 'N/A'))" 2>/dev/null)
        
        echo -e "${BLUE}📋 Orchestration Configuration:${NC}"
        echo -e "   Name: $ORCH_NAME"
        echo -e "   Version: $ORCH_VERSION"
        echo -e "   Super-Agent: $SUPER_AGENT"
        echo -e "   Pattern: $PATTERN"
        echo -e "   Sub-Agents: $SUB_AGENTS"
        echo -e "   Workflow Nodes: $NODES"
        echo -e "   Workflow Edges: $EDGES"
    else
        echo -e "${YELLOW}⚠️  API: NOT RESPONDING${NC}"
        echo -e "${YELLOW}   Server may still be starting up...${NC}"
    fi
else
    echo -e "${YELLOW}⚠️  curl not available, skipping API check${NC}"
fi

echo ""
echo -e "${BLUE}📁 Files:${NC}"
echo -e "   PID File: $PID_FILE"
echo -e "   Log File: $LOG_FILE"
echo -e "   Config: $FRAMEWORK_DIR/.phtnai/PHTN-SCHEMA.json"

if [ -f "$LOG_FILE" ]; then
    LOG_SIZE=$(du -h "$LOG_FILE" | cut -f1)
    echo -e "   Log Size: $LOG_SIZE"
fi

echo ""
echo -e "${BLUE}🎯 Quick Commands:${NC}"
echo -e "   ${GREEN}View logs:${NC}        tail -f $LOG_FILE"
echo -e "   ${GREEN}Stop server:${NC}      ./scripts/stop.sh"
echo -e "   ${GREEN}Restart:${NC}          ./scripts/stop.sh && ./scripts/start.sh"
echo -e "   ${GREEN}View config:${NC}      curl http://localhost:$PORT/api/orchestration/config | python3 -m json.tool"
echo -e "   ${GREEN}Dashboard:${NC}        open http://localhost:$PORT"

