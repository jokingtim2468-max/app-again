'use strict';
// Analysis of a raw recording with ffmpeg only (plus optional Whisper on 60 s chunks):
//   scene scores  one decode at 10 fps, scale=160, select='gte(scene,0)' with metadata print. A score above
//                 0.3 is a cut, the same test as select='gt(scene,0.3)'; the scores are also motion per second.
//   loudness      astats RMS per 0.5 s (asetnsamples=8000 at 16 kHz). Peaks are seconds well above their
//                 neighbourhood median; silence is 1 s or more below -50 dBFS.
//   transcript    optional: 60 s Opus chunks of the source, only where there is sound, through voice.transcribe.
//   scoring       each second gets motion, loudness jump, cut proximity, speech and a silence penalty.
//                 Candidates are 2-8 s windows around the best seconds, with reasons.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { runFfmpeg, probeFile, EditorError, lastLines } = require('./ff');

const MOTION_FPS = 10;
const SCENE_CUT = 0.3;
const SILENCE_DB = -50;
const SILENCE_MIN_SEC = 1;
const CHUNK_SEC = 60;
const TOP_N = 20;
const MIN_CANDIDATE = 2;
const MAX_CANDIDATE = 8;

const round = (n, d = 2) => Math.round(n * 10 ** d) / 10 ** d;

// A fingerprint that does not read the whole file: size, mtime, and the first and last megabyte.
async function fingerprint(file) {
  const st = await fs.promises.stat(file);
  const fd = await fs.promises.open(file, 'r');
  try {
    const head = Buffer.alloc(Math.min(1048576, st.size));
    await fd.read(head, 0, head.length, 0);
    const tailLen = Math.min(1048576, st.size);
    const tail = Buffer.alloc(tailLen);
    await fd.read(tail, 0, tailLen, Math.max(0, st.size - tailLen));
    const hash = crypto.createHash('sha256').update(String(st.size)).update(head).update(tail).digest('hex');
    return { hash, size: st.size };
  } finally {
    await fd.close();
  }
}

async function scanScenes(file, { onSpawn, seconds }) {
  const filter = `fps=${MOTION_FPS},scale=160:-2,select='gte(scene,0)',metadata=mode=print:key=lavfi.scene_score:file=-`;
  const res = await runFfmpeg(['-hide_banner', '-nostdin', '-nostats', '-i', file, '-an', '-vf', filter, '-f', 'null', '-'],
    { collectStdout: true, onSpawn });
  if (res.code !== 0) throw new EditorError(`scene analysis failed: ${lastLines(res.stderr)}`, 'ANALYZE_FAILED');
  const samples = [];
  let t = null;
  for (const line of res.stdout.split('\n')) {
    const tm = /pts_time:([\d.]+)/.exec(line);
    if (tm) { t = Number(tm[1]); continue; }
    const sc = /lavfi\.scene_score=([\d.eE+-]+)/.exec(line);
    if (sc && t !== null) { samples.push({ t, s: Number(sc[1]) }); t = null; }
  }
  const n = Math.max(1, Math.ceil(seconds));
  const sum = new Float64Array(n);
  const cnt = new Float64Array(n);
  const cuts = [];
  for (const { t: at, s } of samples) {
    const i = Math.floor(at);
    if (i < n) { sum[i] += s; cnt[i] += 1; }
    if (s > SCENE_CUT && (cuts.length === 0 || at - cuts[cuts.length - 1] >= 0.5)) cuts.push(round(at, 2));
  }
  const motion = Array.from(sum, (v, i) => (cnt[i] ? v / cnt[i] : 0));
  return { motion, cuts, frames: samples.length };
}

