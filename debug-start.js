/**
 * Debug start script - helps diagnose issues with the startup process
 */

const fs = require('fs');
const path = require('path');
const { execSync, spawnSync } = require('child_process');

// Utility functions
function printHeader(text) {
  console.log('\n' + '='.repeat(80));
  console.log(` ${text} `);
  console.log('='.repeat(80) + '\n');
}

function printSuccess(message) {
  console.log(`\x1b[32m✓ ${message}\x1b[0m`);
}

function printError(message) {
  console.log(`\x1b[31m✗ ${message}\x1b[0m`);
}

function printWarning(message) {
  console.log(`\x1b[33m! ${message}\x1b[0m`);
}

function printInfo(message) {
  console.log(`\x1b[36mi ${message}\x1b[0m`);
}

// System Information
function checkSystem() {
  printHeader("SYSTEM INFORMATION");
  
  // OS information
  console.log("Operating System:");
  console.log(`  Platform: ${process.platform}`);
  console.log(`  Architecture: ${process.arch}`);
  console.log(`  Node.js: ${process.version}`);
  
  // Check for correct architecture support
  if (process.platform === 'darwin' && process.arch === 'arm64') {
    printInfo("Running on Apple Silicon (M1/M2) Mac");
  } else if (process.platform === 'darwin') {
    printInfo("Running on Intel Mac");
  } else if (process.platform === 'win32') {
    printInfo("Running on Windows");
  } else {
    printWarning(`Running on ${process.platform} (${process.arch}) - might have limited testing`);
  }
}

// Check Python
function checkPython() {
  printHeader("PYTHON CHECK");
  
  // Check for .python-path file
  const pythonPathFile = path.join(__dirname, '.python-path');
  if (fs.existsSync(pythonPathFile)) {
    const pythonPath = fs.readFileSync(pythonPathFile, 'utf8').trim();
    printInfo(`Found .python-path file pointing to: ${pythonPath}`);
    
    try {
      const result = spawnSync(pythonPath, ['--version']);
      if (result.status === 0) {
        printSuccess(`Python check successful: ${result.stdout.toString().trim()}`);
      } else {
        printError(`Python check failed with exit code ${result.status}`);
        printError(`Error: ${result.stderr.toString()}`);
        
        // Suggest fix
        printInfo("Try running: chmod +x $(which python3) to fix permissions");
      }
    } catch (err) {
      printError(`Failed to execute Python: ${err.message}`);
    }
  } else {
    printInfo("No .python-path file found, checking system Python");
    
    // Try python3 first on macOS/Linux
    if (process.platform !== 'win32') {
      try {
        const result = spawnSync('python3', ['--version']);
        if (result.status === 0) {
          printSuccess(`Python3 available: ${result.stdout.toString().trim()}`);
          printInfo("Creating .python-path file with 'python3'");
          fs.writeFileSync(pythonPathFile, 'python3');
        } else {
          printWarning("python3 command failed, will try python");
        }
      } catch (err) {
        printWarning(`python3 not found: ${err.message}`);
      }
    }
    
    // Try python as fallback
    try {
      const result = spawnSync('python', ['--version']);
      if (result.status === 0) {
        printSuccess(`Python available: ${result.stdout.toString().trim()}`);
        if (!fs.existsSync(pythonPathFile)) {
          printInfo("Creating .python-path file with 'python'");
          fs.writeFileSync(pythonPathFile, 'python');
        }
      } else {
        printError(`Python check failed with exit code ${result.status}`);
        printError(`Error: ${result.stderr.toString()}`);
      }
    } catch (err) {
      printError(`Python not found: ${err.message}`);
      printError("Please install Python 3.x and ensure it's in your PATH");
    }
  }
  
  // Check python modules
  printInfo("Checking Python modules...");
  
  try {
    const pythonCmd = fs.existsSync(pythonPathFile) 
      ? fs.readFileSync(pythonPathFile, 'utf8').trim()
      : (process.platform !== 'win32' ? 'python3' : 'python');
    
    const modules = ['aiohttp', 'prometheus_client', 'psutil'];
    
    for (const module of modules) {
      try {
        const result = spawnSync(pythonCmd, ['-c', `import ${module}; print(f"${module} version: {${module}.__version__}")`]);
        if (result.status === 0) {
          printSuccess(result.stdout.toString().trim());
        } else {
          printWarning(`Module ${module} check failed: ${result.stderr.toString().trim()}`);
        }
      } catch (err) {
        printWarning(`Module ${module} check error: ${err.message}`);
      }
    }
  } catch (err) {
    printError(`Failed to check Python modules: ${err.message}`);
  }
}

