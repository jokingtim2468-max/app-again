'use strict';

const fs = require('fs');
const path = require('path');
const { Readable } = require('stream');
const {
  app,
  BrowserWindow,
  WebContentsView,
  ipcMain,
  dialog,
  session,
  shell,
  protocol,
} = require('electron');

const pkg = require('./package.json');

// Finished videos play through mmvideo://clip/<id>. The scheme must be declared before the app is ready.
protocol.registerSchemesAsPrivileged([
  { scheme: 'mmvideo', privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true } },
]);

// ---------------------------------------------------------------------------
// State
// ---------------------------------------------------------------------------
let splash = null;
let mainWin = null;
let core = null;
let updaterStarted = false;

const SPLASH_STEPS = [
  'Starting logs',
  'Loading data',
  'Checking local AI (Ollama)',
  'Checking for updates',
];

// Core method/property names that must never be reachable over IPC.
const SEGMENT_RE = /^[A-Za-z][A-Za-z0-9]*$/;
const BLOCKED_SEGMENTS = new Set(['constructor', 'prototype', '__proto__']);

// ---------------------------------------------------------------------------
// Logging helpers (route through core.logger once it exists)
// ---------------------------------------------------------------------------
function coreLog(level, message, meta) {
  try {
    const logger = core && core.logger;
    const fn = logger && logger[level];
    if (typeof fn === 'function') {
      fn.call(logger, message, meta);
      return;
    }
  } catch (_) {
    // fall through to console
  }
  // eslint-disable-next-line no-console
  (level === 'error' ? console.error : console.log)(`[${level}] ${message}`, meta || '');
}

function errMessage(err) {
  return err && err.message ? err.message : String(err);
}

function logDirectory() {
  return path.join(app.getPath('userData'), 'logs');
}

// ---------------------------------------------------------------------------
// Windows
// ---------------------------------------------------------------------------
function createSplash() {
  splash = new BrowserWindow({
    width: 420,
    height: 300,
    frame: false,
    resizable: false,
    movable: true,
    minimizable: false,
    maximizable: false,
    fullscreenable: false,
    skipTaskbar: false,
    show: false,
    center: true,
    backgroundColor: '#0B0F14',
    icon: path.join(__dirname, 'assets', 'logo.png'),
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  splash.once('ready-to-show', () => splash && splash.show());
  splash.loadFile(path.join(__dirname, 'src', 'ui', 'splash.html'));
  splash.on('closed', () => {
    splash = null;
  });
}

function sendSplash(index, text, ok = true) {
  if (!splash || splash.isDestroyed()) return;
  splash.webContents.send('splash:progress', {
    step: index,
    total: SPLASH_STEPS.length,
    pct: Math.round(((index + (ok ? 1 : 0)) / SPLASH_STEPS.length) * 100),
    text,
    ok,
  });
}

function step(index) {
  sendSplash(index, SPLASH_STEPS[index], false);
}

function stepDone(index) {
  sendSplash(index, SPLASH_STEPS[index], true);
}

function closeSplash() {
  if (splash && !splash.isDestroyed()) splash.close();
  splash = null;
}

function createMainWindow() {
  mainWin = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 980,
    minHeight: 640,
    frame: false,
    show: false,
    backgroundColor: '#0B0F14',
    title: pkg.productName,
    icon: path.join(__dirname, 'assets', 'logo.png'),
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });

  mainWin.loadFile(path.join(__dirname, 'src', 'ui', 'index.html'));

  // Never open arbitrary windows; external https links go to the OS browser.
  mainWin.webContents.setWindowOpenHandler(({ url }) => {
    openExternalSafe(url).catch(() => {});
    return { action: 'deny' };
  });
  mainWin.webContents.on('will-navigate', (event, url) => {
    if (!url.startsWith('file://')) {
      event.preventDefault();
      openExternalSafe(url).catch(() => {});
    }
  });

  mainWin.on('closed', () => {
    mainWin = null;
  });
  return mainWin;
}

