'use strict';
const { fetchJson, defaultFetch } = require('../http');
const { truncate } = require('../util');

const WEBHOOK_RE = /^https:\/\/(?:(?:canary|ptb)\.)?discord(?:app)?\.com\/api\/(?:v\d+\/)?webhooks\/\d+\/[\w-]+/i;

function isValidWebhookUrl(url) {
  return WEBHOOK_RE.test(String(url || ''));
}

function createDiscordWebhook({ getSettings, logger, fetchImpl }) {
  const doFetch = fetchImpl || defaultFetch;

  // Never throws; returns {ok, status?, error?}. The URL is never logged.
  async function send(content) {
    const s = await getSettings();
    const url = s.discordWebhookUrl;
    if (!url) return { ok: false, error: 'Discord webhook URL is not set' };
    if (!isValidWebhookUrl(url)) return { ok: false, error: 'Discord webhook URL looks invalid' };
    try {
      const res = await fetchJson(doFetch, url, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        // parse: [] stops the webhook from pinging @everyone/@here.
        body: JSON.stringify({ content: truncate(String(content ?? ''), 2000), allowed_mentions: { parse: [] } })
      }, { timeoutMs: 15000 });
      if (!res.ok) {
        logger && logger.warn('discord webhook rejected', { status: res.status });
        return { ok: false, status: res.status, error: `Discord returned HTTP ${res.status}` };
      }
      return { ok: true, status: res.status };
    } catch (err) {
      logger && logger.warn('discord webhook failed', { error: err.message });
      return { ok: false, error: err.message };
    }
  }

  return {
    send,
    async test() {
      return send('Marketing Master is connected to this channel.');
    }
  };
}

module.exports = { createDiscordWebhook, isValidWebhookUrl };
