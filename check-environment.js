const fs = require('fs');
const path = require('path');
const { execSync } = require('child_process');

// Utility functions
function log(message) {
  console.log(`\x1b[36m[Check]\x1b[0m ${message}`);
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

// Check if a command exists
function commandExists(command) {
  try {
    execSync(`which ${command}`, { stdio: 'ignore' });
    return true;
  } catch (e) {
    return false;
  }
}

// Check if a package is installed
function packageInstalled(packageName) {
  try {
    require.resolve(packageName);
    return true;
  } catch (e) {
    return false;
  }
}

// Check Node.js version
function checkNodeVersion() {
  const nodeVersion = process.version;
  log(`Node.js version: ${nodeVersion}`);
  
  // Extract major version number
  const majorVersion = parseInt(nodeVersion.slice(1).split('.')[0], 10);
  
  if (majorVersion < 14) {
    warn(`Node.js version ${nodeVersion} may be too old. Recommend using Node.js 14 or later.`);
    return false;
  }
  
  return true;
}

// Check required dependencies
function checkDependencies() {
  log('Checking dependencies...');
  
  const requiredPackages = [
    'electron-builder',
    'canvas',
    'png-to-ico'
  ];
  
  let allInstalled = true;
  
  requiredPackages.forEach(pkg => {
    if (packageInstalled(pkg)) {
      log(`✅ ${pkg} is installed`);
    } else {
      error(`❌ ${pkg} is NOT installed. Please run: npm install ${pkg}`);
      allInstalled = false;
    }
  });
  
  return allInstalled;
}

// Check for required tools
function checkRequiredTools() {
  log('Checking required system tools...');
  
  const requiredTools = [
    'curl',
    'node',
    'npm'
  ];
  
  let allAvailable = true;
  
  requiredTools.forEach(tool => {
    if (commandExists(tool)) {
      log(`✅ ${tool} is available`);
    } else {
      error(`❌ ${tool} is NOT available. Please install it on your system.`);
      allAvailable = false;
    }
  });
  
  return allAvailable;
}

// Check icon files
function checkIconFiles() {
  log('Checking icon files...');
  
  const iconPaths = {
    macPng: path.join(__dirname, 'electron', 'assets', 'icons', 'mac', 'icon.png'),
    winIco: path.join(__dirname, 'electron', 'assets', 'icons', 'win', 'icon.ico')
  };
  
  let iconsOk = true;
  
  // Check Mac icon
  if (fs.existsSync(iconPaths.macPng)) {
    const stats = fs.statSync(iconPaths.macPng);
    log(`✅ Mac icon exists (${stats.size} bytes)`);
    
    if (stats.size < 1000) {
      warn('Mac icon file is suspiciously small, might not be a valid image');
      iconsOk = false;
    }
  } else {
    warn('❌ Mac icon not found. Will need to be created.');
    iconsOk = false;
  }
  
  // Check Windows icon
  if (fs.existsSync(iconPaths.winIco)) {
    const stats = fs.statSync(iconPaths.winIco);
    log(`✅ Windows icon exists (${stats.size} bytes)`);
    
    if (stats.size < 1000) {
      warn('Windows icon file is suspiciously small, might not be a valid image');
      iconsOk = false;
    }
  } else {
    warn('❌ Windows icon not found. Will need to be created.');
    iconsOk = false;
  }
  
  return iconsOk;
}

// Main function
async function main() {
  log('Beginning environment check...');
  
  const nodeOk = checkNodeVersion();
  const depsOk = checkDependencies();
  const toolsOk = checkRequiredTools();
  const iconsOk = checkIconFiles();
  
  log('');
  log('Environment check complete:');
  log(`- Node.js version: ${nodeOk ? '✅ OK' : '⚠️ Warning'}`);
  log(`- Dependencies: ${depsOk ? '✅ OK' : '❌ Missing'}`);
  log(`- System tools: ${toolsOk ? '✅ OK' : '❌ Missing'}`);
  log(`- Icon files: ${iconsOk ? '✅ OK' : '⚠️ Need fixing'}`);
  
  if (depsOk && toolsOk) {
    success('Environment is ready for building!');
    process.exit(0);
  } else {
    error('Please fix the issues above before building.');
    process.exit(1);
  }
}

// Run the main function
main().catch(err => {
  error(`Unexpected error: ${err.message}`);
  process.exit(1);
}); 