// Check Docker
function checkDocker() {
  printHeader("DOCKER CHECK");
  
  try {
    const result = spawnSync('docker', ['--version']);
    if (result.status === 0) {
      printSuccess(`Docker available: ${result.stdout.toString().trim()}`);
      
      // Check docker-compose as well
      try {
        const composeResult = spawnSync('docker-compose', ['--version']);
        if (composeResult.status === 0) {
          printSuccess(`Docker Compose available: ${composeResult.stdout.toString().trim()}`);
        } else {
          printError(`Docker Compose check failed: ${composeResult.stderr.toString().trim()}`);
        }
      } catch (err) {
        printError(`Docker Compose not found: ${err.message}`);
      }
    } else {
      printError(`Docker check failed: ${result.stderr.toString().trim()}`);
    }
  } catch (err) {
    printError(`Docker not found: ${err.message}`);
    printError("Please install Docker Desktop from https://www.docker.com/products/docker-desktop");
  }
}

// Check build outputs
function checkBuildOutputs() {
  printHeader("BUILD OUTPUTS");
  
  const distDir = path.join(__dirname, 'dist');
  if (!fs.existsSync(distDir)) {
    printInfo("No 'dist' directory found - app has not been built yet");
    return;
  }
  
  printSuccess("Found 'dist' directory");
  
  // Check for Mac builds
  if (process.platform === 'darwin') {
    const macArmDir = path.join(distDir, 'mac-arm64');
    const macX64Dir = path.join(distDir, 'mac');
    
    if (fs.existsSync(macArmDir)) {
      const appPath = path.join(macArmDir, 'Bluesky Notifications Dashboard.app');
      if (fs.existsSync(appPath)) {
        printSuccess(`Found ARM64 Mac app: ${appPath}`);
      } else {
        printWarning(`ARM64 directory exists but app not found`);
      }
    } else {
      printInfo("No ARM64 Mac build found");
    }
    
    if (fs.existsSync(macX64Dir)) {
      const appPath = path.join(macX64Dir, 'Bluesky Notifications Dashboard.app');
      if (fs.existsSync(appPath)) {
        printSuccess(`Found Intel Mac app: ${appPath}`);
      } else {
        printWarning(`Intel Mac directory exists but app not found`);
      }
    } else {
      printInfo("No Intel Mac build found");
    }
  }
  
  // Check for Windows builds
  if (process.platform === 'win32') {
    const winDir = path.join(distDir, 'win-unpacked');
    if (fs.existsSync(winDir)) {
      const exePath = path.join(winDir, 'Bluesky Notifications Dashboard.exe');
      if (fs.existsSync(exePath)) {
        printSuccess(`Found Windows app: ${exePath}`);
      } else {
        printWarning(`Windows directory exists but exe not found`);
      }
    } else {
      printInfo("No Windows build found");
    }
  }
}

// Full check
function runAllChecks() {
  console.log("Running comprehensive startup diagnostics...\n");
  
  checkSystem();
  checkPython();
  checkDocker();
  checkBuildOutputs();
  
  printHeader("SUMMARY");
  console.log("Diagnostic check complete. If any issues were found, review the logs above.");
  console.log("For further assistance, refer to the README.md file or open an issue on GitHub.");
}

// Run the checks
runAllChecks(); 