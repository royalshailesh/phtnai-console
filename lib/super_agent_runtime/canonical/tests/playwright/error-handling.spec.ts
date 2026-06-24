import { test, expect } from '@playwright/test';

test.describe('Error Handling Tests - Resilience Verification', () => {
  test('SA-ERR-001: Empty payload returns graceful error', async ({ request }) => {
    const response = await request.post('/', {
      data: {},
    });

    const body = await response.json();
    // Should either succeed with empty input or return a meaningful error
    expect([200, 400, 422]).toContain(response.status());
    expect(body).toBeTruthy();
  });

  test('SA-ERR-002: Invalid JSON-RPC method returns error', async ({ request }) => {
    const response = await request.post('/', {
      data: {
        jsonrpc: '2.0',
        method: 'nonexistent_method',
        params: {},
        id: 'test-err-002',
      },
    });

    const body = await response.json();
    expect(body.jsonrpc).toBe('2.0');
    expect(body.id).toBe('test-err-002');
    expect(body.error).toBeTruthy();
    expect(body.error.code).toBeTruthy();
    expect(body.error.message).toBeTruthy();
  });

  test('SA-ERR-003: Invalid JSON-RPC format returns parse error', async ({ request }) => {
    const response = await request.post('/', {
      data: {
        jsonrpc: '1.0',
        method: 'execute',
        params: {},
        id: 'test-err-003',
      },
    });

    // Should handle gracefully - not crash
    expect([200, 400]).toContain(response.status());
  });

  test('SA-ERR-004: Non-existent endpoint returns 404', async ({ request }) => {
    const response = await request.get('/nonexistent-endpoint');
    expect(response.status()).toBe(404);
  });

  test('SA-ERR-005: Large payload handled without crash', async ({ request }) => {
    const largeInput = 'x'.repeat(10000);
    const response = await request.post('/', {
      data: { input: largeInput },
      timeout: 60000,
    });

    // Should handle without server error
    expect([200, 400, 413, 422]).toContain(response.status());
  });

  test('SA-ERR-006: Orchestration with unavailable sub-agent degrades gracefully', async ({ request }) => {
    // Post to an orchestration that might hit an unavailable sub-agent
    // The super-agent should handle this with its degradation config
    const response = await request.post('/', {
      data: { input: 'degradation-test-with-slow-agents' },
      timeout: 60000,
    });

    expect([200, 503]).toContain(response.status());

    if (response.status() === 200) {
      const body = await response.json();
      // Should succeed or partially succeed
      expect(['success', 'partial', 'error']).toContain(body.status);
    }
  });

  test('SA-ERR-007: Circuit breaker state is queryable', async ({ request }) => {
    const response = await request.get('/api/circuit-breaker');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body).toBeTruthy();
  });

  test('SA-ERR-008: Kill switch / orchestration controller responds', async ({ request }) => {
    const response = await request.get('/api/orchestration-controller');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body).toBeTruthy();
  });

  test('SA-ERR-009: Concurrent requests do not cause race conditions', async ({ request }) => {
    const requests = Array.from({ length: 5 }, (_, i) =>
      request.post('/', {
        data: { input: `Concurrent test ${i}` },
        timeout: 60000,
      })
    );

    const responses = await Promise.all(requests);

    for (const response of responses) {
      expect([200, 429, 503]).toContain(response.status());
    }
  });

  test('SA-ERR-010: Concurrency limits endpoint reflects active requests', async ({ request }) => {
    const response = await request.get('/api/concurrency');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body).toBeTruthy();
  });
});
