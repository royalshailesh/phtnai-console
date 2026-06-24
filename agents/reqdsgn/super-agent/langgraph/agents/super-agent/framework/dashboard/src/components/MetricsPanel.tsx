import React, { useMemo } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { useAgentStore } from '../stores/agentStore';

const MetricsPanel: React.FC = () => {
  const { agents } = useAgentStore();

  const healthyCount = useMemo(() => {
    return Object.values(agents).filter((a) => 
      a.status === 'healthy' || a.status === 'processing' || a.status === 'completed'
    ).length;
  }, [agents]);

  const totalAgents = Object.keys(agents).length || 6;
  const healthPercentage = totalAgents > 0 ? ((healthyCount / totalAgents) * 100).toFixed(0) : 0;

  const avgLatency = useMemo(() => {
    const latencies = Object.values(agents)
      .filter((a) => a.status === 'healthy' && a.latency)
      .map((a) => a.latency!);
    
    if (latencies.length === 0) return 0;
    return (latencies.reduce((a, b) => a + b, 0) / latencies.length).toFixed(2);
  }, [agents]);

  return (
    <div style={{ padding: '20px', backgroundColor: '#f9fafb', borderRadius: '8px', border: '1px solid #e5e7eb' }}>
      <h3 style={{ marginTop: 0, marginBottom: '20px', color: '#111827' }}>System Metrics</h3>
      
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '16px', marginBottom: '20px' }}>
        <div style={{ padding: '16px', backgroundColor: 'white', borderRadius: '8px', boxShadow: '0 1px 3px rgba(0,0,0,0.1)' }}>
          <div style={{ fontSize: '14px', color: '#6b7280', marginBottom: '4px' }}>Healthy Agents</div>
          <div style={{ fontSize: '28px', fontWeight: 'bold', color: '#10b981' }}>{healthyCount}/{totalAgents}</div>
        </div>
        
        <div style={{ padding: '16px', backgroundColor: 'white', borderRadius: '8px', boxShadow: '0 1px 3px rgba(0,0,0,0.1)' }}>
          <div style={{ fontSize: '14px', color: '#6b7280', marginBottom: '4px' }}>System Health</div>
          <div style={{ fontSize: '28px', fontWeight: 'bold', color: healthPercentage === '100' ? '#10b981' : '#f59e0b' }}>
            {healthPercentage}%
          </div>
        </div>
        
        <div style={{ padding: '16px', backgroundColor: 'white', borderRadius: '8px', boxShadow: '0 1px 3px rgba(0,0,0,0.1)' }}>
          <div style={{ fontSize: '14px', color: '#6b7280', marginBottom: '4px' }}>Avg Latency</div>
          <div style={{ fontSize: '28px', fontWeight: 'bold', color: '#3b82f6' }}>{avgLatency}ms</div>
        </div>
      </div>

      <div style={{ marginTop: '20px' }}>
        <h4 style={{ marginTop: 0, marginBottom: '12px', color: '#111827', fontSize: '16px' }}>Agent Latencies</h4>
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {Object.entries(agents).map(([id, agent]) => {
            const getStatusColor = () => {
              if (agent.status === 'healthy' || agent.status === 'completed') return '#10b981'; // green
              if (agent.status === 'processing') return '#3b82f6'; // blue
              return '#ef4444'; // red for error/down
            };
            
            return (
              <div key={id} style={{ display: 'flex', alignItems: 'center', padding: '8px', backgroundColor: 'white', borderRadius: '4px' }}>
                <div style={{ flex: 1, fontSize: '14px', color: '#374151' }}>{agent.name}</div>
                <div style={{ 
                  fontSize: '14px', 
                  fontWeight: agent.status === 'processing' ? 'bold' : 'normal',
                  color: getStatusColor()
                }}>
                  {agent.status === 'healthy' || agent.status === 'completed' ? `${agent.latency?.toFixed(0)}ms` : agent.status.toUpperCase()}
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
};

export default MetricsPanel;

