'use strict';
// Editing service: turns a raw gameplay recording into a short post. The editor itself (analysis,
// planning, rendering, feedback) lives in src/core/editor, which is optional: when it is missing or
// fails to load, every method here reports that and the rest of the core keeps working.
//
// Owned here: the chat/remote flows (edit, render in the background, restyle, rate), the recent-file
// list that "this video" resolves to, remote uploads (Telegram, Discord), delivery of finished edits
// back to the owner, the watch folder, and the integration log lines.
const fs = require('node:fs');
const path = require('node:path');
const { uuid, nowIso, truncate } = require('./util');
const { writeAtomic } = require('./store');
const { createIntake, VIDEO_EXT_RE } = require('./editingWatch');

const MB = 1024 * 1024;
// Largest file the owner can send through each bot (Telegram getFile is capped at 20 MB; Discord attachments at 25 MB).
const REMOTE_UPLOAD_MAX = { telegram: 20 * MB, discord: 25 * MB };
// Finished edits go back through the same limits as the video renders (see core/index.js).
const TELEGRAM_OUTPUT_MAX = 50 * MB;
const DISCORD_OUTPUT_MAX = 25 * MB;
const FALLBACK_PLATFORMS = ['tiktok', 'youtube_shorts', 'youtube'];
const MIME_EXT = { 'video/mp4': '.mp4', 'video/quicktime': '.mov', 'video/x-matroska': '.mkv', 'video/webm': '.webm', 'video/x-m4v': '.m4v' };
const RECENT_KEEP = 20;
const PLANS_KEEP = 200;
const WATCH_POLL_MS = 30000;
const NOTE_RATE = (id) => (id ? `Rate it 1-5? (edit id: ${id})` : 'Rate it 1-5?');
const noop = () => {};

function isInside(dir, file) {
  const rel = path.relative(dir, file);
  return rel !== '' && !rel.startsWith('..') && !path.isAbsolute(rel);
}

function extOf(name) {
  const m = /\.[A-Za-z0-9]{2,4}$/.exec(String(name || ''));
  return m ? m[0].toLowerCase() : '';
}

function safeBase(name) {
  const base = path.basename(String(name || '')).replace(/\.[A-Za-z0-9]{2,4}$/, '');
  return base.replace(/[^A-Za-z0-9._-]+/g, '_').replace(/^[._-]+/, '').slice(0, 60);
}

function musicMood(m) {
  if (!m) return 'none';
  if (typeof m === 'string') return m;
  return String(m.mood || m.name || m.title || 'custom');
}

function summarize(plan, platform) {
  const segs = Array.isArray(plan.segments) ? plan.segments : [];
  return {
    planId: String(plan.id || plan.planId || ''),
    platform,
    styleId: String(plan.styleId || ''),
    styleName: String(plan.styleName || plan.styleId || ''),
    hook: String(plan.hook || ''),
    segmentCount: segs.length,
    durationSec: Number(plan.durationSec) || 0,
    musicMood: musicMood(plan.music),
  };
}

// Segments kept with the plan for the Editor's timeline (compact; the agent never sees them).
function compactSegments(list) {
  if (!Array.isArray(list)) return [];
  let at = 0;
  return list.slice(0, 300).map((seg) => {
    const x = seg && typeof seg === 'object' ? seg : {};
    const start = Number.isFinite(Number(x.start ?? x.startSec)) ? Number(x.start ?? x.startSec) : at;
    const duration = Number.isFinite(Number(x.duration)) ? Number(x.duration) : (Number(x.end) > start ? Number(x.end) - start : 0);
    at = start + duration;
    return {
      start: Math.round(start * 100) / 100,
      duration: Math.round(duration * 100) / 100,
      speed: Number.isFinite(Number(x.speed)) ? Number(x.speed) : 1,
      zoom: Number.isFinite(Number(x.zoom)) ? Number(x.zoom) : 1,
      label: truncate(String(x.label || x.kind || x.name || ''), 40),
    };
  });
}

