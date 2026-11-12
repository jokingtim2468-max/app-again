'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { uuid, nowIso, truncate, isPlainObject } = require('./util');
const { writeAtomic } = require('./store');

const ID_RE = /^[A-Za-z0-9-]{8,64}$/;

function createConversations({ dataDir, logger }) {
  if (!dataDir) throw new Error('createConversations: dataDir is required');
  const dir = path.join(dataDir, 'conversations');
  const queues = new Map();

  const fileOf = (id) => {
    if (!ID_RE.test(String(id || ''))) throw new Error('invalid conversation id');
    return path.join(dir, `${id}.json`);
  };

  async function readOne(id) {
    const file = fileOf(id);
    let raw;
    try {
      raw = await fs.promises.readFile(file, 'utf8');
    } catch (err) {
      if (err.code === 'ENOENT') return null;
      throw err;
    }
    try {
      const v = JSON.parse(raw);
      return isPlainObject(v) ? normalize(v) : null;
    } catch (err) {
      const aside = `${file}.corrupt-${Date.now()}`;
      await fs.promises.rename(file, aside).catch(() => {});
      logger && logger.error('conversation file corrupt, moved aside', { error: err.message });
      return null;
    }
  }

  function normalize(c) {
    return {
      id: c.id,
      title: typeof c.title === 'string' ? c.title : 'New chat',
      createdAt: c.createdAt || nowIso(),
      updatedAt: c.updatedAt || c.createdAt || nowIso(),
      skills: Array.isArray(c.skills) ? c.skills.map(String) : [],
      messages: Array.isArray(c.messages) ? c.messages : []
    };
  }

  // Serialized read-modify-write per conversation.
  function transact(id, fn) {
    const key = String(id);
    const prev = queues.get(key) || Promise.resolve();
    const run = prev.catch(() => {}).then(async () => {
      const c = await readOne(id);
      if (!c) throw new Error('conversation not found');
      const result = await fn(c);
      c.updatedAt = nowIso();
      await writeAtomic(fileOf(id), JSON.stringify(c, null, 2));
      return result;
    });
    queues.set(key, run.catch(() => {}));
    return run;
  }

  const meta = (c) => ({ id: c.id, title: c.title, createdAt: c.createdAt, updatedAt: c.updatedAt, skills: c.skills, messageCount: c.messages.length });

  async function list() {
    let names = [];
    try { names = await fs.promises.readdir(dir); } catch { return []; }
    const out = [];
    for (const n of names) {
      if (!n.endsWith('.json')) continue;
      const id = n.slice(0, -5);
      if (!ID_RE.test(id)) continue;
      const c = await readOne(id).catch(() => null);
      if (c) out.push(meta(c));
    }
    return out.sort((a, b) => String(b.updatedAt).localeCompare(String(a.updatedAt)));
  }

  async function get(id) {
    const c = await readOne(id);
    return c;
  }

  async function create({ title, skills } = {}) {
    const now = nowIso();
    const c = {
      id: uuid(),
      title: truncate(String(title || 'New chat'), 120),
      createdAt: now,
      updatedAt: now,
      skills: Array.isArray(skills) ? skills.map(String) : [],
      messages: []
    };
    await writeAtomic(fileOf(c.id), JSON.stringify(c, null, 2));
    return c;
  }

  async function rename(id, title) {
    const clean = truncate(String(title ?? '').trim(), 120);
    if (!clean) throw new Error('title cannot be empty');
    return transact(id, (c) => { c.title = clean; return meta(c); });
  }

  async function setSkills(id, skills) {
    const list = Array.isArray(skills) ? skills.map(String) : [];
    return transact(id, (c) => { c.skills = list; return meta(c); });
  }

  // Appends messages: [{role, content, toolCalls?, toolName?}]. ts is added here.
  async function appendMessages(id, messages) {
    const ts = nowIso();
    const stamped = messages.map((m) => ({ ...m, ts: m.ts || ts }));
    return transact(id, (c) => {
      c.messages.push(...stamped);
      return stamped;
    });
  }

  async function remove(id) {
    const file = fileOf(id);
    try {
      await fs.promises.rm(file);
      return true;
    } catch (err) {
      if (err.code === 'ENOENT') return false;
      throw err;
    }
  }

  // Case-insensitive search across titles and message text. Returns metas with a snippet.
  async function search(query) {
    const q = String(query ?? '').trim().toLowerCase();
    if (!q) return [];
    const all = await list();
    const out = [];
    for (const m of all) {
      const c = await readOne(m.id);
      if (!c) continue;
      let snippet = '';
      if (c.title.toLowerCase().includes(q)) snippet = c.title;
      const hit = c.messages.find((msg) => String(msg.content || '').toLowerCase().includes(q));
      if (hit && !snippet) {
        const text = String(hit.content);
        const i = text.toLowerCase().indexOf(q);
        snippet = text.slice(Math.max(0, i - 40), i + q.length + 60);
      }
      if (snippet) out.push({ ...m, snippet });
    }
    return out;
  }

  return { list, get, create, rename, setSkills, appendMessages, remove, search, transact, readOne, dir };
}

module.exports = { createConversations, ID_RE };
