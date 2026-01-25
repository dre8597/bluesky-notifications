const { app, BrowserWindow, ipcMain, dialog, Menu, Tray, shell } = require('electron');
const path = require('path');
const fs = require('fs');
const { spawn, exec } = require('child_process');
const { execSync } = require('child_process');
const os = require('os');

// Add a safer way to check development mode
let isDev = false;
try {
  // First try to require electron-is-dev
  isDev = require('electron-is-dev');
  console.log('Using electron-is-dev for development detection:', isDev);
} catch (err) {
  console.warn('electron-is-dev not found, falling back to checking process.env.NODE_ENV');
  
  // Check for the --dev argument in process.argv
  const hasDevFlag = process.argv.some(arg => arg === '--dev');
  if (hasDevFlag) {
    console.log('--dev flag detected in process.argv');
    isDev = true;
  } else {
    // Check NODE_ENV
    isDev = process.env.NODE_ENV === 'development';
    console.log(`Checking NODE_ENV: ${process.env.NODE_ENV}, isDev: ${isDev}`);
    
    // Additional check for electron path
    if (!isDev) {
      const execPath = process.execPath.toLowerCase();
      const isElectronDev = execPath.includes('electron') && !execPath.includes('.app');
      console.log(`Checking execPath: ${execPath}, isElectronDev: ${isElectronDev}`);
      isDev = isElectronDev;
    }
  }
}

console.log(`Final development mode determination: ${isDev}`);

const { PythonShell } = require('python-shell');

// Hold references to prevent garbage collection
let mainWindow;
let tray;
let pythonProcess;
let dockerProcess;
let isShuttingDown = false;
let detectedDockerPath = null; // Store the detected Docker path
let projectRoot = null; // Will be set when app is ready

// Dashboard URLs
const GRAFANA_URL = 'http://localhost:3000';
const STATUS_PAGE_PATH = path.join(__dirname, 'status.html');

// Get the actual project root directory
function getProjectRoot() {
  // Get the base app path
  const appPath = app.getAppPath();
  console.log('Initial app path:', appPath);
  
  if (isDev) {
    // In development mode, use the project root directly
    console.log('Development mode - Using project root:', appPath);
    return appPath;
  }
  
  // In production, determine the correct resources path based on platform
  let resourcesPath;
  if (process.platform === 'darwin') {
    // On macOS, handle production paths
    console.log('Production mode - Checking paths');
    
    // Check if we're in the app bundle
    if (appPath.includes('.app/Contents/Resources')) {
      // Already in Resources directory
      resourcesPath = appPath;
    } else {
      // If not in a bundle, use the app path + resources subdirectory
      resourcesPath = path.join(appPath, 'resources');
      
      // As a fallback, if that doesn't exist, try the app bundle path
      if (!fs.existsSync(resourcesPath)) {
        resourcesPath = path.join(app.getPath('exe'), '..', '..', 'Resources');
      }
    }
  } else {
    // For other platforms
    if (process.resourcesPath) {
      resourcesPath = process.resourcesPath;
    } else {
      // Fallback to resources subdirectory
      resourcesPath = path.join(appPath, 'resources');
    }
  }
  
  console.log('Final resources path:', resourcesPath);
  return resourcesPath;
}

