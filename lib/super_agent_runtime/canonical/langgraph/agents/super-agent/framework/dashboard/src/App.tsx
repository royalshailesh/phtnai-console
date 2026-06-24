import React from 'react';
import { Toaster } from 'react-hot-toast';
import AgentFlowMonitor from './components/AgentFlowMonitor';
import MetricsPanel from './components/MetricsPanel';
import ErrorLog from './components/ErrorLog';
import { useAgentStatus } from './hooks/useAgentStatus';
import { useAgentStore } from './stores/agentStore';
import './App.css';

function App() {
  useAgentStatus();
  const { isConnected } = useAgentStore();

  return (
    <div className="app">
      <Toaster position="top-right" />
      
      <header className="header">
        <div className="header-content">
          <h1>🚀 PHTN.AI Data Pipeline Monitoring Dashboard</h1>
          <div className="connection-status">
            <span className={`status-indicator ${isConnected ? 'connected' : 'disconnected'}`} />
            <span>{isConnected ? 'Connected' : 'Disconnected'}</span>
          </div>
        </div>
      </header>

      <main className="main-content">
        <div className="section">
          <h2>Agent Orchestration Flow</h2>
          <AgentFlowMonitor />
        </div>

        <div className="grid">
          <div className="section">
            <MetricsPanel />
          </div>

          <div className="section">
            <ErrorLog />
          </div>
        </div>
      </main>

      <footer className="footer">
        <p>PHTN.AI Data Pipeline Dashboard | Real-time Agent Monitoring | Port 5001</p>
      </footer>
    </div>
  );
}

export default App;

