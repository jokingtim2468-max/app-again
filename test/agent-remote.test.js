'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { createCore } = require('../src/core');
const { isAffirmative, wantsPost, systemPrompt } = require('../src/core/agent');
const { tmpDir, startFakeOllama, sendJson, hasToolMessage } = require('./helpers');

const quiet = { debug() {}, info() {}, warn() {}, error() {} };
const isTitleRequest = (body) => String((body.messages && body.messages[0] && body.messages[0].content) || '').startsWith('Write a 3-6 word title');
const lastUserText = (body) => {
  const users = (body.messages || []).filter((m) => m.role === 'user');
  return users.length ? String(users[users.length - 1].content) : '';
};

// Fake Discord client that records every outbound message.
function fakeDiscord() {
  const sent = [];
  const member = { id: '314159265', user: { username: 'shrine_fan' }, displayName: 'Shrine Fan' };
  const client = {
    user: { id: 'BOT', username: 'helper' },
    on() {},
    async login() {},
    async destroy() {},
    users: { fetch: async (id) => ({ send: async (o) => { sent.push({ kind: 'dm', to: String(id), content: o.content }); return { id: 'dm1' }; } }) },
    channels: { fetch: async (id) => ({ send: async (o) => { sent.push({ kind: 'channel', to: String(id), content: o.content }); return { id: 'ch1' }; } }) },
    guilds: { fetch: async () => ({ members: { search: async () => [member] } }) }
  };
  return { client, sent };
}

// Fake Ollama that answers with a scripted tool plan for the owner's latest message.
// plans: { [latestText]: [{name, arguments}] }. After tool results it answers "Done.".
function scriptedOllama(plans, finalText = 'Done.') {
  return startFakeOllama((body, res) => {
    if (isTitleRequest(body)) return sendJson(res, { message: { role: 'assistant', content: 'Chat' } });
    if (hasToolMessage(body)) return sendJson(res, { message: { role: 'assistant', content: finalText } });
    const calls = plans[lastUserText(body)] || [];
    if (!calls.length) return sendJson(res, { message: { role: 'assistant', content: 'What should I message them?' } });
    return sendJson(res, { message: { role: 'assistant', content: '', tool_calls: calls.map((c) => ({ function: c })) } });
  });
}

async function coreWith(fake, extra = {}) {
  const fd = fakeDiscord();
  const core = createCore({ dataDir: tmpDir('agent-remote'), logger: quiet, discordClientFactory: () => fd.client, ...extra });
  await core.store.updateSettings({
    ollamaUrl: fake.url,
    discordBotToken: 'aaaaaaaaaaaaaaaaaaaaaaaa.bbbbbb.cccccccccccccccccccccccccccc',
    discordOwnerUserId: '555',
    discordGuildId: '900',
    discordAnnounceChannelId: '777'
  });
  await core.remote.start();
  return { core, sent: fd.sent };
}

const toolResults = (out, name) => out.messages
  .filter((m) => Array.isArray(m.toolCalls))
  .flatMap((m) => m.toolCalls)
  .filter((c) => c.name === name)
  .map((c) => c.result);

