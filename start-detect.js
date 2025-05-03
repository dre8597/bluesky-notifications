const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');

// Import dev helpers
let devHelpers;
try {
  devHelpers = require('./start-dev-helpers');
} catch (err) {
  // If the helpers aren't available, we'll use built-in functions
}

// Simple logging functions
function log(message) {
  console.log(`\x1b[36m[Start]\x1b[0m ${message}`);
}

function error(message) {
  console.error(`\x1b[31m[Error]\x1b[0m ${message}`);
  process.exit(1);
}

function success(message) {
  console.log(`\x1b[32m[Success]\x1b[0m ${message}`);
}

// Get platform and architecture info
const platform = process.platform;
const arch = process.arch;

log(`Detected platform: ${platform}, architecture: ${arch}`);

// Check if the app is built
function checkBuiltApp() {
  // Check for compiled app existence based on platform
  if (platform === 'darwin') {
    const macArm64Path = path.join(__dirname, 'dist', 'mac-arm64', 'Bluesky Notifications Dashboard.app');
    const macX64Path = path.join(__dirname, 'dist', 'mac', 'Bluesky Notifications Dashboard.app');
    
    // For M1/M2 Mac (arm64)
    if (arch === 'arm64') {
      if (fs.existsSync(macArm64Path)) {
        return { path: macArm64Path, built: true, isArm64: true };
      } else if (fs.existsSync(macX64Path)) {
        log('⚠️  ARM64 build not found, but x64 build available (will use Rosetta)');
        return { path: macX64Path, built: true, isArm64: false };
      }
    } 
    // For Intel Mac (x64)
    else if (arch === 'x64') {
      if (fs.existsSync(macX64Path)) {
        return { path: macX64Path, built: true, isArm64: false };
      } else if (fs.existsSync(macArm64Path)) {
        log('⚠️  x64 build not found, but ARM64 build available (may not work correctly)');
        return { path: macArm64Path, built: true, isArm64: true };
      }
    }
  } else if (platform === 'win32') {
    const winPath = path.join(__dirname, 'dist', 'win-unpacked', 'Bluesky Notifications Dashboard.exe');
    if (fs.existsSync(winPath)) {
      return { path: winPath, built: true };
    }
  } else if (platform === 'linux') {
    // Check for Linux builds - adjust the path as needed
    const linuxPath = path.join(__dirname, 'dist', 'linux-unpacked', 'bluesky-notifications-dashboard');
    if (fs.existsSync(linuxPath)) {
      return { path: linuxPath, built: true };
    }
  }
  
  return { built: false };
}

// Run the development mode with electron
function runDev() {
  log('Running in development mode...');
  
  // Verify development environment if helpers are available
  if (devHelpers && typeof devHelpers.verifyDevEnvironment === 'function') {
    const isDevEnvReady = devHelpers.verifyDevEnvironment();
    if (!isDevEnvReady) {
      error('Development environment is not ready. Please fix the issues above.');
      return;
    }
  }
  
  // Get arguments for development mode
  const args = process.argv.slice(2);
  
  // Check if we should append the --dev flag if not already present
  if (!args.includes('--dev')) {
    args.push('--dev');
  }
  
  // Launch electron in development mode
  const electronPath = path.join(__dirname, 'node_modules', '.bin', 'electron');
  const electronArgs = ['.', ...args];
  
  log(`Launching Electron with: ${electronPath} ${electronArgs.join(' ')}`);
  const child = spawn(electronPath, electronArgs, { stdio: 'inherit' });
  
  child.on('error', (err) => {
    error(`Failed to start Electron: ${err.message}`);
  });
  
  child.on('exit', (code) => {
    if (code !== 0) {
      log(`Electron process exited with code ${code}`);
    }
  });
}

// Run the built app
function runBuiltApp(appInfo) {
  log(`Running built app: ${appInfo.path}`);
  
  try {
    if (platform === 'darwin') {
      // On macOS, use spawn to launch the .app
      const appExecutable = path.join(appInfo.path, 'Contents', 'MacOS', 'Bluesky Notifications Dashboard');
      const child = spawn(appExecutable, [], { stdio: 'inherit', detached: false });
      child.on('spawn', () => {
        console.log('[Success] Application process spawned.');
      });
      child.on('error', (err) => {
        error(`Failed to start application process: ${err}`);
      });
      child.on('close', (code) => {
        console.log(`[Exit] Application process exited with code ${code}`);
      });
      success('Application launched successfully.');
    } else if (platform === 'win32') {
      // On Windows, directly spawn the .exe
      const child = spawn(appInfo.path, [], { stdio: 'inherit', detached: true });
      child.unref();
      success('Application launched successfully.');
    } else if (platform === 'linux') {
      // On Linux, execute the binary
      const child = spawn(appInfo.path, [], { stdio: 'inherit' });
      child.on('exit', (code) => {
        if (code !== 0) {
          log(`Application exited with code ${code}`);
        }
      });
      success('Application launched successfully.');
    }
  } catch (err) {
    error(`Failed to launch application: ${err.message}`);
  }
}

// Main function
function main() {
  // Check if --dev flag is explicitly provided
  const forceDev = process.argv.includes('--dev');
  
  if (forceDev) {
    runDev();
    return;
  }
  
  // Check for built app
  const appInfo = checkBuiltApp();
  
  if (appInfo.built) {
    log(`Found built application for ${platform} ${arch}`);
    if (platform === 'darwin' && arch === 'arm64' && !appInfo.isArm64) {
      log('Note: Running x64 app on arm64 Mac (via Rosetta 2)');
    }
    runBuiltApp(appInfo);
  } else {
    log('No built application found. Running in development mode.');
    runDev();
  }
}

// Run the main function
main(); 