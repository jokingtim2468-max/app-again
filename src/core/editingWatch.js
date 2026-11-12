'use strict';
const fs = require('node:fs');
const path = require('node:path');

// Video files the editor accepts. Partial downloads (.part, .crdownload, .tmp) never match.
const VIDEO_EXT_RE = /\.(mp4|mov|mkv|webm|m4v)$/i;
const STABLE_MS = 5000;
const DEBOUNCE_MS = 400;

// Watches a folder for new recordings. A file is queued once, after its size has not changed for
// stableMs, so a half-copied file is never analysed. Files already in the folder when the watch
// starts are treated as seen (they are not queued). A file name is queued once per session.
//
//   const intake = createIntake({ dir, onReady: (fullPath) => ... });
//   intake.start();  intake.stop();
//   intake.track(name) / intake.scan()   (used by the watcher and by tests)
function createIntake({ dir, onReady, stableMs = STABLE_MS, debounceMs = DEBOUNCE_MS, log, fsImpl = fs, now = () => Date.now() }) {
  if (!dir) throw new Error('createIntake: dir is required');
  if (typeof onReady !== 'function') throw new Error('createIntake: onReady is required');
  const seen = new Set();
  const tracking = new Map(); // name -> {size, since, timer}
  let watcher = null;
  let running = false;

  const isCandidate = (name) => typeof name === 'string'
    && VIDEO_EXT_RE.test(name)
    && !name.startsWith('.') && !name.startsWith('~');

  function schedule(name, delay) {
    const t = tracking.get(name) || { size: undefined, since: 0, timer: null };
    if (t.timer) clearTimeout(t.timer);
    t.timer = setTimeout(() => {
      t.timer = null;
      check(name).catch((err) => log && log.warn('editor watch: check failed', { error: err.message }));
    }, Math.max(0, delay));
    tracking.set(name, t);
  }

  async function check(name) {
    const full = path.join(dir, name);
    let st;
    try {
      st = await fsImpl.promises.stat(full);
    } catch (_) {
      const t = tracking.get(name);
      if (t && t.timer) clearTimeout(t.timer);
      tracking.delete(name);
      return;
    }
    if (!st.isFile() || seen.has(name)) {
      tracking.delete(name);
      return;
    }
    const t = tracking.get(name) || { size: undefined, since: 0, timer: null };
    tracking.set(name, t);
    if (st.size === 0 || t.size !== st.size) {
      // Still being written (or empty): restart the stability clock.
      t.size = st.size;
      t.since = now();
      schedule(name, stableMs);
      return;
    }
    const quietFor = now() - t.since;
    if (quietFor < stableMs) {
      schedule(name, stableMs - quietFor);
      return;
    }
    tracking.delete(name);
    seen.add(name);
    log && log.info('editor watch: file is stable, queued', { file: name, bytes: st.size });
    onReady(full);
  }

  // Called for every fs event. Debounced per file name.
  function track(name) {
    if (!running || !isCandidate(name) || seen.has(name)) return;
    schedule(name, debounceMs);
  }

  function scan() {
    let names = [];
    try { names = fsImpl.readdirSync(dir); } catch (_) { names = []; }
    for (const n of names) track(n);
  }

  function start() {
    if (running) return;
    fsImpl.mkdirSync(dir, { recursive: true });
    try {
      for (const n of fsImpl.readdirSync(dir)) if (isCandidate(n)) seen.add(n);
    } catch (_) { /* empty folder */ }
    running = true;
    try {
      watcher = fsImpl.watch(dir, { persistent: false }, (_evt, name) => track(name ? String(name) : ''));
      if (watcher && typeof watcher.on === 'function') {
        watcher.on('error', (err) => log && log.warn('editor watch: watcher error', { error: err.message }));
      }
    } catch (err) {
      watcher = null;
      log && log.warn('editor watch: folder cannot be watched', { error: err.message });
    }
  }

  function stop() {
    running = false;
    if (watcher) {
      try { watcher.close(); } catch (_) { /* already closed */ }
      watcher = null;
    }
    for (const t of tracking.values()) if (t.timer) clearTimeout(t.timer);
    tracking.clear();
  }

  return { start, stop, track, scan, dir, isRunning: () => running, pending: () => tracking.size };
}

module.exports = { createIntake, VIDEO_EXT_RE, STABLE_MS, DEBOUNCE_MS };
