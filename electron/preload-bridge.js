'use strict';

const VALID_SEND_CHANNELS = ['app:restart', 'app:reload', 'app:quit', 'open-external'];
const VALID_RECEIVE_CHANNELS = ['app:status', 'app:ready', 'service:status', 'app:error'];

/**
 * Create the API exposed to the renderer.
 * Pure/DI-friendly: caller injects ipcRenderer.
 */
function createPreloadApi({ ipcRenderer } = {}) {
  if (!ipcRenderer) {
    throw new Error('createPreloadApi: ipcRenderer is required');
  }

  const api = {
    // Send messages to main process
    send: (channel, data) => {
      if (VALID_SEND_CHANNELS.includes(channel)) {
        ipcRenderer.send(channel, data);
      }
    },

    /**
     * Receive messages from main process.
     * @param {string} channel - The IPC channel to listen on
     * @param {Function} func - Callback to invoke when message received
     * @returns {Function|undefined} Unsubscribe function to remove listener, or undefined if channel invalid
     */
    receive: (channel, func) => {
      if (VALID_RECEIVE_CHANNELS.includes(channel)) {
        // Deliberately strip event as it includes `sender`
        const wrapped = (_event, ...args) => func(...args);
        let isSubscribed = true;
        
        ipcRenderer.on(channel, wrapped);
        
        // Return idempotent unsubscribe function
        return () => {
          if (isSubscribed) {
            ipcRenderer.removeListener(channel, wrapped);
            isSubscribed = false;
          }
        };
      }
    },

    // Open links in browser
    openExternal: (url) => {
      if (typeof url !== 'string') {
        console.error('openExternal: url must be a string');
        return false;
      }
      try {
        const parsed = new URL(url);
        if (parsed.protocol !== 'http:' && parsed.protocol !== 'https:') {
          console.error(`openExternal: protocol "${parsed.protocol}" not allowed. Only http: and https: are permitted.`);
          return false;
        }
        api.send('open-external', url);
        return true;
      } catch (err) {
        console.error('openExternal: invalid URL', err);
        return false;
      }
    }
  };

  return api;
}

/**
 * Register the preload bridge.
 * Small wrapper around Electron's contextBridge.
 */
function registerPreloadBridge({ contextBridge, ipcRenderer } = {}) {
  if (!contextBridge) throw new Error('registerPreloadBridge: contextBridge is required');
  const api = createPreloadApi({ ipcRenderer });
  contextBridge.exposeInMainWorld('electron', api);
  return api;
}

module.exports = {
  VALID_SEND_CHANNELS,
  VALID_RECEIVE_CHANNELS,
  createPreloadApi,
  registerPreloadBridge
};
