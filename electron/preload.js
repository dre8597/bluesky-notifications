// Preload script runs in renderer process but has access to Node.js APIs
const { contextBridge, ipcRenderer } = require('electron');

// Expose protected methods that allow the renderer process to use
// the ipcRenderer without exposing the entire object
contextBridge.exposeInMainWorld(
  'electron',
  {
    // Send messages to main process
    send: (channel, data) => {
      // whitelist channels
      const validChannels = ['app:restart', 'app:reload', 'app:quit'];
      if (validChannels.includes(channel)) {
        ipcRenderer.send(channel, data);
      }
    },
    // Receive messages from main process
    receive: (channel, func) => {
      const validChannels = ['app:status', 'app:ready', 'service:status', 'app:error'];
      if (validChannels.includes(channel)) {
        // Deliberately strip event as it includes `sender` 
        ipcRenderer.on(channel, (event, ...args) => func(...args));
      }
    },
    // Open links in browser
    openExternal: (url) => {
      ipcRenderer.send('open-external', url);
    }
  }
); 