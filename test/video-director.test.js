'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');
const { createLlm } = require('../src/core/llm');
const { startFakeOllama, sendJson, closedPortUrl, tmpDir } = require('./helpers');
const director = require('../src/core/video/director');
const { buildJobs, validateJob, fitShots, totalOf } = require('../src/core/video/jobs');

const quiet = { debug() {}, info() {}, warn() {}, error() {} };
const BOUNDS = { min: [-10, -10, 0], max: [10, 10, 6] };
const CHARS = [{ id: 'mo', model: '/models/mo.glb' }, { id: 'bo', model: '/models/bo.glb' }];
const MAP = { bounds: BOUNDS, source: 'glb', warnings: [] };
const PROMPT = 'Monkeys race to a lantern and celebrate on top.';

const llmFor = (url) => createLlm({ getSettings: async () => ({ ollamaUrl: url, ollamaModel: 'qwen3:4b' }), logger: quiet });
const replyWith = (res, content) => sendJson(res, { message: { role: 'assistant', content } });
const validShots = (range = [15, 45], characters = [{ id: 'mo' }, { id: 'bo' }], bounds = BOUNDS) =>
  director.templateShots({ range, characters, bounds });

test('a valid LLM plan is used on the first try and asks for JSON', async () => {
  const shots = validShots();
  const fake = await startFakeOllama((body, res) => replyWith(res, JSON.stringify({ shots })));
  try {
    const p = await director.planVideo({ prompt: PROMPT, format: '9:16', characters: CHARS, mapInfo: MAP, llm: llmFor(fake.url), logger: quiet });
    assert.equal(p.source, 'llm');
    assert.equal(p.attempts, 1);
    assert.equal(p.fallbackReason, '');
    assert.equal(fake.requests.length, 1);
    assert.equal(fake.requests[0].format, 'json');
    // The rules tell the model that monkeys have no legs and that Z is up.
    const system = fake.requests[0].messages[0].content;
    assert.match(system, /NO legs/);
    assert.match(system, /Z up/);
    assert.deepEqual(p.shots.map((s) => s.id), shots.map((_, i) => `s${i + 1}`));
  } finally {
    await fake.close();
  }
});

test('an invalid plan is sent back once with the problems listed, then accepted', async () => {
  const good = validShots();
  let n = 0;
  const fake = await startFakeOllama((body, res) => {
    n += 1;
    // Four shots last about 10 s: too short for 9:16 (15-45 s).
    replyWith(res, JSON.stringify(n === 1 ? { shots: good.slice(0, 4) } : { shots: good }));
  });
  try {
    const p = await director.planVideo({ prompt: PROMPT, format: '9:16', characters: CHARS, mapInfo: MAP, llm: llmFor(fake.url), logger: quiet });
    assert.equal(p.source, 'llm');
    assert.equal(p.attempts, 2);
    assert.equal(fake.requests.length, 2);
    const msgs = fake.requests[1].messages;
    assert.equal(msgs[msgs.length - 2].role, 'assistant');
    const repair = msgs[msgs.length - 1].content;
    assert.match(repair, /rejected/);
    assert.match(repair, /the total is 10\.2 s/);
  } finally {
    await fake.close();
  }
});

test('after two failed repairs the template plan is used and the reason is kept', async () => {
  const fake = await startFakeOllama((body, res) => replyWith(res, JSON.stringify({ shots: [] })));
  try {
    const p = await director.planVideo({ prompt: PROMPT, format: '16:9', characters: CHARS, mapInfo: MAP, llm: llmFor(fake.url), logger: quiet });
    assert.equal(p.source, 'template');
    assert.equal(p.attempts, 3);
    assert.equal(fake.requests.length, 3);
    assert.match(p.fallbackReason, /failed validation/);
    assert.equal(p.totalSeconds, 75);
  } finally {
    await fake.close();
  }
});

test('when Ollama is down the planner falls back at once, without repairs', async () => {
  const p = await director.planVideo({ prompt: PROMPT, format: '9:16', characters: CHARS, mapInfo: MAP, llm: llmFor(await closedPortUrl()), logger: quiet });
  assert.equal(p.source, 'template');
  assert.equal(p.attempts, 1);
  assert.match(p.fallbackReason, /local AI call failed/);
  assert.ok(p.totalSeconds >= 15 && p.totalSeconds <= 45);
});

test('no LLM at all gives the template plan with zero attempts', async () => {
  const p = await director.planVideo({ prompt: PROMPT, format: '9:16', characters: CHARS, mapInfo: MAP, llm: null, logger: quiet });
  assert.equal(p.source, 'template');
  assert.equal(p.attempts, 0);
  assert.equal(p.fallbackReason, 'no local AI available');
});

test('JSON wrapped in prose or a code fence is still read', async () => {
  const shots = validShots();
  const fake = await startFakeOllama((body, res) => replyWith(res, `Here is the plan:\n\`\`\`json\n${JSON.stringify({ shots })}\n\`\`\`\nEnjoy.`));
  try {
    const p = await director.planVideo({ prompt: PROMPT, format: '9:16', characters: CHARS, mapInfo: MAP, llm: llmFor(fake.url), logger: quiet });
    assert.equal(p.source, 'llm');
  } finally {
    await fake.close();
  }
});

