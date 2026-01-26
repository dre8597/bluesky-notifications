'use strict';

/**
 * Extracted Electron main-process lifecycle wiring.
 *
 * This module intentionally contains only orchestration glue and is DI-friendly
 * so it can be unit tested without launching Electron.
 */
function createMainOrchestrator({
  app,
  BrowserWindow,
  fs,
  path,
  platform,
  env,
  dirname,
  getIsShuttingDown,
  setIsShuttingDown,
  getProjectRoot,
  setProjectRoot,
  createWindow,
  registerIpcHandlers,
  startBackend,
  stopServices,
  log = console
} = {}) {
  if (!app) throw new Error('createMainOrchestrator: app is required');
  if (!BrowserWindow) throw new Error('createMainOrchestrator: BrowserWindow is required');
  if (!fs || !path) throw new Error('createMainOrchestrator: fs and path are required');
  if (typeof getProjectRoot !== 'function') {
    throw new Error('createMainOrchestrator: getProjectRoot must be a function');
  }
  if (typeof createWindow !== 'function') {
    throw new Error('createMainOrchestrator: createWindow must be a function');
  }
  if (typeof registerIpcHandlers !== 'function') {
    throw new Error('createMainOrchestrator: registerIpcHandlers must be a function');
  }
  if (typeof startBackend !== 'function') {
    throw new Error('createMainOrchestrator: startBackend must be a function');
  }
  if (typeof stopServices !== 'function') {
    throw new Error('createMainOrchestrator: stopServices must be a function');
  }

  const safePlatform = platform || process.platform;
  const safeDirname = dirname || __dirname;
  const safeEnv = env || process.env || {};
  const isE2E = Boolean(safeEnv.PLAYWRIGHT_E2E || safeEnv.E2E);
  const safeGetIsShuttingDown = typeof getIsShuttingDown === 'function' ? getIsShuttingDown : () => false;
  const safeSetIsShuttingDown = typeof setIsShuttingDown === 'function' ? setIsShuttingDown : () => {};
  const safeSetProjectRoot = typeof setProjectRoot === 'function' ? setProjectRoot : () => {};

  function logEnvironmentDebug() {
    // Keep legacy debug prints for troubleshooting, but DI-friendly.
    try {
      log?.log?.('=== ENVIRONMENT DEBUG ===');
      log?.log?.('Platform:', safePlatform);
      log?.log?.('Current working directory:', process.cwd());
      log?.log?.('__dirname:', safeDirname);
      log?.log?.('app.getAppPath():', app.getAppPath?.());
      log?.log?.("app.getPath('exe'):", app.getPath?.('exe'));
      log?.log?.("app.getPath('userData'):", app.getPath?.('userData'));
      log?.log?.('process.resourcesPath:', process.resourcesPath);
      log?.log?.('=== END ENVIRONMENT DEBUG ===');

      const resourcesDir = path.join(app.getAppPath?.() || '', 'resources');
      log?.log?.(`Checking for resources directory at: ${resourcesDir}`);

      if (fs.existsSync(resourcesDir)) {
        log?.log?.('Resources directory exists. Contents:');
        try {
          const files = fs.readdirSync(resourcesDir);
          files.forEach((file) => log?.log?.(`- ${file}`));
        } catch (err) {
          log?.error?.('Error reading resources directory:', err);
        }
      } else {
        log?.warn?.('Resources directory not found!');
      }
    } catch (err) {
      // Debug logging must never crash the app.
      log?.warn?.('Environment debug logging failed:', err);
    }
  }

  async function onReady() {
    logEnvironmentDebug();

    const root = getProjectRoot();
    safeSetProjectRoot(root);
    log?.log?.('Project root directory:', root);

    createWindow();

    // Register after window creation so reload handler can load dashboard.
    registerIpcHandlers();

    // In Playwright E2E mode, avoid starting external dependencies (Python/Docker/Grafana).
    if (!isE2E) {
      try {
        await startBackend();
      } catch (err) {
        log?.error?.('Backend startup failed:', err);
      }
    } else {
      log?.log?.('[E2E] Skipping backend startup (PLAYWRIGHT_E2E/E2E enabled)');
    }
  }

  function onWindowAllClosed() {
    // In E2E mode, keep shutdown fast and hermetic.
    if (isE2E) {
      safeSetIsShuttingDown(true);
      app.quit();
      return;
    }

    if (safePlatform !== 'darwin') {
      safeSetIsShuttingDown(true);
      // Return the promise so tests/callers can await completion.
      return Promise.resolve(stopServices())
        .catch(err => log?.error?.('Error stopping services:', err))
        .finally(() => app.quit());
    }

    return undefined;
  }

  async function onBeforeQuit(event) {
    // In E2E mode, do not stop services (none were started) and avoid Docker calls.
    if (isE2E) {
      if (!safeGetIsShuttingDown()) {
        event?.preventDefault?.();
        safeSetIsShuttingDown(true);
        app.quit();
      }
      return;
    }

    if (!safeGetIsShuttingDown()) {
      event?.preventDefault?.();
      safeSetIsShuttingDown(true);
      try {
        await stopServices();
      } catch (err) {
        log?.error?.('Error stopping services on before-quit:', err);
      } finally {
        try {
          app.quit();
        } catch (err) {
          log?.error?.('app.quit failed on before-quit:', err);
        }
      }
    }
  }

  function start() {
    app.whenReady().then(onReady);
    app.on('window-all-closed', onWindowAllClosed);

    // Single activate handler for macOS dock click.
    app.on('activate', function () {
      if (BrowserWindow.getAllWindows().length === 0) createWindow();
    });

    app.on('before-quit', onBeforeQuit);

    return {
      onReady,
      onWindowAllClosed,
      onBeforeQuit
    };
  }

  return {
    start,
    // Expose handlers for direct unit testing.
    onReady,
    onWindowAllClosed,
    onBeforeQuit,
    logEnvironmentDebug
  };
}

module.exports = {
  createMainOrchestrator
};
