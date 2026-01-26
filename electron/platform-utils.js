'use strict';

/**
 * Determine whether we're running in development mode.
 * Pure/DI-friendly: callers provide argv/env/execPath and a require function.
 */
function determineIsDev({ requireFn, argv, env, execPath, log = console } = {}) {
  const safeArgv = Array.isArray(argv) ? argv : [];
  const safeEnv = env || {};
  const safeExecPath = typeof execPath === 'string' ? execPath : '';

  // Prefer electron-is-dev when available.
  try {
    if (typeof requireFn === 'function') {
      const value = requireFn('electron-is-dev');
      if (typeof value === 'boolean') {
        log?.log?.('Using electron-is-dev for development detection:', value);
        return value;
      }
    }
  } catch (err) {
    log?.warn?.('electron-is-dev not found, falling back to argv/env/execPath');
  }

  // Explicit flag wins.
  const hasDevFlag = safeArgv.some((a) => a === '--dev');
  if (hasDevFlag) {
    log?.log?.('--dev flag detected in process.argv');
    return true;
  }

  // NODE_ENV.
  const nodeEnv = safeEnv.NODE_ENV;
  const isDevFromEnv = nodeEnv === 'development';
  log?.log?.(`Checking NODE_ENV: ${nodeEnv}, isDev: ${isDevFromEnv}`);
  if (isDevFromEnv) return true;

  // Heuristic: electron binary path (mostly useful for local runs).
  const lowered = safeExecPath.toLowerCase();
  const isElectronDev = lowered.includes('electron') && !lowered.includes('.app');
  log?.log?.(`Checking execPath: ${lowered}, isElectronDev: ${isElectronDev}`);
  return isElectronDev;
}

/**
 * Resolve the effective project/resources root.
 *
 * In dev, this is typically the repo root (`app.getAppPath()`).
 * In production, this maps to the packaged resources directory.
 *
 * @param {string} [exePath] - The executable path (required for macOS production fallback).
 * @param {string} [defaultExePath] - Fallback executable path (DI-injected, replaces process.execPath).
 */
function resolveProjectRoot({
  isDev,
  appPath,
  platform,
  resourcesPath,
  exePath,
  defaultExePath,
  existsSync,
  join,
  log = console
} = {}) {
  const safeJoin =
    typeof join === 'function'
      ? join
      : (...parts) => {
          // Minimal join fallback that normalizes '.' and '..' segments.
          const filtered = parts.filter((p) => typeof p === 'string' && p.length > 0);
          if (filtered.length === 0) return '';

          const raw = filtered.join('/');
          const isPosixAbs = raw.startsWith('/');
          const segments = raw.split(/[\\/]+/);

          let prefix = '';
          if (segments[0] && /^[A-Za-z]:$/.test(segments[0])) {
            prefix = `${segments.shift()}/`;
          }
          if (isPosixAbs) {
            prefix = `/${prefix}`;
          }

          const out = [];
          for (const seg of segments) {
            if (!seg || seg === '.') continue;
            if (seg === '..') {
              if (out.length > 0 && out[out.length - 1] !== '..') {
                out.pop();
              } else {
                out.push('..');
              }
              continue;
            }
            out.push(seg);
          }
          return `${prefix}${out.join('/')}`;
        };
  const safeExistsSync = typeof existsSync === 'function' ? existsSync : () => false;

  if (isDev) {
    log?.log?.('Development mode - Using project root:', appPath);
    return appPath;
  }

  let resolved;

  if (platform === 'darwin') {
    log?.log?.('Production mode - Checking paths');

    if (typeof appPath === 'string' && appPath.includes('.app/Contents/Resources')) {
      resolved = appPath;
    } else {
      resolved = safeJoin(appPath, 'resources');
      if (!safeExistsSync(resolved)) {
        // Fallback to app bundle Resources path using injected exePath.
        const safeExePath = exePath || defaultExePath;
        if (safeExePath) {
          resolved = safeJoin(safeExePath, '..', '..', 'Resources');
        } else {
          throw new Error(
            'resolveProjectRoot: exePath or defaultExePath must be provided for macOS production mode. ' +
            'Pass app.getPath("exe") as exePath or inject a default via defaultExePath.'
          );
        }
      }
    }
  } else {
    resolved = resourcesPath || safeJoin(appPath, 'resources');
  }

  log?.log?.('Final resources path:', resolved);
  return resolved;
}

module.exports = {
  determineIsDev,
  resolveProjectRoot
};
