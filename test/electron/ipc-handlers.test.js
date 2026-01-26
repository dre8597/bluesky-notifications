'use strict';

const { createIpcHandlers } = require('../../electron/ipc-handlers');

describe('electron/ipc-handlers', () => {
  it('open-external: only allows http/https', () => {
    const shell = { openExternal: vi.fn() };
    const handlers = createIpcHandlers({
      app: { quit: vi.fn() },
      shell,
      getMainWindow: () => null,
      loadDashboard: vi.fn(),
      restartServices: vi.fn(),
      stopServices: vi.fn(),
      setIsShuttingDown: vi.fn(),
      log: { error: vi.fn() }
    });

    handlers['open-external'](null, 'file:///etc/passwd');
    handlers['open-external'](null, 'javascript:alert(1)');
    handlers['open-external'](null, 'https://example.com');
    handlers['open-external'](null, 'http://example.com');

    expect(shell.openExternal).toHaveBeenCalledTimes(2);
    expect(shell.openExternal).toHaveBeenCalledWith('https://example.com');
    expect(shell.openExternal).toHaveBeenCalledWith('http://example.com');
  });

  it('app:reload prefers loadDashboard if provided', async () => {
    const loadDashboard = vi.fn(async () => undefined);
    const win = { reload: vi.fn() };

    const handlers = createIpcHandlers({
      app: { quit: vi.fn() },
      shell: { openExternal: vi.fn() },
      getMainWindow: () => win,
      loadDashboard,
      restartServices: vi.fn(),
      stopServices: vi.fn(),
      setIsShuttingDown: vi.fn(),
      log: { error: vi.fn() }
    });

    await handlers['app:reload']();

    expect(loadDashboard).toHaveBeenCalledTimes(1);
    expect(win.reload).not.toHaveBeenCalled();
  });

  it('app:reload falls back to window.reload when loadDashboard missing', async () => {
    const win = { reload: vi.fn(() => undefined) };

    const handlers = createIpcHandlers({
      app: { quit: vi.fn() },
      shell: { openExternal: vi.fn() },
      getMainWindow: () => win,
      // loadDashboard omitted
      restartServices: vi.fn(),
      stopServices: vi.fn(),
      setIsShuttingDown: vi.fn(),
      log: { error: vi.fn() }
    });

    await handlers['app:reload']();
    expect(win.reload).toHaveBeenCalledTimes(1);
  });

  it('app:restart awaits restartServices', async () => {
    const restartServices = vi.fn(async () => undefined);

    const handlers = createIpcHandlers({
      app: { quit: vi.fn() },
      shell: { openExternal: vi.fn() },
      getMainWindow: () => null,
      loadDashboard: vi.fn(),
      restartServices,
      stopServices: vi.fn(),
      setIsShuttingDown: vi.fn(),
      log: { error: vi.fn() }
    });

    await handlers['app:restart']();
    expect(restartServices).toHaveBeenCalledTimes(1);
  });

  it('app:quit sets shuttingDown, awaits stopServices, then calls app.quit', async () => {
    const quit = vi.fn();
    const stopServices = vi.fn(async () => undefined);
    const setIsShuttingDown = vi.fn();

    const handlers = createIpcHandlers({
      app: { quit },
      shell: { openExternal: vi.fn() },
      getMainWindow: () => null,
      loadDashboard: vi.fn(),
      restartServices: vi.fn(),
      stopServices,
      setIsShuttingDown,
      log: { error: vi.fn() }
    });

    await handlers['app:quit']();

    expect(setIsShuttingDown).toHaveBeenCalledWith(true);
    expect(stopServices).toHaveBeenCalledTimes(1);
    expect(quit).toHaveBeenCalledTimes(1);
  });

  it('does not throw if stopServices throws (still quits)', async () => {
    const quit = vi.fn();
    const stopServices = vi.fn(async () => {
      throw new Error('boom');
    });

    const handlers = createIpcHandlers({
      app: { quit },
      shell: { openExternal: vi.fn() },
      getMainWindow: () => null,
      loadDashboard: vi.fn(),
      restartServices: vi.fn(),
      stopServices,
      setIsShuttingDown: vi.fn(),
      log: { error: vi.fn() }
    });

    await expect(handlers['app:quit']()).resolves.toBeUndefined();
    expect(quit).toHaveBeenCalledTimes(1);
  });
});
