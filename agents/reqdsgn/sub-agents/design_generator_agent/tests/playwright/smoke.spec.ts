import { test, expect } from '@playwright/test';

test.describe('Smoke Tests - Sub-Agent Verification', () => {
  test('SUB-SMOKE-001: Health endpoint is healthy', async ({ request }) => {
    const response = await request.get('/health');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.status).toBe('healthy');
    expect(body.version).toBeTruthy();
    expect(body.timestamp).toBeTruthy();
  });

  test('SUB-SMOKE-002: Health includes component details', async ({ request }) => {
    const response = await request.get('/health');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.components).toBeInstanceOf(Array);
    expect(body.uptime_seconds).toBeGreaterThan(0);
  });

  test('SUB-SMOKE-003: Agent card is valid', async ({ request }) => {
    const response = await request.get('/.well-known/agent-card.json');
    expect(response.status()).toBe(200);

    const card = await response.json();
    expect(card.name).toBeTruthy();
    expect(card.description).toBeTruthy();
    expect(card.version).toBeTruthy();
    expect(card.capabilities).toBeTruthy();
  });

  test('SUB-SMOKE-004: Liveness probe responds', async ({ request }) => {
    const response = await request.get('/livez');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.status).toBe('live');
  });

  test('SUB-SMOKE-005: Readiness probe responds', async ({ request }) => {
    const response = await request.get('/readyz');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.status).toBe('ready');
  });

  test('SUB-SMOKE-006: Status endpoint returns agent info', async ({ request }) => {
    const response = await request.get('/status');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.agent_id).toBeTruthy();
    expect(body.name).toBeTruthy();
    expect(body.ready).toBe(true);
  });

  test('SUB-SMOKE-007: RPC health.check method works', async ({ request }) => {
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'health.check',
        params: {},
        id: 'smoke-rpc-1',
      },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.jsonrpc).toBe('2.0');
    expect(body.id).toBe('smoke-rpc-1');
    expect(body.result).toBeTruthy();
    expect(body.result.status).toBe('ok');
  });

  test('SUB-SMOKE-008: RPC a2a.describe returns agent card', async ({ request }) => {
    const response = await request.post('/rpc', {
      data: {
        jsonrpc: '2.0',
        method: 'a2a.describe',
        params: {},
        id: 'smoke-rpc-2',
      },
    });
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.jsonrpc).toBe('2.0');
    expect(body.result).toBeTruthy();
    expect(body.result.name).toBeTruthy();
    expect(body.result.capabilities).toBeTruthy();
  });
});
