---
title: Marketing Master - Voice (speech-to-text)
tags: [marketing-master, voice, whisper, cpu, core]
---
# Voice (speech-to-text)

Turns voice messages into text on the CPU. It runs in the core (`src/core/voice/`), with no GPU and no cloud service. Part of [[SPEC]]; the API conventions are in [[CORE]].

## API

```js
const { createTranscriber } = require('./voice');
const t = createTranscriber({ dataDir, logger, getSettings });

await t.warmup();                              // starts the model download/load in the background, returns at once
await t.status();                              // { ready, model, downloading, progress, error }
await t.transcribe(buffer, { mime, filename }); // { text, language, durationSec, ms }
```

- `transcribe` decodes any container ffmpeg reads (Telegram `.oga`/ogg-opus, Discord `.ogg` voice messages, mp3, m4a, wav) to 16 kHz mono Float32 PCM. It uses `ffmpeg-static` as a child process.
- Audio over 10 minutes is rejected. The decoder stops reading as soon as the cap is crossed.
- Long audio runs in 30 s chunks with 5 s stride.
- `language` is the detected or configured language code, or `null` if detection failed (the model then uses English).
- Transcriptions run through one queue, so only one inference runs at a time. Model loading is separate and happens once per model choice.
- `status().progress` is 0-100 for the file currently downloading.
- Logs record timings, model, language and character count. They never include audio or transcript text.

## Settings

| Key | Default | Values |
|---|---|---|
| `whisperModel` | `whisper-base` | `whisper-tiny`, `whisper-base`, `whisper-small`. Any other value falls back to `whisper-base` with a warning. |
| `whisperLanguage` | `auto` | `auto`, an ISO code (`en`, `pt`), or a Whisper name (`english`). |

Changing `whisperModel` takes effect on the next call. The new model downloads on first use, and `status()` shows progress.

## Models and CPU speed

Rough figures for a Ryzen 5 CPU, quantized (q8) ONNX. Speed is processing time divided by audio length: 0.1x means 1 minute of audio takes about 6 seconds.

| Model | Parameters | Speed (x realtime) | When to use |
|---|---|---|---|
| `whisper-tiny` | 39M | ~0.1x | Fastest. Lower accuracy, especially with accents or noise. |
| `whisper-base` | 74M | ~0.2x | Default. Good balance for short voice messages. |
| `whisper-small` | 244M | ~0.6x | Best accuracy here. A 1 minute message takes about 36 seconds. |

Models are cached in `${dataDir}/models`. Each one downloads once from the Hugging Face hub (`onnx-community/whisper-*`).

## How to change the model

1. Set `whisperModel` in settings to `whisper-tiny`, `whisper-base` or `whisper-small`.
2. Or call `t.warmup()` after the change to download it ahead of time.
3. To add another size, add its repo id to `MODEL_REPOS` in `src/core/voice/transcriber.js`. The allowlist is deliberate, so a setting can't trigger a download of an arbitrary model.

Note: `store.updateSettings` only accepts whitelisted keys. `whisperModel` and `whisperLanguage` must be added to that whitelist before the settings UI can change them.

## Packaging

`package.json` has `build.asarUnpack` for `ffmpeg-static`, `onnxruntime-node` and `sharp`, so the native binaries run from outside `app.asar`. The decoder maps the `app.asar` path to `app.asar.unpacked` at runtime.

## Dependencies

- `@huggingface/transformers` 4.3.2 (transformers.js, CPU through onnxruntime-node)
- `ffmpeg-static` 5.3.0 (ffmpeg 7.0.2 static binary)

Tests: `npm test` runs `test/voice.test.js`. The real-model test (downloads whisper-tiny) runs only with `MM_TEST_WHISPER=1` and needs access to huggingface.co.
