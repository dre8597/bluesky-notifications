'use strict';

const VALID_SEND_CHANNELS = ['app:restart', 'app:reload', 'app:quit'];
const VALID_RECEIVE_CHANNELS = ['app:status', 'app:ready', 'service:status', 'app:error'];

/**
 * Create the API exposed to the renderer.
 * Pure/DI-friendly: caller injects ipcRenderer.
 */
function createPreloadApi({ ipcRenderer } = {}) {
  if (!ipcRenderer) {
    throw new Error('createPreloadApi: ipcRenderer is required');
  }

  return {
    // Send messages to main process
    send: (channel, data) => {
      if (VALID_SEND_CHANNELS.includes(channel)) {
        ipcRenderer.send(channel, data);
      }
    },

    // Receive messages from main process
    receive: (channel, func) => {
      if (VALID_RECEIVE_CHANNELS.includes(channel)) {
        // Deliberately strip event as it includes `sender`
        ipcRenderer.on(channel, (_event, ...args) => func(...args));
      }
    },

    // Open links in browser
    openExternal: (url) => {
      ipcRenderer.send('open-external', url);
    }
  };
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
