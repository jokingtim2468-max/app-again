'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { createRenderer, parseProgress, findBlender, jobIdOf } = require('../src/core/video/renderer');
const { tmpDir } = require('./helpers');

const quiet = { debug() {}, info() {}, warn() {}, error() {} };
const posix = process.platform !== 'win32';

// A fake Blender: an executable Node script that reads --job, prints PROGRESS lines and writes the
// output file. FAKE_BLENDER_MODE: ok (default), hang (runs until killed), fail (exit 3).
// FAKE_BLENDER_LOG collects "start <id>" and "end <id>" lines, to check the queue order.
const FAKE_BLENDER = [
  '#!/usr/bin/env node',
  "'use strict';",
  "const fs = require('node:fs');",
  "const path = require('node:path');",
  'const args = process.argv.slice(2);',
  "const job = JSON.parse(fs.readFileSync(args[args.indexOf('--job') + 1], 'utf8'));",
  "const id = path.basename(job.output, '.mp4');",
  'const log = process.env.FAKE_BLENDER_LOG;',
  "const mode = process.env.FAKE_BLENDER_MODE || 'ok';",
  "const note = (line) => { if (log) fs.appendFileSync(log, line + '\\n'); };",
  "note('start ' + id);",
  "console.log('Blender 5.0 (fake)');",
  "console.log('PROGRESS 10 loading map');",
  'setTimeout(() => {',
  "  console.log('PROGRESS 55 shots 1-3');",
  "  if (mode === 'fail') { console.error('boom'); process.exit(3); }",
  "  if (mode === 'hang') { setInterval(() => {}, 1000); return; }",
  '  setTimeout(() => {',
  "    console.log('PROGRESS 100 done');",
  "    fs.writeFileSync(job.output, 'fake mp4 bytes');",
  "    note('end ' + id);",
  '  }, 20);',
  '}, 20);',
  ''
].join('\n');

function setup() {
  const dataDir = tmpDir('vr-data');
  const videoRoot = tmpDir('vr-root');
  fs.mkdirSync(path.join(videoRoot, 'blender'), { recursive: true });
  fs.writeFileSync(path.join(videoRoot, 'blender', 'run.py'), '# stands in for the Blender script\n');
  const binDir = tmpDir('vr-bin');
  const blender = path.join(binDir, 'blender');
  fs.writeFileSync(blender, FAKE_BLENDER);
  fs.chmodSync(blender, 0o755);
  const renderer = createRenderer({ dataDir, videoRoot, getBlenderPath: async () => blender, logger: quiet, killGraceMs: 200 });
  return { dataDir, videoRoot, blender, renderer };
}

function jobFor(dataDir, format = '9:16') {
  const id = crypto.randomUUID();
  const videos = path.join(dataDir, 'videos');
  fs.mkdirSync(videos, { recursive: true });
  return {
    id,
    job: {
      format,
      map: '/maps/level.glb',
      characters: [{ id: 'mo', model: '/models/mo.glb', start: [0, 0, 0] }],
      shots: [{ duration: 1.5, camera: { type: 'wide', target: 'mo' }, actions: [{ character: 'mo', action: 'celebrate', params: {} }] }],
      output: path.join(videos, `${id}.mp4`)
    }
  };
}

test('parseProgress reads PROGRESS lines and clamps the percentage', () => {
  assert.deepEqual(parseProgress('PROGRESS 42 rendering frame 10'), { pct: 42, message: 'rendering frame 10' });
  assert.deepEqual(parseProgress('PROGRESS 7'), { pct: 7, message: '' });
  assert.equal(parseProgress('PROGRESS 250 over').pct, 100);
  assert.equal(parseProgress('Blender 5.0 starting'), null);
  assert.equal(parseProgress('  PROGRESS 3 spaced  ').pct, 3);
});

test('findBlender uses the configured path first and refuses a missing one', () => {
  assert.throws(() => findBlender('/nope/blender', () => false), /does not exist/);
  assert.equal(findBlender('/opt/blender', () => true), '/opt/blender');
  const onlyWindowsInstall = (p) => p === 'C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe';
  assert.equal(findBlender('', onlyWindowsInstall), 'C:\\Program Files\\Blender Foundation\\Blender 5.0\\blender.exe');
  assert.equal(findBlender('', () => false), 'blender', 'falls back to PATH');
});

test('jobIdOf keeps every job output inside the videos folder', () => {
  const dir = '/data/videos';
  assert.equal(jobIdOf({ output: '/data/videos/abcdefgh-1234.mp4' }, dir), 'abcdefgh-1234');
  assert.throws(() => jobIdOf({ output: '/etc/abcdefgh.mp4' }, dir), /must be/);
  assert.throws(() => jobIdOf({ output: '/data/videos/short.mp4' }, dir), /must be/);
  assert.throws(() => jobIdOf({ output: '/data/videos/abcdefgh-1234.mov' }, dir), /must be/);
});

