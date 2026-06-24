import { test, expect } from '@playwright/test';

const SUB_AGENT_PORTS = [5002, 5003, 5004];

test.describe('Smoke Tests - Super Agent Verification', () => {
  test('SA-SMOKE-001: Super-agent is online', async ({ request }) => {
    const response = await request.get('/');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.status).toBe('online');
    expect(body.agent).toBeTruthy();
    expect(body.version).toBeTruthy();
    expect(body.endpoints).toBeTruthy();
  });

  test('SA-SMOKE-002: Agent card is valid', async ({ request }) => {
    const response = await request.get('/.well-known/agent-card.json');
    expect(response.status()).toBe(200);

    const card = await response.json();
    expect(card.name).toBeTruthy();
    expect(card.description).toBeTruthy();
    expect(card.url).toBeTruthy();
    expect(card.capabilities).toBeTruthy();
  });

  test('SA-SMOKE-003: Liveness probe responds', async ({ request }) => {
    const response = await request.get('/health/live');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.status).toBe('alive');
    expect(body.timestamp).toBeTruthy();
  });

  test('SA-SMOKE-004: Readiness probe responds', async ({ request }) => {
    const response = await request.get('/health/ready');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.status).toBe('ready');
    expect(body.checks).toBeInstanceOf(Array);
    expect(body.checks.length).toBeGreaterThan(0);
  });

  test('SA-SMOKE-005: Orchestration config is accessible', async ({ request }) => {
    const response = await request.get('/api/orchestration/config');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.status).toBe('success');
    expect(body.sub_agents).toBeTruthy();
  });

  test('SA-SMOKE-006: Sub-agents health endpoint responds', async ({ request }) => {
    const response = await request.get('/api/sub-agents/health');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.status).toBe('success');
    expect(body.agents).toBeTruthy();
    expect(body.summary).toBeTruthy();
    expect(body.summary.total).toBeGreaterThanOrEqual(3);
  });

  test('SA-SMOKE-007: Metrics endpoint is accessible', async ({ request }) => {
    const response = await request.get('/api/metrics');
    expect(response.status()).toBe(200);
  });

  test('SA-SMOKE-008: Sub-agents list matches schema', async ({ request }) => {
    const response = await request.get('/api/sub-agents');
    expect(response.status()).toBe(200);

    const body = await response.json();
    expect(body.sub_agents || body.agents).toBeTruthy();

    const agents = body.sub_agents || body.agents;
    const agentNames = agents.map((a: any) => a.name || a.id);
    expect(agentNames.length).toBeGreaterThanOrEqual(3);
  });

  test('SA-SMOKE-009: Individual sub-agent ports reachable', async ({ request }) => {
    for (const port of SUB_AGENT_PORTS) {
      const response = await request.get(`http://localhost:${port}/health`, {
        timeout: 5000,
      });
      expect(response.status(), `Sub-agent on port ${port} should be healthy`).toBe(200);
    }
  });

  test('SA-SMOKE-010: Individual sub-agent cards valid', async ({ request }) => {
    for (const port of SUB_AGENT_PORTS) {
      const response = await request.get(
        `http://localhost:${port}/.well-known/agent-card.json`,
        { timeout: 5000 }
      );
      expect(response.status(), `Agent card on port ${port}`).toBe(200);

      const card = await response.json();
      expect(card.name).toBeTruthy();
    }
  });
});
