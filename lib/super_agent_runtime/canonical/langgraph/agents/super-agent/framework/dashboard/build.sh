#!/bin/bash
# Build script for RCA Agent Monitoring Dashboard

set -e

echo "🔨 Building RCA Agent Monitoring Dashboard..."
echo "=============================================="

# Navigate to dashboard directory
cd "$(dirname "$0")"

# Check if node_modules exists, if not install dependencies
if [ ! -d "node_modules" ]; then
    echo "📦 Installing dependencies..."
    npm install
fi

# Build the React app
echo "🏗️  Building React application..."
npm run build

echo "✅ Build complete! Dashboard is ready at: build/"
echo ""
echo "The dashboard will be served by the super agent at:"
echo "   http://localhost:7000/dashboard/"
echo ""
echo "To start the super agent with the dashboard:"
echo "   cd ../../.."
echo "   ./scripts/start_all.sh"

