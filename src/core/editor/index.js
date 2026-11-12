'use strict';
// The editor service: analyze a raw recording, plan an edit, render it, keep the history and learn from
// the owner's ratings. Public surface (all async, JSON in and out):
//   analyze(file) -> {id, ...summary}
//   plan(analysisId, {platform, request, styleId?, musicDir?}) -> {id, styleId, hook, segments, music, ...}
//   render(planId, onProgress({percent, message})) -> {id, editId, output, thumbnail, durationSec, ...}
//   list(), get(id), feedback(editId, {rating, notes}), styles(), history(n), cancel(id), exportTrainingSet()
// Analyses and renders each run one at a time (two queues). Everything is stored under dataDir/editor.
const fs = require('node:fs');
const path = require('node:path');
const { uuid, nowIso } = require('../util');
const { EditorError, probeFile } = require('./ff');
const { analyzeVideo } = require('./analyze');
const { STYLES, listStyles, getStyle, resolveFontFamily, bundledFontsDir } = require('./styles');
const { ensureSfx, scanMusicDir } = require('./audio');
const { createHistory, RECENT_MUSIC } = require('./history');
const { createPreferences } = require('./preferences');
const plan = require('./plan');
const { renderEdit } = require('./render');

const VIDEO_EXT = /\.(mp4|mov|mkv|webm|avi|m4v)$/i;
const ID_RE = /^[A-Za-z0-9-]{8,64}$/;
const DEFAULT_TRANSCRIBE_MINUTES = 15;

