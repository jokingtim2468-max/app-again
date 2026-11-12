'use strict';
const fs = require('node:fs');
const path = require('node:path');
const crypto = require('node:crypto');
const { uuid, nowIso, isPlainObject, normalizeHandle } = require('./util');

const ENTITY_COLLECTIONS = ['leads', 'drafts', 'announcements', 'conversations'];
const ALL_COLLECTIONS = ['settings', ...ENTITY_COLLECTIONS];

const STRING_SETTINGS = [
  'gameName', 'gamePitch', 'ollamaUrl', 'ollamaModel', 'youtubeApiKey', 'discordWebhookUrl',
  'telegramBotToken', 'telegramOwnerChatId', 'telegramChannelId', 'allowedEmailSender',
  'discordBotToken', 'discordOwnerUserId', 'discordAnnounceChannelId', 'discordGuildId',
  'whisperModel', 'whisperLanguage', 'blenderPath', 'mapPath', 'musicDir', 'editorWatchDir'
];
const EDITOR_PLATFORM_RE = /^[a-z][a-z0-9_]{1,31}$/;
const PATH_SETTING_MAX = 1000;
const VIDEO_FORMATS = ['9:16', '16:9', 'both'];
// Same rule as job.schema.json (characters[].id), so a saved id is always valid for Blender.
const CHARACTER_ID_RE = /^[a-z][a-z0-9_]{0,31}$/;
const MAX_CHARACTER_MODELS = 8;

function defaultSettings() {
  return {
    gameName: 'Monkee Mystery',
    gamePitch: '',
    ollamaUrl: 'http://127.0.0.1:11434',
    ollamaModel: 'qwen3:4b',
    youtubeApiKey: '',
    discordWebhookUrl: '',
    telegramBotToken: '',
    telegramOwnerChatId: '',
    telegramChannelId: '',
    smtp: { host: '', port: 587, user: '', pass: '', from: '' },
    imap: { host: '', port: 993, user: '', pass: '' },
    allowedEmailSender: '',
    autoPostAnnouncements: false,
    discordBotToken: '',
    discordOwnerUserId: '',
    discordAnnounceChannelId: '',
    discordGuildId: '',
    remoteAgentEnabled: false,
    whisperModel: 'onnx-community/whisper-base',
    whisperLanguage: 'auto',
    blenderPath: '',
    mapPath: '',
    characterModels: [],
    defaultVideoFormat: '9:16',
    // Editor (raw gameplay recordings). musicDir: your own or royalty-free tracks only.
    musicDir: '',
    editorDefaultPlatform: 'tiktok',
    editorWatchDir: '',
    editorAutoRender: false,
    keywords: ['roblox horror', 'mystery game', 'indie game', 'monkey game']
  };
}

// [{id, path}]: the monkey models the video planner can cast. At most 20, ids unique.
function sanitizeCharacterModels(list) {
  if (!Array.isArray(list)) throw new Error('characterModels must be an array');
  if (list.length > MAX_CHARACTER_MODELS) throw new Error(`at most ${MAX_CHARACTER_MODELS} character models`);
  const seen = new Set();
  return list.map((c) => {
    if (!isPlainObject(c)) throw new Error('each character model needs an id and a path');
    const id = String(c.id ?? '').trim();
    const file = String(c.path ?? '').trim();
    if (!CHARACTER_ID_RE.test(id)) throw new Error(`invalid character id: ${id || '(empty)'} (lowercase letters, digits and _, starting with a letter)`);
    if (!file || file.length > 1000) throw new Error(`character ${id} needs a model file`);
    if (seen.has(id)) throw new Error(`duplicate character id: ${id}`);
    seen.add(id);
    return { id, path: file };
  });
}

function normalizeKeywords(list) {
  if (!Array.isArray(list)) throw new Error('keywords must be an array of strings');
  const out = [];
  for (const k of list) {
    const t = String(k ?? '').trim().slice(0, 80);
    if (t && !out.some((x) => x.toLowerCase() === t.toLowerCase())) out.push(t);
    if (out.length >= 50) break;
  }
  return out;
}

