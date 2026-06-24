import { test, expect } from '@playwright/test';

test.describe('Execution Tests - JSON-RPC Verification', () => {
  test('SUB-EXEC-001: agent.execute completes successfully', async ({ request }) => {
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'agent.execute',
        params: {
          input: { query: 'test data' },
          context: {},
        },
        id: 'exec-001',
      },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.jsonrpc).toBe('2.0');
    expect(body.id).toBe('exec-001');
    expect(body.result).toBeTruthy();
    expect(body.result.output).toBeTruthy();
  });

  test('SUB-EXEC-002: agent.execute with skill routing', async ({ request }) => {
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'agent.execute',
        params: {
          input: { query: 'test skill routing' },
          context: {},
        },
        id: 'exec-002',
      },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.jsonrpc).toBe('2.0');
    expect(body.result).toBeTruthy();
    expect(body.result.output).toBeTruthy();
  });

  test('SUB-EXEC-003: agent.execute returns context', async ({ request }) => {
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'agent.execute',
        params: {
          input: { query: 'context test' },
          context: { session_id: 'test-session-001' },
        },
        id: 'exec-003',
      },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.result).toBeTruthy();
    expect(body.result.context).toBeTruthy();
  });

  test('SUB-EXEC-004: agent.execute preserves request ID', async ({ request }) => {
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'agent.execute',
        params: {
          input: { query: 'id preservation test' },
          context: {},
        },
        id: 'my-custom-id-999',
      },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.id).toBe('my-custom-id-999');
  });

  test('SUB-EXEC-005: Multiple sequential executions succeed', async ({ request }) => {
    for (let i = 0; i < 3; i++) {
      const response = await request.post('/rpc', {
        data: {
          jsonrpc: '2.0',
          method: 'agent.execute',
          params: {
            input: { query: `sequential test ${i}` },
            context: {},
          },
          id: `seq-${i}`,
        },
      });
      expect(response.status()).toBe(200);

      const body = await response.json();
      expect(body.result).toBeTruthy();
    }
  });
});