function learnedFrom(entries) {
  const rated = entries.filter((e) => Number.isInteger(Number(e.rating)) && Number(e.rating) >= 1 && Number(e.rating) <= 5);
  const groups = new Map();
  for (const e of rated) {
    const style = String(e.styleName || e.styleId || 'unknown style');
    const g = groups.get(style) || { style, count: 0, total: 0 };
    g.count += 1;
    g.total += Number(e.rating);
    groups.set(style, g);
  }
  const byStyle = [...groups.values()]
    .map((g) => ({ style: g.style, count: g.count, average: Math.round((g.total / g.count) * 10) / 10 }))
    .sort((a, b) => b.average - a.average || b.count - a.count);
  const rules = [];
  if (byStyle.length) {
    const best = byStyle[0];
    rules.push(`"${best.style}" has the best average so far: ${best.average}/5 over ${best.count} rating(s).`);
  }
  if (byStyle.length > 1) {
    const worst = byStyle[byStyle.length - 1];
    rules.push(`"${worst.style}" has the lowest average so far: ${worst.average}/5 over ${worst.count} rating(s).`);
  }
  const examples = rated
    .filter((e) => String(e.notes || '').trim())
    .slice(-5)
    .map((e) => ({ rating: Number(e.rating), notes: truncate(String(e.notes), 240), style: String(e.styleName || e.styleId || '') }));
  return { ratedCount: rated.length, byStyle, rules, examples };
}

