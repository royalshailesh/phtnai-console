import { defineConfig } from '@playwright/test';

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
    extraHTTPHeaders: {
      'Content-Type': 'application/json',
    },
  },
  outputDir: 'results/artifacts',
  projects: [
    {
      name: 'data-fetcher',
      use: { baseURL: process.env.DATA_FETCHER_URL || 'http://localhost:5002' },
    },
    {
      name: 'data-validator',
      use: { baseURL: process.env.DATA_VALIDATOR_URL || 'http://localhost:5003' },
    },
    {
      name: 'data-processor',
      use: { baseURL: process.env.DATA_PROCESSOR_URL || 'http://localhost:5004' },
    },
  ],
});
