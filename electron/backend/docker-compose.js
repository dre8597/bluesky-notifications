'use strict';

/**
 * Determine the best Docker Compose invocation available on the host.
 *
 * DI-friendly: all side-effectful dependencies are injected.
 *
 * @returns {{ command: string, args: string[] }}
 */
function detectDockerComposeCommand({ execSync, env, log = console } = {}) {
  if (typeof execSync !== 'function') {
    throw new Error('detectDockerComposeCommand: execSync is required');
  }

  const options = { stdio: 'ignore' };
  if (env && typeof env === 'object') {
    options.env = env;
  }

  // Try 'docker compose' first.
  try {
    log?.log?.("[detectDockerComposeCommand] Trying: 'docker compose version'");
    execSync('docker compose version', options);
    log?.log?.('Using new docker compose syntax');
    return { command: 'docker', args: ['compose', 'up', '-d'] };
  } catch (err) {
    log?.warn?.(`Failed 'docker compose version': ${err.message}`);
  }

  // Fall back to legacy docker-compose.
  try {
    log?.log?.("[detectDockerComposeCommand] Trying: 'docker-compose --version'");
    execSync('docker-compose --version', options);
    log?.log?.('Using legacy docker-compose syntax');
    return { command: 'docker-compose', args: ['up', '-d'] };
  } catch (composeErr) {
    log?.warn?.(`Failed 'docker-compose --version': ${composeErr.message}`);
    const pathUsed = env?.PATH ?? process.env.PATH ?? 'Not Set';
    throw new Error(
      `Could not find a working Docker Compose command (docker compose or docker-compose) using system PATH: ${pathUsed}\n\nUnderlying error for 'docker-compose': ${composeErr.message}`
    );
  }
}

/**
 * Internal helper: wrap spawn in a Promise that resolves on exit code 0.
 * 
 * @param {Function} spawn - child_process.spawn
 * @param {string} cmd - command to run
 * @param {string[]} args - argument array
 * @param {Object} options - spawn options
 * @returns {Promise<void>} resolves on exit 0, rejects otherwise
 */
function runSpawn(spawn, cmd, args, options) {
  return new Promise((resolve, reject) => {
    const child = spawn(cmd, args, options);
    
    child.on('error', (err) => {
      reject(err);
    });
    
    child.on('exit', (code) => {
      if (code === 0) {
        resolve();
      } else {
        reject(new Error(`Command '${cmd} ${args.join(' ')}' exited with code ${code}`));
      }
    });
  });
}

/**
 * Determine the best Docker Compose invocation available on the host (async).
 *
 * DI-friendly: all side-effectful dependencies are injected.
 * Uses spawn for non-blocking execution.
 *
 * @param {Object} deps - Dependencies
 * @param {Function} deps.spawn - child_process.spawn
 * @param {Object} [deps.env] - Optional environment variables
 * @param {Object} [deps.log] - Optional logger (console-like)
 * @returns {Promise<{ command: string, args: string[] }>}
 */
async function detectDockerComposeCommandAsync({ spawn, env, log = console } = {}) {
  if (typeof spawn !== 'function') {
    throw new Error('detectDockerComposeCommandAsync: spawn is required');
  }

  const options = { stdio: 'ignore', windowsHide: true };
  if (env && typeof env === 'object') {
    options.env = env;
  }

  // Try 'docker compose' first.
  try {
    log?.log?.("[detectDockerComposeCommandAsync] Trying: 'docker compose version'");
    await runSpawn(spawn, 'docker', ['compose', 'version'], options);
    log?.log?.('[detectDockerComposeCommandAsync] Using new docker compose syntax');
    return { command: 'docker', args: ['compose', 'up', '-d'] };
  } catch (err) {
    const errMsg = err?.message || String(err);
    log?.warn?.(`[detectDockerComposeCommandAsync] Failed 'docker compose version': ${errMsg}`);
  }

  // Fall back to legacy docker-compose.
  try {
    log?.log?.("[detectDockerComposeCommandAsync] Trying: 'docker-compose --version'");
    await runSpawn(spawn, 'docker-compose', ['--version'], options);
    log?.log?.('[detectDockerComposeCommandAsync] Using legacy docker-compose syntax');
    return { command: 'docker-compose', args: ['up', '-d'] };
  } catch (composeErr) {
    const errMsg = composeErr?.message || String(composeErr);
    log?.warn?.(`[detectDockerComposeCommandAsync] Failed 'docker-compose --version': ${errMsg}`);
    const pathUsed = env?.PATH ?? process.env.PATH ?? 'Not Set';
    throw new Error(
      `Could not find a working Docker Compose command (docker compose or docker-compose) using system PATH: ${pathUsed}\n\nUnderlying error for 'docker-compose': ${errMsg}`
    );
  }
}

module.exports = {
  detectDockerComposeCommand,
  detectDockerComposeCommandAsync
};