// ---------------------------------------------------------------------------
// Built-in browser ("Scout"): a WebContentsView in the Browser tab.
// It has NO preload and NO window.api, so web pages cannot reach the core.
// Main reads a page only via executeJavaScript with the read-only extractor.
// ---------------------------------------------------------------------------
const SCOUT_PARTITION = 'persist:scout';
const SCOUT_HOME = 'https://www.youtube.com/';
const AUTO_SCROLL_MAX = 30;
let browserView = null;
let browserAttached = false;
let autoScroll = null; // { stop, scrolls, running }
let lastCapture = null; // { found, added, at } or { error }
let capturedHandles = []; // handles captured this session, for "send to chat"

function chromeUserAgent() {
  const platform = process.platform === 'win32'
    ? 'Windows NT 10.0; Win64; x64'
    : process.platform === 'darwin'
      ? 'Macintosh; Intel Mac OS X 10_15_7'
      : 'X11; Linux x86_64';
  return `Mozilla/5.0 (${platform}) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/${process.versions.chrome} Safari/537.36`;
}

function isHttps(url) {
  try {
    return new URL(String(url)).protocol === 'https:';
  } catch (_) {
    return false;
  }
}

function browserNav() {
  const wc = browserView.webContents;
  const nh = wc.navigationHistory;
  return {
    canGoBack: () => (nh ? nh.canGoBack() : wc.canGoBack()),
    canGoForward: () => (nh ? nh.canGoForward() : wc.canGoForward()),
    back: () => (nh ? nh.goBack() : wc.goBack()),
    forward: () => (nh ? nh.goForward() : wc.goForward()),
  };
}

function browserState() {
  if (!browserView) {
    return { url: '', title: '', canGoBack: false, canGoForward: false, loading: false,
      autoScrolling: false, scrolls: 0, lastCapture };
  }
  const wc = browserView.webContents;
  const nav = browserNav();
  return {
    url: wc.getURL(),
    title: wc.getTitle(),
    canGoBack: nav.canGoBack(),
    canGoForward: nav.canGoForward(),
    loading: wc.isLoading(),
    autoScrolling: Boolean(autoScroll && autoScroll.running),
    scrolls: autoScroll ? autoScroll.scrolls : 0,
    lastCapture,
  };
}

function pushBrowserState() {
  if (mainWin && !mainWin.isDestroyed()) {
    mainWin.webContents.send('browser:state', browserState());
  }
}

function ensureBrowserView() {
  if (browserView) return browserView;
  const ses = session.fromPartition(SCOUT_PARTITION);
  const ua = chromeUserAgent();
  ses.setUserAgent(ua);
  browserView = new WebContentsView({
    webPreferences: {
      session: ses,
      contextIsolation: true,
      nodeIntegration: false,
      sandbox: true,
    },
  });
  const wc = browserView.webContents;
  wc.setUserAgent(ua);
  // Popups open in the same view; external schemes are refused.
  wc.setWindowOpenHandler(({ url }) => {
    if (isHttps(url)) wc.loadURL(url).catch(() => {});
    return { action: 'deny' };
  });
  wc.on('did-start-loading', pushBrowserState);
  wc.on('did-stop-loading', pushBrowserState);
  wc.on('page-title-updated', pushBrowserState);
  wc.on('did-navigate', () => {
    stopAutoScroll();
    pushBrowserState();
  });
  wc.on('did-navigate-in-page', pushBrowserState);
  wc.loadURL(SCOUT_HOME).catch(() => {});
  return browserView;
}

function clampRect(rect) {
  const n = (v) => Math.max(0, Math.round(Number(v) || 0));
  return { x: n(rect && rect.x), y: n(rect && rect.y), width: n(rect && rect.width), height: n(rect && rect.height) };
}

