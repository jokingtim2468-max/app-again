'use strict';
// Video service: plans shot lists (director), renders them through Blender (renderer), keeps the
// records on disk and adds captions and platform exports (ffmpeg). Every method is async and
// returns JSON-serializable data, so it can cross the IPC bridge like the other services.
//
// Layout under dataDir/videos:
//   plans/<planId>.json   the validated shot list (kept so render_video can use it later)
//   jobs/<id>.json        the Blender job file (written by the renderer)
//   <id>.mp4              rendered, captioned videos (id = job id)
//   exports/<id>-<platform>.mp4
//   videos.json           records: status, progress, errors, remote notify target
const fs = require('node:fs');
const path = require('node:path');
const { uuid, nowIso, truncate } = require('../util');
const { writeAtomic } = require('../store');
const { planVideo, FORMATS } = require('./director');
const { buildJobs, validateJob, fitShots, totalOf } = require('./jobs');
const { readMapInfo } = require('./mapInfo');
const { createRenderer, findBlender } = require('./renderer');
const ff = require('./ffmpeg');

const ID_RE = /^[A-Za-z0-9-]{8,64}$/;
const ACTIVE = ['queued', 'rendering'];
const PERSIST_EVERY_MS = 2000;
const noopLogger = { debug() {}, info() {}, warn() {}, error() {} };

function defaultVideoRoot() {
  // src/core/video -> repo root -> video/ (the Blender pipeline lives in video/blender).
  return path.resolve(__dirname, '..', '..', '..', 'video');
}