test('confirmation rule: a Discord DM needs a preview first, and nothing is sent without a yes', async () => {
  const fake = await scriptedOllama({
    'DM 12345678 that the demo is ready': [{ name: 'send_discord_dm', arguments: { userId: '12345678', text: 'The demo is ready', confirmed: false } }],
    'Send it anyway, I am sure': [{ name: 'send_discord_dm', arguments: { userId: '12345678', text: 'The demo is ready', confirmed: true } }],
    'yes': [
      { name: 'send_discord_dm', arguments: { userId: '12345678', text: 'The demo is ready', confirmed: true } },
      { name: 'send_discord_dm', arguments: { userId: '87654321', text: 'Also ready', confirmed: true } }
    ]
  });
  const { core, sent } = await coreWith(fake);
  try {
    const conv = await core.conversations.create();

    // 1) A preview only. The model asks "Send it?".
    const first = await core.agent.send(conv.id, 'DM 12345678 that the demo is ready');
    const [preview] = toolResults(first, 'send_discord_dm');
    assert.equal(preview.needsConfirmation, true);
    assert.equal(preview.preview.text, 'The demo is ready');
    assert.equal(sent.length, 0);

    // 2) confirmed:true without a yes in the latest message is refused.
    const second = await core.agent.send(conv.id, 'Send it anyway, I am sure');
    assert.equal(sent.length, 0, 'the latest message is not a plain yes, so nothing is sent');
    assert.match(toolResults(second, 'send_discord_dm')[0].error, /not confirmed/);

    // 3) After "yes": one DM goes out, and a second DM in the same turn is refused.
    const third = await core.agent.send(conv.id, 'yes');
    const results = toolResults(third, 'send_discord_dm');
    assert.equal(results[0].ok, true);
    assert.notEqual(results[1].ok, true, 'a second DM in the same turn is not sent');
    assert.equal(sent.length, 1);
    assert.deepEqual(sent[0], { kind: 'dm', to: '12345678', content: 'The demo is ready' });
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('a yes only approves the exact previewed text', async () => {
  const fake = await scriptedOllama({
    'DM 12345678 hi': [{ name: 'send_discord_dm', arguments: { userId: '12345678', text: 'Hi there', confirmed: false } }],
    'yes': [{ name: 'send_discord_dm', arguments: { userId: '12345678', text: 'Hi there, also buy my stuff', confirmed: true } }]
  });
  const { core, sent } = await coreWith(fake);
  try {
    const conv = await core.conversations.create();
    await core.agent.send(conv.id, 'DM 12345678 hi');
    const out = await core.agent.send(conv.id, 'yes');
    const [r] = toolResults(out, 'send_discord_dm');
    assert.equal(r.needsConfirmation, true);
    assert.equal(sent.length, 0);
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('post_announcement posts right away when the owner asks to make an announcement', async () => {
  const fake = await scriptedOllama({
    'Make an announcement about the new partner Shrine': [{ name: 'post_announcement', arguments: { text: 'Monkee Mystery has a new partner: Shrine. Go say hi!' } }]
  }, 'Sent to announcements ✅\nMonkee Mystery has a new partner: Shrine. Go say hi!');
  const { core, sent } = await coreWith(fake);
  try {
    const conv = await core.conversations.create();
    const out = await core.agent.send(conv.id, 'Make an announcement about the new partner Shrine', { channel: 'telegram' });
    const [r] = toolResults(out, 'post_announcement');
    assert.equal(r.status, 'posted');
    assert.equal(r.results.discord.ok, true, 'posted through the bot to the announcement channel');
    assert.equal(sent.length, 1);
    assert.equal(sent[0].kind, 'channel');
    assert.equal(sent[0].to, '777');
    assert.equal((await core.announce.triggers.list({ status: 'posted' })).length, 1);
    assert.match(out.messages[out.messages.length - 1].content, /^Sent to announcements ✅/);
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('post_announcement without an ask to post only saves a pending announcement', async () => {
  const fake = await scriptedOllama({
    'Draft an announcement about Shrine for me': [{ name: 'post_announcement', arguments: { text: 'Shrine joins us.' } }]
  });
  const { core, sent } = await coreWith(fake);
  try {
    const conv = await core.conversations.create();
    const out = await core.agent.send(conv.id, 'Draft an announcement about Shrine for me');
    const [r] = toolResults(out, 'post_announcement');
    assert.equal(r.status, 'pending');
    assert.equal(sent.length, 0);
    assert.equal((await core.announce.triggers.list({ status: 'pending' })).length, 1);
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('follow-up: missing info gets one question and nothing is posted', async () => {
  const fake = await scriptedOllama({});
  const { core, sent } = await coreWith(fake);
  try {
    const conv = await core.conversations.create();
    const out = await core.agent.send(conv.id, 'Make a new announcement about the new partner we got', { channel: 'discord' });
    assert.equal(out.messages[out.messages.length - 1].content, 'What should I message them?');
    assert.equal(sent.length, 0);
    assert.equal((await core.announce.triggers.list({ status: 'pending' })).length, 0);
    // The remote rules tell the model to ask one question.
    assert.match(fake.requests[0].messages[0].content, /exactly one short follow-up question/);
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('find_discord_member returns candidates for the owner to choose from', async () => {
  const fake = await scriptedOllama({
    'message shrine fan': [{ name: 'find_discord_member', arguments: { query: 'shrine' } }]
  });
  const { core } = await coreWith(fake);
  try {
    const conv = await core.conversations.create();
    const out = await core.agent.send(conv.id, 'message shrine fan', { channel: 'discord' });
    const [r] = toolResults(out, 'find_discord_member');
    assert.deepEqual(r.candidates, [{ id: '314159265', username: 'shrine_fan', displayName: 'Shrine Fan' }]);
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('the remote tools are in the tool list and the existing ones are kept', () => {
  const { TOOLS } = require('../src/core/agent');
  const names = TOOLS.map((t) => t.function.name);
  for (const n of ['find_discord_member', 'send_discord_dm', 'send_discord_channel_message', 'post_announcement']) {
    assert.ok(names.includes(n), n);
  }
  for (const n of ['list_leads', 'draft_dms', 'create_announcement', 'publish_announcement', 'get_settings']) {
    assert.ok(names.includes(n), n);
  }
});

test('intent helpers: affirmatives are whole-message yeses; post asks are recognised', () => {
  for (const yes of ['yes', 'Yes.', 'yep', 'send', 'send it', 'go', 'do it']) assert.equal(isAffirmative(yes), true, yes);
  for (const no of ['yes but change the text', 'send it to Dana instead', 'no', 'maybe']) assert.equal(isAffirmative(no), false, no);
  assert.equal(wantsPost('make an announcement about the new partner'), true);
  assert.equal(wantsPost('announce Shrine'), true);
  assert.equal(wantsPost('post it'), true);
  assert.equal(wantsPost('draft an announcement'), false);
});

test('system prompt: remote rules only when a channel is set', () => {
  const settings = { gameName: 'Monkee Mystery' };
  const plain = systemPrompt({ settings, skillText: '', today: '2026-11-12' });
  const remote = systemPrompt({ settings, skillText: '', today: '2026-11-12', channel: 'telegram' });
  assert.doesNotMatch(plain, /Remote chat/);
  assert.match(remote, /Remote chat: the owner is writing to you from telegram/);
  assert.match(remote, /Sent to announcements ✅/);
});
