'use strict';
const { fetchBytes, defaultFetch } = require('../http');
const { redactText } = require('../logger');

const IS_VOICE_MESSAGE = 1 << 13; // discord.js MessageFlags.IsVoiceMessage
const MAX_VOICE_BYTES = 25 * 1024 * 1024;
// Owner video attachments: up to the Discord attachment limit for bots (25 MB).
const MAX_VIDEO_UPLOAD_BYTES = 25 * 1024 * 1024;
const VIDEO_NAME_RE = /\.(mp4|mov|mkv|webm|m4v)$/i;
const REPLY_CHUNK = 1900;

function chunkText(text, size = REPLY_CHUNK) {
  const s = String(text ?? '');
  if (!s) return ['(empty)'];
  const out = [];
  for (let i = 0; i < s.length; i += size) out.push(s.slice(i, i + size));
  return out;
}

function listAttachments(msg) {
  return msg.attachments
    ? Array.from(typeof msg.attachments.values === 'function' ? msg.attachments.values() : msg.attachments)
    : [];
}

// A voice message is an audio/ogg attachment on a message with the IS_VOICE_MESSAGE flag.
function pickVoiceAttachment(msg) {
  const flags = typeof msg.flags === 'number'
    ? msg.flags
    : (msg.flags && typeof msg.flags.bitfield === 'number' ? msg.flags.bitfield : 0);
  if ((flags & IS_VOICE_MESSAGE) === 0) return null;
  return listAttachments(msg).find((a) => a && String(a.contentType || '').toLowerCase().startsWith('audio/ogg')) || null;
}

// A video attachment (by content type, or by a video file name).
function pickVideoAttachment(msg) {
  return listAttachments(msg).find((a) => a && (
    String(a.contentType || '').toLowerCase().startsWith('video/') || VIDEO_NAME_RE.test(String(a.name || ''))
  )) || null;
}

