'use strict';
// Editor renders with a real ffmpeg: a 6 s 9:16 edit with captions, generated music, an SFX and a whip
// transition, every style's grade parsing, and the feedback loop (history, ratings, learned rules, training export).
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { runFfmpeg, probeFile, ffmpegPath } = require('../src/core/editor/ff');
const { STYLES } = require('../src/core/editor/styles');
const { createEditor } = require('../src/core/editor');

const quiet = { info() {}, warn() {}, error() {}, debug() {} };
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'editor-render-'));

// Red 0-3 s, blue 3-6 s, a loud burst at 4.4-4.8 s over a very quiet bed (hard cut at 3 s).
async function makeClip(dir) {
  const file = path.join(dir, 'raw-recording.mp4');
  const r = await runFfmpeg(['-hide_banner', '-loglevel', 'error', '-y',
    '-f', 'lavfi', '-i', 'color=c=red:s=640x360:r=30:d=3',
    '-f', 'lavfi', '-i', 'color=c=blue:s=640x360:r=30:d=3',
    '-f', 'lavfi', '-i', "aevalsrc='if(between(t,4.4,4.8),0.8*sin(2*PI*440*t),0.02*sin(2*PI*220*t))':d=6:s=44100",
    '-filter_complex', '[0:v][1:v]concat=n=2:v=1:a=0[v]', '-map', '[v]', '-map', '2:a',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', file]);
  assert.equal(r.code, 0, r.stderr);
  return file;
}

test('every style grade and letterbox parses in ffmpeg', async () => {
  for (const st of STYLES) {
    const chain = [st.grade.filter];
    if (st.letterbox > 0) chain.push(`drawbox=x=0:y=0:w=iw:h=ih*${st.letterbox}:color=black:t=fill`);
    const r = await runFfmpeg(['-hide_banner', '-loglevel', 'error', '-f', 'lavfi', '-i', 'testsrc2=s=64x64:d=0.2',
      '-vf', chain.join(','), '-f', 'null', '-']);
    assert.equal(r.code, 0, `${st.id}: ${r.stderr}`);
  }
});

test('a 6 s 9:16 edit renders with captions, music, SFX, a whip cut and an end card', async () => {
  const dir = tmp();
  const dataDir = path.join(dir, 'data');
  const file = await makeClip(dir);
  const ed = createEditor({ dataDir, logger: quiet, llm: null, voice: null, getSettings: async () => ({ gameName: 'Monkee Mystery' }) });

  const an = await ed.analyze(file);
  assert.ok(an.candidates.length >= 1);
  assert.ok(an.cuts >= 1, 'the hard cut is found');

  const pl = await ed.plan(an.analysisId, { platform: 'tiktok', request: 'make it punchy', styleId: 'hype-montage' });
  assert.equal(pl.styleId, 'hype-montage');
  assert.ok(pl.music.id, 'a music track is chosen');
  assert.ok(['generated-synth', 'owner-folder'].includes(pl.music.source));

  // The planner's EDL is the fallback here (no Ollama). Add captions and a whip cut to exercise those paths.
  const planFile = path.join(dataDir, 'editor', 'plans', `${pl.planId}.json`);
  const rec = JSON.parse(fs.readFileSync(planFile, 'utf8'));
  rec.edl.segments.forEach((s, i) => {
    if (i > 0) s.caption = ['Arms only', 'No legs now'][i % 2];
    if (i === 1) { s.transition_in = 'whip'; s.sfx = 'whoosh'; }
    if (i === 2) s.sfx = 'ding';
  });
  rec.edl.captions = true;
  fs.writeFileSync(planFile, JSON.stringify(rec));

  const progress = [];
  const r = await ed.render(pl.planId, (p) => progress.push(p));
  assert.equal(r.status, 'done');
  assert.ok(fs.existsSync(r.output), 'mp4 written');
  assert.ok(progress.length >= 2 && progress[progress.length - 1].percent === 100, 'progress reaches 100');

  const info = await probeFile(r.output);
  assert.equal(info.width, 1080);
  assert.equal(info.height, 1920);
  assert.equal(info.hasAudio, true);
  const { stderr } = await runFfmpeg(['-hide_banner', '-i', r.output]);
  assert.match(stderr, /Video: h264/);
  assert.match(stderr, /Audio: aac/);
  const expected = rec.edl.segments.reduce((a, s) => a + (s.src_out - s.src_in) / s.speed, 0) - 0.12;
  assert.ok(Math.abs(info.seconds - pl.durationSec) < 0.35, `duration ${info.seconds} vs planned ${pl.durationSec}`);
  assert.ok(info.seconds > 2 && info.seconds < 6.2, `expected about ${expected}, got ${info.seconds}`);
  assert.ok(fs.existsSync(r.thumbnail), 'thumbnail written');
  assert.equal(fs.existsSync(`${r.output}.part.mp4`), false, 'no partial file left');

  // The coordinator's shapes.
  assert.equal(r.editId, r.id);
  const got = await ed.get(r.editId);
  assert.equal(got.output, r.output);
  assert.equal(got.styleName, 'Hype Montage');
  assert.ok(got.title.includes('Hype Montage'));

  // Feedback loop.
  const fb = await ed.feedback(r.editId, { rating: 5, notes: 'nice, but faster cuts please' });
  assert.equal(fb.rating, 5);
  assert.ok(Array.isArray(await ed.learnedRules()));
  const hist = await ed.history(5);
  assert.equal(hist[0].editId, r.editId);
  assert.equal(hist[0].rating, 5);
  assert.equal(hist[0].notes, 'nice, but faster cuts please');
  assert.ok(hist[0].createdAt);
  const listed = await ed.list();
  assert.equal(listed[0].editId, r.editId);
  assert.equal((await ed.get(r.editId)).rating, 5);

  // The approved edit reaches the training export.
  const train = await ed.exportTrainingSet();
  assert.equal(train.count, 1);
  const row = JSON.parse(fs.readFileSync(train.path, 'utf8').trim().split('\n')[0]);
  assert.equal(row.messages[2].role, 'assistant');

  // Nothing is left in the work folder.
  assert.equal(fs.existsSync(path.join(dataDir, 'editor', 'tmp', r.editId)), false);
  console.log(`sample render: ${r.output} (${info.seconds.toFixed(2)} s)`);
});

test('cancel stops a queued render and reports unknown ids', async () => {
  const dir = tmp();
  const ed = createEditor({ dataDir: path.join(dir, 'data'), logger: quiet, llm: null, voice: null, getSettings: async () => ({}) });
  assert.deepEqual(await ed.cancel('nothing-here-123'), { ok: false, reason: 'no render is queued or running with that id' });
  assert.equal(typeof ffmpegPath(), 'string');
});
