'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { createCore } = require('../src/core');
const { createVideo } = require('../src/core/video');
const { readMapInfo } = require('../src/core/video/mapInfo');
const ff = require('../src/core/video/ffmpeg');
const director = require('../src/core/video/director');
const { sanitizeSettingsPatch, mergeSettings } = require('../src/core/store');
const { createTelegram } = require('../src/core/announce/telegram');
const { startFakeOllama, sendJson, tmpDir } = require('./helpers');
const { fakeVideoRoot, makeGlb, waitFor } = require('./video-helpers');

const quiet = { debug() {}, info() {}, warn() {}, error() {} };
const posix = process.platform !== 'win32';

// ---------------------------------------------------------------------------
// Map bounds: read from the file, converted to the Blender frame (Z up)
// ---------------------------------------------------------------------------
test('map bounds come from a .glb in Blender coordinates (glTF Y-up becomes Z-up)', async () => {
  const file = path.join(tmpDir('vs-map'), 'level.glb');
  fs.writeFileSync(file, makeGlb([-5, 0, -3], [5, 4, 3]));
  const info = await readMapInfo(file);
  assert.equal(info.source, 'glb');
  assert.deepEqual(info.warnings, []);
  // Blender: x stays, y = -z (flipped), z = y (up).
  assert.deepEqual(info.bounds.min, [-5, -3, 0]);
  assert.deepEqual(info.bounds.max, [5, 3, 4]);
});

test('map bounds from .obj and .gltf, and clear warnings for files without bounds', async () => {
  const dir = tmpDir('vs-map2');
  const obj = path.join(dir, 'level.obj');
  fs.writeFileSync(obj, 'v 0 0 0\nv 2 4 -6\nf 1 1 1\n');
  const o = await readMapInfo(obj);
  assert.equal(o.source, 'obj');
  assert.deepEqual(o.bounds.min, [0, 0, 0]);
  assert.deepEqual(o.bounds.max, [2, 6, 4]);

  const gltf = path.join(dir, 'level.gltf');
  fs.writeFileSync(gltf, JSON.stringify({ meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }], accessors: [{ min: [0, 0, 0], max: [1, 2, 3] }] }));
  const g = await readMapInfo(gltf);
  assert.deepEqual(g.bounds.min, [0, -3, 0]);
  assert.deepEqual(g.bounds.max, [1, 0, 2]);

  const fbxFile = path.join(dir, 'level.fbx');
  fs.writeFileSync(fbxFile, 'binary stand-in');
  const fbx = await readMapInfo(fbxFile);
  assert.equal(fbx.source, 'default');
  assert.match(fbx.warnings[0], /not read/);

  const missing = await readMapInfo(path.join(dir, 'gone.glb'));
  assert.equal(missing.source, 'default');
  assert.match(missing.warnings[0], /Could not read the map bounds/);

  const none = await readMapInfo('');
  assert.match(none.warnings[0], /No map is set/);
});

// ---------------------------------------------------------------------------
// Settings: the new keys follow the same rules as the schema
// ---------------------------------------------------------------------------
test('video settings are validated: character ids, duplicates, the cap and the default format', () => {
  const clean = sanitizeSettingsPatch({ characterModels: [{ id: 'mo', path: '/m/mo.glb' }], defaultVideoFormat: 'both', blenderPath: ' /b ', mapPath: '/map.glb' });
  assert.deepEqual(clean.characterModels, [{ id: 'mo', path: '/m/mo.glb' }]);
  assert.equal(clean.defaultVideoFormat, 'both');
  assert.equal(clean.blenderPath, '/b');
  assert.throws(() => sanitizeSettingsPatch({ characterModels: [{ id: 'Mo', path: '/x' }] }), /invalid character id/);
  assert.throws(() => sanitizeSettingsPatch({ characterModels: [{ id: 'mo', path: '/x' }, { id: 'mo', path: '/y' }] }), /duplicate/);
  assert.throws(() => sanitizeSettingsPatch({ characterModels: Array.from({ length: 9 }, (_, i) => ({ id: `m${i}`, path: '/x' })) }), /at most 8/);
  assert.throws(() => sanitizeSettingsPatch({ defaultVideoFormat: 'square' }), /defaultVideoFormat must be/);
  const defaults = mergeSettings({});
  assert.equal(defaults.defaultVideoFormat, '9:16');
  assert.deepEqual(defaults.characterModels, []);
  assert.equal(defaults.mapPath, '');
});

