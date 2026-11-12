'use strict';
const fs = require('node:fs');
const path = require('node:path');

// Bounds are in Blender world units (metres, Z up), the frame the job JSON uses. The floor is the
// lowest z. Used when no map is set or its bounds cannot be read (FBX, for example).
const DEFAULT_BOUNDS = Object.freeze({ min: [-10, -10, 0], max: [10, 10, 6] });
const MAX_TEXT_MAP_BYTES = 300 * 1024 * 1024;

const isVec3 = (v) => Array.isArray(v) && v.length === 3 && v.every((n) => Number.isFinite(n));

function unionBounds(acc, min, max) {
  if (!isVec3(min) || !isVec3(max)) return acc;
  if (!acc) return { min: [...min], max: [...max] };
  for (let i = 0; i < 3; i++) {
    acc.min[i] = Math.min(acc.min[i], min[i]);
    acc.max[i] = Math.max(acc.max[i], max[i]);
  }
  return acc;
}

// glTF and OBJ are Y-up. Blender's importers map (x, y, z) to Blender (x, -z, y), so the box is
// converted the same way. This ignores node transforms, so it is an approximation.
function yUpBoxToBlender(box) {
  if (!box) return null;
  // 0 - v rather than -v, so a zero stays +0 (no -0 in the bounds).
  return {
    min: [box.min[0], 0 - box.max[2], box.min[1]],
    max: [box.max[0], 0 - box.min[2], box.max[1]]
  };
}

// Combines the POSITION accessor min/max of every primitive in a glTF document (.glb JSON chunk or .gltf).
function boundsFromGltfDoc(doc) {
  let box = null;
  for (const mesh of (doc && doc.meshes) || []) {
    for (const prim of mesh.primitives || []) {
      const acc = doc.accessors && doc.accessors[(prim.attributes || {}).POSITION];
      if (acc) box = unionBounds(box, acc.min, acc.max);
    }
  }
  return box;
}

// GLB: reads the 12-byte header and the JSON chunk only.
async function glbBounds(file) {
  const fh = await fs.promises.open(file, 'r');
  try {
    const head = Buffer.alloc(20);
    const { bytesRead } = await fh.read(head, 0, 20, 0);
    if (bytesRead < 20 || head.toString('ascii', 0, 4) !== 'glTF') throw new Error('not a GLB file');
    const jsonLen = head.readUInt32LE(12);
    if (head.toString('ascii', 16, 20) !== 'JSON' || jsonLen > 64 * 1024 * 1024) throw new Error('GLB JSON chunk not found');
    const buf = Buffer.alloc(jsonLen);
    await fh.read(buf, 0, jsonLen, 20);
    return yUpBoxToBlender(boundsFromGltfDoc(JSON.parse(buf.toString('utf8'))));
  } finally {
    await fh.close();
  }
}

async function gltfBounds(file) {
  const stat = await fs.promises.stat(file);
  if (stat.size > MAX_TEXT_MAP_BYTES) throw new Error('glTF file is too large to read bounds');
  return yUpBoxToBlender(boundsFromGltfDoc(JSON.parse(await fs.promises.readFile(file, 'utf8'))));
}

async function objBounds(file) {
  const stat = await fs.promises.stat(file);
  if (stat.size > MAX_TEXT_MAP_BYTES) throw new Error('OBJ file is too large to read bounds');
  const text = await fs.promises.readFile(file, 'utf8');
  let box = null;
  for (const line of text.split('\n')) {
    if (line.charCodeAt(0) !== 118 /* v */ || line.charCodeAt(1) !== 32) continue;
    const p = line.trim().split(/\s+/);
    const v = [Number(p[1]), Number(p[2]), Number(p[3])];
    if (!isVec3(v)) continue;
    box = unionBounds(box, v, v);
  }
  return yUpBoxToBlender(box);
}

function clone(b) {
  return { min: [...b.min], max: [...b.max] };
}

// Reads the map's bounding box for the planner. Never throws: a missing or unreadable map
// returns DEFAULT_BOUNDS with a warning, so the planner can still run.
async function readMapInfo(mapPath) {
  const file = String(mapPath || '').trim();
  if (!file) {
    return { path: '', source: 'default', bounds: clone(DEFAULT_BOUNDS), warnings: ['No map is set. Planning uses default bounds; rendering needs a map.'] };
  }
  const ext = path.extname(file).toLowerCase();
  try {
    if (!fs.existsSync(file)) throw new Error('map file does not exist');
    let box = null;
    let source = ext.replace('.', '');
    if (ext === '.glb') box = await glbBounds(file);
    else if (ext === '.gltf') box = await gltfBounds(file);
    else if (ext === '.obj') box = await objBounds(file);
    else {
      return {
        path: file,
        source: 'default',
        bounds: clone(DEFAULT_BOUNDS),
        warnings: [`Bounds are not read from ${ext || 'this'} files yet. Export the map as .glb for accurate planning.`]
      };
    }
    if (!box || !box.min.every((v, i) => box.max[i] > v)) throw new Error('no usable geometry found');
    return { path: file, source, bounds: box, warnings: [] };
  } catch (err) {
    return {
      path: file,
      source: 'default',
      bounds: clone(DEFAULT_BOUNDS),
      warnings: [`Could not read the map bounds (${err.message}). Planning uses default bounds.`]
    };
  }
}

module.exports = { readMapInfo, DEFAULT_BOUNDS, glbBounds, gltfBounds, objBounds, yUpBoxToBlender };
