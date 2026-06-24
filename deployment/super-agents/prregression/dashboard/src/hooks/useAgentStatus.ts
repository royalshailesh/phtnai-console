import { useEffect } from 'react';
import { useAgentStore } from '../stores/agentStore';

export const useAgentStatus = () => {
  const { updateAgents, setConnected, addError } = useAgentStore();

  useEffect(() => {
    // Get the current origin (works for both localhost and deployed versions)
    const apiUrl = window.location.origin + '/api/agent-status/stream';
    const eventSource = new EventSource(apiUrl);

    eventSource.addEventListener('agent_status', (event) => {
      try {
        const data = JSON.parse(event.data);
        updateAgents(data);
        setConnected(true);
      } catch (error) {
        console.error('Error parsing agent status:', error);
        addError(`Failed to parse agent status: ${error}`);
      }
    });

    eventSource.onerror = (error) => {
      console.error('SSE connection error:', error);
      setConnected(false);
      addError('Lost connection to super agent');
    };

    eventSource.onopen = () => {
      console.log('SSE connection established');
      setConnected(true);
    };

    return () => {
      eventSource.close();
    };
  }, [updateAgents, setConnected, addError]);
};

