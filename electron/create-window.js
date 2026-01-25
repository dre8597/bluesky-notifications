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

  function loadDashboard() {
    if (!mainWindow) return;
    if (!grafanaUrl) return;

    log?.log?.('Loading Grafana dashboard URL...');

    setTimeout(() => {
      mainWindow.loadURL(grafanaUrl);

      mainWindow.webContents.on('did-fail-load', () => {
        log?.log?.('Failed to load Grafana dashboard, retrying...');
        setTimeout(() => {
          mainWindow.loadURL(grafanaUrl);
        }, 2000);
      });
    }, 1000);
  }

  mainWindow.on('close', (event) => {
    if (!safeGetIsShuttingDown()) {
      event.preventDefault();
      dialog
        ?.showMessageBox?.({
          type: 'question',
          buttons: ['Yes', 'No', 'Minimize to Tray'],
          defaultId: 2,
          title: 'Confirm',
          message: 'Do you want to quit?',
          detail: 'This will also stop the backend services.'
        })
        .then((result) => {
          if (result.response === 0) {
            safeSetIsShuttingDown(true);
            Promise.resolve(stopServices?.()).then(() => {
              app?.quit?.();
            });
          } else if (result.response === 2) {
            mainWindow.hide();
          }
        });
    }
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
