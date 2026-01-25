'use strict';

const { detectDockerComposeCommandAsync } = require('../../electron/backend/docker-compose');
const { EventEmitter } = require('events');

/**
 * Create a spawn stub that returns an EventEmitter-like child process.
 * Emits 'exit' events asynchronously with configurable exit codes.
 *
 * @param {Object} options
 * @param {number} [options.firstExitCode=0] - Exit code for the first spawn call
 * @param {number} [options.secondExitCode=0] - Exit code for the second spawn call
 * @returns {Function} Mock spawn function
 */
function makeSpawnStub({ firstExitCode = 0, secondExitCode = 0 } = {}) {
  let callCount = 0;
  
  return vi.fn((cmd, args, options) => {
    callCount += 1;
    const exitCode = callCount === 1 ? firstExitCode : secondExitCode;
    const child = new EventEmitter();
    
    // Emit exit event asynchronously to simulate real process behavior
    setTimeout(() => {
      child.emit('exit', exitCode);
    }, 0);
    
    return child;
  });
}

describe('electron/backend/docker-compose', () => {
  it('throws if spawn is not provided', async () => {
    // Async function throws synchronously, which rejects the returned Promise
    await expect(detectDockerComposeCommandAsync()).rejects.toThrow(/spawn is required/i);
  });

  it("prefers 'docker compose' when available", async () => {
    const spawn = makeSpawnStub({ firstExitCode: 0 });
    const log = { log: vi.fn(), warn: vi.fn() };

    const result = await detectDockerComposeCommandAsync({ spawn, env: { PATH: '/bin' }, log });

    expect(spawn).toHaveBeenCalledWith('docker', ['compose', 'version'], expect.any(Object));
    expect(result).toEqual({ command: 'docker', args: ['compose', 'up', '-d'] });
  });

  it("falls back to 'docker-compose' when 'docker compose' fails", async () => {
    const spawn = makeSpawnStub({ firstExitCode: 1, secondExitCode: 0 });
    const log = { log: vi.fn(), warn: vi.fn() };

    const result = await detectDockerComposeCommandAsync({ spawn, env: { PATH: '/usr/bin' }, log });

    expect(spawn).toHaveBeenNthCalledWith(1, 'docker', ['compose', 'version'], expect.any(Object));
    expect(spawn).toHaveBeenNthCalledWith(2, 'docker-compose', ['--version'], expect.any(Object));
    expect(result).toEqual({ command: 'docker-compose', args: ['up', '-d'] });
  });

  it('throws with helpful message when neither command works (includes PATH)', async () => {
    const spawn = makeSpawnStub({ firstExitCode: 1, secondExitCode: 1 });

    await expect(
      detectDockerComposeCommandAsync({
        spawn,
        env: { PATH: '/custom/path' },
        log: { log: vi.fn(), warn: vi.fn() }
      })
    ).rejects.toThrow(/system PATH: \/custom\/path/i);
  });

  it('passes env through to spawn options when provided', async () => {
    const spawn = makeSpawnStub({ firstExitCode: 0 });
    const env = { PATH: '/bin', FOO: 'bar' };

    await detectDockerComposeCommandAsync({ spawn, env, log: { log: vi.fn(), warn: vi.fn() } });

    const options = spawn.mock.calls[0][2];
    expect(options).toMatchObject({ stdio: 'ignore', env });
  });
});
