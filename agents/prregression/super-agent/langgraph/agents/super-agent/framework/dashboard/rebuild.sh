#!/bin/bash

# Dashboard Rebuild Script
# Rebuilds the React dashboard for the PHTN.AI Data Pipeline

echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo "🔨 Rebuilding PHTN.AI Data Pipeline Dashboard"
echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
echo ""

# Check if node_modules exists
if [ ! -d "node_modules" ]; then
    echo "📦 Installing dependencies..."
    npm install
    echo ""
fi

# Build the dashboard
echo "🔨 Building dashboard..."
npm run build

if [ $? -eq 0 ]; then
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "✅ Dashboard rebuilt successfully!"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""
    echo "📝 Next steps:"
    echo "   1. Restart the super-agent:"
    echo "      cd ../scripts"
    echo "      ./stop.sh"
    echo "      ./start.sh"
    echo ""
    echo "   2. Open dashboard:"
    echo "      http://localhost:5001/dashboard/"
    echo ""
    echo "✨ You'll see:"
    echo "   - Super Agent (port 5001)"
    echo "   - Data Fetcher Agent (port 5002)"
    echo "   - Data Validator Agent (port 5003)"
    echo "   - Data Processor Agent (port 5004)"
    echo "   - Real-time status updates"
    echo "   - Parallel execution visualization"
    echo ""
else
    echo ""
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo "❌ Build failed!"
    echo "━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━"
    echo ""
    echo "Please check the error messages above and fix any issues."
    echo ""
    exit 1
fi

