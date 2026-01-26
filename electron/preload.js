// Preload script runs in renderer process but has access to Node.js APIs
const { contextBridge, ipcRenderer } = require('electron');
const { registerPreloadBridge } = require('./preload-bridge');

// Expose protected methods that allow the renderer process to use
// the ipcRenderer without exposing the entire object.
registerPreloadBridge({ contextBridge, ipcRenderer });