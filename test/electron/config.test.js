'use strict';

const { setupPythonEnvironment } = require('../../electron/config');

describe('electron/config setupPythonEnvironment()', () => {
  function makeFs({ existsMap = {}, fileMap = {} } = {}) {
    return {
      existsSync: (p) => Boolean(existsMap[p]),
      readFileSync: (p) => {
        if (!(p in fileMap)) throw new Error(`missing file: ${p}`);
        return fileMap[p];
      }
    };
  }

  it('throws if required params missing', async () => {
    await expect(setupPythonEnvironment()).rejects.toThrow(/projectRoot is required/i);
    await expect(setupPythonEnvironment({ projectRoot: '/x' })).rejects.toThrow(/fs and path are required/i);
    await expect(setupPythonEnvironment({ projectRoot: '/x', fs: {}, path: {} })).rejects.toThrow(/exec is required/i);
  });

  it('uses .python-path contents when present', async () => {
    const path = require('path');
    const projectRoot = '/repo';
    const pythonPathFile = path.join(projectRoot, '.python-path');

    const fs = makeFs({
      existsMap: {
        [pythonPathFile]: true,
        [path.join(projectRoot, 'start.py')]: true
      },
      fileMap: {
        [pythonPathFile]: 'custom-python\n'
      }
    });

    const result = await setupPythonEnvironment({
      projectRoot,
      isDev: false,
      platform: 'darwin',
      appPath: '/app',
      resourcesPath: '/resources',
      fs,
      path,
      exec: vi.fn().mockResolvedValue({ stdout: '', stderr: '' }),
      env: { FIREHOSE_DRY_RUN: '1' },
      log: { log: vi.fn(), warn: vi.fn() }
    });

    expect(result.pythonPath).toBe('custom-python');
    expect(result.firehoseDryRun).toBe('1');
    expect(result.errors).toEqual([]);
  });

  it('in dev mode, uses appPath/resources/start.py as primary and falls back to appPath/start.py', async () => {
    const path = require('path');
    const projectRoot = '/repo';
    const appPath = '/repo';

    const primary = path.join(appPath, 'resources', 'start.py');
    const fallback = path.join(appPath, 'start.py');

    const fs = makeFs({
      existsMap: {
        [primary]: false,
        [fallback]: true
      }
    });

    const result = await setupPythonEnvironment({
      projectRoot,
      isDev: true,
      platform: 'darwin',
      appPath,
      resourcesPath: null,
      fs,
      path,
      exec: vi.fn().mockResolvedValue({ stdout: 'python3', stderr: '' }),
      env: {},
      log: { log: vi.fn(), warn: vi.fn() }
    });

    expect(result.startScriptPath).toBe(fallback);
    expect(result.errors).toEqual([]);
  });

  it('reports error when start.py cannot be found anywhere', async () => {
    const path = require('path');
    const fs = makeFs({ existsMap: {} });

    const result = await setupPythonEnvironment({
      projectRoot: '/repo',
      isDev: false,
      platform: 'win32',
      appPath: '/app',
      resourcesPath: '/resources',
      fs,
      path,
      exec: vi.fn().mockResolvedValue({ stdout: '', stderr: '' }),
      env: {},
      log: { log: vi.fn(), warn: vi.fn() }
    });

    expect(result.errors.join('\n')).toMatch(/Start script not found/i);
    expect(result.checkedStartScriptPaths.length).toBeGreaterThanOrEqual(1);
  });

  it('in production, prefers bundled python runtime when present', async () => {
    const path = require('path');
    const projectRoot = '/repo';
    const resourcesPath = '/Resources';

    // setupPythonEnvironment() uses process.arch to select the folder.
    const bundledPython = path.join(
      resourcesPath,
      'python-runtime',
      `darwin-${process.arch}`,
      'python',
      'bin',
      'python3'
    );

    const fs = makeFs({
      existsMap: {
        [path.join(projectRoot, '.python-path')]: false,
        [bundledPython]: true,
        [path.join(projectRoot, 'start.py')]: true
      }
    });

    const result = await setupPythonEnvironment({
      projectRoot,
      isDev: false,
      platform: 'darwin',
      appPath: '/app',
      resourcesPath,
      fs,
      path,
      exec: vi.fn().mockResolvedValue({ stdout: '', stderr: '' }),
      env: {},
      log: { log: vi.fn(), warn: vi.fn() }
    });

    expect(result.pythonPath).toBe(bundledPython);
  });
});
