'use strict';
// Job builder: a plan becomes one Blender job per format. The job JSON follows job.schema.json and the
// action rules in video/blender/motion.py (validate_action), so Blender accepts what we send.
// Ids live outside the job file (the job id is the output file name).
const path = require('node:path');
const { uuid } = require('../util');
const { LENGTH_RANGE } = require('./director');

const SHORT_MAX_SECONDS = LENGTH_RANGE['9:16'][1];
const JOB_CHARACTER_MAX = 8;
const JOB_SHOT_MAX = 200;
const JOB_ACTION_MAX = 64;
const CHARACTER_ID_RE = /^[a-z][a-z0-9_]{0,31}$/;

// Action params the Blender side accepts (motion.ACTIONS). Required ones come first.
const BLENDER_ACTIONS = {
  idle: { required: [], optional: ['duration'] },
  arm_swing_locomotion: { required: ['to'], optional: ['duration', 'speed', 'max_swing_deg', 'lift'] },
  climb: { required: ['points'], optional: ['frames_per_grab'] },
  jump_fling: { required: ['to'], optional: ['duration', 'height'] },
  look_around: { required: [], optional: ['duration', 'yaws_deg'] },
  wave: { required: [], optional: ['duration', 'hand', 'count'] },
  scared_recoil: { required: [], optional: ['duration', 'distance'] },
  celebrate: { required: [], optional: ['duration', 'cycles'] }
};

const round1 = (n) => Math.round(n * 10) / 10;
const totalOf = (shots) => round1(shots.reduce((sum, s) => sum + s.duration, 0));

// Drops shots from the middle (never the hook at the start, never the last shot) until the cut
// fits maxSeconds. Used to make the 9:16 job from a 16:9 plan.
function fitShots(shots, maxSeconds = SHORT_MAX_SECONDS) {
  const list = shots.slice();
  while (totalOf(list) > maxSeconds && list.length > 3) {
    list.splice(Math.floor((list.length - 1) / 2), 1);
  }
  return list;
}

// The planner's climb is {target, height}. Blender's climb takes {points}: the job sends the target
// as the single grab point. height is checked against the map by the planner but Blender has no
// height param for climb, so it is not sent (see report: open question for the Blender side).
function blenderParams(action, params) {
  if (action === 'climb') return { points: [params.target.slice()] };
  const out = {};
  for (const [k, v] of Object.entries(params)) out[k] = Array.isArray(v) ? v.slice() : v;
  return out;
}

// Shots for the Blender job: only the fields job.schema.json allows.
function jobShots(shots) {
  return shots.map(({ duration, camera, actions }) => ({
    duration,
    camera: { type: camera.type, target: Array.isArray(camera.target) ? camera.target.slice() : camera.target },
    actions: actions.map(({ character, action, params }) => ({
      character,
      action,
      params: blenderParams(action, params)
    }))
  }));
}

// One job per format. "both" yields a 16:9 job with the full shot list and a 9:16 job cut from it.
// Each job's output is ${videosDir}/<id>.mp4, and the id is also the job file name.
function buildJobs(plan, { mapPath, videosDir, newId = uuid }) {
  const formats = plan.format === 'both' ? ['16:9', '9:16'] : [plan.format];
  return formats.map((format) => {
    const id = newId();
    const shots = plan.format === 'both' && format === '9:16' ? fitShots(plan.shots) : plan.shots;
    const job = {
      format,
      map: mapPath,
      characters: plan.characters.map((c) => ({ id: c.id, model: c.model, start: c.start.slice() })),
      shots: jobShots(shots),
      output: path.join(videosDir, `${id}.mp4`)
    };
    return { id, format, job, seconds: totalOf(shots) };
  });
}

const inBox = (p, bounds) => Array.isArray(p) && p.length === 3 &&
  p.every((v, i) => typeof v === 'number' && Number.isFinite(v) && v >= bounds.min[i] - 1e-6 && v <= bounds.max[i] + 1e-6);

// Checks a built job against job.schema.json and motion.validate_action, plus the map bounds.
// Returns a list of problems (empty when the job is fine).
function validateJob(job, bounds) {
  const problems = [];
  const add = (msg) => { if (problems.length < 12) problems.push(msg); };
  if (!['9:16', '16:9'].includes(job.format)) add('format must be 9:16 or 16:9');
  if (!job.map) add('no map is set: export the map from Unity and set it in the Video tab');
  if (!/\.mp4$/.test(String(job.output || ''))) add('output must be an .mp4 path');

  const chars = Array.isArray(job.characters) ? job.characters : [];
  if (chars.length < 1 || chars.length > JOB_CHARACTER_MAX) add(`use 1 to ${JOB_CHARACTER_MAX} characters`);
  const ids = new Set();
  for (const c of chars) {
    if (!CHARACTER_ID_RE.test(String(c.id))) add(`character id "${c.id}" is not valid`);
    if (ids.has(c.id)) add(`duplicate character id ${c.id}`);
    ids.add(c.id);
    if (!c.model) add(`character ${c.id} has no model file`);
    if (!inBox(c.start, bounds)) add(`character ${c.id} starts outside the map bounds`);
  }

  const shots = Array.isArray(job.shots) ? job.shots : [];
  if (shots.length < 1 || shots.length > JOB_SHOT_MAX) add(`use 1 to ${JOB_SHOT_MAX} shots`);
  shots.forEach((s, i) => {
    const n = i + 1;
    if (!(s.duration >= 0.5 && s.duration <= 120)) add(`shot ${n} duration must be 0.5 to 120 s`);
    if (!s.camera || !['wide', 'follow', 'orbit', 'closeup', 'pov'].includes(s.camera.type)) add(`shot ${n} camera type is not valid`);
    else if (typeof s.camera.target === 'string') {
      if (!ids.has(s.camera.target)) add(`shot ${n} camera targets unknown character ${s.camera.target}`);
    } else if (s.camera.target !== undefined && !inBox(s.camera.target, bounds)) {
      add(`shot ${n} camera target is outside the map bounds`);
    }
    if (!Array.isArray(s.actions) || s.actions.length > JOB_ACTION_MAX) { add(`shot ${n} has too many actions`); return; }
    for (const a of s.actions) {
      const spec = BLENDER_ACTIONS[a.action];
      if (!spec) { add(`shot ${n} uses unknown action ${a.action}`); continue; }
      if (!ids.has(a.character)) add(`shot ${n} names unknown character ${a.character}`);
      const params = a.params || {};
      for (const key of spec.required) if (!(key in params)) add(`shot ${n} ${a.action} needs params.${key}`);
      const allowed = new Set([...spec.required, ...spec.optional]);
      for (const key of Object.keys(params)) if (!allowed.has(key)) add(`shot ${n} ${a.action} has no param ${key}`);
      if ('to' in params && !inBox(params.to, bounds)) add(`shot ${n} ${a.action} destination is outside the map bounds`);
      if (Array.isArray(params.points) && !params.points.every((p) => inBox(p, bounds))) {
        add(`shot ${n} ${a.action} points are outside the map bounds`);
      }
    }
  });
  return problems;
}

module.exports = { buildJobs, fitShots, jobShots, blenderParams, validateJob, totalOf, SHORT_MAX_SECONDS, BLENDER_ACTIONS };