// Set up the environment for Python execution
function setupPythonEnvironment() {
  if (!projectRoot) {
    projectRoot = getProjectRoot();
  }
  
  // Check for a .python-path file first
  const pythonPathFile = path.join(projectRoot, '.python-path');
  let pythonExecutable = 'python3'; // Default fallback
  console.log(`Initial Python executable value: ${pythonExecutable}`);
  console.log(`Project root: ${projectRoot}`);
  console.log(`Python path file: ${pythonPathFile}`);
  
  if (fs.existsSync(pythonPathFile)) {
    // Use the python path stored in the file
    pythonExecutable = fs.readFileSync(pythonPathFile, 'utf8').trim();
    console.log(`Using Python from .python-path file: ${pythonExecutable}`);
  } else {
    // Determine if we're in development or production
    if (isDev) {
      // In development, try to use the system Python
      if (process.platform === 'darwin') {
        // On Mac, always try python3 first
        try {
          // Check if python3 exists using execSync
          execSync('which python3', { stdio: 'pipe' });
          pythonExecutable = 'python3';
          console.log('Found python3 on macOS, using it as default');
        } catch (error) {
          console.log('python3 not found on macOS, falling back to python3');
          pythonExecutable = 'python3';
        }
      } else {
        pythonExecutable = process.platform === 'win32' ? 'python.exe' : 'python3';
      }
    } else {
      // In production, use the bundled Python (if available) or system Python
      const pythonBundlePath = path.join(process.resourcesPath, 'python3', 'python3');
      if (fs.existsSync(pythonBundlePath)) {
        pythonExecutable = pythonBundlePath;
      } else {
        // Fall back to system Python, but try python3 first on macOS
        if (process.platform === 'darwin') {
          try {
            execSync('which python3', { stdio: 'pipe' });
            pythonExecutable = 'python3';
          } catch (error) {
            pythonExecutable = 'python3';
          }
        } else {
          pythonExecutable = process.platform === 'win32' ? 'python.exe' : 'python3';
        }
      }
    }
  }
  
  console.log(`Using Python: ${pythonExecutable}`);
  
  // Get the app path where start.py is located
  let startScriptPath;
  
  if (isDev) {
    // In development mode, look for start.py in the resources subdirectory
    startScriptPath = path.join(app.getAppPath(), 'resources', 'start.py');
    console.log(`Looking for start.py in development mode at: ${startScriptPath}`);
  } else {
    // In production mode, look directly in the resources path
    startScriptPath = path.join(projectRoot, 'start.py');
    console.log(`Looking for start.py in production mode at: ${startScriptPath}`);
  }
  
  // If not found, try some fallback locations
  if (!fs.existsSync(startScriptPath)) {
    console.warn(`Start script not found at primary location: ${startScriptPath}, trying fallbacks...`);
    
    const fallbackPaths = [
      path.join(app.getAppPath(), 'start.py'),                    // Project root
      path.join(projectRoot, 'start.py'),                         // Resource root
      path.join(process.resourcesPath, 'start.py'),              // Electron resources
      path.join(process.resourcesPath, 'app', 'start.py'),       // Electron packaged app
      path.join(app.getAppPath(), '..', 'start.py')               // Parent dir
    ];
    
    for (const tryPath of fallbackPaths) {
      console.log(`Checking fallback path: ${tryPath}`);
      if (fs.existsSync(tryPath)) {
        console.log(`Found start.py at fallback location: ${tryPath}`);
        startScriptPath = tryPath;
        break;
      }
    }
  }
  
  console.log(`Final Start script path: ${startScriptPath}`);
  
  if (!fs.existsSync(startScriptPath)) {
    console.error(`Start script not found at: ${startScriptPath}`);
    
    // Log all possible locations we've checked
    const possiblePaths = [
      path.join(projectRoot, 'start.py'),
      path.join(projectRoot, 'resources', 'start.py'),
      path.join(app.getAppPath(), 'start.py'),
      path.join(app.getAppPath(), 'resources', 'start.py')
    ];
    
    console.error('Checked the following paths:');
    possiblePaths.forEach(p => console.error(`- ${p} (exists: ${fs.existsSync(p)})`));
    
    dialog.showErrorBox('Python Error', `Could not find start.py at: ${startScriptPath}`);
  }
  
  return {
    pythonPath: pythonExecutable,
    appPath: projectRoot,
    startScriptPath: startScriptPath
  };
}

