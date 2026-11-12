'use strict';
// Shared helpers for the video tests. Not a test file (exports only).
const fs = require('node:fs');
const path = require('node:path');
const { tmpDir } = require('./helpers');

// A fake Blender: an executable Node script that reads --job, prints PROGRESS lines and writes the
// output file. FAKE_BLENDER_MODE: ok (default), hang (runs until killed), fail (exit 3).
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

// A video root (blender/run.py) and an executable fake Blender. Returns {videoRoot, blender}.
function fakeVideoRoot() {
  const videoRoot = tmpDir('vv-root');
  fs.mkdirSync(path.join(videoRoot, 'blender'), { recursive: true });
  fs.writeFileSync(path.join(videoRoot, 'blender', 'run.py'), '# stands in for the Blender script\n');
  const blender = path.join(tmpDir('vv-bin'), 'blender');
  fs.writeFileSync(blender, FAKE_BLENDER);
  fs.chmodSync(blender, 0o755);
  return { videoRoot, blender };
}

// A minimal binary glTF (.glb) whose only mesh has the given POSITION min and max (glTF, Y up).
function makeGlb(min, max) {
  const json = {
    asset: { version: '2.0' },
    meshes: [{ primitives: [{ attributes: { POSITION: 0 } }] }],
    accessors: [{ componentType: 5126, count: 3, type: 'VEC3', min, max }]
  };
  let body = Buffer.from(JSON.stringify(json), 'utf8');
  const pad = (4 - (body.length % 4)) % 4;
  body = Buffer.concat([body, Buffer.alloc(pad, 0x20)]);
  const header = Buffer.alloc(12);
  header.write('glTF', 0, 'ascii');
  header.writeUInt32LE(2, 4);
  header.writeUInt32LE(12 + 8 + body.length, 8);
  const chunkHead = Buffer.alloc(8);
  chunkHead.writeUInt32LE(body.length, 0);
  chunkHead.write('JSON', 4, 'ascii');
  return Buffer.concat([header, chunkHead, body]);
}

async function waitFor(check, { timeoutMs = 8000, everyMs = 25 } = {}) {
  const started = Date.now();
  for (;;) {
    const value = await check();
    if (value) return value;
    if (Date.now() - started > timeoutMs) throw new Error('timed out waiting for condition');
    await new Promise((r) => setTimeout(r, everyMs));
  }
}

module.exports = { FAKE_BLENDER, fakeVideoRoot, makeGlb, waitFor };