function createEditor({ dataDir, logger, llm, voice, getSettings, musicDir: musicDirOpt, rng } = {}) {
  if (!dataDir || typeof dataDir !== 'string') throw new Error('createEditor: dataDir is required');
  const random = typeof rng === 'function' ? rng : Math.random;
  const root = path.join(dataDir, 'editor');
  const dirs = {
    analysis: path.join(root, 'analysis'),
    plans: path.join(root, 'plans'),
    edits: path.join(root, 'edits'),
    out: path.join(root, 'out'),
    tmp: path.join(root, 'tmp'),
    music: path.join(root, 'music', 'generated'),
    tempo: path.join(root, 'music', 'tempo'),
    sfx: path.join(root, 'sfx'),
    training: path.join(root, 'training')
  };

  // Every log line carries the editor scope; the file names and paths outside dataDir are never logged.
  const log = (level, msg, meta = {}) => {
    try {
      const fn = logger && logger[level];
      if (typeof fn === 'function') fn.call(logger, `editor: ${msg}`, { scope: 'editor', ...meta });
    } catch (_) { /* logging must never break an edit */ }
  };

  const history = createHistory({ dataDir, logger: { warn: (m, x) => log('warn', m, x) } });
  const preferences = createPreferences({ dataDir, history, llm, logger: { info: (m, x) => log('info', m, x), warn: (m, x) => log('warn', m, x) } });

  const settings = async () => {
    try { return (typeof getSettings === 'function' ? await getSettings() : null) || {}; } catch (_) { return {}; }
  };

  async function writeJson(file, value) {
    await fs.promises.mkdir(path.dirname(file), { recursive: true });
    const tmp = `${file}.${process.pid}.tmp`;
    await fs.promises.writeFile(tmp, JSON.stringify(value, null, 2), 'utf8');
    await fs.promises.rename(tmp, file);
  }

  async function readJson(file) {
    try { return JSON.parse(await fs.promises.readFile(file, 'utf8')); } catch (_) { return null; }
  }

  const cleanText = (s, max) => String(s ?? '').replace(/[\u0000-\u001f\u007f]/g, ' ').replace(/\s+/g, ' ').trim().slice(0, max);
  const requireId = (id, what) => {
    if (!ID_RE.test(String(id || ''))) throw new EditorError(`${what} id is not valid`, 'BAD_INPUT');
    return String(id);
  };

  // Two queues: one analysis at a time, one render at a time.
  const queue = () => {
    let chain = Promise.resolve();
    return (fn) => {
      const run = chain.catch(() => {}).then(fn);
      chain = run.catch(() => {});
      return run;
    };
  };
  const analysisQueue = queue();
  const renderQueue = queue();
  const jobs = new Map(); // editId -> {editId, planId, state, child, cancelled}

  // ---- analyze ----
  async function analyze(file) {
    if (typeof file !== 'string' || !path.isAbsolute(file)) throw new EditorError('analyze needs the absolute path of a video file', 'BAD_INPUT');
    if (!VIDEO_EXT.test(file)) throw new EditorError('unsupported file type (use mp4, mov, mkv, webm, avi or m4v)', 'BAD_INPUT');
    if (!fs.existsSync(file)) throw new EditorError('the file is not there any more', 'SOURCE_MISSING');
    const id = uuid();
    return analysisQueue(async () => {
      const s = await settings();
      const minutes = Number(s.editorTranscribeMaxMinutes) > 0 ? Number(s.editorTranscribeMaxMinutes) : DEFAULT_TRANSCRIBE_MINUTES;
      const started = Date.now();
      log('info', 'analysis started', { analysisId: id, file: path.basename(file) });
      const doc = await analyzeVideo({
        file,
        id,
        tmpDir: path.join(dirs.tmp, `analysis-${id}`),
        voice,
        transcribe: s.editorTranscribe !== false,
        maxTranscribeSeconds: minutes * 60,
        log,
        onSpawn: () => {}
      });
      await writeJson(path.join(dirs.analysis, `${id}.json`), doc);
      await fs.promises.rm(path.join(dirs.tmp, `analysis-${id}`), { recursive: true, force: true }).catch(() => {});
      log('info', 'analysis saved', { analysisId: id, ms: Date.now() - started, candidates: doc.candidates.length, warnings: doc.warnings.length });
      return summarizeAnalysis(doc);
    });
  }

  function summarizeAnalysis(doc) {
    const best = doc.candidates.slice().sort((a, b) => b.score - a.score).slice(0, 5);
    return {
      id: doc.id,
      analysisId: doc.id,
      file: doc.source.name,
      durationSec: doc.probe.seconds,
      width: doc.probe.width,
      height: doc.probe.height,
      fps: doc.probe.fps,
      hasAudio: doc.probe.hasAudio,
      cuts: doc.scenes.count,
      candidates: best,
      transcript: doc.transcript.status,
      warnings: doc.warnings,
      timingsMs: doc.timingsMs
    };
  }

  // ---- plan ----
  function normalizePlatform(p) {
    const key = String(p || '').trim().toLowerCase().replace(/\s+/g, '');
    const aliases = { 'tik-tok': 'tiktok', yt: 'youtube', shorts: 'youtube_shorts', 'youtube-shorts': 'youtube_shorts', youtubeshorts: 'youtube_shorts', reels: 'youtube_shorts' };
    const k = aliases[key] || key || 'tiktok';
    if (!plan.PLATFORMS[k]) throw new EditorError(`platform must be one of ${Object.keys(plan.PLATFORMS).join(', ')}`, 'BAD_INPUT');
    return k;
  }

  async function planEdit(analysisId, opts = {}) {
    const aid = requireId(analysisId, 'analysis');
    const doc = await readJson(path.join(dirs.analysis, `${aid}.json`));
    if (!doc) throw new EditorError('that analysis is not found; run analyze again', 'NOT_FOUND');
    const platform = normalizePlatform(opts.platform);
    const spec = plan.PLATFORMS[platform];
    const request = cleanText(opts.request, 500);
    const s = await settings();
    const prefs = await preferences.derive();
    const recentStyles = await history.recentStyles();
    const recent = await history.recent(RECENT_MUSIC);
    const recentMusicIds = recent.map((r) => r.musicId).filter(Boolean);
    const recentSeeds = recent.map((r) => r.musicSeed).filter((x) => Number.isFinite(x));
    const recentHooks = await history.recentHooks();

    const chosen = plan.chooseStyle({
      styleId: opts.styleId ? cleanText(opts.styleId, 40) : null,
      recentStyles,
      disabled: prefs.disabledStyles,
      byStyle: prefs.byStyle,
      rng: random
    });
    const dir = s.musicDir || opts.musicDir || musicDirOpt || '';
    const tracks = await scanMusicDir(dir);
    const music = await plan.chooseMusic({
      style: chosen.style,
      tracks,
      recentMusicIds,
      recentSeeds,
      rng: random,
      genDir: dirs.music,
      tempoDir: dirs.tempo,
      logger: { warn: (m, x) => log('warn', m, x) }
    });
    log('info', 'style and music chosen', {
      analysisId: aid,
      styleId: chosen.style.id,
      reason: chosen.reason,
      rejected: chosen.rejected.map((r) => `${r.id}: ${r.reason}`),
      musicSource: music.source,
      musicId: music.id,
      musicBpm: music.bpm,
      ownerTracks: tracks.length
    });

    const srcDur = doc.probe.seconds;
    const bestCandidate = doc.candidates.slice().sort((a, b) => b.score - a.score)[0] || null;
    const ctx = {
      platform,
      spec,
      range: plan.lengthRange(spec, srcDur),
      srcDur,
      width: doc.probe.width,
      height: doc.probe.height,
      hasAudio: doc.probe.hasAudio,
      silence: doc.silence || [],
      style: chosen.style,
      music: { id: music.id, start: music.start, gain: music.gain, beatSec: music.beatSec },
      candidates: doc.candidates,
      topPeak: bestCandidate ? { peakAt: bestCandidate.peakAt } : null,
      transcript: doc.transcript.snippets || [],
      request,
      rules: prefs.rules,
      examples: prefs.examples,
      recentHooks,
      defaultEndCard: { text: cleanText(s.gameName, 40) || 'Monkee Mystery', seconds: chosen.style.endCard.seconds },
      sourceCrop: normalizeCrop(opts.vrCrop),
      stabilize: Boolean(opts.stabilize),
      rng: random,
      gameName: cleanText(s.gameName, 40) || 'Monkee Mystery'
    };

    const modelPlan = await plan.planWithModel(ctx, { llm, logger: { info: (m, x) => log('info', m, x) } });
    let edl = modelPlan.edl;
    let source = modelPlan.source;
    if (!edl) {
      log('warn', 'using the deterministic plan', { analysisId: aid, reason: modelPlan.fallbackReason, problems: modelPlan.errors.length });
      const fb = plan.fallbackEdl(ctx);
      const check = plan.validateEdl(fb, ctx);
      if (!check.ok) throw new EditorError(`could not build a plan: ${check.errors.join('; ')}`, 'PLAN_FAILED');
      edl = check.edl;
      source = 'fallback';
    }
    const snapped = plan.snapToBeats(edl, ctx);
    edl = snapped.edl;
    const timeline = plan.timelineOf(edl.segments);

    const planId = uuid();
    const record = {
      planId,
      createdAt: nowIso(),
      analysisId: aid,
      platform,
      request,
      styleId: chosen.style.id,
      styleName: chosen.style.name,
      styleReason: chosen.reason,
      rejectedStyles: chosen.rejected,
      music: {
        id: music.id,
        source: music.source,
        license: music.license,
        mood: music.mood,
        bpm: music.bpm,
        key: music.key,
        seed: music.seed,
        generated: music.generated,
        start: music.start,
        gain: music.gain,
        fileName: music.fileName,
        file: music.file
      },
      edl,
      source,
      repairs: modelPlan.repairs,
      fallbackReason: modelPlan.fallbackReason,
      validationErrors: modelPlan.errors,
      beatSnaps: snapped.snapped,
      prompt: modelPlan.prompt || '',
      rules: prefs.rules,
      range: ctx.range,
      sourceHash: doc.source.hash
    };
    await writeJson(path.join(dirs.plans, `${planId}.json`), record);
    log('info', 'plan saved', {
      planId, analysisId: aid, styleId: chosen.style.id, platform, source,
      repairs: modelPlan.repairs, fallbackReason: modelPlan.fallbackReason || undefined,
      segments: edl.segments.length, seconds: timeline.total, beatSnaps: snapped.snapped
    });
    return summarizePlan(record, timeline);
  }

  function normalizeCrop(c) {
    if (!c || typeof c !== 'object') return null;
    const v = ['x', 'y', 'w', 'h'].map((k) => Number(c[k]));
    if (v.some((n) => !Number.isFinite(n))) return null;
    const [x, y, w, h] = v;
    if (x < 0 || y < 0 || w <= 0 || h <= 0 || x + w > 1.0001 || y + h > 1.0001) return null;
    return { x, y, w, h };
  }

  function summarizePlan(record, timeline) {
    const edl = record.edl;
    const style = getStyle(record.styleId);
    const segments = edl.segments.map((s, i) => ({
      start: timeline.segs[i].start,
      duration: timeline.segs[i].dur,
      end: timeline.segs[i].end,
      src_in: s.src_in,
      src_out: s.src_out,
      speed: s.speed,
      zoom: s.zoom,
      transition: s.transition_in,
      caption: s.caption,
      sfx: s.sfx
    }));
    return {
      id: record.planId,
      planId: record.planId,
      analysisId: record.analysisId,
      platform: record.platform,
      styleId: record.styleId,
      styleName: style ? style.name : record.styleId,
      styleReason: record.styleReason,
      rejectedStyles: record.rejectedStyles,
      hook: edl.hook,
      captions: edl.captions,
      segments,
      segmentCount: segments.length,
      durationSec: timeline.total,
      music: { id: record.music.id, mood: record.music.mood, source: record.music.source, bpm: record.music.bpm, generated: record.music.generated, license: record.music.license },
      musicMood: record.music.mood || 'custom',
      endCard: edl.end_card,
      source: record.source,
      repairs: record.repairs,
      fallbackReason: record.fallbackReason,
      beatSnaps: record.beatSnaps,
      warnings: record.validationErrors.length ? [`model repairs: ${record.validationErrors.slice(0, 3).join('; ')}`] : []
    };
  }

  // ---- render ----
  async function render(planId, onProgress) {
    const pid = requireId(planId, 'plan');
    const planRec = await readJson(path.join(dirs.plans, `${pid}.json`));
    if (!planRec) throw new EditorError('that plan is not found; plan again', 'NOT_FOUND');
    const editId = uuid();
    const job = { editId, planId: pid, state: 'queued', child: null, cancelled: false };
    jobs.set(editId, job);
    return renderQueue(async () => {
      if (job.cancelled) {
        jobs.delete(editId);
        throw new EditorError('the render was cancelled before it started', 'ECANCELLED');
      }
      job.state = 'rendering';
      const started = Date.now();
      const analysis = await readJson(path.join(dirs.analysis, `${planRec.analysisId}.json`));
      const record = {
        editId,
        planId: pid,
        analysisId: planRec.analysisId,
        platform: planRec.platform,
        styleId: planRec.styleId,
        styleName: planRec.styleName,
        request: planRec.request,
        prompt: planRec.prompt,
        edl: planRec.edl,
        hook: planRec.edl.hook,
        status: 'rendering',
        createdAt: nowIso(),
        output: '',
        thumbnail: '',
        musicId: planRec.music.id,
        musicMood: planRec.music.mood || 'custom',
        musicSeed: planRec.music.seed,
        musicGenerated: planRec.music.generated,
        sourceHash: planRec.sourceHash
      };
      try {
        if (!analysis) throw new EditorError('the analysis for this plan is gone', 'NOT_FOUND');
        const src = analysis.source.path;
        if (!fs.existsSync(src)) throw new EditorError('the source video is no longer at its original path', 'SOURCE_MISSING');
        const style = getStyle(planRec.styleId);
        if (!style) throw new EditorError(`style ${planRec.styleId} is no longer available`, 'UNKNOWN_STYLE');
        const spec = plan.PLATFORMS[planRec.platform];
        const sfxFiles = await ensureSfx(dirs.sfx);
        const fonts = resolveFontFamily(style.captions.font);
        const outFile = path.join(dirs.out, `${editId}.mp4`);
        const thumbFile = path.join(dirs.out, `${editId}.jpg`);
        await fs.promises.mkdir(dirs.out, { recursive: true });
        record.output = outFile;
        record.thumbnail = thumbFile;
        await writeJson(path.join(dirs.edits, `${editId}.json`), record);
        log('info', 'render started', {
          editId, planId: pid, styleId: style.id, platform: planRec.platform, musicSource: planRec.music.source,
          segments: planRec.edl.segments.length, fontFallback: fonts.fallback
        });
        const result = await renderEdit({
          edl: planRec.edl,
          style,
          src: { path: src, hasAudio: analysis.probe.hasAudio, width: analysis.probe.width, height: analysis.probe.height },
          music: { file: planRec.music.file, gain: planRec.music.gain, start: planRec.music.start },
          sfxFiles,
          size: { W: spec.width, H: spec.height },
          workDir: path.join(dirs.tmp, editId),
          outFile,
          thumbFile,
          fontFamily: fonts.family,
          fontsDir: fonts.fontsDir || null,
          onProgress: (p) => { try { if (onProgress) onProgress({ percent: p.percent, message: p.message, stage: p.stage }); } catch (_) { /* a broken listener is not fatal */ } },
          onSpawn: (child) => { job.child = child; },
          isCancelled: () => job.cancelled,
          log
        });
        const probed = await probeFile(outFile).catch(() => null);
        const bytes = (await fs.promises.stat(outFile)).size;
        const avgShotSec = planRec.edl.segments.length
          ? result.timeline.reduce((a, t) => a + t.dur, 0) / result.timeline.length
          : null;
        Object.assign(record, {
          status: 'done',
          bytes,
          durationSec: probed ? probed.seconds : result.seconds,
          renderMs: Date.now() - started,
          avgShotSec: Math.round((avgShotSec || 0) * 100) / 100,
          captions: planRec.edl.captions,
          loudness: result.loudness,
          title: `${style.name}: ${planRec.edl.hook}`.slice(0, 120),
          thumbnailOk: result.thumbnail
        });
        await writeJson(path.join(dirs.edits, `${editId}.json`), record);
        await history.append({
          kind: 'render',
          editId,
          planId: pid,
          sourceHash: planRec.sourceHash,
          styleId: style.id,
          styleName: style.name,
          planId: pid,
          musicId: planRec.music.id,
          musicSeed: planRec.music.seed,
          musicMood: planRec.music.mood || 'custom',
          musicGenerated: planRec.music.generated,
          sfx: planRec.edl.segments.map((x) => x.sfx).filter(Boolean),
          captions: planRec.edl.captions,
          hook: planRec.edl.hook,
          platform: planRec.platform,
          seconds: record.durationSec,
          avgShotSec: record.avgShotSec,
          renderMs: record.renderMs
        });
        log('info', 'render done', { editId, planId: pid, renderMs: record.renderMs, bytes, seconds: record.durationSec });
        return {
          id: editId,
          editId,
          planId: pid,
          status: 'done',
          output: outFile,
          thumbnail: thumbFile,
          durationSec: record.durationSec,
          bytes,
          renderMs: record.renderMs,
          styleId: style.id,
          hook: planRec.edl.hook,
          title: record.title
        };
      } catch (err) {
        const cancelled = job.cancelled || err.code === 'ECANCELLED';
        record.status = cancelled ? 'cancelled' : 'failed';
        record.error = cancelled ? 'cancelled' : cleanText(err.message, 400);
        if (record.output) {
          await fs.promises.rm(`${record.output}.part.mp4`, { force: true }).catch(() => {});
          if (cancelled) await fs.promises.rm(record.output, { force: true }).catch(() => {});
        }
        await writeJson(path.join(dirs.edits, `${editId}.json`), record).catch(() => {});
        log(cancelled ? 'info' : 'error', cancelled ? 'render cancelled' : 'render failed', { editId, planId: pid, code: err.code || 'ERROR', error: record.error });
        throw err;
      } finally {
        jobs.delete(editId);
        job.child = null;
        await fs.promises.rm(path.join(dirs.tmp, editId), { recursive: true, force: true }).catch(() => {});
      }
    });
  }

  // ---- queries ----
  async function list() {
    let names = [];
    try { names = await fs.promises.readdir(dirs.edits); } catch (_) { return []; }
    const out = [];
    for (const n of names) {
      if (!n.endsWith('.json')) continue;
      const rec = await readJson(path.join(dirs.edits, n));
      if (!rec) continue;
      out.push({
        editId: rec.editId,
        planId: rec.planId,
        status: rec.status,
        styleId: rec.styleId,
        styleName: rec.styleName,
        platform: rec.platform,
        hook: rec.hook,
        title: rec.title || rec.hook,
        durationSec: rec.durationSec,
        output: rec.output,
        rating: rec.feedback ? rec.feedback.rating : null,
        createdAt: rec.createdAt
      });
    }
    return out.sort((a, b) => (a.createdAt < b.createdAt ? 1 : -1)).slice(0, 200);
  }

  async function get(id) {
    const safe = requireId(id, 'edit');
    const edit = await readJson(path.join(dirs.edits, `${safe}.json`));
    if (edit) return { ...edit, id: edit.editId, rating: edit.feedback ? edit.feedback.rating : null, notes: edit.feedback ? edit.feedback.notes : '' };
    const p = await readJson(path.join(dirs.plans, `${safe}.json`));
    if (p) return { ...p, id: p.planId };
    return null;
  }

  async function feedback(editId, { rating, notes } = {}) {
    const id = requireId(editId, 'edit');
    const r = Math.round(Number(rating));
    if (!Number.isFinite(r) || r < 1 || r > 5) throw new EditorError('rating must be a whole number from 1 to 5', 'BAD_INPUT');
    const text = cleanText(notes, 500);
    const rec = await readJson(path.join(dirs.edits, `${id}.json`));
    if (!rec) throw new EditorError('that edit is not found', 'NOT_FOUND');
    rec.feedback = { rating: r, notes: text, at: nowIso() };
    await writeJson(path.join(dirs.edits, `${id}.json`), rec);
    await history.feedbackFor(id, r, text);
    const prefs = await preferences.derive({ summarize: false });
    log('info', 'feedback saved', { editId: id, planId: rec.planId, rating: r, hasNotes: text.length > 0, styleId: rec.styleId, disabledStyles: prefs.disabledStyles.length });
    return { ok: true, editId: id, rating: r, styleId: rec.styleId, disabledStyles: prefs.disabledStyles, rules: prefs.rules };
  }

  async function styles() {
    const prefs = await preferences.derive({ summarize: false });
    return listStyles().map((s) => ({
      ...s,
      disabled: prefs.disabledStyles.includes(s.id),
      averageRating: prefs.byStyle[s.id] ? prefs.byStyle[s.id].avg : null,
      ratedEdits: prefs.byStyle[s.id] ? prefs.byStyle[s.id].n : 0
    }));
  }

  async function historyList(n = 20) {
    const rows = await history.history(n);
    return rows.map((r) => ({
      editId: r.editId,
      planId: r.planId,
      styleId: r.styleId,
      styleName: r.styleName || r.styleId,
      hook: r.hook,
      platform: r.platform,
      seconds: r.seconds,
      rating: r.feedback ? r.feedback.rating : null,
      notes: r.feedback ? r.feedback.notes : '',
      createdAt: r.ts
    }));
  }

  async function cancel(id) {
    const key = String(id || '');
    const job = [...jobs.values()].find((j) => j.editId === key || j.planId === key);
    if (!job) return { ok: false, reason: 'no render is queued or running with that id' };
    job.cancelled = true;
    if (job.child) {
      try { job.child.kill('SIGKILL'); } catch (_) { /* already exited */ }
    }
    log('info', 'cancel requested', { editId: job.editId, state: job.state });
    return { ok: true, editId: job.editId, planId: job.planId, state: job.state };
  }

  async function exportTrainingSet() {
    return preferences.exportTrainingSet();
  }

  return {
    analyze,
    plan: planEdit,
    render,
    list,
    get,
    feedback,
    styles,
    history: historyList,
    cancel,
    exportTrainingSet,
    platforms: Object.keys(plan.PLATFORMS),
    learnedRules: async () => (await preferences.derive({ summarize: false })).rules,
    // Exposed for tests and the Editor view.
    _paths: { root, ...dirs, sfxDir: dirs.sfx, fontsDir: bundledFontsDir() },
    _constants: { STYLE_COUNT: STYLES.length }
  };
}

module.exports = { createEditor };
