import React from 'react';
import { useAgentStore } from '../stores/agentStore';

const ErrorLog: React.FC = () => {
  const { errors, agents } = useAgentStore();

  // Add agent errors to the list
  const allErrors = [
    ...errors,
    ...Object.entries(agents)
      .filter(([_, agent]) => agent.status !== 'healthy')
      .map(([id, agent]) => ({
        id: `${id}-${agent.timestamp}`,
        message: `${agent.name}: ${agent.error || agent.status}`,
        timestamp: agent.timestamp,
      }))
  ].sort((a, b) => new Date(b.timestamp).getTime() - new Date(a.timestamp).getTime()).slice(0, 20);

  return (
    <div style={{ padding: '20px', backgroundColor: '#f9fafb', borderRadius: '8px', border: '1px solid #e5e7eb' }}>
      <h3 style={{ marginTop: 0, marginBottom: '16px', color: '#111827' }}>Error Log</h3>
      
      {allErrors.length === 0 ? (
        <div style={{ padding: '16px', textAlign: 'center', color: '#6b7280' }}>
          ✅ No errors - all systems operational
        </div>
      ) : (
        <div style={{ maxHeight: '300px', overflowY: 'auto' }}>
          {allErrors.map((error) => (
            <div
              key={error.id}
              style={{
                padding: '12px',
                marginBottom: '8px',
                backgroundColor: 'white',
                borderLeft: '4px solid #ef4444',
                borderRadius: '4px',
                boxShadow: '0 1px 2px rgba(0,0,0,0.05)',
              }}
            >
              <div style={{ fontSize: '12px', color: '#6b7280', marginBottom: '4px' }}>
                {new Date(error.timestamp).toLocaleString()}
              </div>
              <div style={{ fontSize: '14px', color: '#111827' }}>
                ⚠️ {error.message}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};

export default ErrorLog;

