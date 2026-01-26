'use strict';

function createMainWindow({
  BrowserWindow,
  Menu,
  Tray,
  dialog,
  shell,
  app,
  fs,
  path,
  platform,
  baseDir,
  statusPagePath,
  grafanaUrl,
  getIsShuttingDown,
  setIsShuttingDown,
  stopServices,
  restartServices,
  log = console
} = {}) {
  if (!BrowserWindow || !path) {
    throw new Error('createMainWindow: BrowserWindow and path are required');
  }

  const safeBaseDir = baseDir || __dirname;
  const safePlatform = platform || process.platform;
  const safeGetIsShuttingDown = typeof getIsShuttingDown === 'function' ? getIsShuttingDown : () => false;
  const safeSetIsShuttingDown = typeof setIsShuttingDown === 'function' ? setIsShuttingDown : () => {};

  const iconPath = path.join(
    safeBaseDir,
    'assets',
    'icons',
    safePlatform === 'win32' ? 'win/icon.png' : 'mac/icon.png'
  );

  const mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(safeBaseDir, 'preload.js')
    },
    icon: iconPath,
    show: false
  });

  // Load the status page while waiting for services to start
  if (statusPagePath) {
    mainWindow.loadFile(statusPagePath);
  }

  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
  });

  const DASHBOARD_MAX_RETRIES = 3;
  const DASHBOARD_RETRY_DELAY_MS = 2000;
  const DASHBOARD_INITIAL_DELAY_MS = 1000;
  let dashboardRetryCount = 0;
  let dashboardRetryTimer = null;
  let dashboardInitialTimer = null;
  let dashboardLoadInFlight = false;

  function clearDashboardTimers() {
    if (dashboardRetryTimer) {
      clearTimeout(dashboardRetryTimer);
      dashboardRetryTimer = null;
    }
    if (dashboardInitialTimer) {
      clearTimeout(dashboardInitialTimer);
      dashboardInitialTimer = null;
    }
  }

  function resetDashboardRetryState() {
    clearDashboardTimers();
    dashboardRetryCount = 0;
    dashboardLoadInFlight = false;
  }

  function clearLoadInFlight() {
    dashboardLoadInFlight = false;
  }

  function attemptLoadDashboard({ isRetry } = {}) {
    if (!mainWindow || mainWindow.isDestroyed()) {
      clearLoadInFlight();
      return;
    }
    if (!grafanaUrl) return;

    if (dashboardLoadInFlight && !isRetry) {
      return;
    }
    dashboardLoadInFlight = true;

    const wc = mainWindow.webContents;
    if (!wc) {
      clearLoadInFlight();
      return;
    }

    let settled = false;

    const onFail = (_event, errorCode, errorDescription) => {
      if (settled) return;
      settled = true;
      wc.removeListener('did-finish-load', onSuccess);
      clearLoadInFlight();

      if (dashboardRetryCount >= DASHBOARD_MAX_RETRIES) {
        log?.warn?.(
          `Failed to load Grafana dashboard after ${DASHBOARD_MAX_RETRIES} retries (last error: ${errorCode} ${errorDescription})`
        );
        return;
      }

      dashboardRetryCount += 1;

      if (!dashboardRetryTimer) {
        log?.log?.(
          `Failed to load Grafana dashboard (attempt ${dashboardRetryCount}/${DASHBOARD_MAX_RETRIES}), retrying...`
        );
        dashboardRetryTimer = setTimeout(() => {
          dashboardRetryTimer = null;
          attemptLoadDashboard({ isRetry: true });
        }, DASHBOARD_RETRY_DELAY_MS);
      }
    };

    const onSuccess = () => {
      if (settled) return;
      settled = true;
      wc.removeListener('did-fail-load', onFail);
      resetDashboardRetryState();
      clearLoadInFlight();
      log?.log?.('Grafana dashboard loaded successfully');
    };

    wc.once('did-finish-load', onSuccess);
    wc.once('did-fail-load', onFail);

    Promise.resolve(mainWindow.loadURL(grafanaUrl)).catch((err) => {
      onFail(null, -1, err?.message || String(err));
    });
  }

  function loadDashboard() {
    if (!mainWindow) return;
    if (!grafanaUrl) return;

    // Cancel any pending retries from a prior load request.
    clearDashboardTimers();

    log?.log?.('Loading Grafana dashboard URL...');

    // Reset state for a fresh load attempt.
    resetDashboardRetryState();
    dashboardInitialTimer = setTimeout(() => {
      dashboardInitialTimer = null;
      attemptLoadDashboard({ isRetry: false });
    }, DASHBOARD_INITIAL_DELAY_MS);
  }

  mainWindow.on('close', (event) => {
    if (safeGetIsShuttingDown()) return;

    const canShowDialog = dialog && typeof dialog.showMessageBox === 'function';
    if (!canShowDialog) {
      // If we cannot show a dialog, never preventDefault and never hang.
      safeSetIsShuttingDown(true);
      (async () => {
        try {
          await Promise.resolve(stopServices?.());
        } catch (err) {
          log?.error?.('Error stopping services on close:', err);
        }
        app?.quit?.();
      })();
      return;
    }

    event.preventDefault();

    dialog
      .showMessageBox({
        type: 'question',
        buttons: ['Yes', 'No', 'Minimize to Tray'],
        defaultId: 2,
        title: 'Confirm',
        message: 'Do you want to quit?',
        detail: 'This will also stop the backend services.'
      })
      .then(async (result) => {
        const response = result?.response;

        if (response === 0) {
          safeSetIsShuttingDown(true);
          try {
            await Promise.resolve(stopServices?.());
          } catch (err) {
            log?.error?.('Error stopping services on close confirmation:', err);
          }
          app?.quit?.();
          return;
        }

        if (response === 2) {
          mainWindow.hide();
          return;
        }

        // Treat undefined/missing response and any other response as cancel/no-op.
      })
      .catch((err) => {
        log?.error?.('Close confirmation dialog failed:', err);
      });
  });

  // Application menu
  const menuTemplate = [
    {
      label: 'File',
      submenu: [
        { label: 'Reload Dashboard', click: () => loadDashboard() },
        { type: 'separator' },
        { label: 'Restart Services', click: () => restartServices?.() },
        { type: 'separator' },
        {
          label: 'Exit',
          click: () => {
            safeSetIsShuttingDown(true);
            Promise.resolve(stopServices?.()).then(() => {
              app?.quit?.();
            });
          }
        }
      ]
    },
    {
      label: 'View',
      submenu: [
        { role: 'reload' },
        { role: 'forceReload' },
        { role: 'toggleDevTools' },
        { type: 'separator' },
        { role: 'resetZoom' },
        { role: 'zoomIn' },
        { role: 'zoomOut' },
        { type: 'separator' },
        { role: 'togglefullscreen' }
      ]
    },
    {
      label: 'Help',
      submenu: [
        {
          label: 'Documentation',
          click: () => shell?.openExternal?.('https://github.com/dre8597/bluesky-notifications/wiki')
        },
        {
          label: 'Report Issue',
          click: () => shell?.openExternal?.('https://github.com/dre8597/bluesky-notifications/issues')
        },
        { type: 'separator' },
        {
          label: 'About',
          click: () => {
            dialog?.showMessageBox?.({
              title: 'About Bluesky Notifications Dashboard',
              message: 'Bluesky Notifications Dashboard',
              detail: `Version ${app?.getVersion?.()}\n\nA monitoring dashboard for Bluesky notifications service.`,
              buttons: ['OK'],
              icon: iconPath
            });
          }
        }
      ]
    }
  ];

  try {
    const menu = Menu?.buildFromTemplate?.(menuTemplate);
    if (menu) Menu?.setApplicationMenu?.(menu);
  } catch (err) {
    log?.error?.('Error creating application menu:', err);
  }

  // Tray
  let tray;
  try {
    const trayIconPath = path.join(
      safeBaseDir,
      'assets',
      'icons',
      safePlatform === 'win32' ? 'win/icon.ico' : 'mac/icon.png'
    );

    if (fs?.existsSync?.(trayIconPath)) {
      tray = new Tray(trayIconPath);
      tray.setToolTip('Bluesky Notifications Dashboard');

      const contextMenu = Menu?.buildFromTemplate?.([
        { label: 'Show Dashboard', click: () => mainWindow.show() },
        { label: 'Restart Services', click: () => restartServices?.() },
        { type: 'separator' },
        {
          label: 'Quit',
          click: () => {
            safeSetIsShuttingDown(true);
            Promise.resolve(stopServices?.()).then(() => {
              app?.quit?.();
            });
          }
        }
      ]);

      if (contextMenu) tray.setContextMenu(contextMenu);
      tray.on('click', () => mainWindow.show());
    } else {
      log?.warn?.('Tray icon not found at:', trayIconPath);
    }
  } catch (err) {
    log?.error?.('Error creating tray:', err);
  }

  return {
    mainWindow,
    tray,
    loadDashboard
  };
}

module.exports = {
  createMainWindow
};
