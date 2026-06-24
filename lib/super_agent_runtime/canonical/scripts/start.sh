#!/bin/bash

###############################################################################
# PHTN.AI Super-Agent Framework - Start Script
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

# Create logs directory if it doesn't exist
mkdir -p "$FRAMEWORK_DIR/logs"

echo -e "${BLUE}╔════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                                                                ║${NC}"
echo -e "${BLUE}║         🚀  Starting PHTN.AI Super-Agent Framework  🚀         ║${NC}"
echo -e "${BLUE}║                                                                ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check if already running
if [ -f "$PID_FILE" ]; then
    PID=$(cat "$PID_FILE")
    if ps -p "$PID" > /dev/null 2>&1; then
        echo -e "${YELLOW}⚠️  Super-agent is already running (PID: $PID)${NC}"
        echo -e "${YELLOW}   Use './scripts/stop.sh' to stop it first${NC}"
        exit 1
    else
        echo -e "${YELLOW}⚠️  Stale PID file found, removing...${NC}"
        rm -f "$PID_FILE"
    fi
fi

# Check if port is available
if lsof -Pi :$PORT -sTCP:LISTEN -t >/dev/null 2>&1; then
    echo -e "${RED}❌ Port $PORT is already in use${NC}"
    echo -e "${RED}   Please stop the process using this port or change the PORT in config.py${NC}"
    exit 1
fi

# Check if configuration exists
if [ ! -f "$FRAMEWORK_DIR/.phtnai/PHTN-SCHEMA.json" ]; then
    echo -e "${RED}❌ Configuration file not found: .phtnai/PHTN-SCHEMA.json${NC}"
    echo -e "${RED}   Please ensure the schema file exists${NC}"
    exit 1
fi

echo -e "${GREEN}✅ Pre-flight checks passed${NC}"
echo ""

# Change to framework directory and set PYTHONPATH
cd "$FRAMEWORK_DIR" || exit 1
export PYTHONPATH="$FRAMEWORK_DIR/src${PYTHONPATH:+:$PYTHONPATH}"

# Check Python version
PYTHON_VERSION=$(python3 --version 2>&1 | awk '{print $2}')
echo -e "${BLUE}📦 Python Version: $PYTHON_VERSION${NC}"

# Activate virtual environment if not already active
if [ -z "$VIRTUAL_ENV" ]; then
    if [ -f "$FRAMEWORK_DIR/venv/bin/activate" ]; then
        echo -e "${BLUE}→ Activating virtual environment...${NC}"
        source "$FRAMEWORK_DIR/venv/bin/activate"
        echo -e "${GREEN}✅ Virtual environment active: $VIRTUAL_ENV${NC}"
    else
        echo -e "${YELLOW}⚠️  No virtual environment found${NC}"
        echo -e "${YELLOW}   Run: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt${NC}"
        exit 1
    fi
else
    echo -e "${GREEN}✅ Virtual environment active: $VIRTUAL_ENV${NC}"
fi
echo ""

# Start the server
echo -e "${BLUE}🚀 Starting super-agent server...${NC}"
echo -e "${BLUE}   Port: $PORT${NC}"
echo -e "${BLUE}   Log file: $LOG_FILE${NC}"
echo ""

# Start uvicorn in background
nohup python3 -m uvicorn app:app --host 0.0.0.0 --port $PORT > "$LOG_FILE" 2>&1 &
SERVER_PID=$!

# Save PID
echo $SERVER_PID > "$PID_FILE"

# Wait a moment for server to start
sleep 3

# Check if server is running
if ps -p $SERVER_PID > /dev/null 2>&1; then
    echo -e "${GREEN}✅ Super-agent started successfully!${NC}"
    echo -e "${GREEN}   PID: $SERVER_PID${NC}"
    echo -e "${GREEN}   URL: http://localhost:$PORT${NC}"
    echo ""
    
    # Try to get configuration info
    if command -v curl >/dev/null 2>&1; then
        sleep 2
        CONFIG_INFO=$(curl -s http://localhost:$PORT/api/orchestration/config 2>/dev/null)
        if [ $? -eq 0 ]; then
            ORCH_NAME=$(echo "$CONFIG_INFO" | python3 -c "import sys, json; data=json.load(sys.stdin); print(data.get('config', {}).get('orchestration_name', 'N/A'))" 2>/dev/null)
            SUB_AGENTS=$(echo "$CONFIG_INFO" | python3 -c "import sys, json; data=json.load(sys.stdin); print(len(data.get('config', {}).get('sub_agents', [])))" 2>/dev/null)
            
            if [ -n "$ORCH_NAME" ] && [ "$ORCH_NAME" != "N/A" ]; then
                echo -e "${BLUE}📊 Orchestration: $ORCH_NAME${NC}"
                echo -e "${BLUE}👥 Sub-Agents: $SUB_AGENTS configured${NC}"
                echo ""
            fi
        fi
    fi
    
    echo -e "${GREEN}🎯 Quick Commands:${NC}"
    echo -e "   ${BLUE}View logs:${NC}        tail -f $LOG_FILE"
    echo -e "   ${BLUE}Stop server:${NC}      ./scripts/stop.sh"
    echo -e "   ${BLUE}Check status:${NC}     ./scripts/status.sh"
    echo -e "   ${BLUE}View config:${NC}      curl http://localhost:$PORT/api/orchestration/config"
    echo -e "   ${BLUE}Dashboard:${NC}        open http://localhost:$PORT"
    echo ""
    echo -e "${GREEN}╔════════════════════════════════════════════════════════════════╗${NC}"
    echo -e "${GREEN}║  Super-Agent Framework is ready! Happy orchestrating! 🎊      ║${NC}"
    echo -e "${GREEN}╚════════════════════════════════════════════════════════════════╝${NC}"
else
    echo -e "${RED}❌ Failed to start super-agent${NC}"
    echo -e "${RED}   Check logs: $LOG_FILE${NC}"
    rm -f "$PID_FILE"
    exit 1
fi