function showBrowser(rect) {
  if (!mainWin || mainWin.isDestroyed()) return;
  const view = ensureBrowserView();
  if (!browserAttached) {
    mainWin.contentView.addChildView(view);
    browserAttached = true;
  }
  view.setBounds(clampRect(rect));
}

function setBrowserBounds(rect) {
  if (browserView && browserAttached) browserView.setBounds(clampRect(rect));
}

function hideBrowser() {
  stopAutoScroll();
  if (browserView && browserAttached && mainWin && !mainWin.isDestroyed()) {
    mainWin.contentView.removeChildView(browserView);
  }
  browserAttached = false;
}

function sleep(ms, token) {
  return new Promise((resolve) => {
    const started = Date.now();
    const tick = () => {
      if (!token || token.stop || Date.now() - started >= ms) return resolve();
      setTimeout(tick, 250);
    };
    tick();
  });
}

function randomBetween(min, max) {
  return Math.round(min + Math.random() * (max - min));
}

async function captureCurrentPage() {
  if (!browserView) throw new Error('Open a page in the browser first');
  const wc = browserView.webContents;
  const url = wc.getURL();
  if (!isHttps(url)) throw new Error('Only https pages can be captured');
  if (!core || typeof core.leads?.importCaptured !== 'function') {
    throw new Error('Lead import is not available');
  }
  let extractorScript;
  try {
    ({ extractorScript } = require('./src/core/leads/extractors'));
  } catch (err) {
    throw new Error(`Lead extractor is not available: ${errMessage(err)}`);
  }
  const hostname = new URL(url).hostname;
  // Read-only: the extractor only reads the DOM and returns plain data.
  const items = await wc.executeJavaScript(extractorScript(hostname));
  if (!Array.isArray(items)) throw new Error('Extractor returned no list');
  const batch = items.slice(0, 500);
  const result = await core.leads.importCaptured(batch);
  for (const item of batch) {
    const h = item && (item.handle || item.url);
    if (h && !capturedHandles.includes(String(h))) capturedHandles.push(String(h));
  }
  capturedHandles = capturedHandles.slice(-200);
  lastCapture = { found: batch.length, result, at: new Date().toISOString() };
  pushBrowserState();
  return lastCapture;
}

function stopAutoScroll() {
  if (autoScroll) {
    autoScroll.stop = true;
    autoScroll = null;
    pushBrowserState();
  }
}

function startAutoScroll() {
  if (autoScroll || !browserView) return;
  const token = { stop: false, scrolls: 0, running: true };
  autoScroll = token;
  pushBrowserState();
  (async () => {
    const wc = browserView.webContents;
    try {
      // Capture what is already on screen, then scroll slowly.
      await captureCurrentPage().catch((err) => {
        lastCapture = { error: errMessage(err), at: new Date().toISOString() };
      });
      while (!token.stop && token.scrolls < AUTO_SCROLL_MAX) {
        await sleep(randomBetween(2000, 5000), token);
        if (token.stop) break;
        // Scroll only. No clicks, no typing, no form submission.
        await wc.executeJavaScript('window.scrollBy(0, Math.round(window.innerHeight * 0.7)); true');
        token.scrolls += 1;
        pushBrowserState();
        await sleep(1200, token);
        if (token.stop) break;
        await captureCurrentPage().catch((err) => {
          lastCapture = { error: errMessage(err), at: new Date().toISOString() };
        });
      }
    } catch (err) {
      coreLog('warn', `Auto-scroll stopped: ${errMessage(err)}`);
    } finally {
      token.running = false;
      if (autoScroll === token) autoScroll = null;
      pushBrowserState();
    }
  })();
}