test('render runs Blender, parses PROGRESS, writes the job file and the output', { skip: !posix }, async () => {
  const { dataDir, renderer } = setup();
  const { id, job } = jobFor(dataDir);
  const seen = [];
  const res = await renderer.render(job, (p) => seen.push(p.pct));
  assert.deepEqual(seen, [10, 55, 100]);
  assert.equal(res.id, id);
  assert.ok(res.bytes > 0);
  assert.ok(fs.existsSync(job.output));
  const written = JSON.parse(fs.readFileSync(path.join(dataDir, 'videos', 'jobs', `${id}.json`), 'utf8'));
  assert.deepEqual(written, job, 'the job file is exactly the job JSON');
  assert.deepEqual(renderer.status(), { running: null, queued: [] });
});

test('one render at a time: a second job waits for the first', { skip: !posix }, async () => {
  const log = path.join(tmpDir('vr-log'), 'order.log');
  const saved = process.env.FAKE_BLENDER_LOG;
  process.env.FAKE_BLENDER_LOG = log;
  try {
    const { dataDir, renderer } = setup();
    const a = jobFor(dataDir);
    const b = jobFor(dataDir, '16:9');
    const pa = renderer.render(a.job);
    const pb = renderer.render(b.job);
    assert.deepEqual(renderer.status().queued, [b.id], 'b waits behind a');
    await Promise.all([pa, pb]);
    const lines = fs.readFileSync(log, 'utf8').trim().split('\n');
    assert.deepEqual(lines, [`start ${a.id}`, `end ${a.id}`, `start ${b.id}`, `end ${b.id}`]);
  } finally {
    if (saved === undefined) delete process.env.FAKE_BLENDER_LOG;
    else process.env.FAKE_BLENDER_LOG = saved;
  }
});

test('cancel removes a queued job without running it', { skip: !posix }, async () => {
  const { dataDir, renderer } = setup();
  const a = jobFor(dataDir);
  const b = jobFor(dataDir);
  const pa = renderer.render(a.job);
  const pb = renderer.render(b.job);
  assert.equal(renderer.cancel(b.id), true);
  await assert.rejects(pb, (err) => err.code === 'ECANCELLED');
  await pa;
  assert.equal(fs.existsSync(b.job.output), false, 'the cancelled job never wrote a file');
  assert.equal(renderer.cancel('does-not-exist-1'), false);
});

test('cancel kills a running Blender and removes its partial output', { skip: !posix }, async () => {
  const saved = process.env.FAKE_BLENDER_MODE;
  process.env.FAKE_BLENDER_MODE = 'hang';
  try {
    const { dataDir, renderer } = setup();
    const { id, job } = jobFor(dataDir);
    let firstProgress;
    const gotProgress = new Promise((resolve) => { firstProgress = resolve; });
    const p = renderer.render(job, () => firstProgress());
    await gotProgress;
    assert.equal(renderer.status().running, id);
    const started = Date.now();
    assert.equal(renderer.cancel(id), true);
    await assert.rejects(p, (err) => err.code === 'ECANCELLED');
    assert.ok(Date.now() - started < 4000, 'the child was stopped quickly');
    assert.equal(renderer.status().running, null);
    assert.equal(fs.existsSync(job.output), false);
  } finally {
    if (saved === undefined) delete process.env.FAKE_BLENDER_MODE;
    else process.env.FAKE_BLENDER_MODE = saved;
  }
});

test('a Blender that exits with an error rejects with its last output', { skip: !posix }, async () => {
  const saved = process.env.FAKE_BLENDER_MODE;
  process.env.FAKE_BLENDER_MODE = 'fail';
  try {
    const { dataDir, renderer } = setup();
    const { job } = jobFor(dataDir);
    await assert.rejects(renderer.render(job), (err) => err.code === 'EBLENDER' && /exited with code 3/.test(err.message) && /boom/.test(err.message));
  } finally {
    if (saved === undefined) delete process.env.FAKE_BLENDER_MODE;
    else process.env.FAKE_BLENDER_MODE = saved;
  }
});

test('missing Blender, missing script and a bad output path are clear errors', { skip: !posix }, async () => {
  const { dataDir, videoRoot } = setup();
  const { job } = jobFor(dataDir);

  const noBlender = createRenderer({ dataDir, videoRoot, getBlenderPath: async () => '/definitely/not/blender', logger: quiet });
  await assert.rejects(noBlender.render(job), (err) => err.code === 'EBLENDER' && /does not exist/.test(err.message));

  const emptyRoot = tmpDir('vr-empty');
  const noScript = createRenderer({ dataDir, videoRoot: emptyRoot, getBlenderPath: async () => '/bin/true', logger: quiet });
  await assert.rejects(noScript.render(job), (err) => err.code === 'ESCRIPT' && /run\.py/.test(err.message));

  const { renderer } = setup();
  await assert.rejects(renderer.render({ ...job, output: '/etc/passwd.mp4' }), /must be/);
});
