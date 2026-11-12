'use strict';

const { contextBridge, ipcRenderer, webUtils } = require('electron');

// Only these main -> renderer channels may be subscribed to.
const ALLOWED_EVENTS = new Set(['splash:progress', 'update:status', 'browser:state', 'video:progress', 'editor:progress']);

function unwrap(res) {
  if (res && res.ok) return res.value;
  const message = (res && res.error && res.error.message) || 'Unknown core error';
  throw new Error(message);
}

function subscribe(channel, callback) {
  const listener = (_event, payload) => callback(payload);
  ipcRenderer.on(channel, listener);
  return () => ipcRenderer.removeListener(channel, listener);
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
    return subscribe(channel, callback);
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

  // Native file picker for the Video view. kind: 'map' | 'character' | 'blender'. Resolves a path or null.
  pickFile(kind) {
    return ipcRenderer.invoke('video:pick', String(kind));
  },

  // Opens the videos folder in the file manager.
  openVideoFolder() {
    return ipcRenderer.invoke('video:openFolder');
  },

  // Video editor: the file picker (chat paperclip, Editor view), a folder shortcut, and the path of a
  // dropped file (sandboxed pages have no File.path, so webUtils gives it).
  editor: {
    pickVideo: () => ipcRenderer.invoke('editor:pick'),
    openFolder: (kind) => ipcRenderer.invoke('editor:openFolder', String(kind)),
    pathForFile: (file) => {
      try {
        return webUtils.getPathForFile(file) || '';
      } catch (_) {
        return '';
      }
    },
  },

  // Chat agent streaming. Each request has its own event channel.
  agent: {
    stream: (req) => ipcRenderer.send('agent:stream', req),
    abort: (reqId) => ipcRenderer.send('agent:abort', reqId),
    onEvent: (reqId, callback) => subscribe('agent:event:' + String(reqId), callback),
  },

  // Built-in browser (Scout). Pages in it get no preload and no api.
  browser: {
    show: (rect) => ipcRenderer.invoke('browser:show', rect),
    hide: () => ipcRenderer.invoke('browser:hide'),
    setBounds: (rect) => ipcRenderer.send('browser:bounds', rect),
    navigate: (url) => ipcRenderer.invoke('browser:navigate', url),
    back: () => ipcRenderer.invoke('browser:back'),
    forward: () => ipcRenderer.invoke('browser:forward'),
    reload: () => ipcRenderer.invoke('browser:reload'),
    capture: () => ipcRenderer.invoke('browser:capture').then(unwrap),
    autoScroll: (on) => ipcRenderer.invoke('browser:autoscroll', Boolean(on)),
    state: () => ipcRenderer.invoke('browser:state'),
    captured: () => ipcRenderer.invoke('browser:captured'),
  },
};

contextBridge.exposeInMainWorld('api', api);
