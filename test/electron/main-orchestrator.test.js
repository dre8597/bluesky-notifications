'use strict';

const { createMainOrchestrator } = require('../../electron/main-orchestrator');

describe('electron/main-orchestrator', () => {
  function makeApp() {
    const listeners = new Map();
    return {
      whenReady: () => Promise.resolve(),
      on: (evt, cb) => listeners.set(evt, cb),
      getAppPath: () => '/app',
      getPath: () => '/exe',
      quit: vi.fn(),
      __listeners: listeners
    };
  }

  it('onReady: creates window, registers IPC, and starts backend when not E2E', async () => {
    const app = makeApp();
    const BrowserWindow = { getAllWindows: () => [] };

    const createWindow = vi.fn();
    const registerIpcHandlers = vi.fn();
    const startBackend = vi.fn();

    const orchestrator = createMainOrchestrator({
      app,
      BrowserWindow,
      fs: { existsSync: () => false, readdirSync: () => [] },
      path: require('path'),
      platform: 'darwin',
      env: {},
      dirname: __dirname,
      getIsShuttingDown: () => false,
      setIsShuttingDown: vi.fn(),
      getProjectRoot: () => '/repo',
      setProjectRoot: vi.fn(),
      createWindow,
      registerIpcHandlers,
      startBackend,
      stopServices: vi.fn(async () => undefined),
      log: { log: vi.fn(), warn: vi.fn(), error: vi.fn() }
    });

    await orchestrator.onReady();

    expect(createWindow).toHaveBeenCalledTimes(1);
    expect(registerIpcHandlers).toHaveBeenCalledTimes(1);
    expect(startBackend).toHaveBeenCalledTimes(1);
  });

  it('onReady: skips backend in E2E mode', async () => {
    const app = makeApp();
    const BrowserWindow = { getAllWindows: () => [] };

    const startBackend = vi.fn();

    const orchestrator = createMainOrchestrator({
      app,
      BrowserWindow,
      fs: { existsSync: () => false, readdirSync: () => [] },
      path: require('path'),
      platform: 'darwin',
      env: { PLAYWRIGHT_E2E: '1' },
      dirname: __dirname,
      getIsShuttingDown: () => false,
      setIsShuttingDown: vi.fn(),
      getProjectRoot: () => '/repo',
      setProjectRoot: vi.fn(),
      createWindow: vi.fn(),
      registerIpcHandlers: vi.fn(),
      startBackend,
      stopServices: vi.fn(async () => undefined),
      log: { log: vi.fn(), warn: vi.fn(), error: vi.fn() }
    });

    await orchestrator.onReady();
    expect(startBackend).not.toHaveBeenCalled();
  });

  it('onWindowAllClosed: on non-darwin stops services then quits', async () => {
    const app = makeApp();
    const BrowserWindow = { getAllWindows: () => [] };

    const stopServices = vi.fn(async () => undefined);
    const setIsShuttingDown = vi.fn();

    const orchestrator = createMainOrchestrator({
      app,
      BrowserWindow,
      fs: { existsSync: () => false, readdirSync: () => [] },
      path: require('path'),
      platform: 'win32',
      env: {},
      dirname: __dirname,
      getIsShuttingDown: () => false,
      setIsShuttingDown,
      getProjectRoot: () => '/repo',
      setProjectRoot: vi.fn(),
      createWindow: vi.fn(),
      registerIpcHandlers: vi.fn(),
      startBackend: vi.fn(),
      stopServices,
      log: { log: vi.fn(), warn: vi.fn(), error: vi.fn() }
    });

    orchestrator.onWindowAllClosed();

    // allow promise chain to settle
    await Promise.resolve();

    expect(setIsShuttingDown).toHaveBeenCalledWith(true);
    expect(stopServices).toHaveBeenCalledTimes(1);
    expect(app.quit).toHaveBeenCalledTimes(1);
  });

  it('onBeforeQuit: when not shutting down, prevents default and stops services then quits', async () => {
    const app = makeApp();
    const BrowserWindow = { getAllWindows: () => [] };

    let shuttingDown = false;
    const getIsShuttingDown = () => shuttingDown;
    const setIsShuttingDown = (v) => {
      shuttingDown = v;
    };

    const stopServices = vi.fn(async () => undefined);

    const orchestrator = createMainOrchestrator({
      app,
      BrowserWindow,
      fs: { existsSync: () => false, readdirSync: () => [] },
      path: require('path'),
      platform: 'darwin',
      env: {},
      dirname: __dirname,
      getIsShuttingDown,
      setIsShuttingDown,
      getProjectRoot: () => '/repo',
      setProjectRoot: vi.fn(),
      createWindow: vi.fn(),
      registerIpcHandlers: vi.fn(),
      startBackend: vi.fn(),
      stopServices,
      log: { log: vi.fn(), warn: vi.fn(), error: vi.fn() }
    });

    const event = { preventDefault: vi.fn() };

    await orchestrator.onBeforeQuit(event);

    expect(event.preventDefault).toHaveBeenCalledTimes(1);
    expect(stopServices).toHaveBeenCalledTimes(1);
    expect(app.quit).toHaveBeenCalledTimes(1);
  });

  it('onBeforeQuit: in E2E, quits immediately and does not stop services', async () => {
    const app = makeApp();
    const BrowserWindow = { getAllWindows: () => [] };

    const stopServices = vi.fn(async () => undefined);

    let shuttingDown = false;
    const event = { preventDefault: vi.fn() };

    const orchestrator = createMainOrchestrator({
      app,
      BrowserWindow,
      fs: { existsSync: () => false, readdirSync: () => [] },
      path: require('path'),
      platform: 'darwin',
      env: { PLAYWRIGHT_E2E: '1' },
      dirname: __dirname,
      getIsShuttingDown: () => shuttingDown,
      setIsShuttingDown: (v) => {
        shuttingDown = v;
      },
      getProjectRoot: () => '/repo',
      setProjectRoot: vi.fn(),
      createWindow: vi.fn(),
      registerIpcHandlers: vi.fn(),
      startBackend: vi.fn(),
      stopServices,
      log: { log: vi.fn(), warn: vi.fn(), error: vi.fn() }
    });

    await orchestrator.onBeforeQuit(event);

    expect(stopServices).not.toHaveBeenCalled();
    expect(app.quit).toHaveBeenCalledTimes(1);
  });
});