// Check if Docker is installed
async function checkDocker() {
  console.log('Checking for Docker installation...');
  
  // First check Python
  try {
    const env = setupPythonEnvironment();
    
    const pythonPathFile = path.join(projectRoot, '..', '.python-path');
    let pythonToCheck = env.pythonPath;
    console.log(`Python path from setupPythonEnvironment: ${pythonToCheck}`);
    
    // If we have a .python-path file, use that for checking
    if (fs.existsSync(pythonPathFile)) {
      const fileContent = fs.readFileSync(pythonPathFile, 'utf8').trim();
      console.log(`Content of .python-path file: '${fileContent}'`);
      if (fileContent) {
        pythonToCheck = fileContent;
        console.log(`Using Python from .python-path file for check: ${pythonToCheck}`);
      } else {
        console.log('Python path file exists but is empty or invalid, using default Python path');
      }
    }
  
    // Check Python
    const checkPython = await new Promise((resolve, reject) => {
      console.log(`Checking Python with command: ${pythonToCheck} --version`);
      
      // Set a proper working directory for the spawn call
      const spawnOptions = {
        cwd: process.resourcesPath || process.cwd(),
        stdio: 'pipe'
      };
      
      try {
        const checkProcess = spawn(pythonToCheck, ['--version'], spawnOptions);
        
        checkProcess.on('close', (code) => {
          if (code === 0) {
            resolve(true);
          } else {
            reject(new Error(`Python check process exited with code ${code}`));
          }
        });
        
        checkProcess.on('error', (err) => {
          console.error('Python spawn error:', err);
          reject(err);
        });
      } catch (err) {
        console.error('Error creating Python check process:', err);
        reject(err);
      }
    });
    
    console.log('Python check passed');
  } catch (err) {
    console.error('Python check failed:', err);
    
    // If Python check failed but we're in dev mode, we might be able to continue
    if (isDev) {
      console.warn('In development mode, continuing despite Python check failure');
    } else {
      dialog.showErrorBox(
        'Python Error',
        `Could not start Python. Please make sure Python 3.x is installed and available in your PATH.\n\nError: ${err.message}`
      );
      return { installed: false };
    }
  }
  
  // Then check Docker - outside of the Python try-catch
  console.log('Checking for Docker...');
  
  // Common Docker paths on macOS, especially for M1/ARM
  const macOSDockerPaths = [
    'docker',                        // In PATH
    '/usr/local/bin/docker',         // Intel Mac common path
    '/opt/homebrew/bin/docker',      // M1/ARM Mac common Homebrew path
    '/Applications/Docker.app/Contents/Resources/bin/docker' // Direct app path
  ];
  
  // Try to find Docker in various paths on macOS
  if (process.platform === 'darwin') {
    console.log('Checking Docker on macOS');
    
    // Try each possible path
    for (const dockerPath of macOSDockerPaths) {
      try {
        console.log(`Checking Docker at: ${dockerPath}`);
        const result = execSync(`"${dockerPath}" --version`, { encoding: 'utf8' });
        console.log(`Docker found: ${result.trim()}`);
        
        // Also check if Docker daemon is running
        try {
          execSync(`"${dockerPath}" info`, { encoding: 'utf8' });
          console.log('Docker daemon is running');
          detectedDockerPath = dockerPath;
          return { installed: true, dockerPath };
        } catch (daemonErr) {
          console.error('Docker daemon not running:', daemonErr.message);
          dialog.showMessageBox({
            type: 'error',
            title: 'Docker Not Running',
            message: 'Docker is installed but not running.',
            detail: 'Please start Docker Desktop and try again.',
            buttons: ['OK'],
            defaultId: 0,
            noLink: true
          });
          return { installed: false };
        }
      } catch (err) {
        console.log(`Docker not found at ${dockerPath}: ${err.message}`);
        // Continue to the next path
      }
    }
    
    // If we get here, Docker wasn't found in any of the checked paths
    console.error('Docker not found in any standard macOS locations');
  } else {
    // For non-macOS platforms
    try {
      console.log('Checking for Docker (non-macOS)');
      execSync('docker --version', { encoding: 'utf8' });
      
      // Check if Docker daemon is running
      try {
        execSync('docker info', { encoding: 'utf8' });
        console.log('Docker daemon is running');
        detectedDockerPath = 'docker';
        return { installed: true, dockerPath: 'docker' };
      } catch (daemonErr) {
        console.error('Docker daemon not running:', daemonErr.message);
        dialog.showMessageBox({
          type: 'error',
          title: 'Docker Not Running',
          message: 'Docker is installed but not running.',
          detail: 'Please start Docker and try again.',
          buttons: ['OK'],
          defaultId: 0,
          noLink: true
        });
        return { installed: false };
      }
    } catch (err) {
      console.error('Docker check failed:', err.message);
    }
  }
  
  // If we get here, Docker is not installed or not found
  dialog.showMessageBox({
    type: 'error',
    title: 'Docker Not Found',
    message: 'Docker is required but not installed or not found.',
    detail: 'Please install Docker Desktop from https://www.docker.com/products/docker-desktop',
    buttons: ['Open Docker Website', 'Close'],
    defaultId: 0,
    noLink: true
  }).then((result) => {
    if (result.response === 0) {
      shell.openExternal('https://www.docker.com/products/docker-desktop');
    }
  });
  
  return { installed: false };
}

