---
title: Marketing Master - Editor
tags: [marketing-master, editor, video, ffmpeg, learning]
---
# Editor

Turns a raw gameplay recording of [[Monkee Mystery]] into a post-ready edit. Code: `src/core/editor/`. Skill: [[video-editing]]. Product contract: [[SPEC]]. Core API: [[CORE]].

The owner drops a recording (1 to 30 minutes, 16:9, square VR mirror, or phone capture) and says "edit this for posting". The editor analyzes it, plans an edit for a platform, renders it, and keeps a history that changes later plans.

## Use

```js
const { createEditor } = require('./src/core/editor');
const ed = createEditor({ dataDir, logger, llm, voice, getSettings });
const an = await ed.analyze('/abs/path/raw.mp4');          // {id, candidates, cuts, transcript, ...}
const pl = await ed.plan(an.id, { platform: 'tiktok', request: 'make it punchy' }); // {id, styleId, hook, segments, music, durationSec}
const r = await ed.render(pl.id, ({ percent, message }) => {});   // {editId, output, thumbnail, durationSec}
await ed.feedback(r.editId, { rating: 4, notes: 'faster cuts please' });
```

Methods (all async, JSON): `analyze(file)`, `plan(analysisId, {platform, request, styleId?, musicDir?, vrCrop?, stabilize?})`, `render(planId, onProgress)`, `list()`, `get(id)`, `feedback(editId, {rating 1-5, notes})`, `styles()`, `history(n)`, `cancel(id)`, `exportTrainingSet()`, `learnedRules()`. The object also has `platforms`: `tiktok`, `youtube_shorts`, `youtube`, `discord`.

## Architecture

| Module | Job |
|---|---|
| `ff.js` | ffmpeg plumbing: binary lookup (asar-aware), runs with progress and cancel hooks, `probeFile`, raw mono decoding |
| `analyze.js` | Scene cuts and motion (one 10 fps pass), loudness per 0.5 s, silence, optional Whisper transcript, per-second scores and candidate windows |
| `styles.js` | Eleven named styles as data, font resolution |
| `audio.js` | Procedural synth (beds and SFX, WAV, no dependencies), owner music folder scan, tempo detection |
| `plan.js` | Style and music choice (variety rules), EDL schema and validator, repair loop, deterministic fallback, beat snapping |
| `render.js` | One filter_complex for video, one for audio, two-pass loudness, ASS captions, progress |
| `history.js` | Append-only `history.jsonl`, recent styles, music and hooks, hook similarity |
| `preferences.js` | Ratings, disabled styles, learned rules, few-shot examples, training export |
| `index.js` | The service: two queues (analysis, render), storage, logs |

Storage under `dataDir/editor`: `analysis/<id>.json` (the analysis, with the source path), `plans/<id>.json`, `edits/<id>.json`, `out/<editId>.mp4` and `.jpg`, `history.jsonl`, `prefs.json`, `training/approved.jsonl`, `music/generated/*.wav`, `music/tempo/*.json`, `sfx/*.wav`.

Logs go through the logger with `scope: 'editor'`. They carry the analysis, plan or edit id. Source paths and file names outside `dataDir` are never logged.

## Analysis
- Scene cuts: `fps=10,scale=160,select='gte(scene,0)'` with metadata print. A score above 0.3 is a cut (the same test as `select='gt(scene,0.3)'`). The same scores give motion per second, so the pass is one decode.
- Loudness: `astats` RMS per 0.5 s at 16 kHz. Peaks are seconds at least 3 dB above their neighbourhood median. Silence is at least 1 s below -50 dBFS.
- Transcript: optional. 60 s Opus chunks, only where there is sound, through `voice.transcribe`. Stops with a note when the model is missing.
- Score per second: 0.35 motion + 0.30 loudness jump + 0.20 cut nearby + 0.15 speech - 0.5 silence. Candidates are 2 to 8 s windows around the best seconds, with reasons ("shot change at 12.0 s", "audio 9.1 dB above nearby median").

Timing on the dev box: a 20 s 640x360 clip analyses in about 0.3 s. A 30 minute recording needs roughly its own length in decode time for the scene pass.

