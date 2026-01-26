'use strict';

const {
  VALID_SEND_CHANNELS,
  VALID_RECEIVE_CHANNELS,
  createPreloadApi,
  registerPreloadBridge
} = require('../../electron/preload-bridge');

describe('electron/preload-bridge', () => {
  it('createPreloadApi throws without ipcRenderer', () => {
    expect(() => createPreloadApi()).toThrow(/ipcRenderer is required/i);
  });

  it('send only allows whitelisted channels', () => {
    const ipcRenderer = { send: vi.fn(), on: vi.fn() };
    const api = createPreloadApi({ ipcRenderer });

    // allowed
    VALID_SEND_CHANNELS.forEach((ch) => api.send(ch, 'x'));
    // not allowed
    api.send('nope', 'x');

    expect(ipcRenderer.send).toHaveBeenCalledTimes(VALID_SEND_CHANNELS.length);
  });

  it('receive only allows whitelisted channels and strips event arg', () => {
    let handler;
    const ipcRenderer = {
      send: vi.fn(),
      on: vi.fn((_ch, fn) => {
        handler = fn;
      })
    };

    const api = createPreloadApi({ ipcRenderer });
    const cb = vi.fn();

    api.receive('nope', cb);
    expect(ipcRenderer.on).not.toHaveBeenCalled();

    api.receive(VALID_RECEIVE_CHANNELS[0], cb);
    expect(ipcRenderer.on).toHaveBeenCalledTimes(1);

    handler({ sender: 'secret' }, 1, 2, 3);
    expect(cb).toHaveBeenCalledWith(1, 2, 3);
  });

  it('registerPreloadBridge registers electron api under window.electron', () => {
    const exposed = {};
    const contextBridge = {
      exposeInMainWorld: (key, api) => {
        exposed[key] = api;
      }
    };
    const ipcRenderer = { send: vi.fn(), on: vi.fn() };

    const api = registerPreloadBridge({ contextBridge, ipcRenderer });

    expect(exposed.electron.electron).toBeUndefined(); // Should not expose internal api object
  });

  describe('openExternal', () => {
    it('allows valid http/https URLs', () => {
      const ipcRenderer = { send: vi.fn(), on: vi.fn() };
      const api = createPreloadApi({ ipcRenderer });

      expect(api.openExternal('http://example.com')).toBe(true);
      expect(ipcRenderer.send).toHaveBeenCalledWith('open-external', 'http://example.com');

      expect(api.openExternal('https://example.com/foo?bar=1')).toBe(true);
      expect(ipcRenderer.send).toHaveBeenCalledWith('open-external', 'https://example.com/foo?bar=1');
    });

    it('rejects non-string input', () => {
      const ipcRenderer = { send: vi.fn(), on: vi.fn() };
      const api = createPreloadApi({ ipcRenderer });

      expect(api.openExternal(123)).toBe(false);
      expect(api.openExternal(null)).toBe(false);
      expect(api.openExternal({})).toBe(false);
      expect(ipcRenderer.send).not.toHaveBeenCalled();
    });

    it('rejects invalid URL strings', () => {
      const ipcRenderer = { send: vi.fn(), on: vi.fn() };
      const api = createPreloadApi({ ipcRenderer });

      expect(api.openExternal('not-a-url')).toBe(false);
      expect(ipcRenderer.send).not.toHaveBeenCalled();
    });

    it('rejects non-http/https protocols', () => {
      const ipcRenderer = { send: vi.fn(), on: vi.fn() };
      const api = createPreloadApi({ ipcRenderer });

      expect(api.openExternal('file:///etc/passwd')).toBe(false);
      expect(api.openExternal('javascript:alert(1)')).toBe(false);
      expect(api.openExternal('data:text/html,hi')).toBe(false);
      expect(api.openExternal('ftp://example.com')).toBe(false);
      expect(ipcRenderer.send).not.toHaveBeenCalled();
    });
  });
});