async function scanLoudness(file, { onSpawn }) {
  const filter = 'aresample=16000,asetnsamples=8000,astats=metadata=1:reset=1,ametadata=mode=print:key=lavfi.astats.Overall.RMS_level:file=-';
  const res = await runFfmpeg(['-hide_banner', '-nostdin', '-nostats', '-i', file, '-vn', '-af', filter, '-f', 'null', '-'],
    { collectStdout: true, onSpawn });
  if (res.code !== 0) throw new EditorError(`audio analysis failed: ${lastLines(res.stderr)}`, 'ANALYZE_FAILED');
  const rms = [];
  let t = null;
  for (const line of res.stdout.split('\n')) {
    const tm = /pts_time:([\d.]+)/.exec(line);
    if (tm) { t = Number(tm[1]); continue; }
    const v = /lavfi\.astats\.Overall\.RMS_level=(-?[\d.]+|-inf|inf)/.exec(line);
    if (v && t !== null) {
      const db = Number(v[1]);
      const i = Math.round(t / 0.5);
      rms[i] = Number.isFinite(db) ? db : (v[1].startsWith('-') ? -90 : 0);
      t = null;
    }
  }
  for (let i = 0; i < rms.length; i++) if (rms[i] === undefined) rms[i] = -90;
  return rms;
}

// Spans of at least SILENCE_MIN_SEC where every 0.5 s chunk is below SILENCE_DB.
function silenceSpans(rms) {
  const spans = [];
  let start = null;
  for (let i = 0; i <= rms.length; i++) {
    const quiet = i < rms.length && rms[i] < SILENCE_DB;
    if (quiet && start === null) start = i;
    if (!quiet && start !== null) {
      const len = (i - start) * 0.5;
      if (len >= SILENCE_MIN_SEC) spans.push({ start: round(start * 0.5, 2), end: round(i * 0.5, 2) });
      start = null;
    }
  }
  return spans;
}

// Whisper on 60 s chunks. Chunks with no sound are skipped (Whisper invents text on silence).
async function transcribeChunks(file, { seconds, rms, voice, tmpDir, maxSeconds, onSpawn, log }) {
  if (!voice || typeof voice.transcribe !== 'function') return { snippets: [], status: 'skipped: voice module not available' };
  try {
    const st = await voice.status?.();
    if (st && st.available === false) return { snippets: [], status: `skipped: ${st.reason || 'voice unavailable'}` };
  } catch (_) { /* status is optional */ }
  await fs.promises.mkdir(tmpDir, { recursive: true });
  const snippets = [];
  const limit = Math.min(seconds, maxSeconds);
  let chunkNo = 0;
  for (let start = 0; start < limit; start += CHUNK_SEC) {
    const len = Math.min(CHUNK_SEC, limit - start);
    const i0 = Math.floor(start / 0.5);
    const i1 = Math.min(rms.length, Math.ceil((start + len) / 0.5));
    const loud = rms.slice(i0, i1).some((db) => db >= SILENCE_DB);
    if (!loud) continue;
    chunkNo += 1;
    const out = path.join(tmpDir, `chunk-${process.pid}-${chunkNo}.ogg`);
    try {
      const enc = await runFfmpeg(['-hide_banner', '-nostdin', '-loglevel', 'error', '-ss', String(start), '-t', String(len), '-i', file,
        '-vn', '-ac', '1', '-ar', '16000', '-c:a', 'libopus', '-b:a', '24k', '-f', 'ogg', '-y', out], { onSpawn });
      if (enc.code !== 0) continue;
      const buf = await fs.promises.readFile(out);
      const result = await voice.transcribe(buf, { mime: 'audio/ogg', filename: 'chunk.ogg' });
      const text = String((result && result.text) || '').replace(/\s+/g, ' ').trim();
      if (/[A-Za-z0-9]/.test(text)) snippets.push({ start: round(start, 1), end: round(start + len, 1), text: text.slice(0, 400) });
    } catch (err) {
      // The model may be missing or still downloading. Keep what was heard and say why it stopped.
      log('warn', 'transcript chunk failed', { chunk: chunkNo, error: err.message });
      await fs.promises.rm(out, { force: true }).catch(() => {});
      return { snippets, status: `partial: ${err.message}` };
    }
    await fs.promises.rm(out, { force: true }).catch(() => {});
  }
  log('info', 'transcript done', { chunks: chunkNo, snippets: snippets.length, maxMinutes: Math.round(limit / 60) });
  return { snippets, status: seconds > maxSeconds ? `partial: first ${Math.round(maxSeconds / 60)} minutes` : 'ok' };
}

