import React, { useMemo } from 'react';
import ReactFlow, {
  Node,
  Edge,
  Background,
  Controls,
  MiniMap,
  BackgroundVariant,
} from 'reactflow';
import 'reactflow/dist/style.css';
import { useAgentStore } from '../stores/agentStore';

const AgentFlowMonitor: React.FC = () => {
  const { agents } = useAgentStore();

  const getStatusColor = (status: string) => {
    switch (status) {
      case 'healthy':
        return '#10b981'; // green
      case 'processing':
        return '#3b82f6'; // blue - actively processing
      case 'completed':
        return '#22c55e'; // bright green - just completed
      case 'error':
        return '#ef4444'; // red
      case 'timeout':
        return '#f59e0b'; // amber
      case 'down':
        return '#6b7280'; // gray
      default:
        return '#9ca3af';
    }
  };

  const nodes: Node[] = useMemo(() => {
    const agentList = [
      { id: 'super_agent', x: 400, y: 50 },
      { id: 'data_fetcher_agent', x: 200, y: 250 },
      { id: 'data_validator_agent', x: 600, y: 250 },
      { id: 'data_processor_agent', x: 400, y: 450 },
    ];

    return agentList.map((agent) => {
      const agentData = agents[agent.id];
      const status = agentData?.status || 'down';
      const latency = agentData?.latency?.toFixed(0) || '?';
      const port = agentData?.port || '?';

      return {
        id: agent.id,
        data: {
          label: (
            <div style={{ textAlign: 'center', padding: '8px' }}>
              <div style={{ fontWeight: 'bold', marginBottom: '4px' }}>
                {agentData?.name || agent.id}
              </div>
              <div style={{ fontSize: '12px' }}>Port: {port}</div>
              <div style={{ fontSize: '12px', fontWeight: status === 'processing' ? 'bold' : 'normal' }}>
                {status === 'healthy' || status === 'completed' ? `${latency}ms` : status.toUpperCase()}
              </div>
            </div>
          ),
        },
        position: { x: agent.x, y: agent.y },
        style: {
          background: getStatusColor(status),
          color: 'white',
          border: '2px solid #000',
          borderRadius: '8px',
          padding: '10px',
          minWidth: '180px',
          boxShadow: '0 4px 6px rgba(0, 0, 0, 0.1)',
        },
      };
    });
  }, [agents]);

  const edges: Edge[] = useMemo(() => {
    const baseEdges = [
      { id: 'e-super-fetcher', source: 'super_agent', target: 'data_fetcher_agent', label: 'PARALLEL' },
      { id: 'e-super-validator', source: 'super_agent', target: 'data_validator_agent', label: 'PARALLEL' },
      { id: 'e-fetcher-processor', source: 'data_fetcher_agent', target: 'data_processor_agent', label: 'GATHER' },
      { id: 'e-validator-processor', source: 'data_validator_agent', target: 'data_processor_agent', label: 'GATHER' },
    ];

    return baseEdges.map((edge) => ({
      ...edge,
      animated: true,
      style: { stroke: '#6b7280', strokeWidth: 2 },
      type: 'smoothstep',
      label: edge.label,
      labelStyle: { fill: '#6b7280', fontWeight: 600, fontSize: 12 },
      labelBgStyle: { fill: '#ffffff', fillOpacity: 0.8 },
      labelBgPadding: [8, 4] as [number, number],
      labelBgBorderRadius: 4,
    }));
  }, []);

  return (
    <div style={{ height: '600px', border: '1px solid #e5e7eb', borderRadius: '8px' }}>
      <ReactFlow
        nodes={nodes}
        edges={edges}
        fitView
        attributionPosition="bottom-left"
      >
        <Background variant={BackgroundVariant.Dots} gap={12} size={1} />
        <Controls />
        <MiniMap
          nodeColor={(node) => {
            const agentData = agents[node.id];
            return getStatusColor(agentData?.status || 'down');
          }}
        />
      </ReactFlow>
    </div>
  );
};

export default AgentFlowMonitor;

