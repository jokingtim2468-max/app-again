'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { createCore } = require('../src/core');
const { createStore } = require('../src/core/store');
const { createTriggers } = require('../src/core/announce/triggers');
const { createDiscordBot } = require('../src/core/remote/discordBot');
const { tmpDir, startFakeOllama, sendJson } = require('./helpers');

const quiet = { debug() {}, info() {}, warn() {}, error() {} };

const answerWith = (text) => (body, res) => sendJson(res, { message: { role: 'assistant', content: text } });

function fakeVoice(text) {
  const calls = [];
  return {
    calls,
    async transcribe(buffer, opts) {
      calls.push({ bytes: buffer.length, ...opts });
      return { text, language: 'en', durationSec: 2, ms: 5 };
    },
    async status() { return { ready: true, model: 'test', downloading: false, progress: 100, error: null }; },
    async warmup() { return {}; }
  };
}

test('gateway: text goes to the agent, the reply comes back, one conversation per channel and owner', async () => {
  const fake = await startFakeOllama(answerWith('Hello owner.'));
  const core = createCore({ dataDir: tmpDir('gw-text'), logger: quiet });
  await core.store.updateSettings({ ollamaUrl: fake.url });
  try {
    const replies = [];
    const reply = async (t) => replies.push(t);
    await core.remote.handleMessage({ channel: 'telegram', ownerId: '42', text: 'hi', reply });
    await core.remote.handleMessage({ channel: 'telegram', ownerId: '42', text: 'again', reply });
    await core.remote.handleMessage({ channel: 'discord', ownerId: '42', text: 'from discord', reply });
    assert.deepEqual(replies, ['Hello owner.', 'Hello owner.', 'Hello owner.']);

    const all = await core.conversations.list();
    const tg = all.filter((c) => c.title === 'Remote: Telegram');
    const dc = all.filter((c) => c.title === 'Remote: Discord');
    assert.equal(tg.length, 1, 'one Telegram conversation for this owner');
    assert.equal(dc.length, 1, 'a separate Discord conversation');
    assert.equal(tg[0].messageCount, 4);
    // The remote channel rules are in the system prompt for remote turns only.
    assert.match(fake.requests[0].messages[0].content, /ask exactly one short follow-up question/);
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('gateway: a voice note is transcribed, echoed as "heard", then sent to the agent', async () => {
  const fake = await startFakeOllama(answerWith('Queued for approval.'));
  const voice = fakeVoice('make an announcement about the new partner Shrine');
  const core = createCore({ dataDir: tmpDir('gw-voice'), logger: quiet, voice });
  await core.store.updateSettings({ ollamaUrl: fake.url });
  try {
    const replies = [];
    await core.remote.handleMessage({
      channel: 'discord',
      ownerId: '7',
      audio: { buffer: Buffer.from('OggS-fake'), mime: 'audio/ogg', filename: 'voice-message.ogg' },
      reply: async (t) => replies.push(t)
    });
    assert.equal(replies[0], '🎙️ heard: make an announcement about the new partner Shrine');
    assert.equal(replies[1], 'Queued for approval.');
    assert.equal(voice.calls[0].mime, 'audio/ogg');
    const lastUser = fake.requests[0].messages[fake.requests[0].messages.length - 1];
    assert.equal(lastUser.content, 'make an announcement about the new partner Shrine');
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('gateway: a failed transcription is reported and the agent is not called', async () => {
  const fake = await startFakeOllama(answerWith('should not be called'));
  const voice = {
    async transcribe() { throw new Error('model file is missing'); },
    async status() { return { ready: false }; },
    async warmup() { return {}; }
  };
  const core = createCore({ dataDir: tmpDir('gw-voice-fail'), logger: quiet, voice });
  await core.store.updateSettings({ ollamaUrl: fake.url });
  try {
    const replies = [];
    const out = await core.remote.handleMessage({
      channel: 'telegram', ownerId: '1', audio: { buffer: Buffer.from('x'), mime: 'audio/ogg', filename: 'v.ogg' },
      reply: async (t) => replies.push(t)
    });
    assert.equal(out.handled, false);
    assert.match(replies[0], /Could not transcribe that voice note: model file is missing/);
    assert.equal(fake.requests.length, 0);
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('gateway: messages for one conversation run in order (per-conversation lock)', async () => {
  const fake = await startFakeOllama((body, res) => {
    const last = body.messages[body.messages.length - 1].content;
    setTimeout(() => sendJson(res, { message: { role: 'assistant', content: `re: ${last}` } }), last === 'first' ? 150 : 0);
  });
  const core = createCore({ dataDir: tmpDir('gw-lock'), logger: quiet });
  await core.store.updateSettings({ ollamaUrl: fake.url });
  try {
    const replies = [];
    const reply = async (t) => replies.push(t);
    await Promise.all([
      core.remote.handleMessage({ channel: 'telegram', ownerId: '5', text: 'first', reply }),
      core.remote.handleMessage({ channel: 'telegram', ownerId: '5', text: 'second', reply })
    ]);
    assert.deepEqual(replies, ['re: first', 're: second']);
    assert.deepEqual(fake.requests.map((r) => r.messages[r.messages.length - 1].content), ['first', 'second']);
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('telegram: only the owner chat reaches the gateway; other chats are ignored and logged', async () => {
  const dir = tmpDir('tg-owner');
  const store = createStore({ dataDir: dir, logger: quiet });
  await store.updateSettings({ telegramBotToken: '1234567:abcdefghijklmnopqrstuvwxyz', telegramOwnerChatId: '100' });
  const warnings = [];
  const ownerReplies = [];
  const routed = [];
  const telegram = {
    async sendOwner(t) { ownerReplies.push(t); return { ok: true }; },
    async sendChannel() { return { ok: true }; }
  };
  const triggers = createTriggers({
    store,
    llm: { async chat() { throw new Error('no model in this test'); } },
    getSettings: () => store.getSettings(),
    announce: { discordWebhook: { send: async () => ({ ok: true }) }, telegram, email: {} },
    logger: { ...quiet, warn: (m) => warnings.push(m) },
    onTelegramOwnerMessage: async (msg) => { routed.push(msg); }
  });
  const s = await store.getSettings();
  const now = Math.floor(Date.now() / 1000);
  try {
    await triggers.handleTelegramUpdate({ message: { chat: { id: 999 }, text: 'hello stranger', date: now } }, s);
    await triggers.handleTelegramUpdate({ message: { chat: { id: 999 }, voice: { file_id: 'f' }, date: now } }, s);
    assert.equal(routed.length, 0, 'non-owner text and voice are ignored');
    assert.equal(warnings.length, 2, 'non-owner messages are logged');
    assert.equal(ownerReplies.length, 0, 'nothing is sent back to a non-owner');

    await triggers.handleTelegramUpdate({ message: { chat: { id: 100 }, text: 'how many leads?', date: now } }, s);
    await triggers.handleTelegramUpdate({ message: { chat: { id: 100 }, voice: { file_id: 'v1' }, date: now } }, s);
    assert.equal(routed.length, 2, 'owner text and voice go to the gateway');
    assert.equal(routed[0].text, 'how many leads?');

    // The partner: shortcut still saves a pending announcement and does not reach the gateway.
    await triggers.handleTelegramUpdate({ message: { chat: { id: 100 }, text: 'partner: Shrine - https://discord.gg/shrine', date: now } }, s);
    assert.equal(routed.length, 2);
    assert.equal((await triggers.list({ status: 'pending' })).length, 1);
    assert.match(ownerReplies[0], /pending/);
  } finally {
    await triggers.stop();
  }
});

test('discord: only the owner user is accepted (DM, or a mention in the guild); others are ignored', async () => {
  const settings = { discordBotToken: 'x', discordOwnerUserId: '555', discordGuildId: '900' };
  const routed = [];
  const warnings = [];
  const bot = createDiscordBot({
    getSettings: async () => settings,
    logger: { ...quiet, warn: (m) => warnings.push(m) },
    handler: async (args) => { routed.push(args); return { handled: true }; },
    fetchImpl: async () => ({ ok: true, status: 200, headers: new Map(), arrayBuffer: async () => new Uint8Array([9, 8, 7]).buffer }),
    clientFactory: () => ({ user: { id: 'BOT', username: 'helper' }, on() {}, async login() {}, async destroy() {} })
  });
  await bot.start();
  const sent = [];
  const channel = { send: async (o) => { sent.push(o.content); return { id: 'm1' }; } };
  const dm = (authorId, content, extra = {}) => ({ author: { id: authorId, bot: false }, guild: null, content, channel, attachments: new Map(), flags: 0, ...extra });

  try {
    assert.equal((await bot.handleMessage(dm('999', 'hi there'))).reason, 'non-owner');
    assert.equal((await bot.handleMessage({ author: { id: 'BOT', bot: true }, guild: null, content: 'loop', channel })).reason, 'bot');
    assert.equal(routed.length, 0);
    assert.equal(warnings.length, 1);

    // A non-owner mention in the guild is ignored too.
    const guildMsg = (authorId) => ({
      author: { id: authorId, bot: false }, guild: { id: '900' }, channel, attachments: new Map(), flags: 0,
      content: '<@BOT> status please', mentions: { has: (u) => u && u.id === 'BOT' }
    });
    assert.equal((await bot.handleMessage(guildMsg('999'))).reason, 'non-owner');
    assert.equal(routed.length, 0);

    await bot.handleMessage(dm('555', 'how many leads?'));
    assert.equal(routed.length, 1);
    assert.equal(routed[0].channel, 'discord');
    assert.equal(routed[0].ownerId, '555');
    assert.equal(routed[0].text, 'how many leads?');

    await bot.handleMessage({ ...guildMsg('555') });
    assert.equal(routed[1].text, 'status please', 'the bot mention is stripped');

    // Guild messages without a mention are not commands.
    const quietGuild = { ...guildMsg('555'), content: 'just chatting', mentions: { has: () => false } };
    assert.equal((await bot.handleMessage(quietGuild)).reason, 'no-mention');
    assert.equal(routed.length, 2);

    // Voice message: audio/ogg attachment with the voice-message flag is downloaded and handed over.
    const voice = dm('555', '', {
      flags: 1 << 13,
      attachments: new Map([['a1', { contentType: 'audio/ogg', url: 'https://cdn.example/v.ogg', size: 3, name: 'voice-message.ogg' }]])
    });
    await bot.handleMessage(voice);
    assert.equal(routed[2].audio.mime, 'audio/ogg');
    assert.deepEqual([...routed[2].audio.buffer], [9, 8, 7]);

    // The reply function sends back to the channel.
    await routed[0].reply('Hello owner');
    assert.deepEqual(sent, ['Hello owner']);
  } finally {
    await bot.stop();
  }
});
