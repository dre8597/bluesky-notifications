// @ts-check

/**
 * Playwright configuration for Electron E2E smoke tests.
 *
 * These tests are intentionally minimal and should be run manually or nightly.
 * They are not intended to be a hard PR gate initially.
 */
const { defineConfig } = require('@playwright/test');

module.exports = defineConfig({
  testDir: 'tests/e2e',
  timeout: 60_000,
  expect: {
    timeout: 15_000
  },
  fullyParallel: false,
  workers: 1,
  retries: process.env.CI ? 1 : 0,
  reporter: [
    ['list'],
    ['html', { outputFolder: 'playwright-report', open: 'never' }]
  ],
  outputDir: 'test-results',
  use: {
    trace: 'on-first-retry'
  }
});
