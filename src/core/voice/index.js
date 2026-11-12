'use strict';
// Speech-to-text module. The shell and the agent use only createTranscriber:
//   const t = createTranscriber({ dataDir, logger, getSettings });
//   await t.transcribe(buffer, { mime, filename }) -> { text, language, durationSec, ms }
//   await t.status()  -> { ready, model, downloading, progress, error }
//   await t.warmup()  -> starts the model download/load in the background
const { createTranscriber, resolveModel, resolveLanguage, MODEL_REPOS, DEFAULT_MODEL } = require('./transcriber');
const { decodeToPcm, SAMPLE_RATE, MAX_AUDIO_SECONDS } = require('./decode');

module.exports = {
  createTranscriber,
  decodeToPcm,
  resolveModel,
  resolveLanguage,
  MODEL_REPOS,
  DEFAULT_MODEL,
  SAMPLE_RATE,
  MAX_AUDIO_SECONDS
};
