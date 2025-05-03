const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

// Simple logging functions
function log(message) {
  console.log(`\x1b[36m[Dev]\x1b[0m ${message}`);
}

function warn(message) {
  console.warn(`\x1b[33m[Warning]\x1b[0m ${message}`);
}

function error(message) {
  console.error(`\x1b[31m[Error]\x1b[0m ${message}`);
}

function success(message) {
  console.log(`\x1b[32m[Success]\x1b[0m ${message}`);
}

/**
 * Checks if python is available and has the right permissions
 * @returns {boolean} True if python is available
 */
function checkPython() {
  log('Checking Python...');
  
  try {
    // On macOS, try the python3 command first (most common)
    if (process.platform === 'darwin') {
      try {
        const pythonVersion = execSync('python3 --version', { encoding: 'utf8' }).trim();
        log(`✅ Python is available: ${pythonVersion}`);
        
        // Create a pythonPath alias file for electron to use
        const pythonPathFile = path.join(__dirname, '.python-path');
        fs.writeFileSync(pythonPathFile, 'python3');
        log('Created .python-path file pointing to python3');
        
        return true;
      } catch (err) {
        warn('python3 not found, will try python...');
      }
    }
    
    // Try the python command
    const pythonVersion = execSync('python --version', { encoding: 'utf8' }).trim();
    log(`✅ Python is available: ${pythonVersion}`);
    
    // Create a pythonPath alias file for electron to use
    const pythonPathFile = path.join(__dirname, '.python-path');
    fs.writeFileSync(pythonPathFile, 'python');
    log('Created .python-path file pointing to python');
    
    return true;
  } catch (err) {
    error(`❌ Python check failed: ${err.message}`);
    error('Please install Python 3.x and ensure it\'s available in your PATH');
    return false;
  }
}

/**
 * Checks if all required node modules are installed
 * @returns {boolean} True if all dependencies are installed
 */
function checkNodeModules() {
  log('Checking node_modules...');
  
  const nodeModulesPath = path.join(__dirname, 'node_modules');
  
  if (!fs.existsSync(nodeModulesPath)) {
    warn('node_modules directory not found. Running npm install...');
    try {
      execSync('npm install', { stdio: 'inherit' });
      success('npm install completed successfully.');
      return true;
    } catch (err) {
      error(`Failed to install dependencies: ${err.message}`);
      return false;
    }
  }
  
  // Check for required dependencies
  const requiredModules = ['electron', 'electron-is-dev'];
  let allFound = true;
  
  for (const module of requiredModules) {
    const modulePath = path.join(nodeModulesPath, module);
    if (!fs.existsSync(modulePath)) {
      warn(`Required module '${module}' not found. Running npm install...`);
      try {
        execSync('npm install', { stdio: 'inherit' });
        success('npm install completed successfully.');
        return true;
      } catch (err) {
        error(`Failed to install dependencies: ${err.message}`);
        return false;
      }
    }
  }
  
  return allFound;
}

/**
 * Checks that electron/main.js and other required files exist
 * @returns {boolean} True if all required files exist
 */
function checkRequiredFiles() {
  log('Checking required files...');
  
  const requiredFiles = [
    path.join(__dirname, 'electron', 'main.js'),
    path.join(__dirname, 'package.json')
  ];
  
  for (const file of requiredFiles) {
    if (!fs.existsSync(file)) {
      error(`Required file not found: ${file}`);
      return false;
    }
  }
  
  return true;
}

/**
 * Verifies the development environment is ready
 * @returns {boolean} True if the environment is ready
 */
function verifyDevEnvironment() {
  log('Verifying development environment...');
  
  const nodeModulesOk = checkNodeModules();
  if (!nodeModulesOk) {
    return false;
  }
  
  const filesOk = checkRequiredFiles();
  if (!filesOk) {
    return false;
  }
  
  const pythonOk = checkPython();
  if (!pythonOk) {
    return false;
  }
  
  success('Development environment is ready.');
  return true;
}

// Export the helper functions
module.exports = {
  verifyDevEnvironment,
  log,
  warn,
  error,
  success
}; 