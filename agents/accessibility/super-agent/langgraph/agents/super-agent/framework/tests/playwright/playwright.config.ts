import { defineConfig } from '@playwright/test';

const BASE_URL = process.env.SUPER_AGENT_URL || 'http://localhost:5001';

export default defineConfig({
  testDir: '.',
  testMatch: '**/*.spec.ts',
  fullyParallel: false,
  forbidOnly: !!process.env.CI,
  retries: process.env.CI ? 1 : 0,
  workers: 1,
  reporter: [
    ['html', { outputFolder: 'playwright-report', open: 'never' }],
    ['json', { outputFile: 'results/results.json' }],
    ['list'],
  ],
  use: {
    baseURL: BASE_URL,
    trace: 'on-first-retry',
    screenshot: 'only-on-failure',
    extraHTTPHeaders: {
      'Content-Type': 'application/json',
    },
  },
  outputDir: 'results/artifacts',
  projects: [
    {
      name: 'api',
      testMatch: [
        'smoke.spec.ts',
        'orchestration.spec.ts',
        'error-handling.spec.ts',
        'performance.spec.ts',
      ],
      use: {},
    },
    {
      name: 'ui',
      testMatch: ['dashboard.spec.ts'],
      use: {
        browserName: 'chromium',
        viewport: { width: 1440, height: 900 },
      },
    },
  ],
});
