'use strict';
// Decodes any audio container ffmpeg understands (ogg/opus, mp3, m4a, wav, ...) into
// 16 kHz mono Float32 PCM, the input format Whisper expects. ffmpeg runs as a child
// process from ffmpeg-static, so no system ffmpeg is needed.
const { spawn } = require('node:child_process');

const SAMPLE_RATE = 16000;
const BYTES_PER_SAMPLE = 4; // Float32
const MAX_AUDIO_SECONDS = 600;
const MAX_INPUT_BYTES = 50 * 1024 * 1024;
const DEFAULT_TIMEOUT_MS = 120000;

function resolveFfmpegPath() {
  let bin;
  try {
    bin = require('ffmpeg-static');
  } catch {
    throw new Error('ffmpeg-static is not installed');
  }
  if (!bin) throw new Error('ffmpeg-static has no binary for this platform');
  // In a packaged Electron app the binary is unpacked beside app.asar (see asarUnpack).
  return bin.replace(/app\.asar([\\/])/, 'app.asar.unpacked$1');
}

// decodeToPcm(buffer, opts?) -> Promise<Float32Array> of 16 kHz mono samples.
// Rejects when the audio is longer than maxSeconds (default 10 minutes), when ffmpeg
// fails, or when it does not finish within timeoutMs. The decoded size is capped while
// streaming, so an over-long file is cut off early instead of being fully decoded.
function decodeToPcm(input, opts = {}) {
  const maxSeconds = opts.maxSeconds ?? MAX_AUDIO_SECONDS;
  const timeoutMs = opts.timeoutMs ?? DEFAULT_TIMEOUT_MS;
  const maxBytes = Math.round(maxSeconds * SAMPLE_RATE * BYTES_PER_SAMPLE);

  if (!Buffer.isBuffer(input)) return Promise.reject(new Error('decodeToPcm: input must be a Buffer'));
  if (input.length === 0) return Promise.reject(new Error('decodeToPcm: audio is empty'));
  if (input.length > MAX_INPUT_BYTES) return Promise.reject(new Error('audio file is too large (max 50 MB)'));

  let ffmpegPath;
  try {
    ffmpegPath = opts.ffmpegPath || resolveFfmpegPath();
  } catch (err) {
    return Promise.reject(err);
  }

  return new Promise((resolve, reject) => {
    const args = [
      '-hide_banner', '-loglevel', 'error',
      '-i', 'pipe:0',
      '-f', 'f32le', '-ac', '1', '-ar', String(SAMPLE_RATE),
      'pipe:1'
    ];
    const child = spawn(ffmpegPath, args, { stdio: ['pipe', 'pipe', 'pipe'], windowsHide: true });
    const chunks = [];
    let total = 0;
    let stderr = '';
    let settled = false;

    const finish = (err, value) => {
      if (settled) return;
      settled = true;
      clearTimeout(timer);
      if (err) {
        try { child.kill('SIGKILL'); } catch { /* already exited */ }
        reject(err);
      } else {
        resolve(value);
      }
    };

    const timer = setTimeout(() => finish(new Error('audio decoding timed out')), timeoutMs);

    child.stdout.on('data', (chunk) => {
      total += chunk.length;
      if (total > maxBytes) {
        finish(new Error(`audio is longer than ${Math.round(maxSeconds / 60)} minutes`));
        return;
      }
      chunks.push(chunk);
    });
    child.stderr.on('data', (chunk) => {
      if (stderr.length < 2000) stderr += chunk.toString('utf8');
    });
    // ffmpeg may exit before reading all of stdin (for example on a corrupt header).
    child.stdin.on('error', () => {});
    child.on('error', (err) => finish(new Error(`ffmpeg failed to start: ${err.message}`)));
    child.on('close', (code) => {
      if (settled) return;
      if (code !== 0) {
        const detail = stderr.trim().split('\n').slice(-1)[0] || `exit code ${code}`;
        finish(new Error(`could not decode audio: ${detail.slice(0, 200)}`));
        return;
      }
      // Copy into a fresh, aligned ArrayBuffer: Buffer.concat may return a pooled slice.
      const bytes = Buffer.concat(chunks, total);
      const aligned = bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.length);
      finish(null, new Float32Array(aligned));
    });

    child.stdin.end(input);
  });
}

module.exports = {
  decodeToPcm,
  resolveFfmpegPath,
  SAMPLE_RATE,
  MAX_AUDIO_SECONDS,
  MAX_INPUT_BYTES
};
