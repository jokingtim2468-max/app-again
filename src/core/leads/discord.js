'use strict';
const { extractEmails } = require('../util');
const { parseCount } = require('./extractors');

const INVITE_RE = /(?:https?:\/\/)?(?:www\.)?(?:discord\.gg|discord(?:app)?\.com\/invite)\/([A-Za-z0-9-]{2,32})/i;
const MEMBERS_RE = /([\d.,]+\s*[KMBkmb]?)\s*(?:members?|users?)\b/i;

// One pasted line: "Server name | https://discord.gg/code | 1.2K members | notes".
// Name is the text before the link, notes the text after it.
function parseDiscordLine(raw) {
  const line = String(raw ?? '').trim();
  if (!line || line.startsWith('#')) return { skip: true };
  const m = INVITE_RE.exec(line);
  if (!m) return { error: 'no discord.gg invite link found' };
  const code = m[1];
  const before = line.slice(0, m.index);
  const after = line.slice(m.index + m[0].length);
  const mm = MEMBERS_RE.exec(line);
  const clean = (s) => s
    .replace(MEMBERS_RE, ' ')
    .replace(/^[\s\-–—|:,;]+|[\s\-–—|:,;]+$/g, '')
    .replace(/\s+/g, ' ')
    .trim();
  return {
    handle: code,
    name: clean(before) || `Discord ${code}`,
    url: `https://discord.gg/${code}`,
    followers: mm ? parseCount(mm[1]) : null,
    contact: extractEmails(line)[0] || '',
    notes: clean(after)
  };
}

function parseDiscordText(text) {
  const candidates = [];
  const errors = [];
  String(text ?? '').split(/\r?\n/).forEach((raw, i) => {
    const r = parseDiscordLine(raw);
    if (r.skip) return;
    if (r.error) { errors.push({ line: i + 1, error: r.error }); return; }
    candidates.push({ platform: 'discord', handle: r.handle, name: r.name, url: r.url, followers: r.followers, contact: r.contact, notes: r.notes });
  });
  return { candidates, errors };
}

function createDiscordLeads({ repo }) {
  return {
    parseDiscordText,
    async importFromText(text) {
      const { candidates, errors } = parseDiscordText(text);
      const result = await repo.addLeads(candidates);
      return { added: result.added, skipped: result.skipped, errors };
    },
    list: (filter = {}) => repo.listLeads({ ...filter, platform: 'discord' }),
    setStatus: repo.setStatus,
    setNotes: repo.setNotes,
    remove: repo.removeLead,
    get: repo.getLead
  };
}

module.exports = { createDiscordLeads, parseDiscordLine, parseDiscordText };
