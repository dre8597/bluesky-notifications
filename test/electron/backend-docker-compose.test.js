'use strict';

const { detectDockerComposeCommand } = require('../../electron/backend/docker-compose');

describe('electron/backend/docker-compose', () => {
  it('throws if execSync is not provided', () => {
    expect(() => detectDockerComposeCommand()).toThrow(/execSync is required/i);
  });

  it("prefers 'docker compose' when available", () => {
    const execSync = vi.fn();
    const log = { log: vi.fn(), warn: vi.fn() };

    const result = detectDockerComposeCommand({ execSync, env: { PATH: '/bin' }, log });

    expect(execSync).toHaveBeenCalledWith('docker compose version', expect.any(Object));
    expect(result).toEqual({ command: 'docker', args: ['compose', 'up', '-d'] });
  });

  it("falls back to 'docker-compose' when 'docker compose' fails", () => {
    const execSync = vi
      .fn()
      .mockImplementationOnce(() => {
        throw new Error('no docker');
      })
      .mockImplementationOnce(() => undefined);

    const log = { log: vi.fn(), warn: vi.fn() };

    const result = detectDockerComposeCommand({ execSync, env: { PATH: '/usr/bin' }, log });

    expect(execSync).toHaveBeenNthCalledWith(1, 'docker compose version', expect.any(Object));
    expect(execSync).toHaveBeenNthCalledWith(2, 'docker-compose --version', expect.any(Object));
    expect(result).toEqual({ command: 'docker-compose', args: ['up', '-d'] });
  });

  it('throws with helpful message when neither command works (includes PATH)', () => {
    const execSync = vi
      .fn()
      .mockImplementationOnce(() => {
        throw new Error('no docker');
      })
      .mockImplementationOnce(() => {
        throw new Error('no docker-compose');
      });

    expect(() =>
      detectDockerComposeCommand({
        execSync,
        env: { PATH: '/custom/path' },
        log: { log: vi.fn(), warn: vi.fn() }
      })
    ).toThrow(/system PATH: \/custom\/path/i);
  });

  it('passes env through to execSync options when provided', () => {
    const execSync = vi.fn();
    const env = { PATH: '/bin', FOO: 'bar' };

    detectDockerComposeCommand({ execSync, env, log: { log: vi.fn(), warn: vi.fn() } });

    const options = execSync.mock.calls[0][1];
    expect(options).toMatchObject({ stdio: 'ignore', env });
  });
});
