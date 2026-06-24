# RCA Agent Monitoring Dashboard

Real-time monitoring dashboard for the RCA Super Agent orchestration platform.

## Features

- 🔄 **Real-time Agent Status**: Live monitoring of all 6 agents via Server-Sent Events (SSE)
- 📊 **Visual Orchestration Flow**: Interactive ReactFlow diagram showing agent dependencies
- 📈 **Performance Metrics**: Latency tracking, health percentage, and system stats
- ⚠️ **Error Monitoring**: Real-time error log with timestamps
- 🎨 **Modern UI**: Beautiful, responsive design with Tailwind-inspired styling

## Architecture

```
React Dashboard (Port 3000 dev / served at :7000/dashboard in prod)
    ↓ SSE Connection
Super Agent FastAPI (Port 7000)
    ↓ Health Checks
Sub-Agents (Ports 7001-7005)
```

## Quick Start

### Development Mode

```bash
# Install dependencies
cd agents/super_agent/rca_super_agent/dashboard
npm install

# Start development server (with hot reload)
npm run dev
```

The dashboard will be available at `http://localhost:3000` with hot reload enabled.

### Production Build

```bash
# Build for production
./build.sh

# Or manually:
npm run build
```

The built files will be in `build/` and automatically served by the super agent at `http://localhost:7000/dashboard/`

## Project Structure

```
dashboard/
├── src/
│   ├── components/
│   │   ├── AgentFlowMonitor.tsx    # ReactFlow visualization
│   │   ├── MetricsPanel.tsx        # Metrics and stats
│   │   └── ErrorLog.tsx            # Error monitoring
│   ├── hooks/
│   │   └── useAgentStatus.ts       # SSE connection hook
│   ├── stores/
│   │   └── agentStore.ts           # Zustand state management
│   ├── types/
│   │   └── index.ts                # TypeScript definitions
│   ├── App.tsx                     # Main application
│   ├── App.css                     # Styling
│   └── main.tsx                    # Entry point
├── build/                          # Production build output
├── package.json                    # Dependencies
├── vite.config.ts                  # Vite configuration
├── build.sh                        # Build script
└── README.md                       # This file
```

## Dependencies

### Core
- **React 18**: UI framework
- **TypeScript**: Type safety
- **Vite**: Build tool and dev server

### Visualization
- **ReactFlow**: Agent orchestration flow diagram
- **Recharts**: Performance charts and metrics

### State Management
- **Zustand**: Lightweight state management for agent data

### UI Components
- **react-hot-toast**: Toast notifications for errors

## API Integration

The dashboard connects to these super agent endpoints:

### SSE Endpoint (Real-time)
```
GET /api/agent-status/stream
```
Streams agent status updates every second.

**Response Format:**
```json
{
  "super_agent": {
    "status": "healthy",
    "name": "rca_super_agent",
    "port": 7000,
    "latency": 12.5,
    "timestamp": "2025-10-18T01:30:00Z"
  },
  "trace_analysis": { ... },
  ...
}
```

### Metrics Endpoint
```
GET /api/metrics
```
Returns aggregated metrics.

## Environment Variables

Development proxy configuration in `vite.config.ts`:
- `/api/*` → `http://localhost:7000`
- `/rpc` → `http://localhost:7000`

## Browser Support

- Chrome/Edge (latest)
- Firefox (latest)
- Safari (latest)

## Troubleshooting

### Dashboard not loading
1. Check if super agent is running on port 7000
2. Verify the build directory exists: `dashboard/build/`
3. Check browser console for errors

### No real-time updates
1. Verify SSE endpoint: `curl http://localhost:7000/api/agent-status/stream`
2. Check browser network tab for SSE connection
3. Ensure all agents are running

### Build errors
```bash
# Clear cache and rebuild
rm -rf node_modules build
npm install
npm run build
```

## Development Tips

### Hot Reload
Development server has hot module replacement (HMR):
```bash
npm run dev
```

### Type Checking
```bash
npx tsc --noEmit
```

### Preview Production Build
```bash
npm run build
npm run preview
```

## Customization

### Update Agent Colors
Edit `getStatusColor()` in `src/components/AgentFlowMonitor.tsx`

### Modify Layout
Edit node positions in `agentList` array in `AgentFlowMonitor.tsx`

### Add New Metrics
Extend `MetricsPanel.tsx` with custom calculations

## Performance

- Gzipped bundle size: ~150KB
- Initial load: < 1s
- SSE updates: Every 1 second
- Memory footprint: < 50MB

## License

Part of the RCA Super Agent platform.