// Start Python backend and services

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
          click: () => shell.openExternal('https://github.com/dre8597/bluesky-notifications/wiki')
        },
        {
          label: 'Report Issue',
          click: () => shell.openExternal('https://github.com/dre8597/bluesky-notifications/issues')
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
        // Use the kill() method for a more forceful shutdown if needed
        if (!pythonProcess.kill()) {
            pythonProcess.kill('SIGKILL');
        }
      } catch (err) {
        console.error('Error stopping Python process:', err);
      }
      pythonProcess = null;
    }
    
    // Stop Docker services
    console.log('Stopping Docker services...');
    
    // Use the detected Docker path if available, otherwise default to 'docker'
    const dockerExecutable = detectedDockerPath || 'docker';
    
    // Determine the correct working directory (where docker-compose.yml is)
    const composeDir = isDev 
      ? path.join(app.getAppPath(), 'resources') 
      : process.resourcesPath;

    const composeDownCommand = `"${dockerExecutable}" compose down --remove-orphans`;
    
    console.log(`Executing Docker stop command: ${composeDownCommand}`);
    console.log(`In working directory: ${composeDir}`);

    exec(composeDownCommand, { cwd: composeDir }, (error, stdout, stderr) => {
      if (error) {
        console.error('Error stopping Docker services gracefully:', error);
        
        // If 'down' fails, try to forcefully remove the containers
        const forceRemoveCommand = `"${dockerExecutable}" rm -f prometheus grafana`;
        console.log(`Graceful shutdown failed. Forcefully removing containers: ${forceRemoveCommand}`);
        
        exec(forceRemoveCommand, { cwd: composeDir }, (rmError) => {
          if (rmError) {
            console.error('Error forcefully removing containers:', rmError);
            dialog.showErrorBox(
              'Docker Shutdown Error',
              'Failed to stop Docker containers. Please stop them manually via Docker Desktop.'
            );
          } else {
            console.log('Containers forcefully removed.');
          }
          resolve();
        });
      } else {
        console.log('Docker services stopped successfully.');
        resolve();
      }
    });
  });
}