test('validateShots enforces the shot rules and names each problem', () => {
  const ids = new Set(['mo', 'bo']);
  const check = (shots, range = [15, 45]) => director.validateShots(shots, { ids, bounds: BOUNDS, lengthRange: range });
  const base = () => validShots();

  assert.deepEqual(check(base()).errors, []);

  let s = base();
  s[0].duration = 2;
  assert.match(check(s).errors.join('|'), /first shot is the hook and must last exactly 1\.5 s/);

  s = base();
  s[2].actions[0].character = 'zz';
  assert.match(check(s).errors.join('|'), /unknown character "zz"/);

  s = base();
  s[3].actions = [{ character: 'mo', action: 'arm_swing_locomotion', params: { to: [99, 0, 1] } }];
  assert.match(check(s).errors.join('|'), /outside the map bounds/);

  s = base();
  s[1].camera.type = s[0].camera.type;
  assert.match(check(s).errors.join('|'), /repeats the camera type of shot 1/);

  s = base();
  s[4].actions = [{ character: 'mo', action: 'moonwalk', params: {} }];
  assert.match(check(s).errors.join('|'), /unknown action "moonwalk"/);

  s = base();
  s[5].duration = 5;
  assert.match(check(s).errors.join('|'), /shot 6 lasts 5 s/);

  s = base();
  s[6].actions = [{ character: 'mo', action: 'climb', params: { target: [1, 1, 3], height: 50 } }];
  assert.match(check(s).errors.join('|'), /climb height must be between 0 and 6/);

  s = base().map((x) => ({ ...x, camera: { type: 'wide', target: 'mo' } }));
  assert.match(check(s).errors.join('|'), /at least 3 different camera types/);

  // A 9:16 plan that runs 60 s is out of range.
  const long = validShots([60, 90]);
  assert.match(check(long).errors.join('|'), /total is [\d.]+ s; it must be 15-45 s/);
});

test('the template plan is valid for every format, cast size and map', async () => {
  const custom = { min: [-20, -5, 0.5], max: [20, 30, 12] };
  for (const format of ['9:16', '16:9', 'both']) {
    for (const n of [1, 3, 8]) {
      const characters = Array.from({ length: n }, (_, i) => ({ id: `m${i + 1}`, model: 'x.glb' }));
      for (const bounds of [BOUNDS, custom]) {
        const plan = await director.planVideo({ prompt: PROMPT, format, characters, mapInfo: { bounds, source: 'glb', warnings: [] }, llm: null, logger: quiet });
        const [lo, hi] = format === '9:16' ? [15, 45] : [60, 90];
        const label = `${format} with ${n} monkeys`;
        assert.equal(plan.source, 'template', label);
        assert.equal(plan.shots[0].duration, 1.5, `first shot, ${label}`);
        assert.equal(plan.shots[0].actions[0].action, 'celebrate', label);
        assert.ok(plan.totalSeconds >= lo && plan.totalSeconds <= hi, `total ${plan.totalSeconds} for ${label}`);
        const v = director.validateShots(plan.shots, {
          ids: new Set(characters.map((c) => c.id)), bounds, lengthRange: [lo, hi]
        });
        assert.deepEqual(v.errors, [], label);
      }
    }
  }
});

test('characters: ids follow the schema rule, are unique, capped at 8, and start inside the map', () => {
  const b = BOUNDS;
  assert.throws(() => director.normalizeCharacters([{ id: 'Monkey' }], b), /invalid character id/);
  assert.throws(() => director.normalizeCharacters([{ id: '1mo' }], b), /invalid character id/);
  assert.throws(() => director.normalizeCharacters([{ id: 'mo' }, { id: 'mo' }], b), /duplicate character id/);
  assert.throws(() => director.normalizeCharacters(Array.from({ length: 9 }, (_, i) => ({ id: `m${i}` })), b), /at most 8/);
  assert.throws(() => director.normalizeCharacters([{ id: 'mo', start: [50, 0, 0] }], b), /outside the map bounds/);
  const [kept, spawned] = director.normalizeCharacters([{ id: 'mo', start: [1, 2, 0] }, { id: 'bo' }], b);
  assert.deepEqual(kept.start, [1, 2, 0]);
  assert.equal(spawned.start[2], b.min[2], 'a spawn point sits on the floor (lowest z)');
});

