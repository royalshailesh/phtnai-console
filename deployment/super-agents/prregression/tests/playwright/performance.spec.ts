import { test, expect } from '@playwright/test';

test.describe('Performance Tests - SLA Verification', () => {
  test('SA-PERF-001: Root endpoint responds under 500ms', async ({ request }) => {
    const start = Date.now();
    const response = await request.get('/');
    const duration = Date.now() - start;

    expect(response.status()).toBe(200);
    expect(duration).toBeLessThan(500);
  });

  test('SA-PERF-002: Agent card responds under 500ms', async ({ request }) => {
    const start = Date.now();
    const response = await request.get('/.well-known/agent-card.json');
    const duration = Date.now() - start;

    expect(response.status()).toBe(200);
    expect(duration).toBeLessThan(500);
  });

  test('SA-PERF-003: Health probes respond under 200ms', async ({ request }) => {
    const start = Date.now();
    const response = await request.get('/health/live');
    const duration = Date.now() - start;

    expect(response.status()).toBe(200);
    expect(duration).toBeLessThan(200);
  });

  test('SA-PERF-004: Single orchestration completes under 30s', async ({ request }) => {
    const start = Date.now();
    const response = await request.post('/', {
      data: { input: 'Performance SLA single request test' },
      timeout: 35000,
    });
    const duration = Date.now() - start;

    expect(response.status()).toBe(200);
    expect(duration).toBeLessThan(30000);

    const body = await response.json();
    expect(body.status).toBe('success');
  });

  test('SA-PERF-005: 10 concurrent orchestrations complete under 60s', async ({ request }) => {
    const concurrency = 10;
    const start = Date.now();

    const requests = Array.from({ length: concurrency }, (_, i) =>
      request.post('/', {
        data: { input: `Concurrent perf test ${i}` },
        timeout: 65000,
      })
    );

    const responses = await Promise.all(requests);
    const totalDuration = Date.now() - start;

    let successCount = 0;
    for (const response of responses) {
      if (response.status() === 200) {
        const body = await response.json();
        if (body.status === 'success') successCount++;
      }
    }

    // At least 80% should succeed
    expect(successCount).toBeGreaterThanOrEqual(Math.ceil(concurrency * 0.8));
    expect(totalDuration).toBeLessThan(60000);
  });

  test('SA-PERF-006: Response times are consistent (low variance)', async ({ request }) => {
    const iterations = 5;
    const durations: number[] = [];

    for (let i = 0; i < iterations; i++) {
      const start = Date.now();
      const response = await request.get('/');
      durations.push(Date.now() - start);
      expect(response.status()).toBe(200);
    }

    const avg = durations.reduce((a, b) => a + b, 0) / durations.length;
    const maxDeviation = Math.max(...durations.map((d) => Math.abs(d - avg)));

    // Max deviation should be less than 3x average (no wild outliers)
    expect(maxDeviation).toBeLessThan(avg * 3);
  });

  test('SA-PERF-007: API metadata endpoints respond under 1s', async ({ request }) => {
    const endpoints = [
      '/api/orchestration/config',
      '/api/sub-agents',
      '/api/metrics',
      '/api/concurrency',
      '/api/circuit-breaker',
    ];

    for (const endpoint of endpoints) {
      const start = Date.now();
      const response = await request.get(endpoint);
      const duration = Date.now() - start;

      expect(response.status(), `${endpoint} should respond`).toBe(200);
      expect(duration, `${endpoint} should be under 1s`).toBeLessThan(1000);
    }
  });

  test('SA-PERF-008: Dashboard loads under 5s', async ({ request }) => {
    const start = Date.now();
    const response = await request.get('/dashboard/');
    const duration = Date.now() - start;

    expect(response.status()).toBe(200);
    expect(duration).toBeLessThan(5000);
  });

  test('SA-PERF-009: Throughput test - 20 requests in 10s window', async ({ request }) => {
    const windowMs = 10000;
    const targetRequests = 20;
    const start = Date.now();
    let completed = 0;

    while (Date.now() - start < windowMs && completed < targetRequests) {
      const response = await request.get('/');
      if (response.status() === 200) completed++;
    }

    const elapsed = Date.now() - start;
    const rps = completed / (elapsed / 1000);

    // Should sustain at least 2 RPS for lightweight GET
    expect(rps).toBeGreaterThan(2);
    expect(completed).toBe(targetRequests);
  });
});
