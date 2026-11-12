'use strict';
// Editor core, no renders: analysis on a generated clip, the EDL validator and repair loop (fake Ollama),
// the deterministic fallback, variety rules, learned preferences, the training export, and the synth.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { runFfmpeg } = require('../src/core/editor/ff');
const { analyzeVideo } = require('../src/core/editor/analyze');
const plan = require('../src/core/editor/plan');
const { getStyle, STYLES } = require('../src/core/editor/styles');
const audio = require('../src/core/editor/audio');
const { createHistory, similarity } = require('../src/core/editor/history');
const { createPreferences, keywordRules } = require('../src/core/editor/preferences');
const { createEditor } = require('../src/core/editor');

const quiet = { info() {}, warn() {}, error() {}, debug() {} };
const tmp = () => fs.mkdtempSync(path.join(os.tmpdir(), 'editor-core-'));

// 6 s clip: red 0-3 s, blue 3-6 s (a hard cut at 3 s), a loud tone burst 4.4-4.8 s over a quiet bed.
async function makeClip(dir, name = 'clip.mp4') {
  const file = path.join(dir, name);
  const r = await runFfmpeg(['-hide_banner', '-loglevel', 'error', '-y',
    '-f', 'lavfi', '-i', 'color=c=red:s=640x360:r=30:d=3',
    '-f', 'lavfi', '-i', 'color=c=blue:s=640x360:r=30:d=3',
    '-f', 'lavfi', '-i', "aevalsrc='if(between(t,4.4,4.8),0.8*sin(2*PI*440*t),0.001*sin(2*PI*220*t))':d=6:s=44100",
    '-filter_complex', '[0:v][1:v]concat=n=2:v=1:a=0[v]', '-map', '[v]', '-map', '2:a',
    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-c:a', 'aac', '-shortest', file]);
  assert.equal(r.code, 0, r.stderr);
  return file;
}

test('analyze finds the hard cut and the loud burst; cache file is written by the caller', async () => {
  const dir = tmp();
  const file = await makeClip(dir);
  const doc = await analyzeVideo({ file, id: 'test-analysis-1', tmpDir: path.join(dir, 't'), voice: null, transcribe: false, log: () => {}, onSpawn: () => {} });
  assert.equal(doc.probe.width, 640);
  assert.equal(doc.probe.hasAudio, true);
  assert.ok(doc.scenes.cuts.some((c) => c > 2.7 && c < 3.3), `cuts: ${doc.scenes.cuts}`);
  assert.ok(doc.peaks.some((p) => p.t > 4 && p.t < 5.2), `peaks: ${JSON.stringify(doc.peaks)}`);
  assert.ok(doc.silence.length >= 1, 'quiet bed counts as silence');
  assert.ok(doc.candidates.length >= 1);
  for (const c of doc.candidates) {
    assert.ok(c.duration >= 2 && c.duration <= 8, `candidate ${c.id} duration ${c.duration}`);
    assert.ok(c.reasons.length >= 1);
  }
  assert.match(doc.transcript.status, /^skipped/);
});

test('EDL validator: accepts a valid plan and names every broken rule', () => {
  const ctx = makeCtx();
  const good = {
    hook: 'Arms only. No legs.',
    segments: [
      { src_in: 1.5, src_out: 3.0, speed: 1, zoom: 1.1, crop_focus: 'center', transition_in: 'cut', caption: 'Watch this' },
      { src_in: 4.0, src_out: 5.5, transition_in: 'cut' }
    ]
  };
  const ok = plan.validateEdl(good, ctx);
  assert.equal(ok.ok, true, ok.errors.join('; '));
  assert.equal(ok.edl.segments[1].crop_focus.x, 0.5);

  const bad = plan.validateEdl({
    hook: 'x'.repeat(70),
    segments: [
      { src_in: 0, src_out: 0.5, transition_in: 'whip' },
      { src_in: 0.2, src_out: 20, speed: 3, zoom: 2 }
    ]
  }, ctx);
  assert.equal(bad.ok, false);
  const text = bad.errors.join('\n');
  assert.match(text, /hook is longer than 60/);
  assert.match(text, /past the source end/);
  assert.match(text, /speed must be/);
  assert.match(text, /zoom must be/);
});

test('EDL validator: the strongest moment must open the edit, and captions are 1-4 words', () => {
  const ctx = makeCtx();
  const late = plan.validateEdl({
    hook: 'Late peak',
    segments: [
      { src_in: 0, src_out: 2, transition_in: 'cut' },
      { src_in: 4, src_out: 5.5, transition_in: 'cut' }
    ]
  }, ctx);
  assert.equal(late.ok, false);
  assert.match(late.errors.join('\n'), /strongest moment/);
  const longCaption = plan.validateEdl({
    hook: 'Fine hook',
    segments: [
      { src_in: 1.5, src_out: 3, transition_in: 'cut' },
      { src_in: 4, src_out: 5.5, transition_in: 'cut', caption: 'one two three four five' }
    ]
  }, ctx);
  assert.equal(longCaption.ok, false);
  assert.match(longCaption.errors.join('\n'), /1-4 words/);
});

test('EDL validator: rejects a hook too close to a recent one', () => {
  const ctx = makeCtx({ recentHooks: ['Arms only, no legs, watch this'] });
  const v = plan.validateEdl({
    hook: 'Arms only no legs watch this now',
    segments: [{ src_in: 1.5, src_out: 3, transition_in: 'cut' }, { src_in: 4, src_out: 5.5 }]
  }, ctx);
  assert.equal(v.ok, false);
  assert.match(v.errors.join('\n'), /too close to a recent hook/);
});

test('planWithModel repairs once with a fake Ollama, then returns the valid EDL', async () => {
  const ctx = makeCtx();
  const replies = [
    { hook: 'Too late', segments: [{ src_in: 0, src_out: 2 }, { src_in: 4, src_out: 5.5 }] }, // peak not in segment 1
    { hook: 'Arms only, watch', segments: [{ src_in: 1.5, src_out: 3, transition_in: 'cut' }, { src_in: 4, src_out: 5.5 }] }
  ];
  const seen = [];
  const llm = {
    isAvailable: async () => true,
    chatRaw: async ({ messages }) => {
      seen.push(messages.length);
      return { content: JSON.stringify(replies.shift()), toolCalls: [] };
    }
  };
  const out = await plan.planWithModel(ctx, { llm, logger: quiet });
  assert.equal(out.source, 'llm');
  assert.equal(out.repairs, 1);
  assert.equal(out.edl.hook, 'Arms only, watch');
  assert.equal(seen.length, 2);
  assert.equal(out.edl.music.id, ctx.music.id, 'the music id is set by code, never by the model');
});

test('planWithModel falls back after 2 failed repairs, and when Ollama is down', async () => {
  const ctx = makeCtx();
  const llmBad = { isAvailable: async () => true, chatRaw: async () => ({ content: 'not json', toolCalls: [] }) };
  const out = await plan.planWithModel(ctx, { llm: llmBad, logger: quiet });
  assert.equal(out.source, 'fallback');
  assert.equal(out.repairs, 2);
  const down = await plan.planWithModel(ctx, { llm: { isAvailable: async () => false, chatRaw: async () => { throw new Error('x'); } }, logger: quiet });
  assert.equal(down.source, 'fallback');
  assert.match(down.fallbackReason, /Ollama/);
});

test('the deterministic fallback always validates, opens on the peak and respects the punch limit', () => {
  for (const style of STYLES.map((s) => s.id)) {
    for (const platform of ['tiktok', 'youtube', 'discord']) {
      const ctx = makeCtx({ styleId: style, platform, srcDur: 40, candidates: candidatesFor(40) });
      const edl = plan.fallbackEdl(ctx);
      const v = plan.validateEdl(edl, ctx);
      assert.equal(v.ok, true, `${style}/${platform}: ${v.errors && v.errors.join('; ')}`);
      const tl = plan.timelineOf(v.edl.segments);
      assert.ok(tl.total >= ctx.range.min - 0.05 && tl.total <= ctx.range.max + 0.05, `${style}/${platform} total ${tl.total}`);
      const zoomedStarts = tl.segs.filter((s, i) => v.edl.segments[i].zoom > 1).map((s) => s.start);
      for (const z of zoomedStarts) {
        assert.ok(zoomedStarts.filter((o) => o >= z && o < z + 15).length <= 3);
      }
    }
  }
});

test('the fallback on a 6 s clip still produces a short valid edit', () => {
  const ctx = makeCtx({ srcDur: 6, candidates: [{ id: 'c1', start: 2, end: 5, peakAt: 3, score: 0.5, reasons: ['high motion'] }] });
  const edl = plan.fallbackEdl(ctx);
  const v = plan.validateEdl(edl, ctx);
  assert.equal(v.ok, true, v.errors && v.errors.join('; '));
  assert.ok(v.edl.total_seconds <= 6.05);
});

test('variety: recent styles are rejected unless the owner names one', () => {
  const rng = () => 0.5;
  const pick = plan.chooseStyle({ styleId: null, recentStyles: ['mystery-noir', 'hype-montage', 'cozy-chill'], disabled: [], byStyle: {}, rng });
  assert.ok(!['mystery-noir', 'hype-montage', 'cozy-chill'].includes(pick.style.id));
  assert.equal(pick.rejected.length, 3);
  const asked = plan.chooseStyle({ styleId: 'mystery-noir', recentStyles: ['mystery-noir'], disabled: [], byStyle: {}, rng });
  assert.equal(asked.style.id, 'mystery-noir');
  assert.match(asked.reason, /allowed by request/);
  assert.throws(() => plan.chooseStyle({ styleId: 'nope', recentStyles: [], disabled: [], byStyle: {}, rng }), /unknown style/);
});

test('variety: a disabled style is skipped', () => {
  const pick = plan.chooseStyle({ styleId: null, recentStyles: [], disabled: STYLES.slice(0, 10).map((s) => s.id), byStyle: {}, rng: () => 0.3 });
  assert.equal(pick.style.id, STYLES[10].id);
});

test('variety: owner music used recently is skipped; generated seeds are never recent', async () => {
  const dir = tmp();
  const music = path.join(dir, 'music');
  fs.mkdirSync(music);
  const bed = audio.renderBed({ mood: 'tense-pulse', bpm: 90, rootMidi: 48, scaleName: 'phrygian', seed: 3 });
  fs.writeFileSync(path.join(music, 'tense-one.wav'), audio.wavBuffer(bed));
  fs.writeFileSync(path.join(music, 'tense-two.wav'), audio.wavBuffer(bed));
  const tracks = await audio.scanMusicDir(music);
  assert.equal(tracks.length, 2);
  const first = tracks[0];
  const picked = await plan.chooseMusic({
    style: getStyle('mystery-noir'), tracks, recentMusicIds: [first.id], recentSeeds: [], rng: () => 0.1,
    genDir: path.join(dir, 'gen'), tempoDir: path.join(dir, 'tempo'), logger: quiet
  });
  assert.equal(picked.source, 'owner-folder');
  assert.notEqual(picked.id, first.id);
  const generated = await plan.chooseMusic({
    style: getStyle('mystery-noir'), tracks: [], recentMusicIds: [], recentSeeds: [], rng: () => 0.2,
    genDir: path.join(dir, 'gen'), tempoDir: path.join(dir, 'tempo'), logger: quiet
  });
  assert.equal(generated.source, 'generated-synth');
  assert.ok(fs.existsSync(generated.file));
});

test('hook variety: history reports the last 10 hooks and the clash check', async () => {
  const dir = tmp();
  const h = createHistory({ dataDir: dir, logger: quiet });
  await h.append({ kind: 'render', editId: 'e1', styleId: 'a', musicId: 'm1', hook: 'Arms only. No legs. Watch this.' });
  await h.append({ kind: 'render', editId: 'e2', styleId: 'b', musicId: 'm2', hook: 'Wait for the wobble' });
  assert.deepEqual(await h.recentStyles(), ['b', 'a']);
  assert.ok(await h.hookClash('Watch this, arms only, no legs'));
  assert.equal(await h.hookClash('A completely different sentence about cheese'), null);
  assert.ok(similarity('same words here', 'same words here') === 1);
});

test('preferences: ratings, disabled styles and keyword rules from fake feedback', async () => {
  const dir = tmp();
  const h = createHistory({ dataDir: dir, logger: quiet });
  const edits = path.join(dir, 'editor', 'edits');
  fs.mkdirSync(edits, { recursive: true });
  const add = async (editId, styleId, rating, notes, extra = {}) => {
    await h.append({ kind: 'render', editId, styleId, musicId: 'm' + editId, musicMood: 'tense-pulse', avgShotSec: 2.5, captions: true, hook: 'h ' + editId, ...extra });
    await h.feedbackFor(editId, rating, notes);
  };
  await add('11111111-a', 'mystery-noir', 5, 'nice but the glitch cuts are too much, I hate glitch');
  await add('22222222-b', 'meme-chaos', 1, 'too loud');
  await add('33333333-c', 'meme-chaos', 2, 'bad, zoom is too much');
  const edl = { hook: 'Strong hook', segments: [{ src_in: 1, src_out: 2.5, speed: 1, zoom: 1, transition_in: 'cut' }, { src_in: 3, src_out: 4.5 }], captions: true };
  fs.writeFileSync(path.join(edits, '11111111-a.json'), JSON.stringify({ edl, styleId: 'mystery-noir', platform: 'tiktok', request: 'x', prompt: 'the prompt' }));
  const prefs = createPreferences({ dataDir: dir, history: h, llm: null, logger: quiet });
  const d = await prefs.derive();
  assert.equal(d.byStyle['mystery-noir'].avg, 5);
  assert.deepEqual(d.disabledStyles, ['meme-chaos']);
  assert.ok(d.rules.includes('avoid glitch transitions'), JSON.stringify(d.rules));
  assert.ok(d.rules.length <= 12);
  assert.equal(d.examples.length, 1);
  assert.equal(d.examples[0].hook, 'Strong hook');
  assert.deepEqual(keywordRules(['please go faster']), ['prefers faster cuts']);
});

test('training export writes approved pairs as chat JSONL', async () => {
  const dir = tmp();
  const h = createHistory({ dataDir: dir, logger: quiet });
  const edits = path.join(dir, 'editor', 'edits');
  fs.mkdirSync(edits, { recursive: true });
  await h.append({ kind: 'render', editId: 'aaaaaaaa-1', styleId: 'hype-montage', musicId: 'x', hook: 'approved one' });
  await h.feedbackFor('aaaaaaaa-1', 5, '');
  await h.append({ kind: 'render', editId: 'bbbbbbbb-2', styleId: 'cozy-chill', musicId: 'y', hook: 'meh' });
  await h.feedbackFor('bbbbbbbb-2', 2, '');
  fs.writeFileSync(path.join(edits, 'aaaaaaaa-1.json'), JSON.stringify({ edl: { hook: 'approved one', segments: [] }, prompt: 'PROMPT' }));
  const prefs = createPreferences({ dataDir: dir, history: h, llm: null, logger: quiet });
  const out = await prefs.exportTrainingSet();
  assert.equal(out.count, 1);
  const lines = fs.readFileSync(out.path, 'utf8').trim().split('\n');
  const row = JSON.parse(lines[0]);
  assert.deepEqual(row.messages.map((m) => m.role), ['system', 'user', 'assistant']);
  assert.equal(row.messages[1].content, 'PROMPT');
  assert.equal(JSON.parse(row.messages[2].content).hook, 'approved one');
});

test('synth: beds and SFX are non-silent WAVs of the expected length', () => {
  const bed = audio.renderBed({ mood: 'upbeat-chiptune', bpm: 128, rootMidi: 48, scaleName: 'major', seed: 5 });
  const wav = audio.wavBuffer(bed);
  assert.equal(wav.toString('ascii', 0, 4), 'RIFF');
  assert.equal(wav.toString('ascii', 8, 12), 'WAVE');
  assert.equal(wav.readUInt16LE(22), 2, 'stereo');
  const secs = bed.n / audio.SR;
  assert.ok(secs >= 30 && secs <= 60, `bed length ${secs}`);
  let sum = 0;
  for (let i = 0; i < bed.n; i++) sum += bed.l[i] * bed.l[i];
  assert.ok(Math.sqrt(sum / bed.n) > 0.02, 'bed is not silent');
  for (const name of ['whoosh', 'impact', 'riser', 'pop', 'scratch', 'ding']) {
    const s = audio.renderSfx(name);
    let e = 0;
    for (let i = 0; i < s.n; i++) e += s.l[i] * s.l[i];
    assert.ok(Math.sqrt(e / s.n) > 0.01, `${name} is not silent`);
  }
  for (const mood of ['tense-pulse', 'upbeat-chiptune', 'lofi-chill', 'cinematic-drone', 'comedic-bounce']) {
    const b = audio.renderBed({ mood, bpm: 100, rootMidi: 50, scaleName: 'minor', seed: 9 });
    let e = 0;
    for (let i = 0; i < b.n; i++) e += b.l[i] * b.l[i];
    assert.ok(Math.sqrt(e / b.n) > 0.01, `${mood} is silent`);
  }
});

test('tempo: an impulse train at 120 BPM is detected', () => {
  const rate = 8000;
  const x = new Float32Array(rate * 20);
  for (let t = 0; t < 20; t += 0.5) {
    const s0 = Math.floor(t * rate);
    for (let k = 0; k < 800 && s0 + k < x.length; k++) x[s0 + k] += Math.sin(2 * Math.PI * 180 * k / rate) * Math.exp(-k / 120);
  }
  const r = audio.analyzeTempo(x, rate);
  assert.ok(r && Math.abs(r.bpm - 120) <= 3, JSON.stringify(r));
});

test('createEditor validates input and reports unknown ids as errors', async () => {
  const dir = tmp();
  const ed = createEditor({ dataDir: dir, logger: quiet, llm: null, voice: null, getSettings: async () => ({}) });
  await assert.rejects(ed.analyze('relative.mp4'), /absolute/);
  await assert.rejects(ed.analyze(path.join(dir, 'x.txt')), /unsupported/);
  await assert.rejects(ed.plan('no good!', {}), /not valid/);
  await assert.rejects(ed.plan('aaaaaaaaaaaa', {}), /not found/);
  await assert.rejects(ed.render('aaaaaaaaaaaa'), /not found/);
  await assert.rejects(ed.feedback('aaaaaaaaaaaa', { rating: 9 }), /1 to 5/);
  const names = (await ed.styles()).map((s) => s.id);
  assert.equal(names.length, 11);
  assert.deepEqual(ed.platforms, ['tiktok', 'youtube_shorts', 'youtube', 'discord']);
});

function candidatesFor(srcDur) {
  const out = [];
  for (let t = 1; t + 3 < srcDur; t += 6) out.push({ id: `c${out.length + 1}`, start: t, end: t + 3, peakAt: t + 1.5, score: 0.3 + (out.length % 3) * 0.2, reasons: out.length % 2 ? ['high motion'] : ['shot change at 1.0 s'] });
  return out;
}

function makeCtx(over = {}) {
  const styleId = over.styleId || 'hype-montage';
  const style = getStyle(styleId);
  const platform = over.platform || 'tiktok';
  const spec = plan.PLATFORMS[platform];
  const srcDur = over.srcDur || 6;
  const candidates = over.candidates || [{ id: 'c1', start: 2, end: 5, peakAt: 2.5, score: 0.5, reasons: ['audio 9.0 dB above nearby median'] }];
  return {
    platform,
    spec,
    range: plan.lengthRange(spec, srcDur),
    srcDur,
    width: 640,
    height: 360,
    hasAudio: true,
    silence: [{ start: 3.0, end: 4.3 }],
    style,
    music: { id: 'gen:test', start: 0, gain: 0.5, beatSec: 0.5 },
    candidates,
    topPeak: candidates.slice().sort((a, b) => b.score - a.score)[0] ? { peakAt: candidates.slice().sort((a, b) => b.score - a.score)[0].peakAt } : null,
    transcript: [],
    request: '',
    rules: [],
    examples: [],
    recentHooks: over.recentHooks || [],
    defaultEndCard: { text: 'Monkee Mystery', seconds: 1.5 },
    sourceCrop: null,
    stabilize: false,
    rng: () => 0.4,
    gameName: 'Monkee Mystery'
  };
}
