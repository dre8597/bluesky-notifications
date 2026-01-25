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
    const pathUsed = env?.PATH || 'Not Set';
    throw new Error(
      `Could not find a working Docker Compose command (docker compose or docker-compose) using system PATH: ${pathUsed}\n\nUnderlying error for 'docker-compose': ${composeErr.message}`
    );
  }
}

module.exports = {
  detectDockerComposeCommand
};
