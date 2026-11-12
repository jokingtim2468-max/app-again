'use strict';
const fs = require('node:fs');
const path = require('node:path');

const ID_RE = /^[a-z0-9][a-z0-9-]{1,63}$/;
const MAX_BYTES = 40 * 1024;
const BUILTIN_DIR = path.join(__dirname, 'skills');

// Parses a small YAML subset: "key: value" lines between --- fences.
// Values may be quoted; "true"/"false" become booleans. Returns {meta, body}.
function parseSkillMarkdown(md) {
  const text = String(md ?? '').replace(/^﻿/, '');
  const m = /^---\r?\n([\s\S]*?)\r?\n---\r?\n?([\s\S]*)$/.exec(text);
  if (!m) return { meta: {}, body: text.trim() };
  const meta = {};
  for (const line of m[1].split(/\r?\n/)) {
    const kv = /^([A-Za-z_][\w-]*)\s*:\s*(.*)$/.exec(line.trim());
    if (!kv) continue;
    let v = kv[2].trim();
    if (/^(["']).*\1$/.test(v)) v = v.slice(1, -1);
    if (v === 'true') v = true;
    else if (v === 'false') v = false;
    meta[kv[1]] = v;
  }
  return { meta, body: m[2].trim() };
}

function toMarkdown({ id, name, description, isDefault }, body) {
  const esc = (s) => String(s ?? '').replace(/\r?\n/g, ' ').replace(/"/g, "'");
  return [
    '---',
    `id: ${id}`,
    `name: "${esc(name)}"`,
    `description: "${esc(description)}"`,
    `default: ${isDefault ? 'true' : 'false'}`,
    '---',
    '',
    String(body).trim(),
    ''
  ].join('\n');
}

function createSkills({ dataDir, logger, builtinDir = BUILTIN_DIR }) {
  const userDir = path.join(dataDir, 'skills');

  function readDir(dir, source) {
    let names = [];
    try { names = fs.readdirSync(dir); } catch { return new Map(); }
    const out = new Map();
    for (const n of names) {
      if (!n.endsWith('.md')) continue;
      try {
        const raw = fs.readFileSync(path.join(dir, n), 'utf8');
        const { meta, body } = parseSkillMarkdown(raw);
        const id = String(meta.id || n.slice(0, -3));
        if (!ID_RE.test(id)) continue;
        out.set(id, {
          id,
          name: String(meta.name || id),
          description: String(meta.description || ''),
          default: meta.default === true,
          source,
          body
        });
      } catch (err) {
        logger && logger.warn('skills: could not read skill', { file: n, error: err.message });
      }
    }
    return out;
  }

  function all() {
    const builtin = readDir(builtinDir, 'builtin');
    const user = readDir(userDir, 'user');
    for (const [id, s] of user) builtin.set(id, s); // user skills override built-ins
    return builtin;
  }

  async function list() {
    return [...all().values()]
      .map(({ body, ...rest }) => rest)
      .sort((a, b) => a.name.localeCompare(b.name));
  }

  async function get(id) {
    const s = all().get(String(id));
    return s || null;
  }

  // Ids of skills that are on by default for new chats.
  async function defaultIds() {
    return [...all().values()].filter((s) => s.default).map((s) => s.id);
  }

  // Saves a user skill. md must carry frontmatter whose id matches the id argument.
  async function save(id, md) {
    if (!ID_RE.test(String(id || ''))) throw new Error('invalid skill id (lowercase letters, digits, dashes)');
    const text = String(md ?? '');
    if (Buffer.byteLength(text, 'utf8') > MAX_BYTES) throw new Error('skill file is too large (40 KB max)');
    const { meta, body } = parseSkillMarkdown(text);
    if (meta.id !== id) throw new Error('frontmatter id must match the skill id');
    if (!body) throw new Error('skill body is empty');
    fs.mkdirSync(userDir, { recursive: true });
    const file = path.join(userDir, `${id}.md`);
    const tmp = `${file}.tmp`;
    fs.writeFileSync(tmp, text.endsWith('\n') ? text : text + '\n', 'utf8');
    fs.renameSync(tmp, file);
    return get(id);
  }

  // Removes a user skill. Built-in skills cannot be removed.
  async function remove(id) {
    if (!ID_RE.test(String(id || ''))) throw new Error('invalid skill id');
    const file = path.join(userDir, `${id}.md`);
    if (!fs.existsSync(file)) {
      if (fs.existsSync(path.join(builtinDir, `${id}.md`))) throw new Error('built-in skills cannot be removed');
      return false;
    }
    fs.unlinkSync(file);
    return true;
  }

  // Concatenated bodies of the given skill ids, for the system prompt.
  async function bodiesFor(ids) {
    const map = all();
    const parts = [];
    for (const id of ids || []) {
      const s = map.get(String(id));
      if (s) parts.push(`### Skill: ${s.name}\n${s.body}`);
    }
    return parts.join('\n\n');
  }

  return { list, get, save, remove, defaultIds, bodiesFor, parseSkillMarkdown, toMarkdown, userDir, builtinDir };
}

module.exports = { createSkills, parseSkillMarkdown, toMarkdown, ID_RE };
