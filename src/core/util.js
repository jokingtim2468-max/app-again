'use strict';
const crypto = require('node:crypto');

const uuid = () => crypto.randomUUID();
const nowIso = () => new Date().toISOString();
const isPlainObject = (v) => v !== null && typeof v === 'object' && !Array.isArray(v);
const clamp = (n, lo, hi) => Math.min(hi, Math.max(lo, n));
const oneLine = (s, max = 200) => String(s ?? '').replace(/\s+/g, ' ').trim().slice(0, max);
const truncate = (s, max) => {
  const t = String(s ?? '');
  return t.length > max ? t.slice(0, Math.max(0, max - 1)) + '…' : t;
};

const EMAIL_RE = /[A-Za-z0-9._%+-]+@[A-Za-z0-9-]+(?:\.[A-Za-z0-9-]+)*\.[A-Za-z]{2,}/g;
function extractEmails(text) {
  return [...new Set((String(text ?? '').match(EMAIL_RE) || []).map((e) => e.toLowerCase()))];
}

// Minimal CSV line splitter with double-quote support.
function splitCsvLine(line) {
  const out = [];
  let cur = '';
  let quoted = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (quoted) {
      if (ch === '"') {
        if (line[i + 1] === '"') { cur += '"'; i++; } else quoted = false;
      } else cur += ch;
    } else if (ch === '"') quoted = true;
    else if (ch === ',') { out.push(cur.trim()); cur = ''; } else cur += ch;
  }
  out.push(cur.trim());
  return out;
}

function normalizeHandle(h) {
  return String(h ?? '').trim().replace(/^@+/, '').toLowerCase();
}

module.exports = { uuid, nowIso, isPlainObject, clamp, oneLine, truncate, extractEmails, splitCsvLine, normalizeHandle };
