const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const { exit } = require('process');

// Simple logging functions
function log(message) {
  console.log(`\x1b[36m[Build]\x1b[0m ${message}`);
}

function error(message) {
  console.error(`\x1b[31m[Error]\x1b[0m ${message}`);
  exit(1);
}

function success(message) {
  console.log(`\x1b[32m[Success]\x1b[0m ${message}`);
}

// Check environment before proceeding
async function checkEnvironment() {
  log('Checking build environment...');
  try {
    // Check if the environment check script exists
    if (!fs.existsSync(path.join(__dirname, 'check-environment.js'))) {
      error('check-environment.js script not found! Please make sure it exists in the project root.');
    }
    
    // Run the environment check script
    execSync('node check-environment.js', { stdio: 'inherit' });
    log('Environment check passed');
    return true;
  } catch (err) {
    error(`Environment check failed: ${err.message}`);
    return false;
  }
}

// Detect system architecture
const isArmMac = process.platform === 'darwin' && process.arch === 'arm64';
const isMac = process.platform === 'darwin';
const isWindows = process.platform === 'win32';

log(`Detected platform: ${process.platform}, architecture: ${process.arch}`);

// Fix icons before building
async function fixIcons() {
  log('Fixing application icons...');
  try {
    // First check if the fix-icons.js script exists
    if (!fs.existsSync(path.join(__dirname, 'fix-icons.js'))) {
      error('fix-icons.js script not found! Please make sure it exists in the project root.');
    }
    
    // Run the fix-icons script
    execSync('node fix-icons.js', { stdio: 'inherit' });
    log('Icons fixed successfully');
    return true;
  } catch (err) {
    error(`Failed to fix icons: ${err.message}`);
    return false;
  }
}

// Run the appropriate build command based on detected architecture
async function runBuild() {
  try {
    // Check environment first
    await checkEnvironment();
    
    // Fix icons before building
    await fixIcons();

    if (isWindows) {
      log('Building for Windows...');
      execSync('npm run build:win', { stdio: 'inherit' });
    } else if (isMac) {
      if (isArmMac) {
        log('Building for macOS ARM (M1/M2)...');
        execSync('npm run build:mac-arm', { stdio: 'inherit' });
      } else {
        log('Building for macOS Intel...');
        execSync('npm run build:mac', { stdio: 'inherit' });
      }
    } else {
      // Default to regular build for other platforms
      log('Building with default configuration...');
      execSync('electron-builder', { stdio: 'inherit' });
    }

    success('Build completed successfully!');
  } catch (err) {
    error(`Build failed: ${err.message}`);
  }
}

// Start the build process
runBuild().catch(err => {
  error(`Unexpected error: ${err.message}`);
}); 