// App ready event
app.whenReady().then(() => {
  // Debug environment
  console.log('=== ENVIRONMENT DEBUG ===');
  console.log('Platform:', process.platform);
  console.log('Current working directory:', process.cwd());
  console.log('__dirname:', __dirname);
  console.log('app.getAppPath():', app.getAppPath());
  console.log('app.getPath(\'exe\'):', app.getPath('exe'));
  console.log('app.getPath(\'userData\'):', app.getPath('userData'));
  console.log('process.resourcesPath:', process.resourcesPath);
  console.log('=== END ENVIRONMENT DEBUG ===');
  
  // Check for resources directory
  const resourcesDir = path.join(app.getAppPath(), 'resources');
  console.log(`Checking for resources directory at: ${resourcesDir}`);
  if (fs.existsSync(resourcesDir)) {
    console.log('Resources directory exists. Contents:');
    try {
      const files = fs.readdirSync(resourcesDir);
      files.forEach(file => console.log(`- ${file}`));
    } catch (err) {
      console.error('Error reading resources directory:', err);
    }
  } else {
    console.warn('Resources directory not found!');
  }
  
  // Initialize paths
  projectRoot = getProjectRoot();
  console.log('Project root directory:', projectRoot);
  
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

// Process JSON messages from Python
function processJsonMessage(jsonMessage) {
  console.log('Processing message from Python:', jsonMessage);
  
  if (jsonMessage.status) {
    // Send status updates to the renderer process
    if (mainWindow && mainWindow.webContents) {
      mainWindow.webContents.send('app:status', jsonMessage);
    }
    
    switch (jsonMessage.status) {
      case 'PYTHON_STARTED':
        console.log('Python backend started successfully');
        updateServiceStatus('python', true);
        break;
        
      case 'SERVICES_READY':
        console.log('All services are ready, loading dashboard...');
        updateServiceStatus('services', true);
        // Give it a moment for everything to fully initialize
        setTimeout(() => {
          loadDashboard();
        }, 2000);
        break;
        
      case 'ERROR':
        console.error('Error from Python:', jsonMessage.message);
        if (mainWindow && mainWindow.webContents) {
          mainWindow.webContents.send('app:error', {
            message: jsonMessage.message || 'Unknown error occurred'
          });
        }
        break;
        
      default:
        console.log('Unknown status from Python:', jsonMessage.status);
    }
  }
}

// Track service status
let serviceStatus = {
  python: false,
  docker: false,
  services: false
};

function updateServiceStatus(service, status) {
  serviceStatus[service] = status;
  
  // Send updated status to renderer
  if (mainWindow && mainWindow.webContents) {
    mainWindow.webContents.send('service:status', {
      service: service,
      status: status,
      allServices: serviceStatus
    });
  }
}

// New function to start backend
async function startBackend() {
  const env = setupPythonEnvironment();
  console.log(`Starting backend with Python at: ${env.pythonPath}`);
  
  // Check if Docker is installed
  const dockerCheckResult = await checkDocker();
  if (!dockerCheckResult.installed) {
    return;
  }
  
  // Function to determine the best docker compose command
  const getBestDockerComposeCommand = async () => {
    // Try 'docker compose' first
    try {
      console.log(`[getBestDockerComposeCommand] Trying: 'docker compose version'`);
      execSync('docker compose version', { stdio: 'ignore' });
      console.log('Using new docker compose syntax');
      return { command: 'docker', args: ['compose', 'up', '-d'] };
    } catch (err) {
      console.warn(`Failed 'docker compose version': ${err.message}`); // Log failure reason
      // If that fails, try 'docker-compose'
      try {
        console.log(`[getBestDockerComposeCommand] Trying: 'docker-compose --version'`);
        execSync('docker-compose --version', { stdio: 'ignore' });
        console.log('Using legacy docker-compose syntax');
        return { command: 'docker-compose', args: ['up', '-d'] };
      } catch (composeErr) {
        console.warn(`Failed 'docker-compose --version': ${composeErr.message}`); // Log failure reason
        // Construct a more informative error message including the PATH used
        let pathUsed = process.env.PATH || 'Not Set'; // Report the default PATH
        throw new Error(`Could not find a working Docker Compose command (docker compose or docker-compose) using system PATH: ${pathUsed}\n\nUnderlying error for 'docker-compose': ${composeErr.message}`); // Include underlying error
      }
    }
  };

  try {
    // getBestDockerComposeCommand now contains internal logging and env setup for its checks
    const { command, args } = await getBestDockerComposeCommand();

    // Log the final command details before spawning
    console.log(`[Docker Spawn] Spawning final command: '${command}'`);
    console.log(`[Docker Spawn] With final args: ${JSON.stringify(args)}`);
    console.log(`[Docker Spawn] In final CWD: '${process.resourcesPath}'`); // Changed to process.resourcesPath
    console.log(`[Docker Spawn] Using default PATH: ${process.env.PATH}`); // Log default PATH

    dockerProcess = spawn(command, args, {
      cwd: process.resourcesPath, // Changed to process.resourcesPath
      detached: false,
      stdio: 'pipe',
      env: process.env // Use the default environment directly
    });

    dockerProcess.stdout.on('data', (data) => {
      console.log(`Docker stdout: ${data}`);
    });

    // Initialize the failure flag on the process object
    dockerProcess.hasFailed = false;

    dockerProcess.on('error', (err) => {
      console.error('Error starting Docker services:', err);

      // Provide more specific error message based on error code
      let errorMessage = `Failed to start Docker services: ${err.message}`;
      let detailMessage = 'Please make sure Docker is running.';
      
      if (err.code === 'ENOENT') {
        errorMessage = 'Docker command not found';
        detailMessage = `Could not find ${command} in the system PATH. Please make sure Docker Desktop is installed properly.`;
      }
      
      // Make sure to set the flag here too
      if (!dockerProcess.hasFailed) {
        dockerProcess.hasFailed = true;
        dialog.showErrorBox(
          'Docker Error',
          `${errorMessage}\n\n${detailMessage}`
        );
      }
    });

    // Add a timeout to detect if Docker starts successfully
    const dockerStartTimeout = setTimeout(() => {
      console.warn('Docker services startup taking longer than expected...');
    }, 10000);
    
    // Clear the timeout when Docker process exits or has activity
    dockerProcess.on('close', (code) => {
      clearTimeout(dockerStartTimeout);
      console.log(`Docker process exited with code ${code}`);
      // Check exit code for failure
      if (code !== 0 && !dockerProcess.hasFailed) { // If exited non-zero and we haven't shown an error yet
        dockerProcess.hasFailed = true;
        dialog.showErrorBox(
          'Docker Compose Error',
          `Docker Compose process exited unexpectedly with code ${code}. Please check the logs.`
        );
      } else if (code === 0) {
        // Docker started successfully
        console.log('Docker services started successfully');
        updateServiceStatus('docker', true);
      }
      // You might want to send an IPC message here to status.html indicating success/failure based on 'code' and 'dockerProcess.hasFailed'
      // e.g., mainWindow.webContents.send('docker-status', { success: code === 0 && !dockerProcess.hasFailed });
    });
  } catch (err) { // Catches the detailed error from getBestDockerComposeCommand if both checks failed
    console.error('Failed to determine or start Docker Compose command:', err);
    dialog.showErrorBox(
      'Docker Compose Error',
      // Use the more detailed error message from the caught error
      `Could not find or execute a Docker Compose command. Please ensure Docker Desktop is installed and running correctly.\n\n${err.message}`
    );
  }
  
  // Wait for Docker to start
  await new Promise(resolve => setTimeout(resolve, 5000));
  
  // Start Python services now that Docker is running
  await startPython(env);
}

// Check and install required Python packages
async function checkPythonDependencies(pythonPath) {
  console.log('Checking Python dependencies...');
  
  // List of required packages
  const requiredPackages = ['psutil'];
  
  for (const pkg of requiredPackages) {
    try {
      // Check if package is installed
      console.log(`Checking for Python package: ${pkg}`);
      execSync(`"${pythonPath}" -c "import ${pkg}"`, { stdio: 'pipe' });
      console.log(`Python package ${pkg} is already installed.`);
    } catch (err) {
      // Package not found, try to install it
      console.log(`Python package ${pkg} not found. Attempting to install...`);
      
      try {
        dialog.showMessageBox({
          type: 'info',
          title: 'Installing Dependencies',
          message: `Installing required Python package: ${pkg}`,
          detail: 'This may take a moment. The application will start once dependencies are installed.',
          buttons: ['OK'],
          defaultId: 0,
          noLink: true
        });
        
        const installOutput = execSync(`"${pythonPath}" -m pip install ${pkg}`, { encoding: 'utf8' });
        console.log(`Successfully installed ${pkg}: ${installOutput}`);
      } catch (installErr) {
        console.error(`Failed to install ${pkg}: ${installErr.message}`);
        dialog.showErrorBox(
          'Dependency Installation Failed',
          `Failed to install required Python package: ${pkg}\n\n` +
          `Error: ${installErr.message}\n\n` +
          `Please try installing it manually: ${pythonPath} -m pip install ${pkg}`
        );
        return false;
      }
    }
  }
  
  console.log('All Python dependencies are installed.');
  return true;
}

// Start Python services
async function startPython(env) {
  // Check and install required dependencies before starting Python
  const dependenciesOk = await checkPythonDependencies(env.pythonPath);
  if (!dependenciesOk) {
    console.error('Failed to ensure all Python dependencies are installed.');
    return;
  }

  // Validate the script path before proceeding
  const scriptDir = path.dirname(env.startScriptPath);
  if (!fs.existsSync(scriptDir)) {
    console.error(`Script directory does not exist: ${scriptDir}`);
    dialog.showErrorBox('Python Error', `Script directory not found: ${scriptDir}`);
    return;
  }

  // Ensure we have a valid working directory
  const workingDir = fs.existsSync(scriptDir) ? scriptDir : process.resourcesPath || os.tmpdir();
  
  // Build Python arguments
  const pyArgs = ['--electron-mode'];
  
  // Check for dry-run mode via environment variable
  if (process.env.FIREHOSE_DRY_RUN === '1' || process.env.FIREHOSE_DRY_RUN === 'true') {
    pyArgs.push('--dry-run');
    console.log('🔧 Dry-run mode enabled via FIREHOSE_DRY_RUN environment variable');
  }
  
  const pyOptions = {
    mode: 'text',
    pythonPath: env.pythonPath,
    scriptPath: workingDir,
    args: pyArgs
  };

  try {
    console.log('Starting Python with options:', JSON.stringify(pyOptions));
    console.log(`Script path: ${env.startScriptPath}`);
    console.log(`Working directory: ${workingDir}`);
    
    pythonProcess = new PythonShell(path.basename(env.startScriptPath), pyOptions);
    
    pythonProcess.on('message', function (message) {
      console.log('Python message:', message);
      
      // Check if message is intended for Electron
      if (typeof message === 'string' && message.startsWith('TO_ELECTRON:')) {
        const electronMessage = message.substring('TO_ELECTRON:'.length);
        console.log('Message for Electron:', electronMessage);
        
        try {
          const jsonMessage = JSON.parse(electronMessage);
          processJsonMessage(jsonMessage);
        } catch (err) {
          console.error('Error parsing JSON message from Python:', err);
        }
      }
    });
    
    // Enhanced error handling for the Python process
    pythonProcess.on('stderr', function(stderr) {
      console.error('Python stderr:', stderr);
      
      // Look for specific permission errors that are common on macOS
      if (stderr.includes('psutil.AccessDenied') || stderr.includes('Operation not permitted')) {
        console.error('Detected permission issue with psutil');
        dialog.showMessageBox({
          type: 'warning',
          title: 'Permission Warning',
          message: 'Limited permissions detected',
          detail: 'The application needs additional permissions to check network ports. Some functionality may be limited.\n\n' +
                 'This is a common issue on macOS and won\'t affect most features.',
          buttons: ['Continue Anyway'],
          defaultId: 0,
          noLink: true
        });
      }
    });
    
    pythonProcess.on('error', function(err) {
      console.error('Python process error:', err);
      dialog.showErrorBox('Python Error', `Python process encountered an error: ${err.message}`);
    });
    
    pythonProcess.on('close', function(exitCode) {
      console.log(`Python process closed with exit code: ${exitCode}`);
      
      if (exitCode !== 0) {
        console.error(`Python process exited with non-zero code: ${exitCode}`);
        
        // Don't show an error dialog for permission issues (we've already handled those)
        if (!pythonProcess.permissionErrorDetected) {
          dialog.showErrorBox('Python Error', 
            `The Python process exited unexpectedly with code ${exitCode}. \n\n` +
            `Check if Python 3.x is properly installed and all required dependencies are available.\n\n` +
            `Script path: ${env.startScriptPath}`);
        }
      }
    });
    
    // Track whether we've seen a permission error
    pythonProcess.permissionErrorDetected = false;
    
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