// ---------------------------------------------------------------------------
// Captions and exports: unit checks (no ffmpeg run)
// ---------------------------------------------------------------------------
test('caption timing: strings are spread evenly, explicit timings are checked', () => {
  const spread = ff.normalizeCaptions(['a', 'b'], 10);
  assert.deepEqual(spread.map((c) => c.start), [0, 5]);
  assert.deepEqual(spread.map((c) => Number(c.end.toFixed(2))), [4.95, 9.95]);
  assert.throws(() => ff.normalizeCaptions([{ text: 'x', start: 1, end: 0.5 }], 10), /timing must be inside/);
  assert.throws(() => ff.normalizeCaptions([{ text: 'x', start: 0, end: 12 }], 10), /timing must be inside/);
  assert.throws(() => ff.normalizeCaptions([], 10), /at least one caption/);
  assert.throws(() => ff.normalizeCaptions(Array(13).fill('x'), 10), /at most 12/);
  assert.throws(() => ff.normalizeCaptions(['   '], 10), /is empty/);
});

test('the ASS file uses a bold caption style with safe-zone margins for vertical clips', () => {
  const captions = [{ text: 'Monkeys swing', start: 0, end: 1.5 }, { text: 'Brace {x} \\ now', start: 1.5, end: 3 }];
  const ass = ff.buildAss({ captions, width: 1080, height: 1920, fontName: 'Arial' });
  assert.match(ass, /PlayResX: 1080\nPlayResY: 1920/);
  // Font 65 px (6% of width), bold, bottom-centered (alignment 2), 30% of the height up from the bottom.
  assert.match(ass, /Style: Caption,Arial,65,.*,-1,0,0,0,100,100,0,0,1,6,0,2,86,86,576,1/);
  assert.match(ass, /Dialogue: 0,0:00:00\.00,0:00:01\.50,Caption,,0,0,0,,Monkeys swing/);
  // Braces start override tags and backslashes start escapes, so both are replaced.
  assert.match(ass, /Brace \(x\) \/ now/);

  const wide = ff.buildAss({ captions: [{ text: 'a', start: 0, end: 1 }], width: 1920, height: 1080, fontName: 'Arial' });
  assert.match(wide, /Style: Caption,Arial,54,/);
  assert.match(wide, /,2,115,115,130,1/);
});

test('ASS times, text escaping, word wrap and the font family per platform', () => {
  assert.equal(ff.assTime(3723.456), '1:02:03.46');
  assert.equal(ff.assTime(0), '0:00:00.00');
  assert.equal(ff.assText(['a\\b{c}']), 'a/b(c)');
  assert.equal(ff.assText(['one', 'two']), 'one\\Ntwo');
  assert.deepEqual(ff.wrapText('one two three four five six', 10), ['one two', 'three four', 'five six']);
  assert.deepEqual(ff.wrapText('abcdefghijklmnop', 6), ['abcdef', 'ghijkl', 'mnop']);
  assert.equal(ff.captionFontName('linux'), 'DejaVu Sans');
  assert.equal(ff.captionFontName('win32'), 'Arial');
  assert.equal(ff.escapeFilterValue('/tmp/a:b.ass'), '/tmp/a\\:b.ass');
});

// Real ffmpeg runs: captions and export on a generated clip. Skipped when the binary is unavailable.
function ffmpegAvailable() {
  try {
    const bin = ff.ffmpegBinary();
    return spawnSync(bin, ['-hide_banner', '-version']).status === 0;
  } catch (_) {
    return false;
  }
}