## Plan
1. Style: a style used in one of the last 3 renders is rejected, and so is a disabled style. The owner's named style is allowed (the music still varies). Among the rest, the best learned average wins, with a small random bonus.
2. Music: an owner track with a matching mood, not used in the last 8 renders, or a generated bed (mood, BPM and key from the style, random seed, never a recent seed).
3. The model writes the EDL as JSON (`format: json`, temperature 0.3). The validator checks: hook at most 8 words and 60 characters, not similar to the last 10 hooks; 2 to 40 segments; source windows inside the source, 0.3 to 12 s; speed 0.25 to 2; zoom 1 to 1.6; transitions from the style; captions 1 to 4 words; the strongest moment inside segment 1 within its first 1.5 s of output; no segment more than 60 percent silent; total length in the platform range; at most 3 punch-ins per 15 s.
4. Up to 2 repairs: the problems go back to the model as a message. The music id is set by code, never by the model.
5. Fallback (Ollama down, or still invalid): the top candidate gives a 1.5 s hook, then the best other candidates in shots of the style's average length. Speed-ups are dropped if the output is short. Mostly silent shots are skipped. Punch-ins are limited to 3 per 15 s.
6. Beat snapping: a cut within 0.12 s of a beat moves onto it, never the first cut, kept only if the total still fits.

Platforms: `tiktok` and `youtube_shorts` 9:16, 1080x1920, 15 to 45 s (target 30 and 35). `youtube` 16:9, 1920x1080, 60 to 120 s. `discord` 16:9, 1280x720, 5 to 30 s. For a source shorter than the range, the range is reduced (never more than the source).

## Render
- Video: per-segment trim and setpts (speed). Optional VR crop (`vrCrop` fractions) and deshake. A fixed-size crop that follows `crop_focus`, with an animated x expression for pans (`crop_focus_end`). `zoompan` punch-ins that ease from above the hold level over 0.3 s. Grade and letterbox from the style. `xfade` (whip, flash, glitch) or concat for cuts. ASS captions (pop, typewriter or none) and hook text in the first 1.6 s. End-card dim with text in the last seconds.
- Audio: the same cuts on the game audio, `atempo` for speed, `acrossfade` at xfades. The music bed is sidechain-ducked under the game audio. SFX are placed at their cut times. A limiter, then `loudnorm` to -14 LUFS. Two-pass: the audio graph runs once with `print_format=json`, then the final run uses the measured values. Only the audio is run twice.
- Output: H.264 CRF 20, veryfast preset, AAC 192k, faststart. A thumbnail is taken at the hook frame. Progress comes from `-progress pipe:1`. The file is written as `.part.mp4` and renamed at the end.

Fonts: the style names OFL families (Space Grotesk, JetBrains Mono, Bebas Neue, Anton). Font files are not bundled (the sandbox could not download them). Without a bundled file, captions use DejaVu Sans on Linux and Arial elsewhere, and the log records the fallback. To bundle fonts, put the `.ttf`/`.otf` files in `src/core/editor/fonts`; they are copied beside the captions file for libass.

## Variety rules
- No style from the last 3 renders (unless the owner names it).
- No owner music track from the last 8 renders; no generated seed from the last 8.
- A hook must differ from the last 10 hooks (word overlap below 0.5). The validator rejects a close hook and the model writes another.
- The history file is the source of truth. Failed and cancelled renders do not count.

## Learning
No model weights change at runtime. The editor learns in four ways:
- Averages per style, per music mood, per pacing band (fast under 1.5 s, medium under 3 s, slow above) and captions on or off. Shown by `styles()`.
- A style rated 2 or lower twice is disabled. It is derived from history, so re-enabling means changing the history.
- Notes become at most 12 short rules. The local model summarizes them when Ollama is up (cached by a hash of the notes, so it runs only when they change). Otherwise keyword rules apply. `learnedRules()` returns them.
- The two best approved EDLs (rating 4 or 5) are few-shot examples in every plan prompt.

`exportTrainingSet()` writes the approved pairs to `editor/training/approved.jsonl` as chat messages: system (the planner prompt), user (the prompt the plan used), assistant (the EDL JSON).

## LoRA path (later)
Once there are about 200 approved edits (rating 4 or 5), fine-tune qwen3:4b on the exported JSONL with unsloth on the 4060: 4-bit base, LoRA rank 16 on the attention and MLP projections, 2 to 3 epochs, a held-out 10 percent to check the validator pass rate. Export the merged model to GGUF and load it in Ollama under a new tag, then point the planner at it. Until then, the rules and examples above carry the learning.

## Limits
- Without Ollama the plans are deterministic. They are valid but generic.
- The transcript depends on Whisper on the CPU, and a long recording is cut at `editorTranscribeMaxMinutes` (default 15).
- Whisper segment timing is per 60 s chunk, so commentary matches shots coarsely.
- Owner music is the owner's responsibility. The log records each track's source and licence field from its sidecar.
- Settings used: `gameName`, `musicDir` (the folder; store.js does not whitelist this key yet), `editorTranscribe`, `editorTranscribeMaxMinutes`, `editorAutoRender`.

## Tests
`test/editor-core.test.js` (analysis, validator and repair with a fake Ollama, fallback for every style, variety, preferences, training export, synth, tempo) and `test/editor-render.test.js` (every grade parses, a real 6 s 9:16 render with captions, whip, SFX and end card, feedback, history and training export).
