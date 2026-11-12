'use strict';
const { fetchJson, defaultFetch } = require('../http');
const { extractEmails, oneLine } = require('../util');

const YT_BASE = 'https://www.googleapis.com/youtube/v3';

// Filters channel resources to the subscriber range and maps them to lead candidates.
// Hidden subscriber counts are skipped. Emails come from the channel description.
function parseChannels(items, { minSubscribers = 1000, maxSubscribers = 200000 } = {}) {
  const out = [];
  for (const item of items || []) {
    const stats = item.statistics || {};
    if (stats.hiddenSubscriberCount) continue;
    const subs = Number(stats.subscriberCount);
    if (!Number.isFinite(subs) || subs < minSubscribers || subs > maxSubscribers) continue;
    const snippet = item.snippet || {};
    const id = item.id;
    const customUrl = String(snippet.customUrl || '');
    const handle = customUrl ? customUrl.replace(/^@/, '') : id;
    const desc = String(snippet.description || '');
    out.push({
      platform: 'youtube',
      handle,
      name: snippet.title || handle,
      url: customUrl ? `https://www.youtube.com/@${handle}` : `https://www.youtube.com/channel/${id}`,
      followers: subs,
      contact: extractEmails(desc)[0] || '',
      notes: oneLine(desc, 200)
    });
  }
  return out;
}

// Optional fallback: YouTube Data API v3 search. Needs youtubeApiKey in settings.
function createYoutubeLeads({ repo, getSettings, logger, fetchImpl }) {
  const doFetch = fetchImpl || defaultFetch;

  async function ytGet(apiKey, resource, params) {
    const url = new URL(`${YT_BASE}/${resource}`);
    for (const [k, v] of Object.entries(params)) url.searchParams.set(k, String(v));
    url.searchParams.set('key', apiKey);
    let res;
    try {
      res = await fetchJson(doFetch, url.toString(), {}, { timeoutMs: 20000 });
    } catch (err) {
      throw new Error(`YouTube request failed (${err.code || 'network'})`);
    }
    if (!res.ok) {
      const reason = res.data && res.data.error && res.data.error.message;
      throw new Error(`YouTube API ${res.status}: ${oneLine(reason || 'request rejected', 200)}`);
    }
    return res.data || {};
  }

  async function search({ keywords, minSubscribers = 1000, maxSubscribers = 200000, maxResultsPerKeyword = 25 } = {}) {
    const s = await getSettings();
    if (!s.youtubeApiKey) throw new Error('YouTube API key is not set (Settings). Use the built-in browser instead.');
    const kws = (keywords && keywords.length ? keywords : s.keywords).slice(0, 5);
    const ids = new Set();
    for (const kw of kws) {
      const data = await ytGet(s.youtubeApiKey, 'search', {
        part: 'snippet', type: 'channel', q: kw, maxResults: Math.min(50, maxResultsPerKeyword)
      });
      for (const item of data.items || []) {
        const id = (item.id && item.id.channelId) || (item.snippet && item.snippet.channelId);
        if (id) ids.add(id);
      }
    }
    const idList = [...ids].slice(0, 150);
    const items = [];
    for (let i = 0; i < idList.length; i += 50) {
      const data = await ytGet(s.youtubeApiKey, 'channels', {
        part: 'snippet,statistics', id: idList.slice(i, i + 50).join(',')
      });
      items.push(...(data.items || []));
    }
    const candidates = parseChannels(items, { minSubscribers, maxSubscribers });
    const result = await repo.addLeads(candidates);
    logger && logger.info('youtube search finished', { keywords: kws.length, scanned: idList.length, inRange: candidates.length, added: result.added.length });
    return { added: result.added, skipped: result.skipped, scanned: idList.length };
  }

  return {
    search,
    list: (filter = {}) => repo.listLeads({ ...filter, platform: 'youtube' }),
    setStatus: repo.setStatus,
    setNotes: repo.setNotes,
    remove: repo.removeLead,
    get: repo.getLead
  };
}

module.exports = { createYoutubeLeads, parseChannels };
