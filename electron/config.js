'use strict';

/**
 * Resolve Python executable + start.py path.
 * Returns data only; callers decide how to display errors.
 * @async
 */
async function setupPythonEnvironment({
  projectRoot,
  isDev,
  platform,
  appPath,
  resourcesPath,
  fs,
  path,
  exec,
  env,
  log = console
} = {}) {
  if (!projectRoot) {
    throw new Error('setupPythonEnvironment: projectRoot is required');
  }
  if (!fs || !path) {
    throw new Error('setupPythonEnvironment: fs and path are required');
  }
  if (!exec) {
    throw new Error('setupPythonEnvironment: exec is required');
  }

  if (typeof platform !== 'string' || platform.trim().length === 0) {
    throw new Error('setupPythonEnvironment: platform is required');
  }
  if (typeof appPath !== 'string' || appPath.trim().length === 0) {
    throw new Error('setupPythonEnvironment: appPath is required');
  }

  const errors = [];
  const warnings = [];

  // 1) Python executable
  const pythonPathFile = path.join(projectRoot, '.python-path');
  let pythonExecutable = 'python3';

  log?.log?.(`Initial Python executable value: ${pythonExecutable}`);
  log?.log?.(`Project root: ${projectRoot}`);
  log?.log?.(`Python path file: ${pythonPathFile}`);

  try {
    if (fs.existsSync(pythonPathFile)) {
      const fromFile = fs.readFileSync(pythonPathFile, 'utf8').trim();
      if (fromFile) {
        pythonExecutable = fromFile;
        log?.log?.(`Using Python from .python-path file: ${pythonExecutable}`);
      } else {
        warnings.push('.python-path exists but is empty; using default python3');
      }
    } else {
      // In production, prefer a bundled Python runtime shipped under:
      //   Resources/python-runtime/<platform>-<arch>/python/...
      // The prepare script stages this into ./python-runtime for electron-builder.
      if (!isDev) {
        const runtimeFolder = `${platform}-${process.arch}`;
        const bundledRoot = resourcesPath ? path.join(resourcesPath, 'python-runtime', runtimeFolder) : null;
        const bundledPython = bundledRoot
          ? (platform === 'win32'
              ? path.join(bundledRoot, 'python', 'python.exe')
              : path.join(bundledRoot, 'python', 'bin', 'python3'))
          : null;

        if (bundledPython && fs.existsSync(bundledPython)) {
          pythonExecutable = bundledPython;
          log?.log?.(`Using bundled Python runtime: ${pythonExecutable}`);
        }
      }

      // If we didn't resolve a bundled python, fall back to system Python.
      if (pythonExecutable === 'python3' || isDev) {
        if (platform === 'darwin') {
          try {
            await exec('which python3', { stdio: 'pipe' });
            pythonExecutable = 'python3';
            log?.log?.('Found python3 on macOS, using it as default');
          } catch (error) {
            // Keep python3 as default.
            warnings.push('python3 not found via `which`; using python3 anyway');
            pythonExecutable = 'python3';
          }
        } else {
          pythonExecutable = platform === 'win32' ? 'python.exe' : 'python3';
        }
      }
    }
  } catch (err) {
    errors.push(`Failed to resolve Python executable: ${err.message}`);
  }

  log?.log?.(`Using Python: ${pythonExecutable}`);

  // 2) start.py path
  let startScriptPath;
  if (isDev) {
    startScriptPath = path.join(appPath, 'resources', 'start.py');
    log?.log?.(`Looking for start.py in development mode at: ${startScriptPath}`);
  } else {
    startScriptPath = path.join(projectRoot, 'start.py');
    log?.log?.(`Looking for start.py in production mode at: ${startScriptPath}`);
  }

  const checkedStartScriptPaths = [startScriptPath];

  if (!fs.existsSync(startScriptPath)) {
    log?.warn?.(`Start script not found at primary location: ${startScriptPath}, trying fallbacks...`);

    const fallbackPaths = [
      path.join(appPath, 'start.py'),
      path.join(projectRoot, 'start.py'),
      resourcesPath ? path.join(resourcesPath, 'start.py') : null,
      resourcesPath ? path.join(resourcesPath, 'app', 'start.py') : null,
      path.join(appPath, '..', 'start.py')
    ].filter(Boolean);

    for (const tryPath of fallbackPaths) {
      checkedStartScriptPaths.push(tryPath);
      log?.log?.(`Checking fallback path: ${tryPath}`);
      if (fs.existsSync(tryPath)) {
        log?.log?.(`Found start.py at fallback location: ${tryPath}`);
        startScriptPath = tryPath;
        break;
      }
    }
  }

  log?.log?.(`Final Start script path: ${startScriptPath}`);

  if (!fs.existsSync(startScriptPath)) {
    errors.push(`Start script not found at: ${startScriptPath}`);
  }

  // Optional: carry through FIREHOSE_DRY_RUN without reading process.env internally.
  const firehoseDryRun = env?.FIREHOSE_DRY_RUN;

  return {
    pythonPath: pythonExecutable,
    appPath: projectRoot,
    startScriptPath,
    firehoseDryRun,
    checkedStartScriptPaths,
    warnings,
    errors
  };
}

module.exports = {
  setupPythonEnvironment
};
