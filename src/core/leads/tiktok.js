'use strict';
const { splitCsvLine, extractEmails } = require('../util');
const { parseCount } = require('./extractors');

const TIKTOK_URL_RE = /(?:https?:\/\/)?(?:www\.|m\.)?tiktok\.com\/@([A-Za-z0-9._]{2,24})/i;
const HANDLE_RE = /^@?([A-Za-z0-9._]{2,24})$/;
const AT_HANDLE_RE = /(?:^|\s)@([A-Za-z0-9._]{2,24})\b/;
const FOLLOWERS_TOKEN_RE = /([\d.,]+\s*[KMBkmb]?)\s*followers?/i;
const NUMERIC_RE = /^[\d.,]+\s*[KMBkmb]?$/;

// Parses one pasted line. Accepts profile URLs, @handles, bare handles, or CSV:
// handle, followers, email, notes. Returns {skip:true}, {error}, or a candidate.
function parseTiktokLine(raw) {
  const line = String(raw ?? '').trim();
  if (!line || line.startsWith('#')) return { skip: true };
  if (/^(handle|username|profile|url)\b\s*(,|$)/i.test(line)) return { skip: true };

  const cols = splitCsvLine(line);
  const first = cols[0] || '';
  const firstUrl = TIKTOK_URL_RE.exec(first);
  const firstHandle = HANDLE_RE.exec(first);

  if (cols.length > 1 && (firstUrl || firstHandle)) {
    const handle = (firstUrl ? firstUrl[1] : firstHandle[1]).toLowerCase();
    let followers = null;
    let contact = '';
    const notes = [];
    for (const c of cols.slice(1)) {
      if (!c) continue;
      if (followers === null && NUMERIC_RE.test(c)) { followers = parseCount(c); continue; }
      const email = extractEmails(c)[0];
      if (email && !contact) { contact = email; continue; }
      notes.push(c);
    }
    return { handle, followers, contact, notes: notes.join(' ') };
  }

  if (cols.length === 1 && firstHandle) return { handle: firstHandle[1].toLowerCase(), followers: null, contact: '', notes: '' };

  const m = TIKTOK_URL_RE.exec(line) || AT_HANDLE_RE.exec(line);
  if (!m) return { error: 'no TikTok handle or profile URL found' };
  const handle = m[1].toLowerCase();
  const fm = FOLLOWERS_TOKEN_RE.exec(line);
  const contact = extractEmails(line)[0] || '';
  let rest = line.replace(m[0], ' ').replace(FOLLOWERS_TOKEN_RE, ' ');
  if (contact) rest = rest.replace(contact, ' ');
  const notes = rest
    .replace(/^[\s\-–—|,:;]+|[\s\-–—|,:;]+$/g, '')
    .replace(/\s+/g, ' ')
    .trim();
  return { handle, followers: fm ? parseCount(fm[1]) : null, contact, notes };
}

function parseTiktokText(text) {
  const candidates = [];
  const errors = [];
  String(text ?? '').split(/\r?\n/).forEach((raw, i) => {
    const r = parseTiktokLine(raw);
    if (r.skip) return;
    if (r.error) { errors.push({ line: i + 1, error: r.error }); return; }
    candidates.push({
      platform: 'tiktok',
      handle: r.handle,
      name: r.handle,
      url: `https://www.tiktok.com/@${r.handle}`,
      followers: r.followers,
      contact: r.contact,
      notes: r.notes
    });
  });
  return { candidates, errors };
}

// Search and hashtag URLs for the user to open by hand. Nothing is fetched or scraped.
function buildSearchUrls(keywords) {
  const out = [];
  const seen = new Set();
  for (const raw of (keywords || []).slice(0, 20)) {
    const kw = String(raw ?? '').trim();
    if (!kw || seen.has(kw.toLowerCase())) continue;
    seen.add(kw.toLowerCase());
    out.push({ keyword: kw, kind: 'search', url: `https://www.tiktok.com/search?q=${encodeURIComponent(kw)}` });
    const tag = kw.toLowerCase().replace(/[^a-z0-9]/g, '');
    if (tag) out.push({ keyword: kw, kind: 'tag', url: `https://www.tiktok.com/tag/${encodeURIComponent(tag)}` });
  }
  return out;
}

function createTiktokLeads({ repo, getSettings }) {
  return {
    parseTiktokText,
    async importFromText(text) {
      const { candidates, errors } = parseTiktokText(text);
      const result = await repo.addLeads(candidates);
      return { added: result.added, skipped: result.skipped, errors };
    },
    async searchUrls(keywords) {
      const kws = keywords && keywords.length ? keywords : (await getSettings()).keywords;
      return buildSearchUrls(kws);
    },
    list: (filter = {}) => repo.listLeads({ ...filter, platform: 'tiktok' }),
    setStatus: repo.setStatus,
    setNotes: repo.setNotes,
    remove: repo.removeLead,
    get: repo.getLead
  };
}

module.exports = { createTiktokLeads, parseTiktokLine, parseTiktokText, buildSearchUrls };
