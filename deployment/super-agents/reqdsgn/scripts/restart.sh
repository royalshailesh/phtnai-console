#!/bin/bash

###############################################################################
# PHTN.AI Super-Agent Framework - Restart Script
###############################################################################

# Color codes for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

# Configuration
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo -e "${BLUE}╔════════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║                                                                ║${NC}"
echo -e "${BLUE}║        🔄  Restarting PHTN.AI Super-Agent Framework  🔄        ║${NC}"
echo -e "${BLUE}║                                                                ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Stop the server
"$SCRIPT_DIR/stop.sh"

# Wait a moment
sleep 2

echo ""

# Start the server
"$SCRIPT_DIR/start.sh"

