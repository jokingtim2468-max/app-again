'use strict';
const { uuid, nowIso, normalizeHandle, extractEmails, oneLine, truncate } = require('../util');
const { scoreLead } = require('../scoring');
const { parseCount } = require('./extractors');

const PLATFORMS = ['youtube', 'tiktok', 'discord'];
const LEAD_STATUSES = ['new', 'contacted', 'replied', 'skipped'];

function safeUrl(u) {
  try {
    const url = new URL(String(u));
    return url.protocol === 'https:' || url.protocol === 'http:' ? url.href : '';
  } catch {
    return '';
  }
}

function platformFromUrl(u) {
  const host = (() => { try { return new URL(u).hostname.toLowerCase(); } catch { return ''; } })();
  if (/(^|\.)tiktok\.com$/.test(host)) return 'tiktok';
  if (/(^|\.)youtube\.com$|(^|\.)youtu\.be$/.test(host)) return 'youtube';
  if (/(^|\.)discord\.(gg|com)$|(^|\.)discordapp\.com$|(^|\.)disboard\.org$|(^|\.)top\.gg$/.test(host)) return 'discord';
  return null;
}

// Turns a candidate from any source (capture, import, API) into the lead shape.
// Returns null when the candidate has no usable identity.
function normalizeCandidate(raw) {
  if (!raw || typeof raw !== 'object') return null;
  const url = safeUrl(raw.url);
  let platform = String(raw.platform || '').toLowerCase();
  if (!PLATFORMS.includes(platform)) platform = platformFromUrl(url) || '';
  if (!PLATFORMS.includes(platform)) return null;

  let handle = String(raw.handle || '').trim();
  if (!handle && url) {
    const u = new URL(url);
    const parts = u.pathname.split('/').filter(Boolean);
    if (platform === 'discord') {
      handle = (u.hostname.includes('discord.gg') ? parts[0] : parts[parts.length - 1]) || '';
    } else {
      const at = parts.find((p) => p.startsWith('@'));
      handle = at || parts[parts.length - 1] || '';
    }
  }
  if (platform === 'tiktok' || platform === 'youtube') handle = normalizeHandle(handle);
  handle = handle.replace(/[^\w.@-]/g, '').slice(0, 80);
  if (!handle) return null;

  const notes = oneLine(Array.isArray(raw.notes) ? raw.notes.join(', ') : raw.notes || '', 500);
  const contact = extractEmails(`${raw.contact || ''} ${notes}`)[0] || '';
  let followers = null;
  if (typeof raw.followers === 'number') followers = Number.isFinite(raw.followers) ? Math.round(raw.followers) : null;
  else if (typeof raw.followers === 'string') followers = parseCount(raw.followers);

  let finalUrl = url;
  if (!finalUrl) {
    if (platform === 'tiktok') finalUrl = `https://www.tiktok.com/@${handle}`;
    else if (platform === 'youtube') finalUrl = `https://www.youtube.com/@${handle}`;
    else finalUrl = `https://discord.gg/${handle}`;
  }

  return {
    platform,
    handle,
    name: oneLine(raw.name || handle, 120) || handle,
    url: finalUrl,
    followers,
    contact,
    notes
  };
}

function createLeadRepo({ store, getSettings }) {
  const keyOf = (platform, handle) => `${platform}:${normalizeHandle(handle)}`;

  // Adds candidates (each with platform). Dedupes by platform+handle and by platform+url,
  // both against stored leads and within the batch. Scores and saves new leads.
  async function addLeads(candidates) {
    const settings = await getSettings();
    const normalized = [];
    let invalid = 0;
    for (const c of candidates || []) {
      const n = normalizeCandidate(c);
      if (n) normalized.push(n); else invalid++;
    }
    return store.transact('leads', (items) => {
      const seenHandles = new Set(items.map((l) => keyOf(l.platform, l.handle)));
      const seenUrls = new Set(items.map((l) => `${l.platform}:${String(l.url || '').toLowerCase()}`));
      const added = [];
      let skipped = invalid;
      for (const c of normalized) {
        const hk = keyOf(c.platform, c.handle);
        const uk = `${c.platform}:${c.url.toLowerCase()}`;
        if (seenHandles.has(hk) || seenUrls.has(uk)) { skipped++; continue; }
        seenHandles.add(hk);
        seenUrls.add(uk);
        const lead = {
          id: uuid(),
          ...c,
          score: 0,
          status: 'new',
          createdAt: nowIso()
        };
        const r = scoreLead(lead, settings);
        lead.score = r.score;
        lead.explanation = r.explanation;
        items.push(lead);
        added.push(lead);
      }
      return { added, skipped };
    });
  }

  async function listLeads({ platform, status, minScore } = {}) {
    const all = await store.list('leads');
    return all
      .filter((l) => (!platform || l.platform === platform))
      .filter((l) => (!status || l.status === status))
      .filter((l) => (minScore === undefined || minScore === null || l.score >= Number(minScore)))
      .sort((a, b) => (b.score - a.score) || String(b.createdAt).localeCompare(String(a.createdAt)));
  }

  async function setStatus(id, status) {
    if (!LEAD_STATUSES.includes(status)) throw new Error(`invalid lead status: ${status}`);
    return store.patch('leads', id, { status });
  }

  async function setNotes(id, notes) {
    return store.patch('leads', id, { notes: truncate(String(notes ?? ''), 2000) });
  }

  async function removeLead(id) {
    return store.remove('leads', id);
  }

  return { addLeads, listLeads, setStatus, setNotes, removeLead, getLead: (id) => store.get('leads', id) };
}

module.exports = { createLeadRepo, normalizeCandidate, PLATFORMS, LEAD_STATUSES, platformFromUrl, safeUrl };
