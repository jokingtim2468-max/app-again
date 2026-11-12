'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { fetchJson, fetchBytes, defaultFetch } = require('../http');
const { truncate } = require('../util');
const { redactText } = require('../logger');

// Bot API sendVideo accepts uploads up to 50 MB.
const TELEGRAM_VIDEO_MAX_BYTES = 50 * 1024 * 1024;

function createTelegram({ getSettings, logger, fetchImpl }) {
  const doFetch = fetchImpl || defaultFetch;

  // Bot API call. The token lives only in the URL, which is never included in errors.
  async function call(method, params = {}, { timeoutMs = 20000, signal } = {}) {
    const s = await getSettings();
    const token = s.telegramBotToken;
    if (!token) throw new Error('Telegram bot token is not set');
    const url = `https://api.telegram.org/bot${token}/${method}`;
    const res = await fetchJson(doFetch, url, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(params)
    }, { timeoutMs, signal });
    if (!res.ok || !res.data || res.data.ok !== true) {
      const desc = (res.data && res.data.description) || `HTTP ${res.status}`;
      throw new Error(`Telegram ${method} failed: ${redactText(String(desc)).slice(0, 200)}`);
    }
    return res.data.result;
  }

  async function sendTo(chatId, text) {
    if (!chatId) return { ok: false, error: 'Telegram chat is not set' };
    try {
      await call('sendMessage', { chat_id: chatId, text: truncate(String(text ?? ''), 4000) });
      return { ok: true };
    } catch (err) {
      logger && logger.warn('telegram send failed', { error: err.message });
      return { ok: false, error: err.message };
    }
  }

  return {
    // Public channel post. Never throws.
    async sendChannel(text) {
      const s = await getSettings();
      return sendTo(s.telegramChannelId, text);
    },
    // Private reply to the owner chat. Never throws.
    async sendOwner(text) {
      const s = await getSettings();
      return sendTo(s.telegramOwnerChatId, text);
    },
    // Uploads an mp4 to the owner chat (sendVideo, 50 MB max). Never throws.
    // Returns {ok, tooLarge?, error?}.
    async sendOwnerVideo(filePath, caption = '') {
      try {
        const s = await getSettings();
        if (!s.telegramBotToken) return { ok: false, error: 'Telegram bot token is not set' };
        if (!s.telegramOwnerChatId) return { ok: false, error: 'Telegram owner chat is not set' };
        const size = (await fs.promises.stat(filePath)).size;
        if (size > TELEGRAM_VIDEO_MAX_BYTES) return { ok: false, tooLarge: true, error: 'file is over 50 MB' };
        const form = new FormData();
        form.append('chat_id', String(s.telegramOwnerChatId));
        form.append('supports_streaming', 'true');
        if (caption) form.append('caption', truncate(String(caption), 1000));
        const bytes = await fs.promises.readFile(filePath);
        form.append('video', new Blob([bytes], { type: 'video/mp4' }), path.basename(filePath));
        const url = `https://api.telegram.org/bot${s.telegramBotToken}/sendVideo`;
        const res = await fetchJson(doFetch, url, { method: 'POST', body: form }, { timeoutMs: 10 * 60 * 1000 });
        if (!res.ok || !res.data || res.data.ok !== true) {
          const desc = (res.data && res.data.description) || `HTTP ${res.status}`;
          return { ok: false, error: redactText(String(desc)).slice(0, 200) };
        }
        return { ok: true };
      } catch (err) {
        logger && logger.warn('telegram video send failed', { error: err.message });
        return { ok: false, error: err.message };
      }
    },
    // Downloads a file sent to the bot (voice notes, audio). Returns a Buffer. The token stays in the URL only.
    async downloadFile(fileId, { maxBytes = 20 * 1024 * 1024 } = {}) {
      const info = await call('getFile', { file_id: String(fileId) });
      if (!info || !info.file_path) throw new Error('Telegram returned no file path');
      if (info.file_size && Number(info.file_size) > maxBytes) throw new Error('file is too large');
      const s = await getSettings();
      const url = `https://api.telegram.org/file/bot${s.telegramBotToken}/${info.file_path}`;
      return fetchBytes(doFetch, url, { maxBytes });
    },
    // Long-poll for updates. Throws on error so the caller can back off; aborts via signal.
    async getUpdates({ offset, timeoutSec = 25, signal } = {}) {
      const result = await call('getUpdates', {
        offset,
        timeout: timeoutSec,
        allowed_updates: ['message']
      }, { timeoutMs: (timeoutSec + 15) * 1000, signal });
      return Array.isArray(result) ? result : [];
    },
    async test() {
      try {
        const me = await call('getMe');
        return { ok: true, username: me && me.username ? String(me.username) : '' };
      } catch (err) {
        return { ok: false, error: err.message };
      }
    }
  };
}

module.exports = { createTelegram };