function median(values) {
  if (!values.length) return 0;
  const s = values.slice().sort((a, b) => a - b);
  return s[Math.floor(s.length / 2)];
}

// Scores each whole second in [0, 1]. Inputs are per-second motion, per-0.5 s RMS, cut times and snippets.
function scoreSeconds({ seconds, motion, rms, cuts, snippets, silence }) {
  const n = Math.max(1, Math.floor(seconds));
  const loud = Array.from({ length: n }, (_, i) => {
    const a = rms[2 * i];
    const b = rms[2 * i + 1];
    const vals = [a, b].filter((v) => v !== undefined);
    return vals.length ? vals.reduce((x, y) => x + y, 0) / vals.length : -90;
  });
  const delta = loud.map((v, i) => v - median(loud.slice(Math.max(0, i - 5), Math.min(n, i + 6))));
  const sorted = motion.slice(0, n).slice().sort((a, b) => a - b);
  const p95 = sorted[Math.floor(sorted.length * 0.95)] || 1;
  const motionN = Array.from({ length: n }, (_, i) => Math.min(1, (motion[i] || 0) / p95));
  const cutNear = Array.from({ length: n }, (_, i) => (cuts.some((c) => c >= i - 0.25 && c < i + 1) ? 1 : 0));
  const speech = Array.from({ length: n }, (_, i) => (snippets.some((s) => s.start <= i + 1 && s.end >= i) ? 1 : 0));
  const quiet = Array.from({ length: n }, (_, i) => silence.some((s) => s.start <= i && s.end >= i + 1));
  const score = Array.from({ length: n }, (_, i) => {
    const v = 0.35 * motionN[i] + 0.3 * Math.max(0, Math.min(1, delta[i] / 8)) + 0.2 * cutNear[i] + 0.15 * speech[i] - (quiet[i] ? 0.5 : 0);
    return Math.max(0, Math.min(1, v));
  });
  return { score, delta, motionN, cutNear, speech, loud };
}

function buildCandidates({ seconds, scores, cuts, snippets }) {
  const n = scores.score.length;
  const order = Array.from({ length: n }, (_, i) => i).sort((a, b) => scores.score[b] - scores.score[a]);
  const picked = [];
  for (const i of order) {
    if (picked.length >= TOP_N) break;
    if (scores.score[i] <= 0.05) break;
    if (picked.some((p) => Math.abs(p.peakSec - i) < 3)) continue;
    const start = Math.max(0, i - 1);
    let end = Math.min(seconds, i + 3);
    while (end - start < MAX_CANDIDATE && end < n && scores.score[end] >= 0.6 * scores.score[i]) end += 1;
    if (end - start < MIN_CANDIDATE) end = Math.min(seconds, start + MIN_CANDIDATE);
    const overlaps = picked.some((p) => start < p.end && end > p.start);
    if (overlaps) continue;
    const reasons = [];
    const cutHere = cuts.find((c) => c >= start && c <= end);
    if (cutHere !== undefined) reasons.push(`shot change at ${cutHere.toFixed(1)} s`);
    if (scores.delta[i] >= 3) reasons.push(`audio ${scores.delta[i].toFixed(1)} dB above nearby median`);
    if (scores.motionN[i] >= 0.7) reasons.push('high motion');
    const snip = snippets.find((s) => s.start <= i + 1 && s.end >= i);
    if (snip) reasons.push(`commentary: "${snip.text.slice(0, 80)}"`);
    if (!reasons.length) reasons.push('motion above the clip average');
    picked.push({
      start: round(start, 2),
      end: round(end, 2),
      duration: round(end - start, 2),
      peakAt: round(i + 0.5, 2),
      peakSec: i,
      score: round(scores.score[i], 2),
      reasons
    });
  }
  return picked.sort((a, b) => a.start - b.start).map((c, k) => ({ id: `c${k + 1}`, ...stripInternal(c) }));
}

function stripInternal(c) {
  const { peakSec, ...rest } = c;
  return rest;
}

