const { execSync } = require('child_process');
const fs = require('fs');
const path = require('path');
const { exit } = require('process');

// Configuration
const config = {
  appName: 'Bluesky Notifications Dashboard',
  version: '1.0.0',
  platforms: ['win', 'mac']  // Platforms to build for
};

// Check if we're on Windows or Mac
const isWindows = process.platform === 'win32';
const isMac = process.platform === 'darwin';

// Check if we're on ARM Mac
const isArmMac = isMac && process.arch === 'arm64';

// Simple logging function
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

// Main build function
async function buildApp() {
  log(`Starting build process for ${config.appName} v${config.version}`);

  // Step 1: Check for Node.js and npm
  log('Checking dependencies...');
  try {
    const nodeVersion = execSync('node --version').toString().trim();
    const npmVersion = execSync('npm --version').toString().trim();
    
    log(`Using Node.js ${nodeVersion} and npm ${npmVersion}`);
  } catch (err) {
    error('Node.js or npm not found. Please install Node.js from https://nodejs.org/');
  }

  // Step 2: Install npm dependencies
  log('Installing npm dependencies...');
  try {
    execSync('npm install', { stdio: 'inherit' });
  } catch (err) {
    error(`Failed to install npm dependencies: ${err.message}`);
  }
  
  // Step 3: Check if Python is installed
  log('Checking for Python...');
  try {
    const pythonCommand = isWindows ? 'python --version' : 'python3 --version';
    const pythonVersion = execSync(pythonCommand).toString().trim();
    log(`Using ${pythonVersion}`);
  } catch (err) {
    error('Python not found. Please install Python from https://www.python.org/downloads/');
  }

  // Step 4: Install Python dependencies
  log('Installing Python dependencies...');
  try {
    const pipCommand = isWindows ? 'pip install -r requirements.txt' : 'pip3 install -r requirements.txt';
    execSync(pipCommand, { stdio: 'inherit' });
  } catch (err) {
    error(`Failed to install Python dependencies: ${err.message}`);
  }

  // Step 5: Create placeholder icons if they don't exist
  log('Checking for icons...');
  const iconPaths = {
    win: path.join(__dirname, 'electron', 'assets', 'icons', 'win', 'icon.ico'),
    mac: path.join(__dirname, 'electron', 'assets', 'icons', 'mac', 'icon.png')
  };

  // Check if icons exist, create placeholder if not
  for (const platform of config.platforms) {
    if ((platform === 'win' && !fs.existsSync(iconPaths.win)) || 
        (platform === 'mac' && !fs.existsSync(iconPaths.mac))) {
        
      log(`Creating placeholder ${platform === 'win' ? 'Windows' : 'macOS'} icon...`);
      try {
        // Ensure the directory exists
        const iconDir = platform === 'win' 
          ? path.join(__dirname, 'electron', 'assets', 'icons', 'win')
          : path.join(__dirname, 'electron', 'assets', 'icons', 'mac');
          
        if (!fs.existsSync(iconDir)) {
          fs.mkdirSync(iconDir, { recursive: true });
        }
        
        // Download sample icons from GitHub
        if (platform === 'win') {
          // Download Windows .ico file
          log('Downloading a sample Windows icon...');
          execSync(`curl -L -o "${iconPaths.win}" https://github.com/electron/electron/raw/main/shell/browser/resources/win/electron.ico`, { stdio: 'inherit' });
        } else {
          // For Mac, download PNG and rename (for simplicity)
          // Since we can't easily create .icns files on Windows
          log('Downloading a sample icon for macOS...');
          const macIconPath = path.join(iconDir, 'icon.png');
          execSync(`curl -L -o "${macIconPath}" https://github.com/electron/electron/raw/main/shell/common/resources/electron.png`, { stdio: 'inherit' });
        }
        log(`Downloaded placeholder ${platform === 'win' ? 'Windows' : 'macOS'} icon`);
      } catch (err) {
        log(`Warning: Could not create ${platform === 'win' ? 'Windows' : 'macOS'} icon: ${err.message}`);
        log('Build will continue but the app may have a default icon.');
      }
    }
  }

  // Step 6: Build the app for each platform
  for (const platform of config.platforms) {
    // Skip Mac build on Windows unless cross-platform build is specifically requested
    if (platform === 'mac' && isWindows) {
      log('Skipping macOS build on Windows platform.');
      continue;
    }
    
    // Skip Windows build on Mac unless cross-platform build is specifically requested
    if (platform === 'win' && isMac) {
      log('Skipping Windows build on macOS platform.');
      continue;
    }
    
    if (platform === 'mac' && isMac) {
      if (isArmMac) {
        // On ARM Mac, build specifically for arm64
        log('Building for macOS (arm64)...');
        try {
          execSync('npm run build:mac-arm', { stdio: 'inherit' });
          success('macOS ARM build completed');
          continue;
        } catch (err) {
          error(`macOS ARM build failed: ${err.message}`);
        }
      } else {
        // On Intel Mac, build for x64
        log('Building for macOS (x64)...');
        try {
          execSync('npm run build:mac', { stdio: 'inherit' });
          success('macOS Intel build completed');
          continue;
        } catch (err) {
          error(`macOS build failed: ${err.message}`);
        }
      }
    }
    
    log(`Building for ${platform === 'win' ? 'Windows' : 'macOS'}...`);
    try {
      execSync(`npm run build:${platform}`, { stdio: 'inherit' });
      success(`Build completed for ${platform === 'win' ? 'Windows' : 'macOS'}`);
    } catch (err) {
      error(`Build failed for ${platform}: ${err.message}`);
    }
  }

  // Final message
  success(`Build process completed for ${config.appName} v${config.version}`);
  log('Builds are available in the dist/ directory');
}

// Start the build process
buildApp().catch(err => {
  error(`Unexpected error: ${err.message}`);
}); 