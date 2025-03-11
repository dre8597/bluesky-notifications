const { app, BrowserWindow, ipcMain, dialog, Menu, Tray, shell } = require('electron');
const path = require('path');
const fs = require('fs');
const { spawn, exec } = require('child_process');

// Add a safer way to check development mode
let isDev = false;
try {
  // First try to require electron-is-dev
  isDev = require('electron-is-dev');
} catch (err) {
  console.warn('electron-is-dev not found, falling back to checking process.env.NODE_ENV');
  // If electron-is-dev is not available, check NODE_ENV
  isDev = process.env.NODE_ENV === 'development';
  // If NODE_ENV is not set, check the command line arguments
  if (typeof isDev !== 'boolean') {
    isDev = process.argv.includes('--dev');
  }
}

const { PythonShell } = require('python-shell');

// Hold references to prevent garbage collection
let mainWindow;
let tray;
let pythonProcess;
let dockerProcess;
let isShuttingDown = false;

// Dashboard URLs
const GRAFANA_URL = 'http://localhost:3000';
const STATUS_PAGE_PATH = path.join(__dirname, 'status.html');

// Paths
const appPath = app.getAppPath();
const userDataPath = app.getPath('userData');

// Set up the environment for Python execution
function setupPythonEnvironment() {
  // Determine if we're in development or production
  const resourcePath = isDev ? appPath : process.resourcesPath;

  // Define possible Python paths (in order of preference)
  let pythonPaths = [
    // Virtual environment in app directory (development)
    path.join(appPath, '.venv', 'Scripts', 'python.exe'),
    // Virtual environment in resources (production)
    path.join(resourcePath, '.venv', 'Scripts', 'python.exe'),
    // System Python paths
    'python.exe',
    'python3.exe',
    // Add more potential paths as needed
  ];

  // Check if any of these paths exist
  let pythonPath = null;
  for (const potentialPath of pythonPaths) {
    // Skip validation for system paths (without directory parts)
    if (!path.dirname(potentialPath) || potentialPath === 'python.exe' || potentialPath === 'python3.exe') {
      pythonPath = potentialPath;
      console.log('Using system Python:', pythonPath);
      break;
    }
    
    if (fs.existsSync(potentialPath)) {
      pythonPath = potentialPath;
      console.log('Found Python at:', pythonPath);
      break;
    }
  }

  if (!pythonPath) {
    console.warn('No Python installation found, falling back to system Python');
    pythonPath = 'python';
  }

  // Get the app path where start.py is located
  const startScriptPath = path.join(appPath, 'start.py');
  
  return {
    pythonPath: pythonPath,
    appPath: appPath,
    startScriptPath: startScriptPath
  };
}

// Check if Docker is installed
async function checkDocker() {
  return new Promise((resolve) => {
    exec('docker --version', (error) => {
      if (error) {
        dialog.showMessageBox({
          type: 'error',
          title: 'Docker Not Found',
          message: 'Docker is required but not installed.',
          detail: 'Please install Docker Desktop from https://www.docker.com/products/docker-desktop',
          buttons: ['Open Docker Website', 'Close'],
          defaultId: 0,
          noLink: true
        }).then((result) => {
          if (result.response === 0) {
            shell.openExternal('https://www.docker.com/products/docker-desktop');
          }
        });
        resolve(false);
      } else {
        resolve(true);
      }
    });
  });
}

