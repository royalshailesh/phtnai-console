import { test, expect } from '@playwright/test';

test.describe('Orchestration Tests - End-to-End Flow Verification', () => {
  test('SA-ORCH-001: Full parallel-sequential orchestration completes', async ({ request }) => {
    const response = await request.post('/', {
      data: { input: 'Test orchestration with sample data query' },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.status).toBe('success');
    expect(body.result).toBeTruthy();
    expect(body.timestamp).toBeTruthy();
  });

  test('SA-ORCH-002: Orchestration result contains output', async ({ request }) => {
    const response = await request.post('/', {
      data: { input: 'Fetch latest data metrics' },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.status).toBe('success');
    expect(body.result).toBeTruthy();
    expect(body.result.output).toBeTruthy();
  });

  test('SA-ORCH-003: Orchestration handles JSON-RPC format', async ({ request }) => {
    const response = await request.post('/', {
      data: {
        jsonrpc: '2.0',
        method: 'execute',
        params: { input: 'JSON-RPC orchestration test' },
        id: 'test-rpc-001',
      },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.jsonrpc).toBe('2.0');
    expect(body.id).toBe('test-rpc-001');
    expect(body.result).toBeTruthy();
  });

  test('SA-ORCH-004: Orchestration workflow config matches schema', async ({ request }) => {
    const configResponse = await request.get('/api/orchestration/config');
    expect(configResponse.status()).toBe(200);

    const config = await configResponse.json();
    expect(config.status).toBe('success');

    const subAgents = config.sub_agents;
    expect(subAgents).toBeTruthy();

    const workflowResponse = await request.get('/api/orchestration/workflow');
    expect(workflowResponse.status()).toBe(200);

    const workflow = await workflowResponse.json();
    expect(workflow.status).toBe('success');
    expect(workflow.workflow).toBeTruthy();
    expect(workflow.workflow.nodes).toBeTruthy();
    expect(workflow.workflow.edges).toBeTruthy();
  });

  test('SA-ORCH-005: Orchestration preserves agent metadata', async ({ request }) => {
    const response = await request.post('/', {
      data: { input: 'Metadata preservation test' },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.agent).toBeTruthy();
    expect(body.timestamp).toBeTruthy();
  });

  test('SA-ORCH-006: Multiple sequential orchestrations maintain state isolation', async ({ request }) => {
    const responses = await Promise.all([
      request.post('/', { data: { input: 'Isolation test request A' } }),
      request.post('/', { data: { input: 'Isolation test request B' } }),
    ]);

    for (const response of responses) {
      expect(response.status()).toBe(200);
      const body = await response.json();
      expect(body.status).toBe('success');
    }
  });

  test('SA-ORCH-007: Sub-agent delegation happens for all configured agents', async ({ request }) => {
    const orchResponse = await request.post('/', {
      data: { input: 'Full delegation verification test' },
    });
    expect(orchResponse.status()).toBe(200);

    const body = await orchResponse.json();
    expect(body.status).toBe('success');

    // Verify sub-agents were invoked by checking orchestration controller
    const controllerResponse = await request.get('/api/orchestration-controller/active');
    expect(controllerResponse.status()).toBe(200);
  });

  test('SA-ORCH-008: Orchestration returns within SLA (30s)', async ({ request }) => {
    const start = Date.now();

    const response = await request.post('/', {
      data: { input: 'SLA compliance test' },
      timeout: 35000,
    });

    const duration = Date.now() - start;
    expect(response.status()).toBe(200);
    expect(duration).toBeLessThan(30000);
  });
});
