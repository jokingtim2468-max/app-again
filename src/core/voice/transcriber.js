'use strict';
// Speech-to-text on CPU with transformers.js (Whisper via onnxruntime-node).
// Models load lazily, once per model choice. Transcriptions run through one queue so
// only one inference runs at a time. Audio and transcript text are never logged.
const path = require('node:path');
const fs = require('node:fs');
const { decodeToPcm, SAMPLE_RATE } = require('./decode');

const MODEL_REPOS = {
  'whisper-tiny': 'onnx-community/whisper-tiny',
  'whisper-base': 'onnx-community/whisper-base',
  'whisper-small': 'onnx-community/whisper-small'
};
const DEFAULT_MODEL = 'whisper-base';
const CHUNK_LENGTH_S = 30;
const STRIDE_LENGTH_S = 5;
const LANGUAGE_PROBE_SECONDS = 30;
// Accepts ISO codes ("en", "pt") and Whisper language names ("english", "portuguese").
const LANGUAGE_RE = /^([a-z]{2,3}|[a-z]{4,})$/;

const NOOP_LOGGER = { debug() {}, info() {}, warn() {}, error() {} };

// Maps the whisperModel setting ("whisper-base", "base", or a repo id from the allowlist)
// to a known model. Anything unknown falls back to the default, so a bad setting can't
// trigger a download of an arbitrary model.
function resolveModel(name, logger = NOOP_LOGGER) {
  const raw = typeof name === 'string' ? name.trim().toLowerCase() : '';
  const key = raw.startsWith('onnx-community/') ? raw.slice('onnx-community/'.length) : raw;
  const normalized = key.startsWith('whisper-') ? key : (key ? `whisper-${key}` : DEFAULT_MODEL);
  if (MODEL_REPOS[normalized]) return { key: normalized, repoId: MODEL_REPOS[normalized] };
  if (raw) logger.warn('unknown whisperModel, using default', { requested: raw, model: DEFAULT_MODEL });
  return { key: DEFAULT_MODEL, repoId: MODEL_REPOS[DEFAULT_MODEL] };
}

function resolveLanguage(value) {
  const raw = typeof value === 'string' ? value.trim().toLowerCase() : '';
  if (!raw || raw === 'auto') return null;
  return LANGUAGE_RE.test(raw) ? raw : null;
}

let tfPromise = null;
function loadTransformers() {
  if (!tfPromise) tfPromise = import('@huggingface/transformers');
  return tfPromise;
}

async function defaultLoadPipeline(repoId, { cacheDir, onProgress }) {
  const tf = await loadTransformers();
  fs.mkdirSync(cacheDir, { recursive: true });
  tf.env.cacheDir = cacheDir;
  const base = { device: 'cpu', progress_callback: onProgress };
  try {
    return await tf.pipeline('automatic-speech-recognition', repoId, { ...base, dtype: 'q8' });
  } catch (err) {
    // Not every model ships a quantized export. Only fall back for that case, not for network errors.
    if (!/quantiz|could not locate|not found|404|dtype/i.test(String(err && err.message))) throw err;
    return tf.pipeline('automatic-speech-recognition', repoId, { ...base, dtype: 'fp32' });
  }
}

function describeError(err) {
  return String((err && err.message) || err).slice(0, 300);
}