test('captions are burned into a real clip and the clip exports for YouTube', { skip: !ffmpegAvailable() }, async () => {
  const dir = tmpDir('vs-ff');
  const clip = path.join(dir, 'src.mp4');
  const made = spawnSync(ff.ffmpegBinary(), ['-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=navy:s=540x960:d=3', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', clip]);
  assert.equal(made.status, 0, String(made.stderr));

  const out = path.join(dir, 'captioned.mp4');
  const r = await ff.captionVideo({ input: clip, output: out, captions: ['One', 'Two'], tmpDir: path.join(dir, 'tmp') });
  assert.equal(r.lines, 2);
  const probed = await ff.probe(out);
  assert.equal(probed.width, 540);
  assert.equal(probed.height, 960);
  assert.ok(Math.abs(probed.seconds - 3) < 0.2, `duration ${probed.seconds}`);
  assert.deepEqual(fs.readdirSync(path.join(dir, 'tmp')), [], 'the temporary ASS file is removed');

  const exported = path.join(dir, 'youtube.mp4');
  const e = await ff.exportForPlatform({ input: out, output: exported, platform: 'youtube' });
  assert.equal(e.width, 1920);
  assert.equal(e.height, 1080);
  assert.ok(e.warnings.some((w) => /letterboxed/.test(w)));
  const check = await ff.probe(exported);
  assert.equal(check.width, 1920);
  assert.equal(check.height, 1080);

  await assert.rejects(ff.exportForPlatform({ input: out, output: exported, platform: 'myspace' }), /platform must be/);
});

// ---------------------------------------------------------------------------
// The video service: plan, render, records, delivery, recovery
// ---------------------------------------------------------------------------
function serviceSetup({ dataDir = tmpDir('vs-data'), deliver } = {}) {
  const { videoRoot, blender } = fakeVideoRoot();
  const map = path.join(tmpDir('vs-map3'), 'level.glb');
  fs.writeFileSync(map, makeGlb([-5, 0, -3], [5, 4, 3]));
  const model = path.join(tmpDir('vs-models'), 'mo.glb');
  fs.writeFileSync(model, 'legless monkey stand-in');
  const settings = {
    characterModels: [{ id: 'mo', path: model }],
    mapPath: map,
    blenderPath: blender,
    defaultVideoFormat: '9:16'
  };
  const delivered = [];
  const video = createVideo({
    dataDir,
    videoRoot,
    getSettings: async () => ({ ...settings }),
    llm: null,
    logger: quiet,
    deliver: deliver || (async (r) => { delivered.push(r); })
  });
  return { dataDir, videoRoot, settings, video, delivered, map, model, blender };
}

const doneOf = (video, id) => async () => {
  const r = await video.status(id);
  return r.status === 'done' || r.status === 'failed' || r.status === 'cancelled' ? r : null;
};

test('plan then render: the owner gets a shot list, and the render finishes with an mp4', { skip: !posix }, async () => {
  const s = serviceSetup();
  try {
    const summary = await s.video.plan({ prompt: 'Monkeys climb a tree and wave', format: '9:16' });
    assert.equal(summary.format, '9:16');
    assert.equal(summary.needsConfirmation, true);
    assert.equal(summary.source, 'template');
    assert.match(summary.fallbackReason, /no local AI/);
    assert.ok(summary.shotLines.length >= 4);
    assert.match(summary.shotLines[0], /1\. 1\.5 s, wide camera: mo celebrate/);

    const r = await s.video.renderPlan(summary.planId);
    assert.equal(r.jobs.length, 1);
    assert.equal(r.jobs[0].kind, 'render');
    const final = await waitFor(doneOf(s.video, r.jobs[0].id));
    assert.equal(final.status, 'done', final.error);
    assert.equal(final.progress, 100);
    assert.ok(final.bytes > 0);
    assert.equal(fs.existsSync(final.output), true);
    assert.equal(path.dirname(final.output), path.join(s.dataDir, 'videos'));
    assert.equal(s.video.list({ kind: 'render' }).length, 1);
  } finally {
    s.video.dispose();
  }
});

test('"both" makes two records: a 16:9 render and a shorter 9:16 cut', { skip: !posix }, async () => {
  const s = serviceSetup();
  try {
    const summary = await s.video.plan({ prompt: 'A long monkey romp', format: 'both' });
    assert.deepEqual(summary.jobs.map((j) => j.format), ['16:9', '9:16']);
    assert.ok(summary.jobs[1].seconds <= 45 && summary.jobs[1].seconds >= 15);
    const r = await s.video.renderPlan(summary.planId);
    assert.deepEqual(r.jobs.map((j) => j.format), ['16:9', '9:16']);
    const finals = await Promise.all(r.jobs.map((j) => waitFor(doneOf(s.video, j.id))));
    assert.deepEqual(finals.map((f) => f.status), ['done', 'done']);
  } finally {
    s.video.dispose();
  }
});

test('planning needs a monkey, rendering needs a map, and a changed map needs a new plan', { skip: !posix }, async () => {
  const s = serviceSetup();
  try {
    s.settings.characterModels = [];
    await assert.rejects(s.video.plan({ prompt: 'x' }), /Add at least one character model/);
    s.settings.characterModels = [{ id: 'mo', path: s.model }];
    const summary = await s.video.plan({ prompt: 'x' });

    s.settings.mapPath = '';
    await assert.rejects(s.video.renderPlan(summary.planId), /Set the map/);

    s.settings.mapPath = path.join(tmpDir('vs-other'), 'other.glb');
    fs.writeFileSync(s.settings.mapPath, makeGlb([-1, 0, -1], [1, 2, 1]));
    await assert.rejects(s.video.renderPlan(summary.planId), /changed since this shot list was planned/);
    await assert.rejects(s.video.renderPlan('no-such-plan-1'), /plan not found/);
  } finally {
    s.video.dispose();
  }
});

test('a finished render for a remote owner is delivered back to the chat; a local one is not', { skip: !posix }, async () => {
  const s = serviceSetup();
  try {
    const remote = await s.video.plan({ prompt: 'Remote request', format: '9:16' });
    const local = await s.video.plan({ prompt: 'Local request', format: '9:16' });
    const [rr] = (await s.video.renderPlan(remote.planId, { notify: { channel: 'telegram' } })).jobs;
    const [lr] = (await s.video.renderPlan(local.planId)).jobs;
    await waitFor(doneOf(s.video, rr.id));
    await waitFor(doneOf(s.video, lr.id));
    await waitFor(async () => s.delivered.length >= 1);
    assert.equal(s.delivered.length, 1);
    assert.equal(s.delivered[0].id, rr.id);
    assert.equal(s.delivered[0].notify.channel, 'telegram');
    assert.equal(s.delivered[0].status, 'done');
  } finally {
    s.video.dispose();
  }
});

test('cancel stops a running render; the record says cancelled and can be removed', { skip: !posix }, async () => {
  const saved = process.env.FAKE_BLENDER_MODE;
  process.env.FAKE_BLENDER_MODE = 'hang';
  const s = serviceSetup();
  try {
    const summary = await s.video.plan({ prompt: 'Will be cancelled', format: '9:16' });
    const [job] = (await s.video.renderPlan(summary.planId)).jobs;
    await waitFor(async () => (await s.video.status(job.id)).status === 'rendering');
    await assert.rejects(s.video.remove(job.id), /Cancel the render/);
    assert.equal((await s.video.cancel(job.id)).cancelled, true);
    const final = await waitFor(doneOf(s.video, job.id));
    assert.equal(final.status, 'cancelled');
    await s.video.remove(job.id);
    assert.equal(s.video.list().length, 0);
  } finally {
    s.video.dispose();
    if (saved === undefined) delete process.env.FAKE_BLENDER_MODE;
    else process.env.FAKE_BLENDER_MODE = saved;
  }
});

test('records survive a restart; a render cut off by a restart is marked failed', { skip: !posix }, async () => {
  const dataDir = tmpDir('vs-restart');
  const first = serviceSetup({ dataDir });
  const summary = await first.video.plan({ prompt: 'Survives a restart', format: '9:16' });
  const [job] = (await first.video.renderPlan(summary.planId)).jobs;
  const finished = await waitFor(doneOf(first.video, job.id));
  assert.equal(finished.status, 'done', finished.error);
  await first.video.dispose();

  const index = path.join(dataDir, 'videos', 'videos.json');
  const records = JSON.parse(fs.readFileSync(index, 'utf8'));
  records.push({ ...records[0], id: 'interrupted-0001', status: 'rendering', progress: 40, message: 'Rendering', output: path.join(dataDir, 'videos', 'interrupted-0001.mp4') });
  fs.writeFileSync(index, JSON.stringify(records));

  const second = createVideo({ dataDir, videoRoot: first.videoRoot, getSettings: async () => ({ ...first.settings }), logger: quiet });
  try {
    await second.ready;
    const done = await second.status(job.id);
    assert.equal(done.status, 'done');
    const interrupted = await second.status('interrupted-0001');
    assert.equal(interrupted.status, 'failed');
    assert.equal(interrupted.message, 'Interrupted');
    assert.match(interrupted.error, /closed before this render finished/);
  } finally {
    second.dispose();
  }
});

test('captions and platform exports work on a finished video', async () => {
  if (!ffmpegAvailable()) return;
  const dataDir = tmpDir('vs-cap');
  const videos = path.join(dataDir, 'videos');
  fs.mkdirSync(videos, { recursive: true });
  const id = 'finished-clip-0001';
  const clip = path.join(videos, `${id}.mp4`);
  const made = spawnSync(ff.ffmpegBinary(), ['-hide_banner', '-loglevel', 'error', '-y', '-f', 'lavfi', '-i', 'color=c=darkgreen:s=540x960:d=4', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', clip]);
  assert.equal(made.status, 0);
  // Seed a finished render record, as an earlier session would have left it.
  fs.writeFileSync(path.join(videos, 'videos.json'), JSON.stringify([{
    id, kind: 'render', planId: null, sourceId: null, title: 'Seeded', format: '9:16', seconds: 4,
    status: 'done', progress: 100, message: 'Done', output: clip, bytes: fs.statSync(clip).size, error: '', notify: null,
    createdAt: '2026-11-12T10:00:00.000Z', updatedAt: '2026-11-12T10:00:00.000Z'
  }]));
  const video = createVideo({ dataDir, videoRoot: tmpDir('vs-cap-root'), getSettings: async () => ({}), logger: quiet });
  try {
    const captioned = await video.addCaptions(id, ['First line', 'Second line']);
    assert.equal(captioned.kind, 'captioned');
    assert.equal(captioned.sourceId, id);
    assert.equal(captioned.status, 'done');
    assert.equal((await ff.probe(captioned.output)).height, 960);

    const exported = await video.exportForPlatform(captioned.id, 'tiktok');
    assert.equal(exported.width, 1080);
    assert.equal(exported.height, 1920);
    assert.equal(fs.existsSync(exported.path), true);
    assert.equal(path.dirname(exported.path), path.join(videos, 'exports'));

    await assert.rejects(video.addCaptions('does-not-exist-1', ['x']), /video not found/);
  } finally {
    video.dispose();
  }
});

test('readiness reports Blender, the script, the map and the monkeys', { skip: !posix }, async () => {
  const s = serviceSetup();
  try {
    const r = await s.video.readiness();
    assert.equal(r.blender.found, true);
    assert.equal(r.blender.verified, true);
    assert.equal(r.scriptFound, true);
    assert.equal(r.mapSource, 'glb');
    assert.deepEqual(r.mapWarnings, []);
    assert.equal(r.characters.length, 1);
    assert.deepEqual(r.queue, { running: null, queued: [] });
  } finally {
    s.video.dispose();
  }
});

// ---------------------------------------------------------------------------
// Remote delivery: Telegram sendVideo (multipart) and the owner-only Discord file DM
// ---------------------------------------------------------------------------
test('Telegram receives the mp4 as a multipart sendVideo to the owner chat', async () => {
  const file = path.join(tmpDir('vs-tg'), 'clip.mp4');
  fs.writeFileSync(file, 'bytes');
  const calls = [];
  const fetchImpl = async (url, init) => {
    calls.push({ url, body: init.body });
    return { ok: true, status: 200, text: async () => JSON.stringify({ ok: true, result: {} }) };
  };
  const tg = createTelegram({
    getSettings: async () => ({ telegramBotToken: '123456:TOKEN', telegramOwnerChatId: '42' }),
    logger: quiet,
    fetchImpl
  });
  const r = await tg.sendOwnerVideo(file, 'Video ready');
  assert.equal(r.ok, true);
  assert.match(calls[0].url, /\/bot123456:TOKEN\/sendVideo$/);
  assert.ok(calls[0].body instanceof FormData);
  assert.equal(calls[0].body.get('chat_id'), '42');
  assert.equal(calls[0].body.get('caption'), 'Video ready');
  assert.ok(calls[0].body.get('video') instanceof Blob);

  const noChat = createTelegram({ getSettings: async () => ({ telegramBotToken: 'x:y' }), logger: quiet, fetchImpl });
  assert.match((await noChat.sendOwnerVideo(file)).error, /owner chat/);
});

test('Discord sends the file by DM to the owner only', async () => {
  const { createDiscordBot } = require('../src/core/remote/discordBot');
  const sent = [];
  const client = {
    on() {},
    async login() {},
    user: { username: 'bot' },
    users: { fetch: async (id) => ({ id, send: async (opts) => { sent.push(opts); return { id: 'm1' }; } }) },
    async destroy() {}
  };
  const bot = createDiscordBot({
    getSettings: async () => ({ discordBotToken: 'a.b.c', discordOwnerUserId: '111' }),
    logger: quiet,
    clientFactory: () => client,
    handler: async () => ({})
  });
  await bot.start();
  const file = path.join(tmpDir('vs-dc'), 'clip.mp4');
  fs.writeFileSync(file, 'bytes');
  const r = await bot.sendFileDM('111', file, 'Video ready');
  assert.equal(r.ok, true);
  assert.deepEqual(sent[0].files, [file]);
  assert.equal(sent[0].content, 'Video ready');
  await bot.stop();
});

test('through the core, a remote render goes back to the Telegram owner chat', { skip: !posix }, async () => {
  const { videoRoot, blender } = fakeVideoRoot();
  const map = path.join(tmpDir('vs-core-map'), 'level.glb');
  fs.writeFileSync(map, makeGlb([-5, 0, -3], [5, 4, 3]));
  const model = path.join(tmpDir('vs-core-models'), 'mo.glb');
  fs.writeFileSync(model, 'x');
  const sends = [];
  const fetchImpl = async (url, init) => {
    if (/sendVideo$/.test(url)) sends.push({ url, form: init.body });
    return { ok: true, status: 200, text: async () => JSON.stringify({ ok: true, result: {} }) };
  };
  const core = createCore({ dataDir: tmpDir('vs-core'), logger: quiet, videoRoot, fetchImpl });
  try {
    await core.store.updateSettings({
      telegramBotToken: '123456:TOKEN',
      telegramOwnerChatId: '42',
      mapPath: map,
      blenderPath: blender,
      characterModels: [{ id: 'mo', path: model }]
    });
    const summary = await core.video.plan({ prompt: 'Sent back to my phone', format: '9:16' });
    const { jobs } = await core.video.renderPlan(summary.planId, { notify: { channel: 'telegram' } });
    await waitFor(doneOf({ status: (id) => core.video.status(id) }, jobs[0].id));
    await waitFor(async () => sends.length === 1);
    assert.match(sends[0].url, /\/bot123456:TOKEN\/sendVideo$/);
    assert.equal(sends[0].form.get('chat_id'), '42');
    assert.match(sends[0].form.get('caption'), /Video ready: Sent back to my phone/);
  } finally {
    await core.dispose();
  }
});

// ---------------------------------------------------------------------------
// The chat agent: make_video plans, render_video needs the owner's yes
// ---------------------------------------------------------------------------
test('the chat plans a video, then renders only after the owner says yes', { skip: !posix }, async () => {
  const { videoRoot, blender } = fakeVideoRoot();
  const map = path.join(tmpDir('vs-agent-map'), 'level.glb');
  fs.writeFileSync(map, makeGlb([-5, 0, -3], [5, 4, 3]));
  const model = path.join(tmpDir('vs-agent-models'), 'mo.glb');
  fs.writeFileSync(model, 'x');
  const template = director.templateShots({ range: [15, 45], characters: [{ id: 'mo' }], bounds: { min: [-5, -3, 0], max: [5, 3, 4] } });

  let planId = null;
  const toolCall = (res, name, args) => sendJson(res, { message: { role: 'assistant', content: '', tool_calls: [{ function: { name, arguments: args } }] } });
  const reply = (res, content) => sendJson(res, { message: { role: 'assistant', content } });
  const fake = await startFakeOllama((body, res) => {
    if (body.format === 'json') return reply(res, JSON.stringify({ shots: template }));
    const first = String(body.messages[0].content || '');
    if (first.startsWith('Write a 3-6 word title')) return reply(res, 'Monkey video chat');
    const last = body.messages[body.messages.length - 1];
    if (last.role === 'tool') {
      if (last.tool_name === 'make_video') planId = JSON.parse(last.content).planId;
      return reply(res, `Done with ${last.tool_name}.`);
    }
    if (last.content.startsWith('make')) return toolCall(res, 'make_video', { prompt: 'Monkeys climb', format: '9:16' });
    if (last.content.startsWith('render') || last.content === 'yes') return toolCall(res, 'render_video', { planId });
    return reply(res, 'ok');
  });
  const dataDir = tmpDir('vs-agent');
  const core = createCore({ dataDir, logger: quiet, videoRoot });
  try {
    await core.store.updateSettings({ ollamaUrl: fake.url, blenderPath: blender, mapPath: map, characterModels: [{ id: 'mo', path: model }] });
    const conv = await core.conversations.create({});

    // 1. The owner asks for a video: a plan, nothing rendered.
    await core.agent.send(conv.id, 'make a monkey video');
    assert.ok(planId, 'make_video returned a plan');
    assert.equal((await core.video.list()).length, 0);

    // 2. "render it" is not a yes: the render is refused.
    const refused = await core.agent.send(conv.id, 'render it');
    const refusedCall = refused.messages.find((m) => m.toolCalls && m.toolCalls.some((t) => t.name === 'render_video'));
    assert.ok(refusedCall, 'the model tried render_video');
    assert.match(refusedCall.toolCalls[0].result.error, /must say yes first/);
    assert.equal((await core.video.list()).length, 0, 'nothing was queued');

    // 3. A yes starts the render.
    const approved = await core.agent.send(conv.id, 'yes');
    const approvedCall = approved.messages.find((m) => m.toolCalls && m.toolCalls.some((t) => t.name === 'render_video'));
    assert.ok(approvedCall.toolCalls[0].result.jobs, 'the render was queued');
    const listed = await core.video.list();
    assert.equal(listed.length, 1);
    const [job] = listed;
    await waitFor(async () => (await core.video.status(job.id)).status === 'done');
  } finally {
    await core.dispose();
    await fake.close();
  }
});
