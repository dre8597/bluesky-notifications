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

  it('throws if required params missing', () => {
    expect(() => setupPythonEnvironment()).toThrow(/projectRoot is required/i);
    expect(() => setupPythonEnvironment({ projectRoot: '/x' })).toThrow(/fs and path are required/i);
  });

  it('uses .python-path contents when present', () => {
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

    const result = setupPythonEnvironment({
      projectRoot,
      isDev: false,
      platform: 'darwin',
      appPath: '/app',
      resourcesPath: '/resources',
      fs,
      path,
      execSync: vi.fn(),
      env: { FIREHOSE_DRY_RUN: '1' },
      log: { log: vi.fn(), warn: vi.fn() }
    });

    expect(result.pythonPath).toBe('custom-python');
    expect(result.firehoseDryRun).toBe('1');
    expect(result.errors).toEqual([]);
  });

  it('in dev mode, uses appPath/resources/start.py as primary and falls back to appPath/start.py', () => {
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

    const result = setupPythonEnvironment({
      projectRoot,
      isDev: true,
      platform: 'darwin',
      appPath,
      resourcesPath: null,
      fs,
      path,
      execSync: vi.fn(() => 'python3'),
      env: {},
      log: { log: vi.fn(), warn: vi.fn() }
    });

    expect(result.startScriptPath).toBe(fallback);
    expect(result.errors).toEqual([]);
  });

  it('reports error when start.py cannot be found anywhere', () => {
    const path = require('path');
    const fs = makeFs({ existsMap: {} });

    const result = setupPythonEnvironment({
      projectRoot: '/repo',
      isDev: false,
      platform: 'win32',
      appPath: '/app',
      resourcesPath: '/resources',
      fs,
      path,
      execSync: vi.fn(),
      env: {},
      log: { log: vi.fn(), warn: vi.fn() }
    });

    expect(result.errors.join('\n')).toMatch(/Start script not found/i);
    expect(result.checkedStartScriptPaths.length).toBeGreaterThanOrEqual(1);
  });
});
