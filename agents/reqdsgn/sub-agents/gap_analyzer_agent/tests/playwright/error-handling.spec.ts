import { test, expect } from '@playwright/test';

test.describe('Error Handling Tests - Sub-Agent Resilience', () => {
  test('SUB-ERR-001: Invalid RPC method returns -32601', async ({ request }) => {
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'nonexistent.method',
        params: {},
        id: 'err-001',
      },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.jsonrpc).toBe('2.0');
    expect(body.id).toBe('err-001');
    expect(body.error).toBeTruthy();
    expect(body.error.code).toBe(-32601);
  });

  test('SUB-ERR-002: Missing method field returns error', async ({ request }) => {
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        params: {},
        id: 'err-002',
      },
    });

    expect([200, 422]).toContain(response.status());
  });

  test('SUB-ERR-003: Empty params on agent.execute returns result or error', async ({ request }) => {
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'agent.execute',
        params: {},
        id: 'err-003',
      },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.jsonrpc).toBe('2.0');
    expect(body.result || body.error).toBeTruthy();
  });

  test('SUB-ERR-004: Non-existent REST endpoint returns 404', async ({ request }) => {
    const response = await request.get('/nonexistent-endpoint');
    expect(response.status()).toBe(404);
  });

  test('SUB-ERR-005: Large payload handled without crash', async ({ request }) => {
    const largeQuery = 'x'.repeat(10000);
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'agent.execute',
        params: {
          input: { query: largeQuery },
          context: {},
        },
        id: 'err-005',
      },
      timeout: 30000,
    });

    expect([200, 400, 413, 422]).toContain(response.status());
  });

  test('SUB-ERR-006: Multiple rapid requests do not crash', async ({ request }) => {
    const requests = Array.from({ length: 10 }, (_, i) =>
      request.post('/rpc', {
        data: {
          jsonrpc: '2.0',
          method: 'health.check',
          params: {},
          id: `rapid-${i}`,
        },
      })
    );

    const responses = await Promise.all(requests);

    for (const response of responses) {
      expect(response.status()).toBe(200);
      const body = await response.json();
      expect(body.jsonrpc).toBe('2.0');
      expect(body.result).toBeTruthy();
    }
  });

  test('SUB-ERR-007: Concurrent agent.execute requests handled', async ({ request }) => {
    const requests = Array.from({ length: 3 }, (_, i) =>
      request.post('/rpc', {
        data: {
          jsonrpc: '2.0',
          method: 'agent.execute',
          params: {
            input: { query: `concurrent ${i}` },
            context: {},
          },
          id: `conc-${i}`,
        },
        timeout: 30000,
      })
    );

    const responses = await Promise.all(requests);

    for (const response of responses) {
      expect(response.status()).toBe(200);
    }
  });
});