function registerBrowserIpc() {
  ipcMain.handle('browser:show', (event, rect) => {
    showBrowser(rect);
    return browserState();
  });
  ipcMain.handle('browser:hide', () => {
    hideBrowser();
    return true;
  });
  ipcMain.on('browser:bounds', (event, rect) => setBrowserBounds(rect));
  ipcMain.handle('browser:navigate', (event, url) => {
    if (!isHttps(url)) throw new Error('Only https addresses can be opened');
    ensureBrowserView().webContents.loadURL(String(url)).catch(() => {});
    return true;
  });
  ipcMain.handle('browser:back', () => {
    if (browserView && browserNav().canGoBack()) browserNav().back();
    return browserState();
  });
  ipcMain.handle('browser:forward', () => {
    if (browserView && browserNav().canGoForward()) browserNav().forward();
    return browserState();
  });
  ipcMain.handle('browser:reload', () => {
    if (browserView) browserView.webContents.reload();
    return true;
  });
  ipcMain.handle('browser:capture', async () => {
    try {
      return { ok: true, value: await captureCurrentPage() };
    } catch (err) {
      lastCapture = { error: errMessage(err), at: new Date().toISOString() };
      pushBrowserState();
      return { ok: false, error: { message: errMessage(err) } };
    }
  });
  ipcMain.handle('browser:autoscroll', (event, on) => {
    if (on) startAutoScroll();
    else stopAutoScroll();
    return browserState();
  });
  ipcMain.handle('browser:state', () => browserState());
  ipcMain.handle('browser:captured', () => capturedHandles.slice(-100));
}

// ---------------------------------------------------------------------------
// Agent (chat) streaming. Events are pushed on 'agent:event:<reqId>'.
// ---------------------------------------------------------------------------
const agentRuns = new Map(); // reqId -> AbortController

function registerAgentIpc() {
  ipcMain.on('agent:stream', (event, req) => {
    const { convId, text, skills, reqId, attachment } = req || {};
    if (typeof reqId !== 'string' || !reqId || agentRuns.has(reqId)) return;
    const sender = event.sender;
    let finished = false;
    const send = (evt) => {
      if (!evt || typeof evt !== 'object') return;
      if (evt.type === 'error') evt = { ...evt, message: evt.message || evt.error || 'Something went wrong' };
      if (evt.type === 'done' || evt.type === 'error') finished = true;
      if (!sender.isDestroyed()) sender.send('agent:event:' + reqId, evt);
    };

    if (!core || !core.agent || typeof core.agent.sendStream !== 'function') {
      send({ type: 'error', message: 'The assistant is not available in this build' });
      return;
    }

    const controller = new AbortController();
    agentRuns.set(reqId, controller);
    (async () => {
      try {
        // Core signature: sendStream(convId, text, opts, onEvent).
        const out = core.agent.sendStream(String(convId), String(text || ''), {
          skills: Array.isArray(skills) ? skills.map(String) : [],
          attachment: chatAttachment(attachment),
          signal: controller.signal,
        }, send);
        // Support both styles: events via onEvent, or an async iterable.
        if (out && typeof out[Symbol.asyncIterator] === 'function') {
          for await (const evt of out) {
            if (controller.signal.aborted) break;
            send(evt);
          }
        } else {
          await out;
        }
      } catch (err) {
        if (!controller.signal.aborted) {
          coreLog('error', `Agent stream failed: ${errMessage(err)}`);
          send({ type: 'error', message: errMessage(err) });
        }
      } finally {
        agentRuns.delete(reqId);
        if (!finished) send({ type: 'done', aborted: controller.signal.aborted });
      }
    })();
  });

  ipcMain.on('agent:abort', (event, reqId) => {
    const controller = agentRuns.get(reqId);
    if (controller) controller.abort();
  });
}

// ---------------------------------------------------------------------------
// Core loading
// ---------------------------------------------------------------------------
function withTimeout(promise, ms, label) {
  let timer;
  const timeout = new Promise((_, reject) => {
    timer = setTimeout(() => reject(new Error(`${label} timed out after ${ms}ms`)), ms);
  });
  return Promise.race([promise, timeout]).finally(() => clearTimeout(timer));
}