test('"both" plans once to the 16:9 length and cuts the 9:16 job from it', async () => {
  const p = await director.planVideo({ prompt: PROMPT, format: 'both', characters: CHARS, mapInfo: MAP, llm: null, logger: quiet });
  assert.equal(p.format, 'both');
  assert.deepEqual(p.lengthRange, [60, 90]);
  const videosDir = path.join(tmpDir('vd-both'), 'videos');
  const jobs = buildJobs({ ...p, mapPath: '/maps/level.glb' }, { mapPath: '/maps/level.glb', videosDir });
  assert.deepEqual(jobs.map((j) => j.format), ['16:9', '9:16']);
  const [wide, tall] = jobs;
  assert.equal(wide.job.shots.length, p.shots.length, '16:9 keeps every shot');
  assert.ok(tall.seconds >= 15 && tall.seconds <= 45, `9:16 is ${tall.seconds} s`);
  assert.ok(tall.job.shots.length < p.shots.length, '9:16 is shorter');
  assert.equal(tall.job.shots[0].actions[0].action, 'celebrate', 'the hook stays first');
  for (const j of jobs) {
    assert.deepEqual(validateJob(j.job, p.bounds), [], `${j.format} job is valid`);
    assert.equal(path.dirname(j.job.output), videosDir);
    assert.match(path.basename(j.job.output), /^[0-9a-f-]{36}\.mp4$/);
    assert.equal(path.basename(j.job.output), `${j.id}.mp4`);
  }
  // The cut keeps the camera rule: no two neighbours share a camera type.
  for (let i = 1; i < tall.job.shots.length; i++) {
    assert.notEqual(tall.job.shots[i].camera.type, tall.job.shots[i - 1].camera.type);
  }
});

test('the cut never drops the hook or the last shot, and stops at the limit', () => {
  const shots = validShots([60, 90]);
  const cut = fitShots(shots, 45);
  assert.ok(totalOf(cut) <= 45);
  assert.equal(cut[0], shots[0]);
  assert.equal(cut[cut.length - 1], shots[shots.length - 1]);
});

test('climb is sent to Blender as points (its validator rejects target and height)', () => {
  const p = director.templateShots({ range: [15, 45], characters: [{ id: 'mo' }], bounds: BOUNDS });
  const climb = p.find((s) => s.actions[0].action === 'climb');
  assert.ok(climb, 'the template has a climb');
  const [job] = buildJobs(
    { format: '9:16', characters: [{ id: 'mo', model: 'mo.glb', start: [0, 0, 0] }], shots: p },
    { mapPath: 'level.glb', videosDir: tmpDir('vd-climb') }
  ).map((b) => b.job);
  const sent = job.shots.find((s) => s.actions[0].action === 'climb').actions[0].params;
  assert.deepEqual(Object.keys(sent), ['points']);
  assert.deepEqual(sent.points, [climb.actions[0].params.target]);
  assert.deepEqual(validateJob(job, BOUNDS), []);
});

test('validateJob catches jobs Blender would reject', () => {
  const job = {
    format: '9:16',
    map: 'level.glb',
    characters: [{ id: 'mo', model: 'mo.glb', start: [0, 0, 0] }],
    shots: [{ duration: 1.5, camera: { type: 'wide', target: 'mo' }, actions: [{ character: 'mo', action: 'climb', params: { target: [1, 1, 3] } }] }],
    output: '/data/videos/abcdefgh-1234.mp4'
  };
  const problems = validateJob(job, BOUNDS).join('|');
  assert.match(problems, /climb needs params\.points/);
  assert.match(problems, /has no param target/);
  assert.match(validateJob({ ...job, map: '' }, BOUNDS).join('|'), /no map is set/);
  assert.match(validateJob({ ...job, characters: [{ id: 'Mo', model: 'mo.glb', start: [0, 0, 0] }] }, BOUNDS).join('|'), /not valid/);
});

test('jobs validate against the Blender team\'s job.schema.json (skipped without python3 or their files)', (t) => {
  const repo = path.resolve(__dirname, '..');
  const schemaDir = path.join(repo, 'video', 'blender');
  if (!fs.existsSync(path.join(schemaDir, 'schema_check.py'))) return t.skip('video/blender is not present');
  if (spawnSync('python3', ['--version']).status !== 0) return t.skip('python3 is not installed');
  const code = [
    'import json, sys',
    'sys.path.insert(0, sys.argv[1])',
    'import schema_check',
    'schema = schema_check.load_schema(sys.argv[2])',
    'print(json.dumps(schema_check.validate(json.load(open(sys.argv[3])), schema)))'
  ].join('\n');
  const p = director.templateShots({ range: [60, 90], characters: [{ id: 'mo' }, { id: 'bo' }], bounds: BOUNDS });
  const dir = tmpDir('vd-schema');
  const jobs = buildJobs(
    { format: 'both', characters: [{ id: 'mo', model: 'mo.glb', start: [0, 0, 0] }, { id: 'bo', model: 'bo.glb', start: [1, 0, 0] }], shots: p },
    { mapPath: 'level.glb', videosDir: dir }
  );
  for (const j of jobs) {
    const file = path.join(dir, `${j.id}.job.json`);
    fs.writeFileSync(file, JSON.stringify(j.job));
    // -B: write no bytecode into the Blender folder. -I: ignore the environment and user site-packages.
    const r = spawnSync('python3', ['-B', '-I', '-c', code, schemaDir, path.join(schemaDir, 'job.schema.json'), file], { encoding: 'utf8' });
    assert.equal(r.status, 0, r.stderr);
    assert.deepEqual(JSON.parse(r.stdout), [], `${j.format} job matches the schema`);
  }
});
