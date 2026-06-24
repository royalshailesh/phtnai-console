export interface AgentStatus {
  status: 'healthy' | 'processing' | 'completed' | 'error' | 'timeout' | 'down';
  name: string;
  port: number;
  latency?: number;
  error?: string;
  timestamp: string;
  note?: string;
}

export interface AgentStatuses {
  [key: string]: AgentStatus;
}

export interface AgentNode {
  id: string;
  label: string;
  status: AgentStatus['status'];
  port: number;
  latency?: number;
}

