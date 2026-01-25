const fs = require('fs');
const path = require('path');
const { pathToFileURL } = require('url');

const { test, expect } = require('@playwright/test');
const { _electron: electron } = require('playwright');

function getElectronExecutablePath() {
  try {
    // The 'electron' package exports the expected executable path.
    return require('electron');
  } catch (_err) {
    return null;
  }
}

function ensureElectronBinaryOrSkip() {
  const electronPath = getElectronExecutablePath();
  if (!electronPath || !fs.existsSync(electronPath)) {
    test.skip(
      true,
      `Electron binary not available at '${electronPath}'. Run 'npm install' (with network access) to download Electron before running E2E.`
    );
  }
}

function buildElectronArgs() {
  // We launch the local Electron main process directly.
  // In this repo, electron/main.js lives under electron/.
  return [path.join(__dirname, '..', '..', 'electron', 'main.js')];
}

function getMockDashboardUrl() {
  const filePath = path.join(__dirname, '..', '..', 'electron', 'dashboard-mock.html');
  return pathToFileURL(filePath).toString();
}

test.describe('Electron app smoke', () => {
  test('launches and shows the status window with preload API available', async () => {
    ensureElectronBinaryOrSkip();
    const electronApp = await electron.launch({
      args: buildElectronArgs(),
      env: {
        ...process.env,
        // Point the dashboard loader at a local fixture so the test stays hermetic.
        GRAFANA_URL: getMockDashboardUrl(),
        // Keep E2E runs hermetic-ish: avoid sending real notifications.
        FIREHOSE_DRY_RUN: process.env.FIREHOSE_DRY_RUN || '1',
        // Tell the main orchestrator not to start Docker/Python in E2E.
        PLAYWRIGHT_E2E: '1'
      }
    });

    try {
      const page = await electronApp.firstWindow();

      // Ensure the window is visible.
      await page.waitForLoadState('domcontentloaded');

      // The first UI is the local status.html page.
      await expect(page).toHaveTitle(/Bluesky Notifications Dashboard/i);

      // Preload bridge should exist.
      const hasElectronApi = await page.evaluate(() => Boolean(window.electron));
      expect(hasElectronApi).toBe(true);

      // The status UI renders a progress bar.
      await expect(page.locator('#progress')).toBeVisible();

      // Basic IPC flow: invoke reload (should not throw).
      // In E2E we point the dashboard loader at a local fixture (see GRAFANA_URL above).
      await page.evaluate(() => {
        window.electron.send('app:reload');
      });

      // Wait for the app to transition from status.html to the dashboard fixture.
      await expect(page).toHaveTitle(/mock dashboard/i);
      await expect(page.locator('#dashboard-root')).toBeVisible();
      const dashboardMarker = await page.evaluate(() => Boolean(window.__DANTE_E2E_DASHBOARD__));
      expect(dashboardMarker).toBe(true);

      // NOTE: We intentionally do NOT wait for Grafana/Docker readiness.
      // Those are validated by manual runs or a future nightly environment.
    } finally {
      // Close the app to avoid leaving Electron running.
      await electronApp.close();
    }
  });

  test('handles app:quit IPC without crashing the test runner', async () => {
    ensureElectronBinaryOrSkip();
    const electronApp = await electron.launch({
      args: buildElectronArgs(),
      env: {
        ...process.env,
        FIREHOSE_DRY_RUN: process.env.FIREHOSE_DRY_RUN || '1',
        PLAYWRIGHT_E2E: '1'
      }
    });

    try {
      const page = await electronApp.firstWindow();
      await page.waitForLoadState('domcontentloaded');

      // Send quit, then wait for Electron to exit.
      await page.evaluate(() => {
        window.electron.send('app:quit');
      });
    } finally {
      await electronApp.close();
    }
  });
});
