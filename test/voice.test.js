'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { createTranscriber, decodeToPcm, resolveModel, resolveLanguage } = require('../src/core/voice');

// Builds a PCM WAV in memory. fill(i) returns a sample in [-1, 1].
function makeWav({ sampleRate = 44100, seconds = 1, bits = 16, fill = () => 0 }) {
  const frames = Math.round(sampleRate * seconds);
  const bytesPer = bits / 8;
  const dataLen = frames * bytesPer;
  const buf = Buffer.alloc(44 + dataLen);
  buf.write('RIFF', 0);
  buf.writeUInt32LE(36 + dataLen, 4);
  buf.write('WAVE', 8);
  buf.write('fmt ', 12);
  buf.writeUInt32LE(16, 16);
  buf.writeUInt16LE(1, 20); // PCM
  buf.writeUInt16LE(1, 22); // mono
  buf.writeUInt32LE(sampleRate, 24);
  buf.writeUInt32LE(sampleRate * bytesPer, 28);
  buf.writeUInt16LE(bytesPer, 32);
  buf.writeUInt16LE(bits, 34);
  buf.write('data', 36);
  buf.writeUInt32LE(dataLen, 40);
  for (let i = 0; i < frames; i++) {
    const v = Math.max(-1, Math.min(1, fill(i, sampleRate)));
    const off = 44 + i * bytesPer;
    if (bits === 16) buf.writeInt16LE(Math.round(v * 32767), off);
    else buf.writeUInt8(Math.round(128 + v * 127), off);
  }
  return buf;
}

const sine = (i, rate) => 0.5 * Math.sin((2 * Math.PI * 440 * i) / rate);
const silent = () => 0;

function tmpDir() {
  return fs.mkdtempSync(path.join(os.tmpdir(), 'mm-voice-test-'));
}

const quietLogger = { debug() {}, info() {}, warn() {}, error() {} };

test('decodeToPcm turns a 1 s sine WAV into ~16000 mono float samples', async () => {
  const pcm = await decodeToPcm(makeWav({ sampleRate: 44100, seconds: 1, fill: sine }));
  assert.ok(pcm instanceof Float32Array);
  assert.ok(Math.abs(pcm.length - 16000) <= 160, `expected ~16000 samples, got ${pcm.length}`);
  let peak = 0;
  for (const v of pcm) peak = Math.max(peak, Math.abs(v));
  assert.ok(peak > 0.4 && peak < 0.6, `sine peak should be ~0.5, got ${peak}`);
});

test('decodeToPcm rejects audio longer than 10 minutes', async () => {
  // 8 kHz 8-bit silence, 601 s: about 4.8 MB on input, about 38.5 MB decoded at 16 kHz float.
  const long = makeWav({ sampleRate: 8000, seconds: 601, bits: 8, fill: silent });
  await assert.rejects(decodeToPcm(long), /longer than 10 minutes/);
});

test('decodeToPcm rejects input that is not audio', async () => {
  await assert.rejects(decodeToPcm(Buffer.from('this is not audio at all, just text')), /could not decode audio/);
});

test('decodeToPcm rejects empty input', async () => {
  await assert.rejects(decodeToPcm(Buffer.alloc(0)), /empty/);
});

test('status() before any load is not ready and does not load the model', async () => {
  let loads = 0;
  const t = createTranscriber({
    dataDir: tmpDir(),
    logger: quietLogger,
    getSettings: () => ({ whisperModel: 'whisper-base', whisperLanguage: 'en' }),
    loadPipeline: async () => { loads++; return async () => ({ text: '' }); }
  });
  const st = await t.status();
  assert.deepEqual(st, {
    ready: false,
    model: 'onnx-community/whisper-base',
    downloading: false,
    progress: 0,
    error: null
  });
  assert.equal(loads, 0);
});

test('transcriptions go through one queue: never more than one inference at a time', async () => {
  let active = 0;
  let maxActive = 0;
  let loads = 0;
  const fakePipe = async (pcm) => {
    active++;
    maxActive = Math.max(maxActive, active);
    await new Promise((r) => setTimeout(r, 40));
    active--;
    return { text: `  heard ${pcm.length}  ` };
  };
  const t = createTranscriber({
    dataDir: tmpDir(),
    logger: quietLogger,
    getSettings: () => ({ whisperModel: 'whisper-tiny', whisperLanguage: 'en' }),
    loadPipeline: async () => { loads++; return fakePipe; }
  });

  const wav = makeWav({ sampleRate: 16000, seconds: 0.5, fill: sine });
  const results = await Promise.all([t.transcribe(wav), t.transcribe(wav), t.transcribe(wav)]);

  assert.equal(maxActive, 1, 'inference must never overlap');
  assert.equal(loads, 1, 'the model loads once and is reused');
  for (const r of results) {
    assert.equal(r.text, 'heard 8000');
    assert.equal(r.language, 'en');
    assert.ok(Math.abs(r.durationSec - 0.5) < 0.01);
    assert.equal(typeof r.ms, 'number');
  }
  const st = await t.status();
  assert.equal(st.ready, true);
  assert.equal(st.error, null);
});

