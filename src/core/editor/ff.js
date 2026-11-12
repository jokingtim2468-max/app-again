'use strict';
// ffmpeg plumbing for the editor: binary lookup (asar-aware), process runs with stdout/stderr hooks
// and a spawn callback for cancelling, ffmpeg -i probing and raw mono decoding for tempo detection.
// Arguments go straight to the binary (no shell).
const fs = require('node:fs');
const { spawn } = require('node:child_process');

class EditorError extends Error {
  constructor(message, code = 'EDITOR_ERROR') {
    super(message);
    this.name = 'EditorError';
    this.code = code;
  }
}

function ffmpegPath() {
  let bin = null;
  try { bin = require('ffmpeg-static'); } catch (_) { bin = null; }
  if (!bin) throw new EditorError('ffmpeg is not installed', 'FFMPEG_MISSING');
  // In a packaged Electron app the binary is unpacked beside app.asar (see asarUnpack).
  const resolved = String(bin).replace(/app\.asar([\\/])/, 'app.asar.unpacked$1');
  if (!fs.existsSync(resolved)) throw new EditorError('the ffmpeg binary is missing', 'FFMPEG_MISSING');
  return resolved;
}

// Runs ffmpeg. Non-zero exit codes are returned, not thrown. Options:
//   onSpawn(child)      gets the child process (for cancel)
//   onStdout(chunk)    streamed stdout (for -progress pipe:1)
//   collectStdout      keep all stdout in the result
//   onStderr(chunk)    streamed stderr
//   cwd, timeoutMs
function runFfmpeg(args, opts = {}) {
  return new Promise((resolve, reject) => {
    let child;
    try {
      child = spawn(ffmpegPath(), args, { stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true, cwd: opts.cwd });
    } catch (err) {
      reject(err);
      return;
    }
    if (opts.onSpawn) opts.onSpawn(child);
    let stdout = '';
    let stderr = '';
    child.stdout.setEncoding('utf8');
    child.stderr.setEncoding('utf8');
    child.stdout.on('data', (chunk) => {
      if (opts.collectStdout) stdout += chunk;
      if (opts.onStdout) opts.onStdout(chunk);
    });
    child.stderr.on('data', (chunk) => {
      stderr = (stderr + chunk).slice(-16000);
      if (opts.onStderr) opts.onStderr(chunk);
    });
    const timer = opts.timeoutMs
      ? setTimeout(() => { try { child.kill('SIGKILL'); } catch (_) { /* already gone */ } }, opts.timeoutMs)
      : null;
    child.on('error', (err) => { if (timer) clearTimeout(timer); reject(err); });
    child.on('close', (code, signal) => {
      if (timer) clearTimeout(timer);
      resolve({ code, signal, stdout, stderr });
    });
  });
}

// The last few stderr lines, for error messages (no paths are added by ffmpeg beyond its own).
function lastLines(stderr, n = 3) {
  return String(stderr || '').split(/\r?\n/).filter(Boolean).slice(-n).join(' | ');
}

// Reads duration, frame size, frame rate and audio presence from `ffmpeg -i`.
// ffmpeg exits non-zero here (no output), which is expected.
async function probeFile(file) {
  if (!fs.existsSync(file)) throw new EditorError('the source video is missing', 'SOURCE_MISSING');
  const { stderr } = await runFfmpeg(['-hide_banner', '-nostdin', '-i', file]);
  const d = /Duration:\s*(\d+):(\d{2}):(\d{2}(?:\.\d+)?)/.exec(stderr);
  const v = /Stream #\d+:\d+[^\n]*: Video:([^\n]*)/.exec(stderr);
  if (!v) throw new EditorError('the file has no video stream', 'NO_VIDEO');
  const dims = /,\s*(\d{2,5})x(\d{2,5})[\s,[]/.exec(v[1]);
  if (!d || !dims) throw new EditorError('could not read the video duration or frame size', 'PROBE_FAILED');
  const fpsMatch = /(\d+(?:\.\d+)?)\s*fps/.exec(v[1]) || /(\d+(?:\.\d+)?)\s*tbr/.exec(v[1]);
  const rot = /rotate\s*:\s*(-?\d+)/.exec(stderr);
  let width = Number(dims[1]);
  let height = Number(dims[2]);
  // A 90 or 270 degree rotation flag (phone captures) swaps the displayed size.
  if (rot && Math.abs(Number(rot[1])) % 180 === 90) [width, height] = [height, width];
  return {
    seconds: Number(d[1]) * 3600 + Number(d[2]) * 60 + Number(d[3]),
    width,
    height,
    fps: fpsMatch ? Number(fpsMatch[1]) : 30,
    hasAudio: /Stream #\d+:\d+[^\n]*: Audio:/.test(stderr)
  };
}

// Decodes a file's first `seconds` to mono Float32 PCM at `sampleRate` (for tempo detection).
function decodeMonoFloat(file, { sampleRate = 8000, seconds = 180 } = {}) {
  return new Promise((resolve, reject) => {
    let child;
    try {
      child = spawn(ffmpegPath(), [
        '-hide_banner', '-loglevel', 'error', '-nostdin',
        '-t', String(seconds), '-i', file,
        '-vn', '-ac', '1', '-ar', String(sampleRate), '-f', 'f32le', 'pipe:1'
      ], { stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true });
    } catch (err) {
      reject(err);
      return;
    }
    const chunks = [];
    let total = 0;
    child.stdout.on('data', (c) => { chunks.push(c); total += c.length; });
    child.stderr.resume();
    child.on('error', reject);
    child.on('close', (code) => {
      if (code !== 0 && total === 0) {
        reject(new EditorError('the audio could not be decoded', 'DECODE_FAILED'));
        return;
      }
      const buf = Buffer.concat(chunks, total);
      const n = Math.floor(buf.length / 4);
      const out = new Float32Array(n);
      for (let i = 0; i < n; i++) out[i] = buf.readFloatLE(i * 4);
      resolve(out);
    });
  });
}

module.exports = { EditorError, ffmpegPath, runFfmpeg, lastLines, probeFile, decodeMonoFloat };
