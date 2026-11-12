'use strict';
// Music and SFX for the editor, with no dependencies.
//  - A procedural synth renders royalty-free beds (30-60 s, five moods, BPM and key set, randomized per seed)
//    and six SFX as 16-bit stereo WAV at 44.1 kHz. Nothing is sampled, so there is no licence to track.
//  - scanMusicDir reads the owner's folder (mp3/wav/ogg/m4a/flac). A sidecar JSON ({mood, bpm, license})
//    or the filename tags each track. Every track keeps its source for the log.
//  - detectTempo finds BPM and the first beat with an energy onset detector, so cuts can land on beats.
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { decodeMonoFloat } = require('./ff');
const { MOOD_IDS, SFX_NAMES } = require('./styles');

const SR = 44100;
const KEYS = { C: 0, 'C#': 1, D: 2, 'D#': 3, E: 4, F: 5, 'F#': 6, G: 7, 'G#': 8, A: 9, 'A#': 10, B: 11 };
const SCALES = {
  minor: [0, 2, 3, 5, 7, 8, 10],
  major: [0, 2, 4, 5, 7, 9, 11],
  dorian: [0, 2, 3, 5, 7, 9, 10],
  phrygian: [0, 1, 3, 5, 7, 8, 10]
};
const MOOD_SCALE = {
  'tense-pulse': ['phrygian', 'minor'],
  'upbeat-chiptune': ['major'],
  'lofi-chill': ['dorian', 'major'],
  'cinematic-drone': ['minor'],
  'comedic-bounce': ['major']
};
const MOOD_KEYWORDS = [
  [/tense|pulse|dark|horror|suspense|creep/i, 'tense-pulse'],
  [/upbeat|hype|chiptune|8bit|arcade|retro|energy/i, 'upbeat-chiptune'],
  [/lofi|lo-fi|chill|calm|cozy|cosy|soft/i, 'lofi-chill'],
  [/cinematic|drone|epic|trailer|ambient|orchestral/i, 'cinematic-drone'],
  [/comedy|comedic|bounce|funny|silly|goofy|bouncy/i, 'comedic-bounce']
];
const AUDIO_EXT = /\.(mp3|wav|ogg|m4a|flac)$/i;

