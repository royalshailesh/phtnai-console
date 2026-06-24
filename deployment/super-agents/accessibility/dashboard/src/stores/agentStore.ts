import { create } from 'zustand';
import { AgentStatuses } from '../types';

interface AgentStore {
  agents: AgentStatuses;
  updateAgents: (agents: AgentStatuses) => void;
  isConnected: boolean;
  setConnected: (connected: boolean) => void;
  errors: Array<{id: string, message: string, timestamp: string}>;
  addError: (message: string) => void;
}

export const useAgentStore = create<AgentStore>((set) => ({
  agents: {},
  updateAgents: (agents) => set({ agents }),
  isConnected: false,
  setConnected: (connected) => set({ isConnected: connected }),
  errors: [],
  addError: (message) => set((state) => ({
    errors: [
      ...state.errors,
      { id: Date.now().toString(), message, timestamp: new Date().toISOString() }
    ].slice(-50) // Keep last 50 errors
  })),
}));