// Folder holding video/blender/run.py. Blender runs as its own process, so the script must sit
// outside the asar archive when packaged (asarUnpack in package.json).
function videoRootDir() {
  return app.isPackaged
    ? path.join(process.resourcesPath, 'app.asar.unpacked', 'video')
    : path.join(__dirname, 'video');
}

function videosDir() {
  return path.join(app.getPath('userData'), 'videos');
}

// Finished edits from the video editor (see core/editing.js). Served through mmvideo://edit/<file>.
function editorOutDir() {
  return path.join(app.getPath('userData'), 'editor', 'out');
}

async function loadCore() {
  step(0);
  const { createCore } = require('./src/core');
  stepDone(0);

  step(1);
  core = createCore({
    dataDir: app.getPath('userData'),
    videoRoot: videoRootDir(),
    // Render progress goes to the Video view; the renderer only accepts 'video:progress' from here.
    onVideoEvent: (evt) => {
      if (mainWin && !mainWin.isDestroyed()) mainWin.webContents.send('video:progress', evt);
    },
    // Editor progress and results go to the Editor view (only 'editor:progress' is allowed in preload).
    onEditorEvent: (evt) => {
      if (mainWin && !mainWin.isDestroyed()) mainWin.webContents.send('editor:progress', evt);
    },
  });
  // Touch the store once so a corrupt data file fails here, not in the UI.
  if (core && core.store && typeof core.store.getSettings === 'function') {
    await core.store.getSettings();
  }
  stepDone(1);
}

// Non-fatal: the remote agent (Telegram / Discord / voice) never blocks startup.
async function startRemoteAgent() {
  try {
    if (core && core.voice && typeof core.voice.warmup === 'function') {
      Promise.resolve(core.voice.warmup()).catch((err) => coreLog('warn', `Voice warmup failed: ${errMessage(err)}`));
    }
    if (core && core.remote && typeof core.remote.resume === 'function') {
      await core.remote.resume();
    }
  } catch (err) {
    coreLog('warn', `Remote agent did not start: ${errMessage(err)}`);
  }
  // The watch folder for recordings. Non-fatal: the editor is optional.
  try {
    if (core && core.editor && typeof core.editor.start === 'function') await core.editor.start();
  } catch (err) {
    coreLog('warn', `Editor watch folder did not start: ${errMessage(err)}`);
  }
}

async function checkOllama() {
  step(2);
  try {
    const ok = core && core.llm && typeof core.llm.isAvailable === 'function'
      ? await withTimeout(Promise.resolve(core.llm.isAvailable()), 4000, 'Ollama check')
      : false;
    coreLog('info', `Ollama available: ${Boolean(ok)}`);
  } catch (err) {
    // Non-fatal: the app falls back to template drafts.
    coreLog('warn', `Ollama check failed: ${errMessage(err)}`);
  }
  stepDone(2);
}

function sendUpdate(payload) {
  const targets = [splash, mainWin].filter((w) => w && !w.isDestroyed());
  for (const w of targets) {
    w.webContents.send('update:status', payload);
  }
}

function setupUpdater() {
  if (updaterStarted) return null;
  updaterStarted = true;
  const { autoUpdater } = require('electron-updater');

  autoUpdater.channel = pkg.updateChannel || 'latest';
  autoUpdater.autoDownload = true;
  autoUpdater.autoInstallOnAppQuit = true;
  autoUpdater.logger = {
    info: (m) => coreLog('info', `[updater] ${m}`),
    warn: (m) => coreLog('warn', `[updater] ${m}`),
    error: (m) => coreLog('error', `[updater] ${m}`),
    debug: () => {},
  };

  autoUpdater.on('checking-for-update', () => sendUpdate({ state: 'checking' }));
  autoUpdater.on('update-available', (info) =>
    sendUpdate({ state: 'available', version: info && info.version }));
  autoUpdater.on('update-not-available', () => sendUpdate({ state: 'none' }));
  autoUpdater.on('download-progress', (p) =>
    sendUpdate({ state: 'downloading', percent: Math.round(p.percent || 0) }));
  autoUpdater.on('update-downloaded', (info) =>
    sendUpdate({ state: 'downloaded', version: info && info.version }));
  autoUpdater.on('error', (err) => {
    coreLog('error', `Auto-update error: ${errMessage(err)}`);
    sendUpdate({ state: 'error', message: errMessage(err) });
  });
  return autoUpdater;
}

