'use strict';

const { determineIsDev, resolveProjectRoot } = require('../../electron/platform-utils');

describe('electron/platform-utils', () => {
  describe('determineIsDev()', () => {
    it('prefers electron-is-dev when requireFn returns boolean', () => {
      const requireFn = vi.fn(() => true);
      const log = { log: vi.fn(), warn: vi.fn() };

      const isDev = determineIsDev({ requireFn, argv: [], env: {}, execPath: '/bin/electron', log });

      expect(isDev).toBe(true);
      expect(requireFn).toHaveBeenCalledWith('electron-is-dev');
    });

    it('falls back to --dev flag when electron-is-dev unavailable', () => {
      const requireFn = vi.fn(() => {
        throw new Error('missing');
      });

      const isDev = determineIsDev({ requireFn, argv: ['node', 'x', '--dev'], env: {}, execPath: '', log: { log: vi.fn(), warn: vi.fn() } });
      expect(isDev).toBe(true);
    });

    it('falls back to NODE_ENV=development', () => {
      const requireFn = vi.fn(() => {
        throw new Error('missing');
      });

      const isDev = determineIsDev({ requireFn, argv: [], env: { NODE_ENV: 'development' }, execPath: '', log: { log: vi.fn(), warn: vi.fn() } });
      expect(isDev).toBe(true);
    });

    it('uses execPath heuristic for electron dev binary', () => {
      const requireFn = vi.fn(() => {
        throw new Error('missing');
      });

      const isDev = determineIsDev({ requireFn, argv: [], env: {}, execPath: '/usr/local/bin/electron', log: { log: vi.fn(), warn: vi.fn() } });
      expect(isDev).toBe(true);
    });

    it('returns false when no dev signals present', () => {
      const requireFn = vi.fn(() => {
        throw new Error('missing');
      });

      const isDev = determineIsDev({ requireFn, argv: [], env: { NODE_ENV: 'production' }, execPath: '/Applications/App.app/Contents/MacOS/App', log: { log: vi.fn(), warn: vi.fn() } });
      expect(isDev).toBe(false);
    });
  });

  describe('resolveProjectRoot()', () => {
    it('returns appPath in dev mode', () => {
      const root = resolveProjectRoot({ isDev: true, appPath: '/repo', platform: 'darwin', join: (...p) => p.join('/'), existsSync: () => false, log: { log: vi.fn() } });
      expect(root).toBe('/repo');
    });

    it('uses resourcesPath on non-darwin production', () => {
      const root = resolveProjectRoot({
        isDev: false,
        appPath: '/app',
        platform: 'win32',
        resourcesPath: 'C:/resources',
        exePath: 'C:/app.exe',
        join: (...p) => p.join('/'),
        existsSync: () => true,
        log: { log: vi.fn() }
      });
      expect(root).toBe('C:/resources');
    });

    it('on darwin: uses appPath when it already contains .app/Contents/Resources', () => {
      const root = resolveProjectRoot({
        isDev: false,
        appPath: '/Applications/X.app/Contents/Resources',
        platform: 'darwin',
        resourcesPath: '/ignored',
        exePath: '/Applications/X.app/Contents/MacOS/X',
        join: (...p) => p.join('/'),
        existsSync: () => true,
        log: { log: vi.fn() }
      });

      expect(root).toBe('/Applications/X.app/Contents/Resources');
    });

    it('on darwin: falls back to exePath Resources when appPath/resources missing', () => {
      const existsSync = vi.fn((p) => p.includes('/Applications/X.app/Contents/Resources'));
      const join = (...p) => p.join('/');

      const root = resolveProjectRoot({
        isDev: false,
        appPath: '/somewhere',
        platform: 'darwin',
        resourcesPath: null,
        exePath: '/Applications/X.app/Contents/MacOS/X',
        join,
        existsSync,
        log: { log: vi.fn() }
      });

      expect(root).toContain('/Applications/X.app/Contents/MacOS/X/../../Resources');
    });

    it('on darwin: throws descriptive error when exePath/defaultExePath not provided in fallback path', () => {
      const existsSync = vi.fn(() => false); // Force fallback path
      const join = (...p) => p.join('/');

      expect(() => {
        resolveProjectRoot({
          isDev: false,
          appPath: '/somewhere',
          platform: 'darwin',
          resourcesPath: null,
          exePath: null,
          defaultExePath: null,
          join,
          existsSync,
          log: { log: vi.fn() }
        });
      }).toThrow(/exePath or defaultExePath must be provided/);
    });
  });
});