// Only the keys present in the patch are returned, so partial updates keep the other fields.
function sanitizeMail(obj, fields) {
  if (!isPlainObject(obj)) throw new Error('mail settings must be an object');
  const out = {};
  for (const f of fields) if (f in obj) out[f] = String(obj[f] ?? '').trim();
  if ('port' in obj) {
    const port = Number(obj.port);
    if (!Number.isInteger(port) || port < 1 || port > 65535) throw new Error('invalid port');
    out.port = port;
  }
  return out;
}

// Only whitelisted keys survive; unknown keys are dropped.
function sanitizeSettingsPatch(patch) {
  if (!isPlainObject(patch)) throw new Error('settings patch must be an object');
  const out = {};
  for (const key of STRING_SETTINGS) if (key in patch) out[key] = String(patch[key] ?? '').trim();
  if ('autoPostAnnouncements' in patch) {
    out.autoPostAnnouncements = patch.autoPostAnnouncements === true || patch.autoPostAnnouncements === 'true';
  }
  if ('remoteAgentEnabled' in patch) {
    out.remoteAgentEnabled = patch.remoteAgentEnabled === true || patch.remoteAgentEnabled === 'true';
  }
  if ('defaultVideoFormat' in patch) {
    const v = String(patch.defaultVideoFormat ?? '').trim();
    if (!VIDEO_FORMATS.includes(v)) throw new Error('defaultVideoFormat must be 9:16, 16:9 or both');
    out.defaultVideoFormat = v;
  }
  for (const key of ['musicDir', 'editorWatchDir']) {
    if (key in out && out[key].length > PATH_SETTING_MAX) throw new Error(`${key} is too long`);
  }
  if ('editorAutoRender' in patch) {
    out.editorAutoRender = patch.editorAutoRender === true || patch.editorAutoRender === 'true';
  }
  if ('editorDefaultPlatform' in patch) {
    const v = String(patch.editorDefaultPlatform ?? '').trim().toLowerCase();
    if (v && !EDITOR_PLATFORM_RE.test(v)) throw new Error('editorDefaultPlatform must be a short platform name, such as tiktok');
    out.editorDefaultPlatform = v || 'tiktok';
  }
  if ('characterModels' in patch) out.characterModels = sanitizeCharacterModels(patch.characterModels);
  if ('keywords' in patch) out.keywords = normalizeKeywords(patch.keywords);
  if ('smtp' in patch) out.smtp = sanitizeMail(patch.smtp, ['host', 'user', 'pass', 'from']);
  if ('imap' in patch) out.imap = sanitizeMail(patch.imap, ['host', 'user', 'pass']);
  return out;
}

function mergeSettings(stored) {
  const d = defaultSettings();
  const s = isPlainObject(stored) ? stored : {};
  const out = d;
  for (const key of Object.keys(d)) {
    if (key === 'smtp' || key === 'imap') continue;
    if (key in s) out[key] = s[key];
  }
  out.smtp = { ...d.smtp, ...(isPlainObject(s.smtp) ? s.smtp : {}) };
  out.imap = { ...d.imap, ...(isPlainObject(s.imap) ? s.imap : {}) };
  if (!Array.isArray(out.keywords)) out.keywords = defaultSettings().keywords;
  return out;
}

async function writeAtomic(file, text) {
  await fs.promises.mkdir(path.dirname(file), { recursive: true });
  const tmp = `${file}.${process.pid}.${crypto.randomBytes(4).toString('hex')}.tmp`;
  try {
    const fh = await fs.promises.open(tmp, 'w');
    try {
      await fh.writeFile(text, 'utf8');
      await fh.sync();
    } finally {
      await fh.close();
    }
    // Windows can briefly lock the target (antivirus/indexer); retry the rename a few times.
    for (let attempt = 0; ; attempt++) {
      try {
        await fs.promises.rename(tmp, file);
        break;
      } catch (err) {
        if (attempt >= 4 || !['EPERM', 'EACCES', 'EBUSY'].includes(err.code)) throw err;
        await new Promise((r) => setTimeout(r, 50 * (attempt + 1)));
      }
    }
  } catch (err) {
    await fs.promises.rm(tmp, { force: true }).catch(() => {});
    throw err;
  }
}

