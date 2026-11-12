// Validates the video render job against video/blender/job.schema.json.
// Uses a small validator for the JSON Schema subset the schema uses (no new deps).
// The Blender check is skipped when no `blender` binary (or BLENDER_BIN) is available.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { spawnSync } = require('node:child_process');

const ROOT = path.join(__dirname, '..');
const BLENDER_DIR = path.join(ROOT, 'video', 'blender');
const SCHEMA = JSON.parse(fs.readFileSync(path.join(BLENDER_DIR, 'job.schema.json'), 'utf8'));
const EXAMPLE = path.join(BLENDER_DIR, 'examples', 'example.job.json');

const TYPES = {
  object: (v) => v !== null && typeof v === 'object' && !Array.isArray(v),
  array: (v) => Array.isArray(v),
  string: (v) => typeof v === 'string',
  boolean: (v) => typeof v === 'boolean',
  number: (v) => typeof v === 'number' && Number.isFinite(v),
  integer: (v) => Number.isInteger(v),
  null: (v) => v === null,
};

function validate(value, schema, at = '$', errors = []) {
  if (!schema || typeof schema !== 'object') return errors;
  if (schema.type) {
    const types = Array.isArray(schema.type) ? schema.type : [schema.type];
    if (!types.some((t) => TYPES[t](value))) {
      errors.push(`${at}: expected ${types.join('/')}`);
      return errors;
    }
  }
  if (schema.enum && !schema.enum.some((e) => JSON.stringify(e) === JSON.stringify(value))) {
    errors.push(`${at}: not one of ${JSON.stringify(schema.enum)}`);
  }
  if (schema.const !== undefined && JSON.stringify(schema.const) !== JSON.stringify(value)) {
    errors.push(`${at}: must be ${JSON.stringify(schema.const)}`);
  }
  if (schema.anyOf) {
    const ok = schema.anyOf.some((sub) => validate(value, sub, at, []).length === 0);
    if (!ok) errors.push(`${at}: matches none of the allowed forms`);
  }
  if (TYPES.object(value)) {
    for (const key of schema.required || []) {
      if (!(key in value)) errors.push(`${at}: missing required property '${key}'`);
    }
    const props = schema.properties || {};
    for (const [key, sub] of Object.entries(props)) {
      if (key in value) validate(value[key], sub, `${at}.${key}`, errors);
    }
    const extra = schema.additionalProperties === undefined ? true : schema.additionalProperties;
    for (const key of Object.keys(value)) {
      if (key in props) continue;
      if (extra === false) errors.push(`${at}: unknown property '${key}'`);
      else if (typeof extra === 'object') validate(value[key], extra, `${at}.${key}`, errors);
    }
  }
  if (Array.isArray(value)) {
    if (schema.minItems !== undefined && value.length < schema.minItems) errors.push(`${at}: needs at least ${schema.minItems} items`);
    if (schema.maxItems !== undefined && value.length > schema.maxItems) errors.push(`${at}: allows at most ${schema.maxItems} items`);
    if (schema.items) value.forEach((item, i) => validate(item, schema.items, `${at}[${i}]`, errors));
  }
  if (typeof value === 'string') {
    if (schema.minLength !== undefined && value.length < schema.minLength) errors.push(`${at}: shorter than ${schema.minLength}`);
    if (schema.pattern && !new RegExp(schema.pattern).test(value)) errors.push(`${at}: does not match ${schema.pattern}`);
  }
  if (typeof value === 'number') {
    if (schema.minimum !== undefined && value < schema.minimum) errors.push(`${at}: must be >= ${schema.minimum}`);
    if (schema.maximum !== undefined && value > schema.maximum) errors.push(`${at}: must be <= ${schema.maximum}`);
  }
  return errors;
}

// cross-field checks the schema cannot express
function crossCheck(job) {
  const errors = [];
  const ids = job.characters.map((c) => c.id);
  if (new Set(ids).size !== ids.length) errors.push('$.characters: ids must be unique');
  job.shots.forEach((shot, i) => {
    const t = shot.camera.target;
    if (typeof t === 'string' && !ids.includes(t)) errors.push(`$.shots[${i}].camera.target: unknown character '${t}'`);
    shot.actions.forEach((a, j) => {
      if (!ids.includes(a.character)) errors.push(`$.shots[${i}].actions[${j}].character: unknown '${a.character}'`);
    });
  });
  return errors;
}

test('schema validator rejects a broken job (sanity check of the validator)', () => {
  const bad = { format: '4:3', map: 'm.glb', characters: [], shots: [], output: 'x.gif' };
  const errors = validate(bad, SCHEMA);
  assert.ok(errors.some((e) => e.includes('format')));
  assert.ok(errors.some((e) => e.includes('output')));
  assert.ok(errors.some((e) => e.includes('minItems') || e.includes('at least 1 items') || e.includes('needs at least')));
});

test('example job is valid against job.schema.json', () => {
  const job = JSON.parse(fs.readFileSync(EXAMPLE, 'utf8'));
  assert.deepEqual(validate(job, SCHEMA), []);
  assert.deepEqual(crossCheck(job), []);
});

test('example job rejects an unknown action name', () => {
  const job = JSON.parse(fs.readFileSync(EXAMPLE, 'utf8'));
  job.shots[0].actions[0].action = 'moonwalk';
  assert.ok(validate(job, SCHEMA).length > 0);
});

test('climb accepts either points or a target with height (schema accepts params objects)', () => {
  const job = JSON.parse(fs.readFileSync(EXAMPLE, 'utf8'));
  job.shots[0].actions.push({ character: 'brown', action: 'climb', params: { target: [0, 3.9, 2.8], height: 2 } });
  assert.deepEqual(validate(job, SCHEMA), []);
});

const blenderBin = process.env.BLENDER_BIN || 'blender';
const hasBlender = spawnSync(blenderBin, ['--version'], { encoding: 'utf8' }).status === 0;

test('blender accepts the example job (skipped without Blender)', { skip: !hasBlender && 'blender not found' }, () => {
  const r = spawnSync(blenderBin, ['--background', '--python', path.join(BLENDER_DIR, 'run.py'),
    '--', '--job', EXAMPLE, '--validate-only'], { encoding: 'utf8' });
  assert.equal(r.status, 0, r.stderr || r.stdout);
  assert.match(r.stdout, /OK/);
});