// Discord bot. Accepts commands only from discordOwnerUserId: in DMs, or with a mention in the guild.
// clientFactory is injected by tests; the real discord.js client is created lazily.
// largeFileNote(platform) -> text for a file that is too big to download (the watch-folder message).
function createDiscordBot({ getSettings, handler, logger, fetchImpl, clientFactory, largeFileNote }) {
  const doFetch = fetchImpl || defaultFetch;
  let client = null;
  let online = false;
  let lastError = '';

  function makeClient() {
    if (clientFactory) return clientFactory();
    const { Client, GatewayIntentBits, Partials } = require('discord.js');
    return new Client({
      intents: [
        GatewayIntentBits.Guilds,
        GatewayIntentBits.GuildMembers,
        GatewayIntentBits.GuildMessages,
        GatewayIntentBits.DirectMessages,
        GatewayIntentBits.MessageContent
      ],
      partials: [Partials.Channel]
    });
  }

  const safeError = (err) => redactText(String(err && err.message ? err.message : err)).slice(0, 300);

  async function start() {
    if (client && online) return status();
    const s = await getSettings();
    if (!s.discordBotToken) throw new Error('Discord bot token is not set');
    const c = makeClient();
    if (typeof c.on === 'function') {
      c.on('messageCreate', (msg) => {
        handleMessage(msg).catch((err) => logger && logger.warn('discord: handling message failed', { error: safeError(err) }));
      });
      c.on('error', (err) => {
        lastError = safeError(err);
        logger && logger.warn('discord: client error', { error: lastError });
      });
    }
    try {
      await c.login(s.discordBotToken);
      client = c;
      online = true;
      lastError = '';
    } catch (err) {
      client = null;
      online = false;
      lastError = safeError(err);
      throw new Error(`Discord login failed: ${lastError}`);
    }
    logger && logger.info('discord: bot online');
    return status();
  }

  async function stop() {
    const c = client;
    client = null;
    online = false;
    if (c && typeof c.destroy === 'function') await c.destroy().catch(() => {});
    return status();
  }

  function status() {
    const user = client && client.user;
    return {
      running: Boolean(client),
      online,
      username: user && user.username ? String(user.username) : '',
      lastError
    };
  }

  function isOnline() {
    return online && Boolean(client);
  }

  async function sendTo(channel, text) {
    try {
      let last = null;
      for (const part of chunkText(text)) {
        last = await channel.send({ content: part, allowedMentions: { parse: [] } });
      }
      return { ok: true, id: last && last.id ? String(last.id) : undefined };
    } catch (err) {
      return { ok: false, error: safeError(err) };
    }
  }

  // Inbound message handler. Public so tests can drive it with fake messages.
  async function handleMessage(msg) {
    if (!msg || !msg.author || msg.author.bot) return { handled: false, reason: 'bot' };
    const s = await getSettings();
    const authorId = String(msg.author.id);
    if (!s.discordOwnerUserId || authorId !== String(s.discordOwnerUserId)) {
      logger && logger.warn('discord: ignored message from a non-owner');
      return { handled: false, reason: 'non-owner' };
    }
    const bot = client && client.user;
    const isDM = !msg.guild;
    if (!isDM) {
      if (s.discordGuildId && String(msg.guild.id) !== String(s.discordGuildId)) {
        return { handled: false, reason: 'other-guild' };
      }
      const mentioned = Boolean(bot && msg.mentions && typeof msg.mentions.has === 'function' && msg.mentions.has(bot));
      if (!mentioned) return { handled: false, reason: 'no-mention' };
    }

    let text = String(msg.content || '');
    if (bot && bot.id) text = text.replace(new RegExp(`<@!?${bot.id}>`, 'g'), '');
    text = text.trim();

    let audio = null;
    const voice = pickVoiceAttachment(msg);
    if (voice) {
      const reply = (t) => sendTo(msg.channel, t);
      if (voice.size && Number(voice.size) > MAX_VOICE_BYTES) {
        await reply('That voice message is too large (25 MB max).');
        return { handled: false, reason: 'too-large' };
      }
      try {
        const buffer = await fetchBytes(doFetch, voice.url, { maxBytes: MAX_VOICE_BYTES });
        audio = { buffer, mime: String(voice.contentType || 'audio/ogg'), filename: voice.name || 'voice-message.ogg' };
      } catch (err) {
        await reply(`Could not download that voice message: ${safeError(err)}`);
        return { handled: false, reason: 'download-failed' };
      }
    }
    let upload = null;
    const video = pickVideoAttachment(msg);
    if (video) {
      const reply = (t) => sendTo(msg.channel, t);
      if (video.size && Number(video.size) > MAX_VIDEO_UPLOAD_BYTES) {
        const note = typeof largeFileNote === 'function'
          ? await largeFileNote('discord')
          : 'That video is over 25 MB. Drop it into the watch folder instead.';
        await reply(note);
        return { handled: false, reason: 'too-large' };
      }
      try {
        const buffer = await fetchBytes(doFetch, video.url, { maxBytes: MAX_VIDEO_UPLOAD_BYTES });
        upload = { buffer, filename: video.name || 'video.mp4', mime: String(video.contentType || 'video/mp4'), kind: 'video' };
      } catch (err) {
        await reply(`Could not download that video: ${safeError(err)}`);
        return { handled: false, reason: 'download-failed' };
      }
    }

    if (!text && !audio && !upload) return { handled: false, reason: 'empty' };

    return handler({
      channel: 'discord',
      ownerId: authorId,
      text,
      audio,
      upload,
      reply: (t) => sendTo(msg.channel, t).then((r) => {
        if (!r.ok) throw new Error(r.error);
      })
    });
  }

  function requireOnline() {
    if (!isOnline()) throw new Error('Discord bot is not online. Start the remote agent in Settings.');
    return client;
  }

  async function sendDM(userId, text) {
    const c = requireOnline();
    const user = await c.users.fetch(String(userId));
    const m = await user.send({ content: String(text), allowedMentions: { parse: [] } });
    return { ok: true, id: m && m.id ? String(m.id) : undefined };
  }

  // Sends one file (plus a short text) to one user by DM. The caller checks the 25 MB limit.
  async function sendFileDM(userId, filePath, text = '') {
    const c = requireOnline();
    const user = await c.users.fetch(String(userId));
    const m = await user.send({
      content: String(text).slice(0, 1900),
      files: [filePath],
      allowedMentions: { parse: [] }
    });
    return { ok: true, id: m && m.id ? String(m.id) : undefined };
  }

  async function sendChannel(channelId, text) {
    const c = requireOnline();
    const channel = await c.channels.fetch(String(channelId));
    if (!channel || typeof channel.send !== 'function') throw new Error('that channel cannot take messages');
    const m = await channel.send({ content: String(text), allowedMentions: { parse: [] } });
    return { ok: true, id: m && m.id ? String(m.id) : undefined };
  }

  // Posts to the announcement channel. Never throws (same contract as the webhook).
  async function postAnnouncement(text) {
    try {
      const s = await getSettings();
      if (!s.discordAnnounceChannelId) return { ok: false, error: 'no Discord announcement channel set' };
      await sendChannel(s.discordAnnounceChannelId, text);
      return { ok: true };
    } catch (err) {
      return { ok: false, error: safeError(err) };
    }
  }

  // Looks up members of the configured guild by name prefix. Returns candidates only.
  async function findMembers(query, { limit = 10 } = {}) {
    const c = requireOnline();
    const s = await getSettings();
    if (!s.discordGuildId) throw new Error('Set the Discord server ID (discordGuildId) in Settings first.');
    const guild = await c.guilds.fetch(String(s.discordGuildId));
    const found = await guild.members.search({ query: String(query), limit });
    const list = typeof found.values === 'function' ? Array.from(found.values()) : Array.from(found);
    return list.slice(0, limit).map((m) => {
      const user = m.user || {};
      return {
        id: String(m.id),
        username: String(user.username || ''),
        displayName: String(m.displayName || user.globalName || user.username || '')
      };
    });
  }

  return {
    start,
    stop,
    status,
    isOnline,
    handleMessage,
    sendDM,
    sendFileDM,
    sendChannel,
    postAnnouncement,
    findMembers
  };
}

module.exports = { createDiscordBot, pickVoiceAttachment, pickVideoAttachment, chunkText, IS_VOICE_MESSAGE, MAX_VIDEO_UPLOAD_BYTES };