function createVideo({
  dataDir,
  videoRoot = defaultVideoRoot(),
  getSettings,
  llm,
  logger = noopLogger,
  onEvent = () => {},
  deliver = null,
  renderer: rendererOverride = null
}) {
  if (!dataDir) throw new Error('createVideo: dataDir is required');
  if (typeof getSettings !== 'function') throw new Error('createVideo: getSettings is required');
  const root = path.join(dataDir, 'videos');
  const plansDir = path.join(root, 'plans');
  const jobsDir = path.join(root, 'jobs');
  const exportsDir = path.join(root, 'exports');
  const tmpDir = path.join(root, 'tmp');
  const indexFile = path.join(root, 'videos.json');
  const renderer = rendererOverride || createRenderer({
    dataDir,
    videoRoot,
    getBlenderPath: async () => (await getSettings()).blenderPath,
    logger
  });

  const records = new Map();
  const lastPersist = new Map();
  let writeChain = Promise.resolve();
  let ffChain = Promise.resolve();

  const now = () => nowIso();
  const publicRecord = (r) => ({ ...r });

  const emit = (r) => {
    try { onEvent({ type: 'record', record: publicRecord(r) }); } catch (_) { /* a broken listener is not fatal */ }
  };

  // Serialized writes: each call snapshots the records, and the writes run in call order.
  function persist() {
    const snapshot = JSON.stringify([...records.values()], null, 2);
    const run = writeChain.catch(() => {}).then(() => writeAtomic(indexFile, snapshot));
    writeChain = run.catch(() => {});
    return run;
  }

  // ffmpeg work (captions, exports) runs one at a time.
  function serialFF(fn) {
    const run = ffChain.catch(() => {}).then(fn);
    ffChain = run.catch(() => {});
    return run;
  }

  async function readJson(file) {
    try {
      return JSON.parse(await fs.promises.readFile(file, 'utf8'));
    } catch (err) {
      if (err.code !== 'ENOENT') logger.warn('video: unreadable file', { file: path.basename(file), error: err.message });
      return null;
    }
  }

  async function load() {
    await fs.promises.mkdir(root, { recursive: true });
    const list = (await readJson(indexFile)) || [];
    for (const r of Array.isArray(list) ? list : []) {
      if (!r || !ID_RE.test(String(r.id))) continue;
      if (ACTIVE.includes(r.status)) {
        // The app closed while this was rendering. Nothing is running any more.
        Object.assign(r, { status: 'failed', message: 'Interrupted', error: 'The app closed before this render finished.', updatedAt: now() });
      }
      records.set(r.id, r);
    }
    await persist();
  }

  const ready = load().catch((err) => {
    logger.error('video: could not load records', { error: err.message });
  });

  async function update(id, patch, { save = true } = {}) {
    const r = records.get(id);
    if (!r) return null;
    Object.assign(r, patch, { updatedAt: now() });
    emit(r);
    if (save) await persist();
    return r;
  }

  function onProgress(id, { pct, message }) {
    const r = records.get(id);
    if (!r || r.status === 'done') return;
    r.status = 'rendering';
    r.progress = pct;
    if (message) r.message = message;
    r.updatedAt = now();
    emit(r);
    const t = Date.now();
    if (t - (lastPersist.get(id) || 0) >= PERSIST_EVERY_MS) {
      lastPersist.set(id, t);
      persist().catch(() => {});
    }
  }

  // Remote owners (Telegram, Discord) get the finished file back in their chat.
  function notifyIfRemote(r) {
    if (!deliver || !r.notify) return;
    Promise.resolve()
      .then(() => deliver(publicRecord(r)))
      .catch((err) => logger.warn('video: delivery failed', { id: r.id, error: err.message }));
  }

  function startRender(built, rec) {
    renderer.render(built.job, (p) => onProgress(rec.id, p))
      .then(async (res) => {
        await update(rec.id, { status: 'done', progress: 100, message: 'Done', bytes: res.bytes, error: '' });
        notifyIfRemote(records.get(rec.id));
      })
      .catch(async (err) => {
        const cancelled = err.code === 'ECANCELLED';
        await update(rec.id, {
          status: cancelled ? 'cancelled' : 'failed',
          message: cancelled ? 'Cancelled' : 'Failed',
          error: cancelled ? '' : err.message
        });
        if (!cancelled) notifyIfRemote(records.get(rec.id));
        else logger.info('video: render cancelled', { id: rec.id });
      });
  }

  function planSummary(p) {
    const cut = p.format === 'both' ? fitShots(p.shots) : null;
    const jobs = p.format === 'both'
      ? [{ format: '16:9', seconds: totalOf(p.shots) }, { format: '9:16', seconds: totalOf(cut) }]
      : [{ format: p.format, seconds: totalOf(p.shots) }];
    const shotLines = p.shots.map((s, i) => {
      const acts = s.actions.map((a) => `${a.character} ${a.action.replace(/_/g, ' ')}`).join(', ');
      return `${i + 1}. ${s.duration} s, ${s.camera.type} camera: ${acts}`;
    });
    return {
      planId: p.id,
      prompt: p.prompt,
      format: p.format,
      jobs,
      shotCount: p.shots.length,
      shotLines,
      source: p.source,
      fallbackReason: p.fallbackReason || '',
      warnings: p.warnings || [],
      mapSource: p.mapSource,
      needsConfirmation: true,
      note: 'Show this shot list and ask the owner "Render it?". Rendering takes minutes. Call render_video only after the owner says yes.'
    };
  }

  // Starter assets bundled with the app, used until the owner picks their own.
  function starterModels() {
    const dir = path.join(videoRoot, 'assets', 'characters');
    return [['monkey_brown', 'monkey_brown.glb'], ['monkey_mystery', 'monkey_mystery.glb']]
      .map(([id, f]) => ({ id, path: path.join(dir, f) }))
      .filter((m) => fs.existsSync(m.path));
  }
  function starterMap() {
    const p = path.join(videoRoot, 'assets', 'maps', 'test_map.glb');
    return fs.existsSync(p) ? p : '';
  }
  function effective(s) {
    const own = Array.isArray(s.characterModels) ? s.characterModels : [];
    return { models: own.length ? own : starterModels(), mapPath: s.mapPath || starterMap() };
  }

  // Plans a video from an idea. Saves the plan and returns its summary. Renders nothing.
  async function plan({ prompt, format } = {}) {
    await ready;
    const s = await getSettings();
    const fmt = FORMATS.includes(format) ? format : (FORMATS.includes(s.defaultVideoFormat) ? s.defaultVideoFormat : '9:16');
    const { models, mapPath } = effective(s);
    if (!models.length) throw new Error('Add at least one character model in the Video tab first.');
    const mapInfo = await readMapInfo(mapPath);
    const p = await planVideo({
      prompt,
      format: fmt,
      characters: models.map((c) => ({ id: c.id, model: c.path })),
      mapInfo,
      llm,
      logger
    });
    p.id = uuid();
    p.mapPath = effective(s).mapPath;
    p.status = 'planned';
    p.createdAt = now();
    await fs.promises.mkdir(plansDir, { recursive: true });
    await writeAtomic(path.join(plansDir, `${p.id}.json`), JSON.stringify(p, null, 2));
    logger.info('video: plan saved', { planId: p.id, format: fmt, source: p.source, shots: p.shots.length });
    return planSummary(p);
  }

  // Queues one render per job (two for "both"). Returns the new records at once.
  async function renderPlan(planId, { notify = null } = {}) {
    await ready;
    if (!ID_RE.test(String(planId || ''))) throw new Error('unknown plan');
    const planFile = path.join(plansDir, `${planId}.json`);
    const p = await readJson(planFile);
    if (!p) throw new Error('plan not found; ask for a new shot list');
    const s = await getSettings();
    const mapPath = effective(s).mapPath;
    if (!mapPath) throw new Error('Set the map exported from Unity in the Video tab first.');
    if (mapPath !== p.mapPath) throw new Error('The map changed since this shot list was planned. Plan the video again.');
    if ([...records.values()].some((r) => r.planId === planId && ACTIVE.includes(r.status))) {
      throw new Error('This shot list is already rendering.');
    }
    const built = buildJobs(p, { mapPath, videosDir: root });
    for (const b of built) {
      const problems = validateJob(b.job, p.bounds);
      if (problems.length) throw new Error(`The ${b.format} job is not valid: ${problems[0]}`);
    }
    const remote = notify && notify.channel ? { channel: String(notify.channel) } : null;
    const created = built.map((b) => {
      const rec = {
        id: b.id,
        kind: 'render',
        planId,
        sourceId: null,
        title: truncate(p.prompt, 120),
        format: b.format,
        seconds: b.seconds,
        status: 'queued',
        progress: 0,
        message: 'Waiting for the render queue',
        output: b.job.output,
        bytes: 0,
        error: '',
        notify: remote,
        createdAt: now(),
        updatedAt: now()
      };
      records.set(rec.id, rec);
      return rec;
    });
    p.status = 'queued';
    await writeAtomic(planFile, JSON.stringify(p, null, 2));
    await persist();
    created.forEach((rec, i) => {
      emit(rec);
      startRender(built[i], rec);
    });
    logger.info('video: render queued', { planId, jobs: created.map((r) => r.id) });
    return { planId, jobs: created.map(publicRecord) };
  }

  function list({ kind } = {}) {
    return [...records.values()]
      .filter((r) => !kind || r.kind === kind)
      .sort((a, b) => String(b.createdAt).localeCompare(String(a.createdAt)))
      .map(publicRecord);
  }

  // Status of one video or render job. Also reports the render queue.
  async function status(id) {
    await ready;
    const r = records.get(id);
    if (!r) throw new Error('video not found');
    return { ...publicRecord(r), queue: renderer.status() };
  }

  async function cancel(id) {
    await ready;
    const r = records.get(id);
    if (!r) throw new Error('video not found');
    if (!ACTIVE.includes(r.status)) return { cancelled: false, status: r.status };
    return { cancelled: renderer.cancel(id) };
  }

  async function remove(id) {
    await ready;
    const r = records.get(id);
    if (!r) throw new Error('video not found');
    if (ACTIVE.includes(r.status)) throw new Error('Cancel the render before removing it.');
    records.delete(id);
    await persist();
    const files = [path.join(jobsDir, `${id}.json`)];
    if (path.dirname(r.output || '') === root) files.push(r.output);
    await Promise.all(files.map((f) => fs.promises.rm(f, { force: true }).catch(() => {})));
    return { removed: true };
  }

  function requireDone(videoId) {
    const r = records.get(videoId);
    if (!r) throw new Error('video not found');
    if (r.status !== 'done') throw new Error('finish the render first');
    if (!fs.existsSync(r.output)) throw new Error('the video file is missing');
    return r;
  }

  // Burns captions into a new copy of the video. lines: strings (spread evenly) or {text,start,end}.
  async function addCaptions(videoId, lines) {
    await ready;
    const src = requireDone(videoId);
    const id = uuid();
    const output = path.join(root, `${id}.mp4`);
    const rec = {
      id,
      kind: 'captioned',
      planId: src.planId || null,
      sourceId: src.id,
      title: src.title,
      format: src.format,
      seconds: src.seconds,
      status: 'rendering',
      progress: 0,
      message: 'Adding captions',
      output,
      bytes: 0,
      error: '',
      notify: null,
      createdAt: now(),
      updatedAt: now()
    };
    records.set(id, rec);
    await persist();
    emit(rec);
    try {
      await serialFF(() => ff.captionVideo({ input: src.output, output, captions: lines, tmpDir }));
      const st = await fs.promises.stat(output);
      await update(id, { status: 'done', progress: 100, message: 'Captioned', bytes: st.size });
      return publicRecord(records.get(id));
    } catch (err) {
      await update(id, { status: 'failed', message: 'Failed', error: err.message });
      throw err;
    }
  }

  // Re-encodes a finished video for a platform. Returns the file path (the folder can be opened).
  async function exportForPlatform(videoId, platform) {
    await ready;
    if (!Object.keys(ff.PLATFORMS).includes(platform)) throw new Error('platform must be tiktok, youtube_shorts or youtube');
    const src = requireDone(videoId);
    await fs.promises.mkdir(exportsDir, { recursive: true });
    const out = path.join(exportsDir, `${src.id}-${platform}.mp4`);
    const r = await serialFF(() => ff.exportForPlatform({ input: src.output, output: out, platform }));
    return { path: out, platform, width: r.width, height: r.height, seconds: r.seconds, warnings: r.warnings };
  }

  // What is set up: Blender, the render script, ffmpeg, the map and the characters.
  async function readiness() {
    const s = await getSettings();
    let blender;
    try {
      const b = findBlender(s.blenderPath);
      blender = { found: true, verified: b !== 'blender', path: b };
    } catch (err) {
      blender = { found: false, verified: false, path: '', error: err.message };
    }
    let ffmpeg = true;
    try { ff.ffmpegBinary(); } catch (_) { ffmpeg = false; }
    const map = s.mapPath ? await readMapInfo(s.mapPath) : null;
    return {
      blender,
      scriptFound: fs.existsSync(renderer.scriptPath),
      ffmpeg,
      mapPath: s.mapPath || '',
      mapSource: map ? map.source : '',
      mapWarnings: map ? map.warnings : ['No map set. Export the map from Unity and choose it in the Video tab.'],
      characters: Array.isArray(s.characterModels) ? s.characterModels : [],
      defaultVideoFormat: s.defaultVideoFormat,
      queue: renderer.status()
    };
  }

  // Cancels running renders and waits for pending writes, so the records on disk are current.
  async function dispose() {
    renderer.cancelAll();
    await new Promise((r) => setImmediate(r));
    await writeChain.catch(() => {});
  }

  return {
    ready,
    plan,
    renderPlan,
    list,
    status,
    get: status,
    cancel,
    remove,
    addCaptions,
    exportForPlatform,
    readiness,
    paths: () => ({ dir: root, jobsDir, plansDir, exportsDir }),
    dispose
  };
}

module.exports = { createVideo, defaultVideoRoot, PLATFORMS: Object.keys(ff.PLATFORMS) };