function createTranscriber({ dataDir, logger, getSettings, loadPipeline, decode = decodeToPcm } = {}) {
  if (!dataDir || typeof dataDir !== 'string') throw new Error('createTranscriber: dataDir is required');
  const log = logger && typeof logger.info === 'function' ? logger : NOOP_LOGGER;
  const cacheDir = path.join(dataDir, 'models');

  const readSettings = () => {
    try {
      return (typeof getSettings === 'function' && getSettings()) || {};
    } catch {
      return {};
    }
  };
  const selected = () => resolveModel(readSettings().whisperModel, log);

  const state = {
    pipe: null,
    loadedKey: null,
    loading: null,
    loadingKey: null,
    progress: 0,
    error: null
  };
  let queue = Promise.resolve();

  const onProgress = (event) => {
    if (event && event.status === 'progress' && typeof event.progress === 'number') {
      state.progress = Math.max(0, Math.min(100, Math.round(event.progress)));
    }
  };

  // Loads the selected model once. Concurrent callers share one load. A load for an
  // older model choice is not allowed to overwrite a newer one.
  function ensurePipeline() {
    const { key, repoId } = selected();
    if (state.pipe && state.loadedKey === key) return Promise.resolve(state.pipe);
    if (state.loading && state.loadingKey === key) return state.loading;

    if (state.pipe && state.loadedKey !== key) state.pipe = null;
    state.error = null;
    state.progress = 0;
    state.loadingKey = key;
    const started = Date.now();
    log.info('loading speech model', { model: repoId });

    const load = Promise.resolve()
      .then(() => (loadPipeline ? loadPipeline(repoId, { cacheDir, onProgress }) : defaultLoadPipeline(repoId, { cacheDir, onProgress })))
      .then((pipe) => {
        if (state.loadingKey === key) {
          state.pipe = pipe;
          state.loadedKey = key;
        }
        log.info('speech model ready', { model: repoId, ms: Date.now() - started });
        return pipe;
      })
      .catch((err) => {
        if (state.loadingKey === key) state.error = describeError(err);
        log.error('speech model failed to load', { model: repoId, error: describeError(err) });
        throw err;
      })
      .finally(() => {
        if (state.loading === load) {
          state.loading = null;
          state.loadingKey = null;
        }
      });
    state.loading = load;
    return load;
  }

  // Whisper's generate() silently defaults to English when no language is given, so
  // "auto" needs its own step: one decoder pass on the first 30 s, then argmax over the
  // language tokens. Returns the language code, or null when detection fails.
  async function detectLanguage(pipe, pcm) {
    try {
      const tf = await loadTransformers();
      const window = pcm.subarray(0, Math.min(pcm.length, LANGUAGE_PROBE_SECONDS * SAMPLE_RATE));
      const { input_features: inputFeatures } = await pipe.processor(window);
      const genConfig = pipe.model.generation_config;
      const startToken = genConfig.decoder_start_token_id ?? pipe.model.config.decoder_start_token_id;
      const langToId = genConfig.lang_to_id || {};
      const decoderInputIds = new tf.Tensor('int64', BigInt64Array.from([BigInt(startToken)]), [1, 1]);
      const { logits } = await pipe.model({ input_features: inputFeatures, decoder_input_ids: decoderInputIds });
      const vocab = logits.dims[logits.dims.length - 1];
      let bestToken = null;
      let bestScore = -Infinity;
      for (const [token, id] of Object.entries(langToId)) {
        if (id >= vocab) continue;
        const score = logits.data[id];
        if (score > bestScore) {
          bestScore = score;
          bestToken = token;
        }
      }
      return bestToken ? bestToken.replace(/^<\|/, '').replace(/\|>$/, '') : null;
    } catch (err) {
      log.warn('language detection failed, using English', { error: describeError(err) });
      return null;
    }
  }

  function enqueue(task) {
    const result = queue.then(task);
    queue = result.catch(() => {});
    return result;
  }

  // transcribe(buffer, {mime, filename}) -> {text, language, durationSec, ms}
  // mime and filename are accepted for callers and logs. ffmpeg detects the format itself.
  async function transcribe(buffer, { mime } = {}) {
    const callStarted = Date.now();
    const decodeStarted = Date.now();
    const pcm = await decode(buffer);
    const decodeMs = Date.now() - decodeStarted;
    if (!pcm.length) throw new Error('no audio could be decoded');
    const durationSec = Math.round((pcm.length / SAMPLE_RATE) * 100) / 100;

    return enqueue(async () => {
      const asrStarted = Date.now();
      const pipe = await ensurePipeline();
      const configured = resolveLanguage(readSettings().whisperLanguage);
      let language = configured;
      let detectMs = 0;
      if (!configured) {
        const t = Date.now();
        language = await detectLanguage(pipe, pcm);
        detectMs = Date.now() - t;
      }

      const options = { chunk_length_s: CHUNK_LENGTH_S, stride_length_s: STRIDE_LENGTH_S };
      if (language) options.language = language;
      const output = await pipe(pcm, options);
      const text = String((output && output.text) || '').trim();
      const asrMs = Date.now() - asrStarted;
      const ms = Date.now() - callStarted;

      log.info('transcribed', {
        model: selected().repoId,
        mime: typeof mime === 'string' ? mime : undefined,
        durationSec,
        language,
        chars: text.length,
        decodeMs,
        detectMs,
        asrMs,
        ms
      });
      return { text, language, durationSec, ms };
    });
  }

  // status() -> {ready, model, downloading, progress, error}. Never triggers a load.
  async function status() {
    const { key, repoId } = selected();
    return {
      ready: Boolean(state.pipe && state.loadedKey === key),
      model: repoId,
      downloading: Boolean(state.loading),
      progress: state.progress,
      error: state.error
    };
  }

  // warmup() starts the model download and load in the background and returns right away
  // with the current status. Failures are stored in status().error.
  async function warmup() {
    ensurePipeline().catch(() => {});
    return status();
  }

  return { transcribe, status, warmup };
}

module.exports = { createTranscriber, resolveModel, resolveLanguage, MODEL_REPOS, DEFAULT_MODEL };