async function checkUpdates() {
  step(3);
  if (!app.isPackaged) {
    coreLog('info', 'Skipping update check (not packaged)');
    stepDone(3);
    return;
  }
  try {
    const updater = setupUpdater();
    // Never block startup for more than 5 seconds; the check keeps running.
    await withTimeout(updater.checkForUpdatesAndNotify(), 5000, 'Update check');
  } catch (err) {
    coreLog('warn', `Update check did not finish: ${errMessage(err)}`);
  }
  stepDone(3);
}

function showCoreError(err) {
  const logPath = logDirectory();
  dialog.showMessageBoxSync({
    type: 'error',
    title: 'Marketing Master could not start',
    message: 'The core services failed to load.',
    detail: `${errMessage(err)}\n\nLogs: ${logPath}`,
    buttons: ['Quit'],
  });
}

// ---------------------------------------------------------------------------
// IPC
// ---------------------------------------------------------------------------
function resolveCoreMethod(dotted) {
  if (typeof dotted !== 'string' || dotted.length === 0 || dotted.length > 200) {
    throw new Error('Invalid core path');
  }
  const segments = dotted.split('.');
  let parent = null;
  let target = core;
  for (const seg of segments) {
    if (!SEGMENT_RE.test(seg) || BLOCKED_SEGMENTS.has(seg)) {
      throw new Error(`Blocked core path segment: ${seg}`);
    }
    if (target === null || (typeof target !== 'object' && typeof target !== 'function')) {
      throw new Error(`Unknown core path: ${dotted}`);
    }
    // Services are class instances, so methods live on the prototype: use `in`.
    if (!(seg in target) || seg in Object.prototype) {
      throw new Error(`Unknown core path: ${dotted}`);
    }
    parent = target;
    target = target[seg];
  }
  if (typeof target !== 'function') {
    throw new Error(`Not a function: ${dotted}`);
  }
  return { fn: target, thisArg: parent };
}

// ---------------------------------------------------------------------------
// Video: file pickers, the open-folder action and the mmvideo:// player protocol
// ---------------------------------------------------------------------------
const VIDEO_ID_RE = /^[A-Za-z0-9-]{8,64}$/;
const MODEL_FILTERS = [{ name: '3D models', extensions: ['glb', 'fbx', 'obj'] }];

const EDIT_FILE_RE = /^[A-Za-z0-9][A-Za-z0-9._-]{0,120}\.(mp4|webm|mov)$/i;
const MEDIA_TYPES = { mp4: 'video/mp4', webm: 'video/webm', mov: 'video/quicktime' };

// mmvideo://clip/<id> -> dataDir/videos/<id>.mp4 (renders, captioned copies).
// mmvideo://edit/<file> -> dataDir/editor/out/<file> (finished edits). Nothing else is served.
function resolveMediaFile(url) {
  let name;
  try {
    name = decodeURIComponent(url.pathname.replace(/^\/+/, ''));
  } catch (_) {
    return null;
  }
  if (url.hostname === 'clip') {
    if (!VIDEO_ID_RE.test(name)) return null;
    const dir = videosDir();
    const file = path.join(dir, `${name}.mp4`);
    return path.dirname(file) === dir ? { file, type: 'video/mp4' } : null;
  }
  if (url.hostname === 'edit') {
    if (!EDIT_FILE_RE.test(name)) return null;
    const dir = editorOutDir();
    const file = path.join(dir, name);
    if (path.dirname(file) !== dir) return null;
    return { file, type: MEDIA_TYPES[name.split('.').pop().toLowerCase()] };
  }
  return null;
}