// Loudness peaks: seconds at least 3 dB above their neighbourhood, best first.
function loudPeaks(scores, limit = 30) {
  const out = [];
  for (let i = 0; i < scores.delta.length; i++) {
    if (scores.delta[i] >= 3) out.push({ t: i + 0.5, db: round(scores.loud[i], 1), delta: round(scores.delta[i], 1) });
  }
  return out.sort((a, b) => b.delta - a.delta).slice(0, limit).sort((a, b) => a.t - b.t);
}

// analyzeVideo: full analysis of one source file. Returns the JSON stored under editor/analysis.
async function analyzeVideo({ file, id, tmpDir, voice, transcribe = true, maxTranscribeSeconds = 900, log, onSpawn }) {
  const timings = {};
  const t0 = Date.now();
  const probe = await probeFile(file);
  timings.probe = Date.now() - t0;
  if (probe.seconds < 1) throw new EditorError('the video is shorter than one second', 'TOO_SHORT');
  const fp = await fingerprint(file);
  log('info', 'probe done', { analysisId: id, seconds: round(probe.seconds, 1), width: probe.width, height: probe.height, fps: round(probe.fps, 2), hasAudio: probe.hasAudio, bytes: fp.size });

  let s = Date.now();
  const scenes = await scanScenes(file, { onSpawn, seconds: probe.seconds });
  timings.scenes = Date.now() - s;
  log('info', 'scene pass done', { analysisId: id, cuts: scenes.cuts.length, ms: timings.scenes });

  s = Date.now();
  const rms = probe.hasAudio ? await scanLoudness(file, { onSpawn }) : [];
  timings.audio = Date.now() - s;
  const silence = probe.hasAudio ? silenceSpans(rms) : [];
  log('info', 'audio pass done', { analysisId: id, chunks: rms.length, silentSpans: silence.length, ms: timings.audio });

  s = Date.now();
  let transcript = { snippets: [], status: probe.hasAudio ? 'skipped: transcription off' : 'skipped: no audio track' };
  if (transcribe && probe.hasAudio) {
    transcript = await transcribeChunks(file, { seconds: probe.seconds, rms, voice, tmpDir, maxSeconds: maxTranscribeSeconds, onSpawn, log });
  }
  timings.transcript = Date.now() - s;

  s = Date.now();
  const seconds = probe.seconds;
  const scores = scoreSeconds({ seconds, motion: scenes.motion, rms, cuts: scenes.cuts, snippets: transcript.snippets, silence });
  const candidates = buildCandidates({ seconds, scores, cuts: scenes.cuts, snippets: transcript.snippets });
  timings.score = Date.now() - s;
  log('info', 'scoring done', { analysisId: id, candidates: candidates.length, ms: timings.score });

  const warnings = [];
  if (!probe.hasAudio) warnings.push('no audio track: hype is judged from motion and cuts only');
  if (seconds > 1800) warnings.push('long recording: the analysis is coarse; trim the source for a tighter edit');
  if (transcript.status.startsWith('partial') || transcript.status.startsWith('skipped: ')) warnings.push(`transcript ${transcript.status}`);

  return {
    id,
    version: 1,
    createdAt: new Date().toISOString(),
    source: { path: file, name: path.basename(file), hash: fp.hash, size: fp.size },
    probe: { seconds: round(probe.seconds, 2), width: probe.width, height: probe.height, fps: round(probe.fps, 3), hasAudio: probe.hasAudio },
    scenes: { cuts: scenes.cuts, count: scenes.cuts.length, frames: scenes.frames },
    motion: scenes.motion.map((v) => round(v, 3)),
    loudness: { windowSec: 0.5, rmsDb: rms.map((v) => round(v, 1)) },
    silence: silence,
    peaks: loudPeaks({ ...scores }),
    transcript: { status: transcript.status, snippets: transcript.snippets },
    candidates,
    warnings,
    timingsMs: { ...timings, total: Date.now() - t0 }
  };
}

module.exports = {
  analyzeVideo,
  scoreSeconds,
  buildCandidates,
  silenceSpans,
  fingerprint,
  MOTION_FPS,
  SCENE_CUT,
  SILENCE_DB
};
