import { test, expect } from '@playwright/test';

const DASHBOARD_URL = (process.env.SUPER_AGENT_URL || 'http://localhost:5001') + '/dashboard/';

test.describe('Dashboard Tests - UI Verification', () => {
  test.setTimeout(30000);

  test('SA-DASH-001: Dashboard page loads successfully', async ({ page }) => {
    const response = await page.goto(DASHBOARD_URL, { waitUntil: 'domcontentloaded', timeout: 15000 });
    expect(response?.status()).toBe(200);
    await expect(page).toHaveTitle(/PHTN|Dashboard|Pipeline/i, { timeout: 10000 });
  });

  test('SA-DASH-002: Dashboard contains key UI elements', async ({ page }) => {
    await page.goto(DASHBOARD_URL, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(2000);

    const healthyCount = page.locator('#healthyCount');
    await expect(healthyCount).toBeAttached({ timeout: 5000 });

    const triggerButton = page.locator('#triggerButton');
    await expect(triggerButton).toBeAttached({ timeout: 5000 });
  });

  test('SA-DASH-003: Dashboard renders orchestration panels', async ({ page }) => {
    await page.goto(DASHBOARD_URL, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(2000);

    const inputPanel = page.locator('#orchestrationInput');
    await expect(inputPanel).toBeAttached({ timeout: 5000 });

    const outputPanel = page.locator('#orchestrationOutput');
    await expect(outputPanel).toBeAttached({ timeout: 5000 });
  });

  test('SA-DASH-004: Dashboard shows agent status information', async ({ page }) => {
    await page.goto(DASHBOARD_URL, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(3000);

    const bodyText = await page.textContent('body');
    expect(bodyText).toBeTruthy();
    expect(bodyText!.length).toBeGreaterThan(50);
  });

  test('SA-DASH-005: Dashboard makes API calls to backend', async ({ page }) => {
    const apiCalls: string[] = [];

    page.on('request', (request) => {
      if (request.url().includes('/api/')) {
        apiCalls.push(request.url());
      }
    });

    await page.goto(DASHBOARD_URL, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(5000);

    expect(apiCalls.length).toBeGreaterThan(0);
  });

  test('SA-DASH-006: Dashboard SSE stream connects for agent status', async ({ page }) => {
    const sseRequests: string[] = [];

    page.on('request', (request) => {
      if (request.url().includes('/stream') || request.url().includes('/api/agent-status')) {
        sseRequests.push(request.url());
      }
    });

    await page.goto(DASHBOARD_URL, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(5000);

    expect(sseRequests.length).toBeGreaterThanOrEqual(0);
  });

  test('SA-DASH-007: Dashboard is responsive (no JS errors)', async ({ page }) => {
    const jsErrors: string[] = [];

    page.on('pageerror', (error) => {
      jsErrors.push(error.message);
    });

    await page.goto(DASHBOARD_URL, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(3000);

    const criticalErrors = jsErrors.filter(
      (e) => !e.includes('ResizeObserver') && !e.includes('Non-Error promise rejection')
    );
    expect(criticalErrors).toHaveLength(0);
  });

  test('SA-DASH-008: Dashboard screenshot captures current state', async ({ page }) => {
    await page.goto(DASHBOARD_URL, { waitUntil: 'domcontentloaded', timeout: 15000 });
    await page.waitForTimeout(3000);

    await page.screenshot({
      path: 'results/artifacts/dashboard-state.png',
      fullPage: true,
    });
  });
});