// Start Python backend and services
async function startBackend() {
  const env = setupPythonEnvironment();
  
  // Check if Python and start.py exist
  if (!fs.existsSync(env.startScriptPath)) {
    console.error('Start script not found at:', env.startScriptPath);
    dialog.showErrorBox(
      'Python Error', 
      `The start script was not found at: ${env.startScriptPath}\n\nPlease make sure the application is installed correctly.`
    );
    return;
  }
  
  // Check if we can run Python
  try {
    const checkPython = await new Promise((resolve, reject) => {
      const checkProcess = spawn(env.pythonPath, ['--version']);
      
      checkProcess.on('close', (code) => {
        if (code === 0) {
          resolve(true);
        } else {
          reject(new Error(`Python check failed with exit code ${code}`));
        }
      });
      
      checkProcess.on('error', (err) => {
        reject(err);
      });
      
      // Set a timeout in case the process hangs
      setTimeout(() => {
        reject(new Error('Python check timed out'));
      }, 5000);
    });
    
    console.log('Python check successful');
  } catch (err) {
    console.error('Python check failed:', err);
    dialog.showErrorBox(
      'Python Error', 
      `Could not run Python: ${err.message}\n\nPlease make sure Python is installed and in your PATH.`
    );
    return;
  }
  
  // Check if Docker is installed
  const dockerInstalled = await checkDocker();
  if (!dockerInstalled) {
    return;
  }
  
  // Start Docker services
  if (process.platform === 'win32') {
    dockerProcess = spawn('cmd.exe', ['/c', 'docker-compose up -d'], {
      cwd: env.appPath,
      detached: false,
      stdio: 'pipe'
    });
  } else {
    dockerProcess = spawn('docker-compose', ['up', '-d'], {
      cwd: env.appPath,
      detached: false,
      stdio: 'pipe'
    });
  }
  
  dockerProcess.on('error', (err) => {
    console.error('Failed to start Docker services:', err);
    dialog.showErrorBox('Docker Error', 'Failed to start Docker services: ' + err.message);
  });
  
  // Wait for Docker to start
  await new Promise(resolve => setTimeout(resolve, 5000));
  
  // Start Python services
  const pyOptions = {
    mode: 'text',
    pythonPath: env.pythonPath,
    scriptPath: env.appPath,
    args: ['--electron-mode']
  };
  
  try {
    console.log('Starting Python with options:', JSON.stringify(pyOptions));
    pythonProcess = new PythonShell('start.py', pyOptions);
    
    pythonProcess.on('message', function (message) {
      console.log('Python message:', message);
      if (message.includes('Grafana dashboard is ready')) {
        console.log('Dashboard is ready, loading it now...');
        loadDashboard();
      }
    });
    
    // Also listen for stdout for more reliable communication
    pythonProcess.on('stdout', function(message) {
      console.log('Python stdout:', message);
      if (message.includes('Grafana dashboard is ready')) {
        console.log('Dashboard is ready, loading it now...');
        loadDashboard();
      }
    });
    
    pythonProcess.on('error', function (err) {
      console.error('Python Error:', err);
      dialog.showErrorBox('Python Error', 'Failed to start Python services: ' + err.message);
    });
    
    pythonProcess.on('close', function () {
      console.log('Python process closed');
      if (!isShuttingDown) {
        dialog.showMessageBox({
          type: 'warning',
          title: 'Service Stopped',
          message: 'The backend service has unexpectedly stopped.',
          buttons: ['Restart', 'Close'],
          defaultId: 0
        }).then((result) => {
          if (result.response === 0) {
            startBackend();
          }
        });
      }
    });
  } catch (err) {
    console.error('Failed to start Python process:', err);
    dialog.showErrorBox('Python Error', 'Failed to start Python process: ' + err.message);
  }
}

