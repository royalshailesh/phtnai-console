import { test, expect } from '@playwright/test';

test.describe('Performance Tests - Sub-Agent SLA Verification', () => {
  test('SUB-PERF-001: Health endpoint responds under 500ms', async ({ request }) => {
    const start = Date.now();
    const response = await request.get('/health');
    const duration = Date.now() - start;

    expect(response.status()).toBe(200);
    expect(duration).toBeLessThan(500);
  });

  test('SUB-PERF-002: Agent card responds under 500ms', async ({ request }) => {
    const start = Date.now();
    const response = await request.get('/.well-known/agent-card.json');
    const duration = Date.now() - start;

    expect(response.status()).toBe(200);
    expect(duration).toBeLessThan(500);
  });

  test('SUB-PERF-003: RPC health.check under 200ms', async ({ request }) => {
    const start = Date.now();
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'health.check',
        params: {},
        id: 'perf-003',
      },
    });
    const duration = Date.now() - start;

    expect(response.status()).toBe(200);
    expect(duration).toBeLessThan(200);
  });

  test('SUB-PERF-004: agent.execute under 10s', async ({ request }) => {
    const start = Date.now();
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'agent.execute',
        params: {
          input: { query: 'performance test' },
          context: {},
        },
        id: 'perf-004',
      },
      timeout: 15000,
    });
    const duration = Date.now() - start;

    expect(response.status()).toBe(200);
    expect(duration).toBeLessThan(10000);
  });

  test('SUB-PERF-005: 5 concurrent RPC requests under 5s', async ({ request }) => {
    const concurrency = 5;
    const start = Date.now();

    const requests = Array.from({ length: concurrency }, (_, i) =>
      request.post('/rpc', {
        data: {
          jsonrpc: '2.0',
          method: 'health.check',
          params: {},
          id: `conc-${i}`,
        },
      })
    );

    const responses = await Promise.all(requests);
    const totalDuration = Date.now() - start;

    for (const response of responses) {
      expect(response.status()).toBe(200);
    }
    expect(totalDuration).toBeLessThan(5000);
  });

  test('SUB-PERF-006: Response times are consistent', async ({ request }) => {
    const iterations = 5;
    const durations: number[] = [];

    for (let i = 0; i < iterations; i++) {
      const start = Date.now();
      const response = await request.get('/health');
      durations.push(Date.now() - start);
      expect(response.status()).toBe(200);
    }

    const avg = durations.reduce((a, b) => a + b, 0) / durations.length;
    const maxDeviation = Math.max(...durations.map((d) => Math.abs(d - avg)));

    expect(maxDeviation).toBeLessThan(avg * 3);
  });

  test('SUB-PERF-007: Throughput - 20 health requests in 5s', async ({ request }) => {
    const start = Date.now();
    let completed = 0;

    while (Date.now() - start < 5000 && completed < 20) {
      const response = await request.get('/health');
      if (response.status() === 200) completed++;
    }

    const elapsed = Date.now() - start;
    const rps = completed / (elapsed / 1000);

    expect(rps).toBeGreaterThan(4);
    expect(completed).toBe(20);
  });
});
