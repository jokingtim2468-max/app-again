'use strict';

const { contextBridge, ipcRenderer } = require('electron');

// Only these main -> renderer channels may be subscribed to.
const ALLOWED_EVENTS = new Set(['splash:progress', 'update:status']);

function unwrap(res) {
  if (res && res.ok) return res.value;
  const message = (res && res.error && res.error.message) || 'Unknown core error';
  throw new Error(message);
}

const api = {
  // Calls a core method by dotted path, e.g. api.call('leads.youtube.search', opts).
  call(path, ...args) {
    return ipcRenderer.invoke('core', path, args).then(unwrap);
  },

  // Subscribe to a main-process event. Returns an unsubscribe function.
  on(channel, callback) {
    if (!ALLOWED_EVENTS.has(channel)) {
      throw new Error(`Event channel not allowed: ${channel}`);
    }
    const listener = (_event, payload) => callback(payload);
    ipcRenderer.on(channel, listener);
    return () => ipcRenderer.removeListener(channel, listener);
  },

  win: {
    minimize: () => ipcRenderer.send('win:control', 'minimize'),
    maximize: () => ipcRenderer.send('win:control', 'maximize'),
    close: () => ipcRenderer.send('win:control', 'close'),
  },

  // Opens an https link in the system browser. Other schemes are refused.
  openExternal(url) {
    return ipcRenderer.invoke('open-external', url);
  },

  appInfo() {
    return ipcRenderer.invoke('app:info');
  },
};

contextBridge.exposeInMainWorld('api', api);