// Serves the media files above. Range requests are supported so <video> can seek.
async function serveVideo(request) {
  const notFound = () => new Response('not found', { status: 404 });
  let url;
  try {
    url = new URL(request.url);
  } catch (_) {
    return notFound();
  }
  const target = resolveMediaFile(url);
  if (!target) return notFound();
  const file = target.file;
  let size;
  try {
    size = (await fs.promises.stat(file)).size;
  } catch (_) {
    return notFound();
  }
  const headers = { 'content-type': target.type, 'accept-ranges': 'bytes' };
  const m = /^bytes=(\d*)-(\d*)$/.exec(request.headers.get('range') || '');
  if (m && (m[1] !== '' || m[2] !== '')) {
    let start;
    let end;
    if (m[1] === '') {
      const suffix = Number(m[2]);
      start = Math.max(0, size - suffix);
      end = size - 1;
    } else {
      start = Number(m[1]);
      end = m[2] === '' ? size - 1 : Math.min(Number(m[2]), size - 1);
    }
    if (!(start <= end && start < size)) {
      return new Response('range not satisfiable', { status: 416, headers: { 'content-range': `bytes */${size}` } });
    }
    return new Response(Readable.toWeb(fs.createReadStream(file, { start, end })), {
      status: 206,
      headers: { ...headers, 'content-length': String(end - start + 1), 'content-range': `bytes ${start}-${end}/${size}` },
    });
  }
  return new Response(Readable.toWeb(fs.createReadStream(file)), {
    status: 200,
    headers: { ...headers, 'content-length': String(size) },
  });
}

// Editor: the file picker for the chat paperclip and the Editor view, and the folder shortcut.
const EDITOR_FOLDERS = ['watch', 'inbox', 'out'];
const VIDEO_FILTERS = [{ name: 'Video', extensions: ['mp4', 'mov', 'mkv', 'webm'] }];

function registerEditorIpc() {
  ipcMain.handle('editor:pick', async (event) => {
    const owner = BrowserWindow.fromWebContents(event.sender) || mainWin;
    const res = await dialog.showOpenDialog(owner, {
      title: 'Choose a recording to edit',
      properties: ['openFile'],
      filters: VIDEO_FILTERS,
    });
    if (res.canceled || !res.filePaths[0]) return null;
    const file = res.filePaths[0];
    return { path: file, name: path.basename(file) };
  });

  // Opens the watch, inbox or output folder. The page names the folder; the path comes from core.
  ipcMain.handle('editor:openFolder', async (event, kind) => {
    if (!EDITOR_FOLDERS.includes(kind)) throw new Error('unknown folder');
    if (!core || !core.editor) throw new Error('The editor is not available');
    const p = await core.editor.paths();
    const dir = kind === 'watch' ? p.watchDir : kind === 'inbox' ? p.inboxDir : p.outDir;
    await fs.promises.mkdir(dir, { recursive: true });
    const err = await shell.openPath(dir);
    if (err) throw new Error(err);
    return true;
  });
}

// The chat attachment: a video the owner picked. Only an absolute path with a video extension passes.
function chatAttachment(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const p = typeof raw.path === 'string' ? raw.path : '';
  if (!p || p.length > 2000 || !path.isAbsolute(p) || !/\.(mp4|mov|mkv|webm|m4v)$/i.test(p)) return null;
  return { path: p, name: path.basename(p).slice(0, 200) };
}