// dataDir: the app data folder. getSettings: async. loadEditor: async () => editor object (see src/core/editor).
// telegram / discordBot: the bot clients (for delivery). appendRemoteNote(channel, ownerId, text): puts a note
// into the owner's remote conversation so a later "that was great" knows which edit it means.
// watchOptions (tests): {stableMs, debounceMs} for the watch folder. Defaults: 5 s stable, 400 ms debounce.
function createEditing({ dataDir, getSettings, logger, loadEditor, telegram, discordBot, appendRemoteNote, onEvent, watchOptions = {} }) {
  if (!dataDir) throw new Error('createEditing: dataDir is required');
  const log = logger || { info: noop, warn: noop, error: noop, debug: noop };
  const root = path.join(dataDir, 'editor');
  const inboxDir = path.join(root, 'inbox');
  const outDir = path.join(root, 'out');
  const defaultWatchDir = path.join(root, 'watch');
  const stateFile = path.join(root, 'integration.json');

  // ---- state (recent files, plans, edits): small JSON, written atomically, serialized ----
  let state = null;
  let stateChain = Promise.resolve();

  async function loadState() {
    if (state) return state;
    try {
      const v = JSON.parse(await fs.promises.readFile(stateFile, 'utf8'));
      state = {
        recent: Array.isArray(v.recent) ? v.recent : [],
        plans: v.plans && typeof v.plans === 'object' ? v.plans : {},
        edits: v.edits && typeof v.edits === 'object' ? v.edits : {},
        lastStyleId: typeof v.lastStyleId === 'string' ? v.lastStyleId : '',
        lastEditId: typeof v.lastEditId === 'string' ? v.lastEditId : '',
      };
    } catch (_) {
      state = { recent: [], plans: {}, edits: {}, lastStyleId: '', lastEditId: '' };
    }
    return state;
  }

  function mutate(fn) {
    const run = stateChain.catch(() => {}).then(async () => {
      const s = await loadState();
      const result = await fn(s);
      const keys = Object.keys(s.plans);
      if (keys.length > PLANS_KEEP) {
        for (const k of keys.slice(0, keys.length - PLANS_KEEP)) delete s.plans[k];
      }
      await fs.promises.mkdir(root, { recursive: true });
      await writeAtomic(stateFile, JSON.stringify(s, null, 2));
      return result;
    });
    stateChain = run.catch(() => {});
    return run;
  }

  // ---- the editor module (optional) ----
  let editorPromise = null;
  let editorError = '';

  function getEditor() {
    if (!editorPromise) {
      editorPromise = (async () => {
        if (typeof loadEditor !== 'function') throw new Error('the editor module is not installed');
        const ed = await loadEditor();
        if (!ed || typeof ed.analyze !== 'function' || typeof ed.plan !== 'function' || typeof ed.render !== 'function') {
          throw new Error('the editor module does not have analyze, plan and render');
        }
        editorError = '';
        return ed;
      })().catch((err) => {
        editorError = err && err.message ? err.message : String(err);
        editorPromise = null; // try again next time (the module may have been installed since)
        log.warn('editor: not available', { error: editorError });
        return null;
      });
    }
    return editorPromise;
  }

  async function requireEditor() {
    const ed = await getEditor();
    if (!ed) throw new Error(`The video editor is not available: ${editorError || 'not installed'}`);
    return ed;
  }

  const emit = (evt) => {
    try {
      if (typeof onEvent === 'function') onEvent({ ...evt, at: nowIso() });
    } catch (_) { /* a broken listener must not stop an edit */ }
  };

  // ---- paths and settings ----
  async function paths() {
    const s = await getSettings();
    const configured = typeof s.editorWatchDir === 'string' ? s.editorWatchDir.trim() : '';
    return { root, inboxDir, outDir, watchDir: configured || defaultWatchDir };
  }

  async function ensureDirs() {
    await Promise.all([inboxDir, outDir].map((d) => fs.promises.mkdir(d, { recursive: true })));
  }

  // Only files the owner gave us: attached in chat, sent in Telegram/Discord, dropped in the watch
  // folder, or picked in the app. Anything else is refused, so a remote message cannot point the
  // editor at an arbitrary file on disk.
  async function resolveFile(file) {
    const st = await loadState();
    const p = await paths();
    const exists = async (f) => { try { return (await fs.promises.stat(f)).isFile(); } catch (_) { return false; } };
    const raw = typeof file === 'string' ? file.trim() : '';
    if (!raw) {
      for (const r of st.recent) {
        if (r && r.path && await exists(r.path)) return { path: r.path, name: r.name || path.basename(r.path), source: r.source || '' };
      }
      throw new Error('There is no recording yet. Attach one in the chat, send it in Telegram or Discord, or drop it in the watch folder.');
    }
    let full = '';
    if (path.isAbsolute(raw)) {
      full = path.resolve(raw);
    } else if (!raw.includes('/') && !raw.includes('\\')) {
      // A bare file name: look for it in the inbox and the watch folder.
      for (const dir of [inboxDir, p.watchDir]) {
        const candidate = path.join(dir, raw);
        if (await exists(candidate)) { full = candidate; break; }
      }
    }
    if (!full) throw new Error(`I cannot find the recording "${truncate(raw, 120)}". Attach it again.`);
    const allowedDir = isInside(inboxDir, full) || isInside(p.watchDir, full);
    const noted = st.recent.find((r) => r && r.path === full);
    if (!allowedDir && !noted) {
      throw new Error('I can only edit recordings you attached, sent, dropped in the watch folder or picked in the app.');
    }
    if (!VIDEO_EXT_RE.test(full)) throw new Error('That file is not a video (mp4, mov, mkv, webm or m4v).');
    if (!(await exists(full))) throw new Error('That recording is no longer there.');
    return { path: full, name: path.basename(full), source: noted ? noted.source : '' };
  }

  async function noteFile(file, source) {
    const full = path.resolve(String(file || ''));
    if (!VIDEO_EXT_RE.test(full)) throw new Error('Only video files (mp4, mov, mkv, webm, m4v) can be edited.');
    let st;
    try { st = await fs.promises.stat(full); } catch (_) { throw new Error('That file does not exist.'); }
    if (!st.isFile()) throw new Error('That is not a file.');
    const name = path.basename(full);
    await mutate((s) => {
      s.recent = [{ path: full, name, source: String(source || 'app'), at: nowIso() }, ...s.recent.filter((r) => r && r.path !== full)].slice(0, RECENT_KEEP);
    });
    log.info('editor: recording noted', { file: name, source: String(source || 'app') });
    return { ok: true, name };
  }

  // Remote upload: validated, saved to the inbox, noted as the most recent recording.
  async function saveUpload({ channel, buffer, filename, mime }) {
    const uploadId = uuid();
    const ch = channel === 'discord' ? 'discord' : 'telegram';
    if (!Buffer.isBuffer(buffer) || buffer.length === 0) throw new Error('The upload is empty.');
    if (buffer.length > REMOTE_UPLOAD_MAX[ch]) throw new Error('The upload is too large for this channel.');
    const ext = VIDEO_EXT_RE.test(String(filename || '')) ? extOf(filename) : (MIME_EXT[String(mime || '').toLowerCase()] || '');
    if (!ext || !VIDEO_EXT_RE.test(`x${ext}`)) throw new Error('Send a video file: mp4, mov, mkv, webm or m4v.');
    await ensureDirs();
    const name = `${Date.now()}-${safeBase(filename) || 'recording'}${ext}`;
    const full = path.join(inboxDir, name);
    await fs.promises.writeFile(full, buffer, { flag: 'wx' });
    log.info('editor: remote upload saved', { uploadId, channel: ch, bytes: buffer.length, file: name });
    await noteFile(full, ch);
    return { path: full, name, uploadId };
  }

  // ---- styles, plans and the render ----
  async function styleList(ed) {
    if (!ed || typeof ed.styles !== 'function') return [];
    try {
      const r = await ed.styles();
      const list = Array.isArray(r) ? r : (r && Array.isArray(r.styles) ? r.styles : []);
      return list.map((x) => ({ id: String(x.id || ''), name: String(x.name || x.id || '') })).filter((x) => x.id);
    } catch (err) {
      log.warn('editor: styles unavailable', { error: err.message });
      return [];
    }
  }

  // An explicit style must exist. With none given, a different style is picked each time (avoiding
  // the last one used and the one being replaced). Returns '' when the editor should choose.
  async function chooseStyle(ed, requested, exclude = '') {
    const req = String(requested || '').trim();
    const items = await styleList(ed);
    if (req) {
      const hit = items.find((x) => x.id === req || x.name.toLowerCase() === req.toLowerCase());
      if (hit) return hit.id;
      if (items.length) throw new Error(`Unknown style "${truncate(req, 60)}". Use list_edit_styles to see the styles.`);
      return req;
    }
    const st = await loadState();
    const avoid = new Set([exclude, st.lastStyleId].filter(Boolean));
    const pool = items.filter((x) => !avoid.has(x.id));
    const from = pool.length ? pool : items.filter((x) => x.id !== exclude);
    if (!from.length) return '';
    return from[Math.floor(Math.random() * from.length)].id;
  }

  async function planAndRecord(ed, { analysisId, file, fileName, platform, request, styleId, source, channel }) {
    const opts = { platform, request };
    if (styleId) opts.styleId = styleId;
    const plan = await ed.plan(analysisId, opts);
    const planId = String((plan && (plan.id || plan.planId)) || '');
    if (!planId) throw new Error('The planner returned no plan id.');
    const usedStyle = String(plan.styleId || styleId || '');
    await mutate((s) => {
      s.plans[planId] = {
        analysisId, file: file || '', fileName: fileName || '', platform, request, styleId: usedStyle,
        hook: String(plan.hook || ''), durationSec: Number(plan.durationSec) || 0,
        music: musicMood(plan.music), segments: compactSegments(plan.segments), createdAt: nowIso()
      };
      if (usedStyle) s.lastStyleId = usedStyle;
    });
    log.info('editor: planned', { planId, analysisId, source: source || 'app', channel: channel || 'app', style: usedStyle });
    return plan;
  }

  async function defaultPlatform(p) {
    const s = await getSettings();
    return String(p || '').trim().toLowerCase() || s.editorDefaultPlatform || 'tiktok';
  }

  // edit_video: analyse, plan, then either wait for the owner's yes or (editorAutoRender) render now.
  async function startEdit({ file, platform, request, style, channel, source } = {}) {
    const ed = await requireEditor();
    const s = await getSettings();
    const rec = await resolveFile(file);
    const plat = await defaultPlatform(platform);
    const req = truncate(String(request || '').trim(), 1000);
    const analysis = await ed.analyze(rec.path);
    const analysisId = String((analysis && (analysis.id || analysis.analysisId)) || '');
    if (!analysisId) throw new Error('The analysis returned no id.');
    log.info('editor: analysed', { analysisId, file: rec.name, source: source || rec.source || 'app', channel: channel || 'app' });
    const styleId = await chooseStyle(ed, style);
    const plan = await planAndRecord(ed, { analysisId, file: rec.path, fileName: rec.name, platform: plat, request: req, styleId, source: source || rec.source, channel });
    const summary = summarize(plan, plat);
    emit({ type: 'plan', planId: summary.planId, summary });
    if (s.editorAutoRender) {
      startRender(summary.planId, { channel });
      return { ...summary, rendering: true, note: 'Rendering now. The finished edit is sent back when it is ready.' };
    }
    return { ...summary, rendering: false, note: 'Not rendered yet. Show this summary and ask "Render it?". Call render_edit only after the owner says yes.' };
  }

  // Plans made recently (from chat, Telegram, Discord or the watch folder), newest first.
  async function recentPlans(n = 10) {
    const st = await loadState();
    return Object.entries(st.plans)
      .map(([planId, p]) => ({
        planId,
        fileName: p.fileName || '',
        platform: p.platform || '',
        styleName: p.styleId || '',
        hook: p.hook || '',
        createdAt: p.createdAt || '',
        rendered: Boolean(p.rendered),
      }))
      .sort((a, b) => String(b.createdAt).localeCompare(String(a.createdAt)))
      .slice(0, Math.max(1, Math.min(50, Number(n) || 10)));
  }

  // What the Editor view shows for a plan: hook, segment timeline, music mood.
  async function planView(planId) {
    const st = await loadState();
    const p = st.plans[String(planId || '')];
    if (!p) throw new Error('That plan is not known.');
    return {
      planId: String(planId),
      platform: p.platform,
      styleId: p.styleId,
      styleName: p.styleId,
      request: p.request,
      fileName: p.fileName,
      hook: p.hook || '',
      durationSec: p.durationSec || 0,
      music: p.music || 'none',
      segments: Array.isArray(p.segments) ? p.segments : [],
    };
  }

  // Re-plans the same recording with another style (and the music that style brings).
  async function restyle(planId, { style } = {}) {
    const ed = await requireEditor();
    const st = await loadState();
    const prev = st.plans[String(planId || '')];
    if (!prev) throw new Error('That plan is not known. Start the edit again with edit_video.');
    const styleId = await chooseStyle(ed, style, prev.styleId);
    if (!styleId) throw new Error('No other style is available.');
    if (styleId === prev.styleId) throw new Error('That is already the style of this plan. Pick another.');
    const plan = await planAndRecord(ed, { analysisId: prev.analysisId, file: prev.file, fileName: prev.fileName, platform: prev.platform, request: prev.request, styleId, source: 'restyle' });
    const summary = summarize(plan, prev.platform);
    return { ...summary, previousPlanId: String(planId), previousStyleId: prev.styleId, rendering: false, note: 'Re-planned. Not rendered yet. Ask "Render it?".' };
  }

  const renders = new Map(); // planId -> promise

  function startRender(planId, { channel } = {}) {
    const id = String(planId || '').trim();
    if (renders.has(id)) return { planId: id, status: 'rendering', already: true };
    const job = runRender(id, { channel }).catch((err) => {
      log.error('editor: render failed', { planId: id, channel: channel || 'app', error: err.message });
      emit({ type: 'error', planId: id, error: err.message });
      if (channel) notifyRemote(channel, `The edit failed: ${err.message}`).catch(() => {});
    }).finally(() => renders.delete(id));
    renders.set(id, job);
    return { planId: id, status: 'rendering' };
  }

  async function runRender(planId, { channel }) {
    const ed = await requireEditor();
    log.info('editor: render started', { planId, channel: channel || 'app' });
    emit({ type: 'progress', planId, percent: 0, message: 'Starting' });
    const onProgress = (p) => {
      const pct = Math.max(0, Math.min(100, Math.round(Number(p && p.percent) || 0)));
      emit({ type: 'progress', planId, percent: pct, message: String((p && p.message) || '') });
    };
    const r = await ed.render(planId, onProgress);
    const editId = String((r && (r.editId || r.id)) || '');
    let rec = null;
    if (editId && typeof ed.get === 'function') rec = await Promise.resolve(ed.get(editId)).catch(() => null);
    const output = String((rec && (rec.output || rec.outputPath)) || (r && (r.output || r.outputPath)) || '');
    const title = String((rec && rec.title) || 'Edit');
    await mutate((s) => {
      if (editId) {
        s.edits[editId] = { planId, channel: channel || '', output, at: nowIso() };
        s.lastEditId = editId;
      }
      if (s.plans[planId]) s.plans[planId].rendered = editId || true;
    });
    log.info('editor: render finished', { editId, planId, channel: channel || 'app' });
    emit({ type: 'done', planId, editId, output, title });
    // The render succeeded even if the message cannot be sent: a delivery failure is logged, not reported as a failed edit.
    if (channel) {
      await deliverEdit({ channel, editId, output, title }).catch((err) => {
        log.warn('editor: delivery failed', { editId, channel, error: err.message });
      });
    }
  }

  function renderPlan(planId, opts = {}) {
    const id = String(planId || '').trim();
    if (!id) throw new Error('planId is required');
    if (!/^[A-Za-z0-9._:-]{1,200}$/.test(id)) throw new Error('planId is not valid');
    return requireEditor().then(() => startRender(id, opts));
  }

  // ---- delivery of finished edits to the owner's chat ----
  async function fileSize(file) {
    try { return (await fs.promises.stat(file)).size; } catch (_) { return 0; }
  }

  async function ownerIdFor(channel) {
    const s = await getSettings();
    return channel === 'telegram' ? s.telegramOwnerChatId : s.discordOwnerUserId;
  }

  async function notifyRemote(channel, text) {
    if (channel === 'telegram') return telegram.sendOwner(text);
    const s = await getSettings();
    if (!s.discordOwnerUserId || !discordBot.isOnline()) return { ok: false };
    return discordBot.sendDM(s.discordOwnerUserId, text).then(() => ({ ok: true }), (err) => ({ ok: false, error: err.message }));
  }

  async function deliverEdit({ channel, editId, output, title }) {
    const ask = NOTE_RATE(editId);
    const size = output ? await fileSize(output) : 0;
    let sent = false;
    if (channel === 'telegram') {
      if (size > 0 && size <= TELEGRAM_OUTPUT_MAX) {
        const r = await telegram.sendOwnerVideo(output, `Edit ready: ${title}\n${ask}`);
        sent = Boolean(r && r.ok);
      }
      if (!sent) {
        const why = size > TELEGRAM_OUTPUT_MAX ? ' It is too large for Telegram (50 MB max).' : '';
        await telegram.sendOwner(output ? `Edit ready: ${title}.${why} Saved at: ${output}\n${ask}` : `Edit ready: ${title}\n${ask}`);
      }
    } else if (channel === 'discord') {
      const s = await getSettings();
      if (!s.discordOwnerUserId || !discordBot.isOnline()) {
        log.warn('editor: discord is offline, edit not delivered', { editId });
      } else {
        if (size > 0 && size <= DISCORD_OUTPUT_MAX) {
          try {
            await discordBot.sendFileDM(s.discordOwnerUserId, output, `Edit ready: ${title}\n${ask}`);
            sent = true;
          } catch (_) { sent = false; }
        }
        if (!sent) {
          const why = size > DISCORD_OUTPUT_MAX ? ' It is too large to attach (25 MB max).' : '';
          await discordBot.sendDM(s.discordOwnerUserId, output ? `Edit ready: ${title}.${why} Saved at: ${output}\n${ask}` : `Edit ready: ${title}\n${ask}`);
        }
      }
    }
    // Put the question in the owner's remote conversation too, so the next reply can be rated.
    if (typeof appendRemoteNote === 'function') {
      const ownerId = await ownerIdFor(channel);
      if (ownerId) await Promise.resolve(appendRemoteNote(channel, String(ownerId), ask)).catch(() => {});
    }
    log.info('editor: edit delivered', { editId, channel, sent });
    return { sent };
  }

  async function largeFileNote(platform) {
    const p = await paths();
    const isDiscord = platform === 'discord';
    return `That video is over ${isDiscord ? '25' : '20'} MB, the most ${isDiscord ? 'Discord' : 'Telegram'} lets me download. `
      + `Drop the file into the watch folder instead: ${p.watchDir}. It is picked up once it has finished copying. `
      + 'You can also open the Editor tab in the app and choose it there.';
  }

  // ---- feedback, history, learning ----
  async function feedback(editId, { rating, notes } = {}) {
    const st = await loadState();
    const id = String(editId || '').trim() || st.lastEditId;
    if (!id) throw new Error('There is no edit to rate yet.');
    const r = Number(rating);
    if (!Number.isInteger(r) || r < 1 || r > 5) throw new Error('rating must be a whole number from 1 to 5');
    const ed = await requireEditor();
    await ed.feedback(id, { rating: r, notes: truncate(String(notes || ''), 1000) });
    log.info('editor: feedback saved', { editId: id, rating: r });
    return { ok: true, editId: id, rating: r };
  }

  async function safeList(fn, fallback) {
    const ed = await getEditor();
    if (!ed || typeof ed[fn] !== 'function') return fallback;
    try {
      const v = await ed[fn]();
      return v === undefined ? fallback : v;
    } catch (err) {
      log.warn('editor: list failed', { fn, error: err.message });
      return fallback;
    }
  }

  async function status() {
    const ed = await getEditor();
    const s = await getSettings();
    const p = await paths();
    return {
      available: Boolean(ed),
      reason: ed ? '' : (editorError || 'not installed'),
      platforms: ed && Array.isArray(ed.platforms) ? ed.platforms : FALLBACK_PLATFORMS,
      defaultPlatform: s.editorDefaultPlatform || 'tiktok',
      autoRender: Boolean(s.editorAutoRender),
      musicDir: s.musicDir || '',
      watchDir: p.watchDir,
      inboxDir,
      outDir,
      watching: Boolean(intake && intake.isRunning()),
      rendering: [...renders.keys()],
    };
  }

  // Adds the editor's own learned rules (from its preferences) ahead of the plain averages.
  async function withEditorRules(learned) {
    try {
      const ed = await getEditor();
      if (ed && typeof ed.learnedRules === 'function') {
        const own = await ed.learnedRules();
        if (Array.isArray(own) && own.length) learned.rules = [...own.map(String), ...learned.rules];
      }
    } catch { /* the editor is optional; keep the plain averages */ }
    return learned;
  }

  async function overview() {
    const history = await safeList('history', []);
    const entries = Array.isArray(history) ? history.slice(0, 20) : [];
    return {
      status: await status(),
      history: entries,
      learned: await withEditorRules(learnedFrom(Array.isArray(history) ? history : [])),
      styles: await styleList(await getEditor()),
    };
  }

  // ---- watch folder ----
  let intake = null;
  let watchKey = '';
  let watchTimer = null;

  async function refreshWatch() {
    const p = await paths();
    if (intake && intake.isRunning() && watchKey === p.watchDir) return;
    if (intake) intake.stop();
    intake = createIntake({
      dir: p.watchDir,
      stableMs: watchOptions.stableMs,
      debounceMs: watchOptions.debounceMs,
      log,
      onReady: (full) => {
        onWatched(full).catch((err) => log.warn('editor: watched file failed', { file: path.basename(full), error: err.message }));
      },
    });
    watchKey = p.watchDir;
    intake.start();
    log.info('editor: watching folder', { dir: p.watchDir });
  }

  async function onWatched(full) {
    await noteFile(full, 'watch');
    emit({ type: 'watch', file: path.basename(full) });
    const ed = await getEditor();
    if (!ed) {
      log.warn('editor: watched file waiting for the editor module', { file: path.basename(full) });
      return;
    }
    await startEdit({ file: full, source: 'watch' });
  }

  async function start() {
    await ensureDirs();
    await refreshWatch();
    if (!watchTimer) {
      watchTimer = setInterval(() => { refreshWatch().catch(() => {}); }, WATCH_POLL_MS);
      if (watchTimer.unref) watchTimer.unref();
    }
    return status();
  }

  function stop() {
    if (watchTimer) clearInterval(watchTimer);
    watchTimer = null;
    if (intake) intake.stop();
    intake = null;
    watchKey = '';
  }

  return {
    start,
    stop,
    status,
    overview,
    paths,
    noteFile,
    saveUpload,
    largeFileNote,
    resolveFile,
    styles: async () => styleList(await getEditor()),
    list: async () => safeList('list', []),
    get: async (id) => {
      const ed = await requireEditor();
      return ed.get(String(id));
    },
    history: async (n) => {
      const ed = await getEditor();
      if (!ed || typeof ed.history !== 'function') return [];
      return ed.history(Math.max(1, Math.min(200, Number(n) || 20)));
    },
    analyze: async (file) => {
      const ed = await requireEditor();
      const rec = await resolveFile(file);
      return ed.analyze(rec.path);
    },
    plan: async (analysisId, opts = {}) => {
      const ed = await requireEditor();
      const plat = await defaultPlatform(opts.platform);
      const req = truncate(String(opts.request || '').trim(), 1000);
      const styleId = await chooseStyle(ed, opts.styleId);
      const plan = await planAndRecord(ed, { analysisId: String(analysisId), platform: plat, request: req, styleId, source: 'app' });
      return summarize(plan, plat);
    },
    cancel: async (id) => {
      const ed = await requireEditor();
      return ed.cancel(String(id));
    },
    startEdit,
    restyle,
    planView,
    recentPlans,
    renderPlan,
    feedback,
    exportTrainingSet: async () => {
      const ed = await requireEditor();
      if (typeof ed.exportTrainingSet !== 'function') throw new Error('The editor cannot export a training set yet.');
      return ed.exportTrainingSet();
    },
    learned: async () => {
      const history = await safeList('history', []);
      return withEditorRules(learnedFrom(Array.isArray(history) ? history : []));
    },
    lastEditId: async () => (await loadState()).lastEditId,
    dispose: async () => {
      stop();
      await stateChain.catch(() => {});
    },
  };
}

module.exports = {
  createEditing,
  learnedFrom,
  summarize,
  REMOTE_UPLOAD_MAX,
  TELEGRAM_OUTPUT_MAX,
  DISCORD_OUTPUT_MAX,
  NOTE_RATE,
  FALLBACK_PLATFORMS,
};
