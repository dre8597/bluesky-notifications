'use strict';

/**
 * Create IPC handler functions.
 *
 * This module is intentionally free of direct `ipcMain` usage.
 * The caller (electron main bootstrap) registers these handlers.
 */
function createIpcHandlers({
  app,
  shell,
  getMainWindow,
  loadDashboard,
  restartServices,
  stopServices,
  setIsShuttingDown,
  log = console
} = {}) {
  if (!app) throw new Error('createIpcHandlers: app is required');

  const safeGetMainWindow = typeof getMainWindow === 'function' ? getMainWindow : () => null;
  const safeSetIsShuttingDown = typeof setIsShuttingDown === 'function' ? setIsShuttingDown : () => {};

  return {
    'open-external': async (_event, url) => {
      try {
        if (typeof url !== 'string' || url.length === 0) return;
        // Very light validation: only allow http(s).
        if (!/^https?:\/\//i.test(url)) return;
        await shell?.openExternal?.(url);
      } catch (err) {
        log?.error?.('open-external handler failed:', err);
      }
    },

    'app:reload': async () => {
      try {
        // Prefer reloading Grafana, but fall back to a hard reload.
        if (typeof loadDashboard === 'function') {
          await loadDashboard();
          return;
        }
        const win = safeGetMainWindow();
        const reload = win?.reload;
        if (typeof reload === 'function') {
          await Promise.resolve(reload.call(win));
        }
      } catch (err) {
        log?.error?.('app:reload handler failed:', err);
      }
    },

    'app:restart': async () => {
      try {
        if (typeof restartServices === 'function') {
          await restartServices();
        }
      } catch (err) {
        log?.error?.('app:restart handler failed:', err);
      }
    },

    'app:quit': async () => {
      try {
        safeSetIsShuttingDown(true);
        if (typeof stopServices === 'function') {
          await stopServices();
        }
      } catch (err) {
        log?.error?.('app:quit stopServices failed:', err);
      } finally {
        try {
          app.quit();
        } catch (err) {
          log?.error?.('app:quit app.quit failed:', err);
        }
      }
    }
  };
}

module.exports = {
  createIpcHandlers
};