test('a failed model load is reported in status() and the next call retries', async () => {
  let attempts = 0;
  const t = createTranscriber({
    dataDir: tmpDir(),
    logger: quietLogger,
    getSettings: () => ({ whisperModel: 'whisper-tiny', whisperLanguage: 'en' }),
    loadPipeline: async () => {
      attempts++;
      if (attempts === 1) throw new Error('network unreachable');
      return async () => ({ text: 'ok' });
    }
  });
  const wav = makeWav({ sampleRate: 16000, seconds: 0.2, fill: sine });

  const warm = await t.warmup();
  assert.equal(warm.model, 'onnx-community/whisper-tiny');
  await new Promise((r) => setTimeout(r, 20));
  const failed = await t.status();
  assert.equal(failed.ready, false);
  assert.match(failed.error, /network unreachable/);

  const r = await t.transcribe(wav);
  assert.equal(r.text, 'ok');
  assert.equal((await t.status()).error, null);
});

test('warmup() returns at once and the load continues in the background', async () => {
  let release;
  const gate = new Promise((r) => { release = r; });
  const t = createTranscriber({
    dataDir: tmpDir(),
    logger: quietLogger,
    getSettings: () => ({}),
    loadPipeline: async () => { await gate; return async () => ({ text: '' }); }
  });
  const during = await t.warmup();
  assert.equal(during.downloading, true);
  assert.equal(during.ready, false);
  release();
  await new Promise((r) => setTimeout(r, 20));
  assert.equal((await t.status()).ready, true);
});

test('resolveModel accepts the allowlisted names and falls back to base for anything else', () => {
  assert.equal(resolveModel('whisper-tiny').repoId, 'onnx-community/whisper-tiny');
  assert.equal(resolveModel('small').repoId, 'onnx-community/whisper-small');
  assert.equal(resolveModel('whisper-base').key, 'whisper-base');
  assert.equal(resolveModel(undefined).repoId, 'onnx-community/whisper-base');
  assert.equal(resolveModel('someone/evil-model', quietLogger).repoId, 'onnx-community/whisper-base');
});

test('resolveLanguage treats auto and blank as detect, and keeps codes and names', () => {
  assert.equal(resolveLanguage('auto'), null);
  assert.equal(resolveLanguage(''), null);
  assert.equal(resolveLanguage(undefined), null);
  assert.equal(resolveLanguage('PT'), 'pt');
  assert.equal(resolveLanguage('portuguese'), 'portuguese');
  assert.equal(resolveLanguage('bad; rm -rf'), null);
});

test('createTranscriber requires dataDir', () => {
  assert.throws(() => createTranscriber({}), /dataDir is required/);
});

// Network test: downloads whisper-tiny from huggingface.co. Run with MM_TEST_WHISPER=1.
test('real whisper-tiny downloads, loads and transcribes', {
  skip: !process.env.MM_TEST_WHISPER,
  timeout: 15 * 60 * 1000
}, async (t) => {
  const dataDir = tmpDir();
  const tr = createTranscriber({
    dataDir,
    logger: quietLogger,
    getSettings: () => ({ whisperModel: 'whisper-tiny', whisperLanguage: 'en' })
  });
  await tr.warmup();
  let st = await tr.status();
  const deadline = Date.now() + 13 * 60 * 1000;
  while (!st.ready && !st.error && Date.now() < deadline) {
    await new Promise((r) => setTimeout(r, 2000));
    st = await tr.status();
  }
  assert.equal(st.error, null, `model load failed: ${st.error}`);
  assert.equal(st.ready, true);

  const espeak = spawnSync('espeak-ng', ['--version']);
  if (espeak.status !== 0) {
    t.diagnostic('espeak-ng not installed: speech sample skipped, transcribing 1 s of silence instead');
    const quiet = await tr.transcribe(makeWav({ sampleRate: 16000, seconds: 1, fill: silent }));
    assert.equal(typeof quiet.text, 'string');
    return;
  }
  const speechWav = path.join(dataDir, 'speech.wav');
  spawnSync('espeak-ng', ['-w', speechWav, 'hello world, this is a test of speech recognition']);
  const r = await tr.transcribe(fs.readFileSync(speechWav));
  t.diagnostic(`transcript: ${r.text}`);
  assert.match(r.text.toLowerCase(), /hello|world|test/);
});
