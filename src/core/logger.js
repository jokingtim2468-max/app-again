'use strict';
const fs = require('node:fs');
const path = require('node:path');

const LEVELS = { debug: 10, info: 20, warn: 30, error: 40 };
const KEEP_FILES = 14;
const FILE_RE = /^app-\d{4}-\d{2}-\d{2}\.log$/;
const SECRET_KEY_RE = /pass(word)?|token|secret|api_?key|webhook/i;
const MAX_DEPTH = 5;

function localDay(d = new Date()) {
  const m = String(d.getMonth() + 1).padStart(2, '0');
  const day = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${m}-${day}`;
}

// Removes Telegram bot tokens, Discord webhook URLs and key-like query params from text.
function redactText(input) {
  return String(input)
    .replace(/\b\d{6,12}:[A-Za-z0-9_-]{20,}\b/g, '[redacted-token]')
    // Discord bot tokens: base64 id, timestamp and HMAC parts joined by dots.
    .replace(/\b[A-Za-z0-9_-]{24,30}\.[A-Za-z0-9_-]{6}\.[A-Za-z0-9_-]{27,40}\b/g, '[redacted-token]')
    .replace(/https?:\/\/(?:[\w-]+\.)*(?:discord|discordapp)\.com\/api\/(?:v\d+\/)?webhooks\/\S+/gi, '[redacted-webhook]')
    .replace(/([?&](?:key|api_key|token)=)[^&\s]+/gi, '$1[redacted]');
}

function redactValue(value, depth = 0) {
  if (value === null || value === undefined) return value;
  if (typeof value === 'string') return redactText(value);
  if (typeof value === 'number' || typeof value === 'boolean') return value;
  if (value instanceof Error) return { error: redactText(value.message), name: value.name };
  if (depth >= MAX_DEPTH) return '[truncated]';
  if (Array.isArray(value)) return value.slice(0, 50).map((v) => redactValue(v, depth + 1));
  if (typeof value === 'object') {
    const out = {};
    for (const [k, v] of Object.entries(value)) {
      out[k] = SECRET_KEY_RE.test(k) ? '[redacted]' : redactValue(v, depth + 1);
    }
    return out;
  }
  if (typeof value === 'function') return '[function]';
  return String(value);
}

function listLogFiles(dir) {
  let names;
  try { names = fs.readdirSync(dir); } catch { return []; }
  return names.filter((n) => FILE_RE.test(n)).sort().map((n) => path.join(dir, n));
}

// Keeps the newest KEEP_FILES log files. `exclude` (today's file) is kept outside the count.
function prune(dir, exclude) {
  const others = listLogFiles(dir).filter((f) => f !== exclude);
  const keep = exclude ? KEEP_FILES - 1 : KEEP_FILES;
  for (const f of others.slice(0, Math.max(0, others.length - keep))) {
    try { fs.unlinkSync(f); } catch { /* ignore */ }
  }
}

function readRecent(dir, n) {
  const limit = Math.min(Math.max(Number(n) || 200, 1), 2000);
  const files = listLogFiles(dir);
  const out = [];
  for (let i = files.length - 1; i >= 0 && out.length < limit; i--) {
    let text = '';
    try { text = fs.readFileSync(files[i], 'utf8'); } catch { continue; }
    const lines = text.split('\n');
    for (let j = lines.length - 1; j >= 0 && out.length < limit; j--) {
      if (!lines[j]) continue;
      try { out.push(JSON.parse(lines[j])); } catch { /* skip malformed line */ }
    }
  }
  return out.reverse();
}

function makeLogger(shared, scope) {
  const currentFile = () => {
    const day = localDay();
    if (shared.day !== day) {
      shared.day = day;
      shared.file = path.join(shared.dir, `app-${day}.log`);
      prune(shared.dir, shared.file);
    }
    return shared.file;
  };

  const write = (level, msg, meta) => {
    if (LEVELS[level] < shared.minRank) return;
    const text = redactText(String(msg));
    const entry = { ts: new Date().toISOString(), level, msg: text };
    if (scope) entry.scope = scope;
    if (meta !== undefined) entry.meta = redactValue(meta);
    let line;
    try { line = JSON.stringify(entry); } catch { line = JSON.stringify({ ts: entry.ts, level, msg: text, meta: '[unserializable]' }); }
    try {
      fs.appendFileSync(currentFile(), line + '\n', 'utf8');
    } catch (err) {
      process.stderr.write(`logger: write failed (${err.code || 'error'})\n`);
    }
    if (shared.echo) {
      const label = `[${entry.ts}] ${level.toUpperCase()}${scope ? ' ' + scope : ''}`;
      (console[level] || console.log)(`${label} ${text}`);
    }
  };

  return {
    debug: (msg, meta) => write('debug', msg, meta),
    info: (msg, meta) => write('info', msg, meta),
    warn: (msg, meta) => write('warn', msg, meta),
    error: (msg, meta) => write('error', msg, meta),
    child: (sub) => makeLogger(shared, scope ? `${scope}.${sub}` : sub),
    getRecent: (n = 200) => readRecent(shared.dir, n),
    get dir() { return shared.dir; }
  };
}

// Daily log files in <dataDir>/logs/app-YYYY-MM-DD.log, JSON lines, newest 14 kept.
function createLogger({ dataDir, level = process.env.MM_LOG_LEVEL || 'info', console: echo = true } = {}) {
  if (!dataDir) throw new Error('createLogger: dataDir is required');
  const dir = path.join(dataDir, 'logs');
  fs.mkdirSync(dir, { recursive: true });
  prune(dir, null);
  return makeLogger({ dir, echo, minRank: LEVELS[level] ?? LEVELS.info, day: null, file: null }, '');
}

module.exports = { createLogger, redactText, redactValue, LEVELS, KEEP_FILES };