// ---- deterministic randomness ----
function mulberry32(seed) {
  let a = seed >>> 0;
  return function next() {
    a = (a + 0x6D2B79F5) | 0;
    let t = Math.imul(a ^ (a >>> 15), 1 | a);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}
const pick = (rnd, arr) => arr[Math.floor(rnd() * arr.length) % arr.length];
const hz = (midi) => 440 * Math.pow(2, (midi - 69) / 12);

// ---- sample buffer and voices ----
class Buffer2 {
  constructor(seconds) {
    this.n = Math.max(1, Math.ceil(seconds * SR));
    this.l = new Float32Array(this.n);
    this.r = new Float32Array(this.n);
  }
  put(i, v, pan = 0) {
    if (i < 0 || i >= this.n) return;
    this.l[i] += v * (1 - pan) * 0.5;
    this.r[i] += v * (1 + pan) * 0.5;
  }
  // A tone with an optional pitch glide. kind: sine | square | tri | saw.
  tone(start, dur, { freq, kind = 'sine', amp = 0.3, attack = 0.005, decay = 0.2, pan = 0, glideTo = null, detune = 1 }) {
    const s0 = Math.floor(start * SR);
    const len = Math.floor(dur * SR);
    let phase = 0;
    for (let k = 0; k < len; k++) {
      const t = k / SR;
      const f = glideTo ? freq + (glideTo - freq) * (k / len) : freq;
      phase += (f * detune) / SR;
      phase -= Math.floor(phase);
      const env = Math.min(1, t / attack) * Math.exp(-t / decay) * (k > len * 0.85 ? (len - k) / (len * 0.15) : 1);
      let w;
      if (kind === 'square') w = phase < 0.5 ? 1 : -1;
      else if (kind === 'tri') w = 4 * Math.abs(phase - 0.5) - 1;
      else if (kind === 'saw') w = 2 * phase - 1;
      else w = Math.sin(2 * Math.PI * phase);
      this.put(s0 + k, w * amp * env, pan);
    }
  }
  // Filtered noise: a one-pole low-pass whose cutoff sweeps from fc0 to fc1 over the length.
  noise(start, dur, { amp = 0.2, fc0 = 800, fc1 = 800, env = 'pad', pan = 0, seed = 1, highpass = false }) {
    const rnd = mulberry32(seed);
    const s0 = Math.floor(start * SR);
    const len = Math.floor(dur * SR);
    let y = 0;
    for (let k = 0; k < len; k++) {
      const u = k / len;
      const fc = fc0 + (fc1 - fc0) * u;
      const a = 1 - Math.exp((-2 * Math.PI * fc) / SR);
      const x = rnd() * 2 - 1;
      y += a * (x - y);
      let v = highpass ? x - y : y;
      let e;
      if (env === 'hit') e = Math.exp(-(k / SR) * 30);
      else if (env === 'swell') e = u * u;
      else if (env === 'arch') e = Math.sin(Math.PI * u);
      else e = Math.min(1, u * 20) * Math.min(1, (1 - u) * 20);
      this.put(s0 + k, v * amp * e, pan);
    }
  }
  // Pitch sweep for kicks and booms.
  sweep(start, dur, { f0, f1, amp = 0.5, decay = 2.5, pan = 0 }) {
    const s0 = Math.floor(start * SR);
    const len = Math.floor(dur * SR);
    let phase = 0;
    for (let k = 0; k < len; k++) {
      const u = k / len;
      const f = f1 + (f0 - f1) * Math.exp(-u * 6);
      phase += f / SR;
      this.put(s0 + k, Math.sin(2 * Math.PI * phase) * amp * Math.exp(-(k / SR) * decay), pan);
    }
  }
  normalize(peak = 0.85) {
    let max = 0;
    for (let i = 0; i < this.n; i++) max = Math.max(max, Math.abs(this.l[i]), Math.abs(this.r[i]));
    if (max <= 0) return this;
    const g = peak / max;
    for (let i = 0; i < this.n; i++) { this.l[i] *= g; this.r[i] *= g; }
    return this;
  }
}

// 16-bit PCM stereo WAV.
function wavBuffer(buf) {
  const frames = buf.n;
  const dataBytes = frames * 4;
  const out = Buffer.alloc(44 + dataBytes);
  out.write('RIFF', 0, 'ascii');
  out.writeUInt32LE(36 + dataBytes, 4);
  out.write('WAVE', 8, 'ascii');
  out.write('fmt ', 12, 'ascii');
  out.writeUInt32LE(16, 16);
  out.writeUInt16LE(1, 20);
  out.writeUInt16LE(2, 22);
  out.writeUInt32LE(SR, 24);
  out.writeUInt32LE(SR * 4, 28);
  out.writeUInt16LE(4, 32);
  out.writeUInt16LE(16, 34);
  out.write('data', 36, 'ascii');
  out.writeUInt32LE(dataBytes, 40);
  let o = 44;
  const clip = (v) => Math.max(-1, Math.min(1, v));
  for (let i = 0; i < frames; i++) {
    out.writeInt16LE(Math.round(clip(buf.l[i]) * 32767), o);
    out.writeInt16LE(Math.round(clip(buf.r[i]) * 32767), o + 2);
    o += 4;
  }
  return out;
}

// ---- beds ----
// bars: 4 beats each. The bed is rendered in whole bars so it loops on the bar line.
function bedBars(bpm) {
  const secPerBar = 240 / bpm;
  return Math.max(1, Math.ceil(32 / secPerBar));
}

function chordOf(scale, deg) {
  const n = scale.length;
  const at = (d) => scale[d % n] + 12 * Math.floor(d / n);
  const root = at(deg);
  const third = at(deg + 2);
  const fifth = at(deg + 4);
  return [root, third > root ? third : third + 12, fifth > root ? fifth : fifth + 12];
}

function renderBed({ mood, bpm, rootMidi, scaleName, seed }) {
  const rnd = mulberry32(seed);
  const scale = SCALES[scaleName];
  const bars = bedBars(bpm);
  const beat = 60 / bpm;
  const buf = new Buffer2(bars * 4 * beat);
  const progressions = scaleName === 'major'
    ? [[0, 4, 5, 3], [0, 5, 3, 4], [0, 3, 4, 0]]
    : [[0, 5, 6, 4], [0, 3, 4, 0], [0, 6, 5, 6]];
  const prog = pick(rnd, progressions);
  const chordFor = (bar) => chordOf(scale, prog[bar % 4]).map((m) => m + rootMidi);
  const pan = (rnd() - 0.5) * 0.3;

  for (let bar = 0; bar < bars; bar++) {
    const t0 = bar * 4 * beat;
    const ch = chordFor(bar);
    if (mood === 'tense-pulse') {
      for (let e = 0; e < 8; e++) {
        const m = e % 2 === 0 ? ch[0] - 24 : ch[2] - 24;
        buf.tone(t0 + e * beat / 2, beat / 2.2, { freq: hz(m), kind: 'sine', amp: 0.42, decay: 0.12, attack: 0.004, pan });
        buf.noise(t0 + e * beat / 2, 0.04, { amp: 0.05, fc0: 6000, fc1: 6000, env: 'hit', seed: bar * 16 + e + 3, highpass: true });
      }
      if (bar % 2 === 1) buf.tone(t0 + beat * 2, beat * 1.5, { freq: hz(ch[0] + 12), kind: 'saw', amp: 0.08, attack: 0.05, decay: 0.8, pan: -pan });
    } else if (mood === 'upbeat-chiptune') {
      for (let e = 0; e < 16; e++) {
        const m = [ch[0], ch[1], ch[2], ch[1]][e % 4] + 12;
        buf.tone(t0 + e * beat / 4, beat / 5, { freq: hz(m), kind: 'square', amp: 0.13, decay: 0.09, attack: 0.002, pan: e % 2 ? 0.2 : -0.2 });
      }
      for (let q = 0; q < 4; q++) {
        buf.tone(t0 + q * beat, beat * 0.8, { freq: hz(ch[0] - 12), kind: 'tri', amp: 0.35, decay: 0.3, attack: 0.003 });
        if (q % 2 === 0) buf.sweep(t0 + q * beat, 0.16, { f0: 150, f1: 45, amp: 0.7, decay: 9 });
        if (q % 2 === 1) buf.noise(t0 + q * beat, 0.12, { amp: 0.22, fc0: 5000, fc1: 5000, env: 'hit', seed: bar * 8 + q + 11, highpass: true });
      }
    } else if (mood === 'lofi-chill') {
      buf.tone(t0, beat * 4 * 0.98, { freq: hz(ch[0] + 12), kind: 'tri', amp: 0.16, attack: 0.08, decay: 1.6, pan: -0.25 });
      buf.tone(t0, beat * 4 * 0.98, { freq: hz(ch[1] + 12), kind: 'tri', amp: 0.12, attack: 0.08, decay: 1.6, pan: 0.2 });
      buf.tone(t0, beat * 4 * 0.98, { freq: hz(ch[2] + 12), kind: 'tri', amp: 0.12, attack: 0.08, decay: 1.6, pan: 0 });
      buf.sweep(t0, 0.25, { f0: 110, f1: 50, amp: 0.4, decay: 14 });
      buf.sweep(t0 + beat * 2, 0.25, { f0: 110, f1: 50, amp: 0.36, decay: 14 });
      buf.noise(t0 + beat, 0.18, { amp: 0.12, fc0: 1800, fc1: 1200, env: 'hit', seed: bar * 4 + 7 });
      buf.noise(t0 + beat * 3, 0.18, { amp: 0.12, fc0: 1800, fc1: 1200, env: 'hit', seed: bar * 4 + 9 });
      buf.noise(t0, beat * 4, { amp: 0.012, fc0: 9000, fc1: 9000, env: 'pad', seed: 77 + bar, highpass: true });
    } else if (mood === 'cinematic-drone') {
      if (bar % 4 === 0) {
        buf.sweep(t0, 2.4, { f0: 90, f1: 28, amp: 0.8, decay: 0.9 });
        buf.noise(t0, 2.0, { amp: 0.12, fc0: 200, fc1: 2500, env: 'swell', seed: bar + 101 });
      }
      const padDur = beat * 4;
      [ch[0] - 12, ch[2] - 12, ch[0] + 12].forEach((m, k) => {
        buf.tone(t0, padDur, { freq: hz(m), kind: 'sine', amp: 0.13, attack: 1.2, decay: 3, pan: (k - 1) * 0.3 });
        buf.tone(t0, padDur, { freq: hz(m) * 1.004, kind: 'saw', amp: 0.035, attack: 1.4, decay: 3, pan: (k - 1) * 0.4 });
      });
      if (bar % 4 === 3) buf.noise(t0 + beat * 2, beat * 2, { amp: 0.14, fc0: 300, fc1: 6000, env: 'swell', seed: bar + 55 });
    } else { // comedic-bounce
      for (let e = 0; e < 8; e++) {
        const m = pick(rnd, [ch[0], ch[1], ch[2], ch[0] + 12]) + (rnd() < 0.2 ? 12 : 0);
        const accent = e % 4 === 0;
        buf.tone(t0 + e * beat / 2, beat / 2.5, {
          freq: hz(m + 12),
          kind: 'sine',
          amp: accent ? 0.34 : 0.22,
          decay: 0.09,
          attack: 0.002,
          pan: e % 2 ? 0.35 : -0.35,
          glideTo: accent ? hz(m + 19) : null
        });
      }
      for (let q = 0; q < 4; q++) {
        buf.tone(t0 + q * beat, beat * 0.7, { freq: hz(pick(rnd, [ch[0], ch[2]]) - 12), kind: 'tri', amp: 0.3, decay: 0.25, attack: 0.004 });
      }
      if (bar % 2 === 1) buf.noise(t0 + beat * 3.5, 0.1, { amp: 0.25, fc0: 4000, fc1: 4000, env: 'hit', seed: bar + 9, highpass: true });
    }
  }
  return buf.normalize(0.8);
}

const SFX_SPEC = {
  whoosh: { seconds: 0.9, seed: 3 },
  impact: { seconds: 1.4, seed: 5 },
  riser: { seconds: 1.6, seed: 7 },
  pop: { seconds: 0.12, seed: 9 },
  scratch: { seconds: 0.45, seed: 11 },
  ding: { seconds: 0.9, seed: 13 }
};

function renderSfx(name) {
  const spec = SFX_SPEC[name];
  if (!spec) throw new Error(`unknown sfx: ${name}`);
  const buf = new Buffer2(spec.seconds);
  if (name === 'whoosh') {
    buf.noise(0, spec.seconds, { amp: 0.9, fc0: 300, fc1: 5000, env: 'arch', seed: spec.seed });
  } else if (name === 'impact') {
    buf.sweep(0, spec.seconds, { f0: 120, f1: 32, amp: 0.95, decay: 2.2 });
    buf.noise(0, 0.08, { amp: 0.5, fc0: 3000, fc1: 3000, env: 'hit', seed: spec.seed });
  } else if (name === 'riser') {
    buf.noise(0, spec.seconds, { amp: 0.6, fc0: 200, fc1: 7000, env: 'swell', seed: spec.seed });
    buf.tone(0, spec.seconds, { freq: 200, glideTo: 820, kind: 'sine', amp: 0.2, attack: 0.3, decay: 1.2 });
  } else if (name === 'pop') {
    buf.tone(0, spec.seconds, { freq: 900, glideTo: 1400, kind: 'sine', amp: 0.8, attack: 0.001, decay: 0.03 });
  } else if (name === 'scratch') {
    buf.tone(0, spec.seconds, { freq: 2000, glideTo: 200, kind: 'saw', amp: 0.5, attack: 0.001, decay: 0.2 });
    buf.noise(0, spec.seconds, { amp: 0.4, fc0: 4000, fc1: 4000, env: 'pad', seed: spec.seed, highpass: true });
  } else if (name === 'ding') {
    buf.tone(0, spec.seconds, { freq: 1318.5, kind: 'sine', amp: 0.7, attack: 0.002, decay: 0.45 });
    buf.tone(0, spec.seconds, { freq: 2637, kind: 'sine', amp: 0.2, attack: 0.002, decay: 0.2 });
  }
  return buf.normalize(0.8);
}

// Writes SFX once into dataDir/editor/sfx and returns their paths.
async function ensureSfx(sfxDir) {
  await fs.promises.mkdir(sfxDir, { recursive: true });
  const out = {};
  for (const name of SFX_NAMES) {
    const file = path.join(sfxDir, `${name}.wav`);
    if (!fs.existsSync(file) || fs.statSync(file).size < 1000) {
      await fs.promises.writeFile(file, wavBuffer(renderSfx(name)));
    }
    out[name] = file;
  }
  return out;
}

// Renders a bed for (mood, bpm, key, seed) into genDir, once. Returns the file and the timing.
async function ensureBed({ genDir, mood, bpm, rootName = 'C', seed }) {
  if (!MOOD_IDS.includes(mood)) throw new Error(`unknown mood: ${mood}`);
  const root = 48 + (KEYS[rootName] ?? 0);
  const scaleName = pick(mulberry32(seed + 1), MOOD_SCALE[mood]);
  const id = `${mood}-${bpm}-${rootName.replace('#', 's')}-${seed}`;
  const file = path.join(genDir, `${id}.wav`);
  if (!fs.existsSync(file)) {
    await fs.promises.mkdir(genDir, { recursive: true });
    const bed = renderBed({ mood, bpm, rootMidi: root, scaleName, seed });
    await fs.promises.writeFile(file, wavBuffer(bed));
  }
  const bars = bedBars(bpm);
  return { file, seconds: bars * 4 * 60 / bpm, bpm, beatSec: 60 / bpm, scale: scaleName, bars };
}

// ---- owner music folder ----
function moodFromName(name) {
  for (const [re, mood] of MOOD_KEYWORDS) if (re.test(name)) return mood;
  return null;
}

async function scanMusicDir(dir) {
  if (!dir) return [];
  let names;
  try { names = await fs.promises.readdir(dir); } catch (_) { return []; }
  const tracks = [];
  for (const name of names.sort()) {
    if (!AUDIO_EXT.test(name)) continue;
    const file = path.join(dir, name);
    let meta = {};
    const sidecar = path.join(dir, name.replace(AUDIO_EXT, '.json'));
    try { meta = JSON.parse(await fs.promises.readFile(sidecar, 'utf8')) || {}; } catch (_) { meta = {}; }
    const mood = MOOD_IDS.includes(meta.mood) ? meta.mood : moodFromName(name);
    tracks.push({
      id: `owner-${crypto.createHash('sha1').update(name).digest('hex').slice(0, 10)}`,
      file,
      name,
      mood,
      bpm: Number.isFinite(Number(meta.bpm)) && Number(meta.bpm) > 0 ? Number(meta.bpm) : null,
      source: 'owner-folder',
      license: typeof meta.license === 'string' && meta.license ? meta.license : 'owner-provided'
    });
  }
  return tracks;
}

// Energy onset detector: frame RMS, positive flux, autocorrelation over 70-180 BPM.
function analyzeTempo(samples, rate = 8000) {
  const hop = 128;
  const frames = Math.floor(samples.length / hop);
  if (frames < 64) return null;
  const env = new Float32Array(frames);
  for (let f = 0; f < frames; f++) {
    let s = 0;
    for (let i = f * hop; i < (f + 1) * hop; i++) s += samples[i] * samples[i];
    env[f] = Math.sqrt(s / hop);
  }
  const flux = new Float32Array(frames);
  for (let f = 1; f < frames; f++) flux[f] = Math.max(0, env[f] - env[f - 1]);
  const framesPerSec = rate / hop;
  let best = { score: -1, lag: 0 };
  for (let bpm = 70; bpm <= 180; bpm += 0.5) {
    const lag = Math.round((60 / bpm) * framesPerSec);
    let sum = 0;
    for (let f = 0; f + lag < frames; f++) sum += flux[f] * flux[f + lag];
    if (sum > best.score) best = { score: sum, lag, bpm };
  }
  if (!best.lag) return null;
  let mean = 0;
  for (let f = 0; f < frames; f++) mean += flux[f];
  mean /= frames;
  let sd = 0;
  for (let f = 0; f < frames; f++) sd += (flux[f] - mean) ** 2;
  sd = Math.sqrt(sd / frames);
  let offset = 0;
  for (let f = 0; f < frames; f++) {
    if (flux[f] > mean + 1.5 * sd) { offset = f / framesPerSec; break; }
  }
  return { bpm: Math.round(best.bpm * 10) / 10, offset: Math.round(offset * 1000) / 1000 };
}

// Cached per file (path + size + mtime), so the detector runs once per track.
async function detectTempo(file, cacheDir) {
  const st = await fs.promises.stat(file);
  const key = crypto.createHash('sha1').update(`${file}|${st.size}|${st.mtimeMs}`).digest('hex').slice(0, 16);
  const cacheFile = path.join(cacheDir, `${key}.json`);
  try {
    return JSON.parse(await fs.promises.readFile(cacheFile, 'utf8'));
  } catch (_) { /* not cached yet */ }
  const samples = await decodeMonoFloat(file, { sampleRate: 8000, seconds: 180 });
  const tempo = analyzeTempo(samples, 8000);
  const result = tempo ? { ...tempo, analysedSeconds: Math.round(samples.length / 8000) } : { bpm: null, offset: 0, analysedSeconds: 0 };
  await fs.promises.mkdir(cacheDir, { recursive: true });
  await fs.promises.writeFile(cacheFile, JSON.stringify(result));
  return result;
}

module.exports = {
  SR,
  KEYS,
  SCALES,
  mulberry32,
  Buffer2,
  wavBuffer,
  renderBed,
  renderSfx,
  ensureSfx,
  ensureBed,
  scanMusicDir,
  moodFromName,
  analyzeTempo,
  detectTempo,
  bedBars
};