// Create the main application window
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1200,
    height: 800,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      preload: path.join(__dirname, 'preload.js')
    },
    icon: path.join(__dirname, 'assets', 'icons', 
      process.platform === 'win32' ? 'win/icon.png' : 'mac/icon.png'),
    show: false
  });
  
  // Load the status page while waiting for services to start
  mainWindow.loadFile(STATUS_PAGE_PATH);
  
  // Show window when ready
  mainWindow.once('ready-to-show', () => {
    mainWindow.show();
  });
  
  // Handle window close
  mainWindow.on('close', (event) => {
    if (!isShuttingDown) {
      event.preventDefault();
      dialog.showMessageBox({
        type: 'question',
        buttons: ['Yes', 'No', 'Minimize to Tray'],
        defaultId: 2,
        title: 'Confirm',
        message: 'Do you want to quit?',
        detail: 'This will also stop the backend services.'
      }).then((result) => {
        if (result.response === 0) {
          isShuttingDown = true;
          stopServices().then(() => {
            app.quit();
          });
        } else if (result.response === 2) {
          mainWindow.hide();
        }
      });
    }
  });
  
  // Create application menu
  const template = [
    {
      label: 'File',
      submenu: [
        {
          label: 'Reload Dashboard',
          click: () => loadDashboard()
        },
        { type: 'separator' },
        {
          label: 'Restart Services',
          click: () => restartServices()
        },
        { type: 'separator' },
        {
          label: 'Exit',
          click: () => {
            isShuttingDown = true;
            stopServices().then(() => {
              app.quit();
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
          click: () => shell.openExternal('https://github.com/yourusername/bluesky-notifications/wiki')
        },
        {
          label: 'Report Issue',
          click: () => shell.openExternal('https://github.com/yourusername/bluesky-notifications/issues')
        },
        { type: 'separator' },
        {
          label: 'About',
          click: () => {
            dialog.showMessageBox({
              title: 'About Bluesky Notifications Dashboard',
              message: 'Bluesky Notifications Dashboard',
              detail: `Version ${app.getVersion()}\n\nA monitoring dashboard for Bluesky notifications service.`,
              buttons: ['OK'],
              icon: path.join(__dirname, 'assets', 'icons', 
                process.platform === 'win32' ? 'win/icon.png' : 'mac/icon.png')
            });
          }
        }
      ]
    }
  ];
  
  const menu = Menu.buildFromTemplate(template);
  Menu.setApplicationMenu(menu);
  
  // Create tray icon
  createTray();
}

// Create the system tray icon and menu
function createTray() {
  try {
    const iconPath = path.join(__dirname, 'assets', 'icons', 
      process.platform === 'win32' ? 'win/icon.ico' : 'mac/icon.png');
    
    // Check if icon file exists
    if (!fs.existsSync(iconPath)) {
      console.warn('Tray icon not found at:', iconPath);
      return; // Skip tray creation if icon doesn't exist
    }
    
    tray = new Tray(iconPath);
    tray.setToolTip('Bluesky Notifications Dashboard');
    
    const contextMenu = Menu.buildFromTemplate([
      {
        label: 'Show Dashboard',
        click: () => {
          mainWindow.show();
        }
      },
      {
        label: 'Restart Services',
        click: () => restartServices()
      },
      { type: 'separator' },
      {
        label: 'Quit',
        click: () => {
          isShuttingDown = true;
          stopServices().then(() => {
            app.quit();
          });
        }
      }
    ]);
    
    tray.setContextMenu(contextMenu);
    
    tray.on('click', () => {
      mainWindow.show();
    });
  } catch (err) {
    console.error('Error creating tray:', err);
  }
}

// Load the Grafana dashboard
function loadDashboard() {
  if (mainWindow) {
    console.log('Loading Grafana dashboard URL...');
    
    // Add a small delay to ensure Grafana is fully loaded
    setTimeout(() => {
      mainWindow.loadURL(GRAFANA_URL);
      
      // Add a retry mechanism in case the first load attempt fails
      mainWindow.webContents.on('did-fail-load', () => {
        console.log('Failed to load Grafana dashboard, retrying...');
        setTimeout(() => {
          mainWindow.loadURL(GRAFANA_URL);
        }, 2000);
      });
    }, 1000);
  }
}

// Restart all services
async function restartServices() {
  await stopServices();
  startBackend();
}

// Stop all running services
async function stopServices() {
  return new Promise((resolve) => {
    console.log('Stopping all services...');
    
    // Stop Python process
    if (pythonProcess) {
      console.log('Stopping Python process...');
      try {
        pythonProcess.end();
      } catch (err) {
        console.error('Error stopping Python process:', err);
      }
      pythonProcess = null;
    }
    
    // Stop Docker services
    console.log('Stopping Docker services...');
    exec('docker-compose down', { cwd: app.getAppPath() }, (error) => {
      if (error) {
        console.error('Error stopping Docker services:', error);
      }
      
      console.log('All services stopped');
      resolve();
    });
  });
}

// App ready event
app.whenReady().then(() => {
  createWindow();
  startBackend();
  
  app.on('activate', function () {
    if (BrowserWindow.getAllWindows().length === 0) createWindow();
  });
});

// App will quit when all windows are closed (except on macOS)
app.on('window-all-closed', function () {
  if (process.platform !== 'darwin') {
    isShuttingDown = true;
    stopServices().then(() => {
      app.quit();
    });
  }
});

// Handle macOS dock click
app.on('activate', function () {
  if (BrowserWindow.getAllWindows().length === 0) createWindow();
});

// Clean shutdown
app.on('before-quit', async (event) => {
  if (!isShuttingDown) {
    event.preventDefault();
    isShuttingDown = true;
    await stopServices();
    app.quit();
  }
});

// IPC events for renderer process communication could be added here 