function registerVideoIpc() {
  // Native file picker. kind: 'map' | 'character' (3D models) or 'blender' (program). Returns a path or null.
  ipcMain.handle('video:pick', async (event, kind) => {
    const picks = {
      map: { title: 'Choose the map exported from Unity', filters: MODEL_FILTERS },
      character: { title: 'Choose a monkey model', filters: MODEL_FILTERS },
      blender: {
        title: 'Find Blender',
        filters: [{ name: 'Blender', extensions: ['exe', 'app'] }, { name: 'All files', extensions: ['*'] }],
      },
    };
    const pick = picks[kind];
    if (!pick) throw new Error('unknown file picker');
    const owner = BrowserWindow.fromWebContents(event.sender) || mainWin;
    const res = await dialog.showOpenDialog(owner, { title: pick.title, properties: ['openFile'], filters: pick.filters });
    return res.canceled || !res.filePaths[0] ? null : res.filePaths[0];
  });

  // Opens dataDir/videos in the file manager. Takes no path from the page.
  ipcMain.handle('video:openFolder', async () => {
    const dir = videosDir();
    await fs.promises.mkdir(dir, { recursive: true });
    const err = await shell.openPath(dir);
    if (err) throw new Error(err);
    return true;
  });
}

function registerIpc() {
  registerVideoIpc();
  registerEditorIpc();
  ipcMain.handle('core', async (event, dotted, args) => {
    const callArgs = Array.isArray(args) ? args : [];
    try {
      if (!core) throw new Error('Core is not loaded');
      const { fn, thisArg } = resolveCoreMethod(dotted);
      const value = await fn.apply(thisArg, callArgs);
      return { ok: true, value };
    } catch (err) {
      coreLog('error', `IPC core.${dotted} failed: ${errMessage(err)}`, {
        stack: err && err.stack,
      });
      return { ok: false, error: { message: errMessage(err) } };
    }
  });

  ipcMain.handle('open-external', async (event, url) => openExternalSafe(url));
  registerBrowserIpc();
  registerAgentIpc();

  ipcMain.handle('app:info', () => ({
    name: pkg.productName,
    version: app.getVersion(),
    packaged: app.isPackaged,
    logDir: logDirectory(),
    updateChannel: pkg.updateChannel || 'latest',
  }));

  ipcMain.on('win:control', (event, action) => {
    const win = BrowserWindow.fromWebContents(event.sender);
    if (!win) return;
    switch (action) {
      case 'minimize':
        win.minimize();
        break;
      case 'maximize':
        if (win.isMaximized()) win.unmaximize();
        else win.maximize();
        break;
      case 'close':
        win.close();
        break;
      default:
        break;
    }
  });
}

async function openExternalSafe(url) {
  let parsed;
  try {
    parsed = new URL(String(url));
  } catch (_) {
    throw new Error('Invalid URL');
  }
  if (parsed.protocol !== 'https:') {
    throw new Error('Only https links can be opened');
  }
  await shell.openExternal(parsed.toString());
  return true;
}

// ---------------------------------------------------------------------------
// Startup
// ---------------------------------------------------------------------------
async function startup() {
  createSplash();
  try {
    await loadCore();
  } catch (err) {
    console.error('Core failed to load:', err);
    closeSplash();
    showCoreError(err);
    app.quit();
    return;
  }

  startRemoteAgent();
  await checkOllama();
  await checkUpdates();

  const win = createMainWindow();
  win.once('ready-to-show', () => {
    win.show();
    closeSplash();
  });
  // If the window never signals ready (should not happen), still reveal it.
  setTimeout(() => {
    if (win && !win.isDestroyed() && !win.isVisible()) {
      win.show();
      closeSplash();
    }
  }, 10000);
}

const gotLock = app.requestSingleInstanceLock();
if (!gotLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    const w = mainWin || splash;
    if (w && !w.isDestroyed()) {
      if (w.isMinimized()) w.restore();
      w.focus();
    }
  });

  app.whenReady().then(() => {
    protocol.handle('mmvideo', serveVideo);
    registerIpc();
    return startup();
  });

  app.on('window-all-closed', () => {
    if (process.platform !== 'darwin') app.quit();
  });

  app.on('activate', () => {
    if (BrowserWindow.getAllWindows().length === 0 && core) {
      createMainWindow();
    }
  });
}