function createStore({ dataDir, logger }) {
  if (!dataDir) throw new Error('createStore: dataDir is required');
  const dir = path.join(dataDir, 'data');
  const fileOf = (name) => path.join(dir, `${name}.json`);
  const emptyValue = (name) => (name === 'settings' ? {} : []);
  const queues = new Map();

  const assertCollection = (name) => {
    if (!ALL_COLLECTIONS.includes(name)) throw new Error(`unknown collection: ${name}`);
  };
  const assertEntity = (name) => {
    if (!ENTITY_COLLECTIONS.includes(name)) throw new Error(`unknown collection: ${name}`);
  };

  async function read(name) {
    const file = fileOf(name);
    let raw;
    try {
      raw = await fs.promises.readFile(file, 'utf8');
    } catch (err) {
      if (err.code === 'ENOENT') return emptyValue(name);
      throw err;
    }
    try {
      const value = JSON.parse(raw);
      const valid = name === 'settings' ? isPlainObject(value) : Array.isArray(value);
      if (!valid) throw new Error('unexpected JSON shape');
      return value;
    } catch (err) {
      const aside = `${file}.corrupt-${Date.now()}`;
      await fs.promises.rename(file, aside).catch(() => {});
      logger && logger.error('store: corrupt file moved aside', { collection: name, error: err.message });
      return emptyValue(name);
    }
  }

  // Serialized read-modify-write per collection. fn may mutate the value and returns any result.
  async function transact(name, fn) {
    assertCollection(name);
    const prev = queues.get(name) || Promise.resolve();
    const run = prev.catch(() => {}).then(async () => {
      const value = await read(name);
      const result = await fn(value);
      await writeAtomic(fileOf(name), JSON.stringify(value, null, 2));
      return result;
    });
    queues.set(name, run.catch(() => {}));
    return run;
  }

  async function getSettings() {
    return mergeSettings(await read('settings'));
  }

  async function updateSettings(patch) {
    const clean = sanitizeSettingsPatch(patch);
    return transact('settings', (raw) => {
      const next = { ...raw, ...clean };
      if (clean.smtp) next.smtp = { ...(raw.smtp || {}), ...clean.smtp };
      if (clean.imap) next.imap = { ...(raw.imap || {}), ...clean.imap };
      for (const key of Object.keys(raw)) delete raw[key];
      Object.assign(raw, next);
      return mergeSettings(raw);
    });
  }

  async function list(collection) {
    assertEntity(collection);
    return read(collection);
  }

  async function get(collection, id) {
    assertEntity(collection);
    const items = await read(collection);
    return items.find((x) => x.id === id) || null;
  }

  async function upsert(collection, item) {
    assertEntity(collection);
    if (!isPlainObject(item)) throw new Error('item must be an object');
    return transact(collection, (items) => {
      const now = nowIso();
      const id = item.id || uuid();
      const idx = items.findIndex((x) => x.id === id);
      const existing = idx >= 0 ? items[idx] : null;
      const saved = {
        ...(existing || {}),
        ...item,
        id,
        createdAt: item.createdAt || (existing && existing.createdAt) || now,
        updatedAt: now
      };
      if (idx >= 0) items[idx] = saved;
      else items.push(saved);
      return saved;
    });
  }

  async function patch(collection, id, fields) {
    assertEntity(collection);
    if (!isPlainObject(fields)) throw new Error('fields must be an object');
    return transact(collection, (items) => {
      const idx = items.findIndex((x) => x.id === id);
      if (idx < 0) throw new Error(`${collection} item not found`);
      const { id: _ignored, ...rest } = fields;
      items[idx] = { ...items[idx], ...rest, id, updatedAt: nowIso() };
      return items[idx];
    });
  }

  async function remove(collection, id) {
    assertEntity(collection);
    return transact(collection, (items) => {
      const idx = items.findIndex((x) => x.id === id);
      if (idx < 0) return false;
      items.splice(idx, 1);
      return true;
    });
  }

  return {
    getSettings,
    updateSettings,
    list,
    get,
    upsert,
    patch,
    remove,
    transact,
    dataDir: dir
  };
}

module.exports = { createStore, defaultSettings, sanitizeSettingsPatch, mergeSettings, writeAtomic, normalizeHandle };
