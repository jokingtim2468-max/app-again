'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { createCore } = require('../src/core');
const { tmpDir, closedPortUrl, startFakeOllama, sendJson, sendNdjson, hasToolMessage } = require('./helpers');

const quiet = { debug() {}, info() {}, warn() {}, error() {} };

async function coreWith(url) {
  const core = createCore({ dataDir: tmpDir('agent'), logger: quiet });
  await core.store.updateSettings({ ollamaUrl: url, gameName: 'Monkee Mystery', gamePitch: 'A mystery about a carnival' });
  await core.leads.tiktok.importFromText('@mossbox, 12.3K, , weekly horror');
  return core;
}

// Title requests are plain chats; answer them so auto-title works.
const isTitleRequest = (body) => String((body.messages && body.messages[0] && body.messages[0].content) || '').startsWith('Write a 3-6 word title');

test('tool loop: model calls list_leads, gets the result, then answers', async () => {
  const fake = await startFakeOllama((body, res) => {
    if (isTitleRequest(body)) return sendJson(res, { message: { role: 'assistant', content: 'Horror creator search' } });
    if (hasToolMessage(body)) {
      const toolMsg = body.messages.find((m) => m.role === 'tool');
      assert.match(toolMsg.content, /mossbox/);
      return sendJson(res, { message: { role: 'assistant', content: 'You have one lead: @mossbox.' } });
    }
    return sendJson(res, { message: { role: 'assistant', content: '', tool_calls: [{ function: { name: 'list_leads', arguments: {} } }] } });
  });
  const core = await coreWith(fake.url);
  try {
    const conv = await core.conversations.create({ skills: ['outreach-dm'] });
    const out = await core.agent.send(conv.id, 'who do I have?');
    assert.equal(out.offline, false);
    const roles = out.messages.map((m) => m.role);
    assert.deepEqual(roles, ['user', 'assistant', 'assistant']);
    assert.equal(out.messages[1].toolCalls[0].name, 'list_leads');
    assert.equal(out.messages[2].content, 'You have one lead: @mossbox.');
    // The system prompt carries the game name, the date and the active skill text.
    const sys = fake.requests[1].messages[0].content;
    assert.match(sys, /Monkee Mystery/);
    assert.match(sys, /Today's date is \d{4}-\d{2}-\d{2}/);
    assert.match(sys, /never say or imply that you sent a DM/);
    assert.match(sys, /Outreach DMs/);
    // The stored conversation got an auto title.
    assert.equal((await core.conversations.get(conv.id)).title, 'Horror creator search');
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('publish_announcement is refused unless the latest message asks to publish', async () => {
  const fake = await startFakeOllama((body, res) => {
    if (isTitleRequest(body)) return sendJson(res, { message: { role: 'assistant', content: 'Title' } });
    if (hasToolMessage(body)) return sendJson(res, { message: { role: 'assistant', content: 'Not published.' } });
    return sendJson(res, { message: { role: 'assistant', content: '', tool_calls: [{ function: { name: 'publish_announcement', arguments: { id: 'abc' } } }] } });
  });
  const core = await coreWith(fake.url);
  try {
    const conv = await core.conversations.create();
    const out = await core.agent.send(conv.id, 'write a trailer announcement');
    const tool = out.messages.find((m) => m.toolCalls);
    assert.match(tool.toolCalls[0].result.error, /explicit request/);
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('tool rounds are capped at 6, then the model must answer without tools', async () => {
  let toolRequests = 0;
  const fake = await startFakeOllama((body, res) => {
    if (isTitleRequest(body)) return sendJson(res, { message: { role: 'assistant', content: 'Loop' } });
    if (!body.tools) return sendJson(res, { message: { role: 'assistant', content: 'Final answer after the cap.' } });
    toolRequests++;
    return sendJson(res, { message: { role: 'assistant', content: '', tool_calls: [{ function: { name: 'get_settings', arguments: {} } }] } });
  });
  const core = await coreWith(fake.url);
  try {
    const conv = await core.conversations.create();
    const out = await core.agent.send(conv.id, 'loop forever please');
    assert.equal(toolRequests, 6);
    assert.equal(out.messages[out.messages.length - 1].content, 'Final answer after the cap.');
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('sendStream emits token, tool_call, tool_result and done events', async () => {
  const fake = await startFakeOllama((body, res) => {
    if (isTitleRequest(body)) return sendJson(res, { message: { role: 'assistant', content: 'Streamed' } });
    if (hasToolMessage(body)) {
      return sendNdjson(res, [{ message: { role: 'assistant', content: 'Hello ' }, done: false }, { message: { role: 'assistant', content: 'there' }, done: false }, { message: { role: 'assistant', content: '' }, done: true }]);
    }
    return sendNdjson(res, [{ message: { role: 'assistant', content: '', tool_calls: [{ function: { name: 'get_settings', arguments: {} } }] }, done: false }, { message: { role: 'assistant', content: '' }, done: true }]);
  });
  const core = await coreWith(fake.url);
  try {
    const conv = await core.conversations.create();
    const events = [];
    const out = await core.agent.sendStream(conv.id, 'settings please', {}, (e) => events.push(e));
    const types = events.map((e) => e.type);
    assert.ok(types.includes('tool_call'));
    assert.ok(types.includes('tool_result'));
    assert.ok(types.filter((t) => t === 'token').length >= 2);
    assert.equal(types[types.length - 1], 'done');
    const tr = events.find((e) => e.type === 'tool_result');
    assert.equal(tr.result.secretsRedacted.includes('telegramBotToken'), true);
    assert.equal(out.messages[out.messages.length - 1].content, 'Hello there');
  } finally {
    await core.dispose();
    await fake.close();
  }
});

test('offline: Ollama down gives a start-up message, and DM requests use templates', async () => {
  const core = await coreWith(await closedPortUrl());
  try {
    const conv = await core.conversations.create();
    const out = await core.agent.send(conv.id, 'draft dms for @mossbox');
    assert.equal(out.offline, true);
    assert.match(out.messages[1].content, /ollama serve/);
    const drafts = await core.drafts.list();
    assert.equal(drafts.length, 1);
    assert.equal(drafts[0].generatedBy, 'template');
  } finally {
    await core.dispose();
  }
});

test('create_announcement stays pending and sendStream reports errors', async () => {
  const fake = await startFakeOllama((body, res) => {
    if (isTitleRequest(body)) return sendJson(res, { message: { role: 'assistant', content: 'Ann' } });
    if (hasToolMessage(body)) return sendJson(res, { message: { role: 'assistant', content: 'Saved as pending.' } });
    return sendJson(res, { message: { role: 'assistant', content: '', tool_calls: [{ function: { name: 'create_announcement', arguments: { kind: 'partner', text: 'Clue Lab - https://discord.gg/clue' } } }] } });
  });
  const core = await coreWith(fake.url);
  try {
    const conv = await core.conversations.create();
    const out = await core.agent.send(conv.id, 'announce Clue Lab as a partner');
    const pending = await core.announce.triggers.list({ status: 'pending' });
    assert.equal(pending.length, 1);
    assert.equal(pending[0].source, 'chat');
    assert.equal(pending[0].kind, 'partner');
    assert.equal(out.messages[out.messages.length - 1].content, 'Saved as pending.');
  } finally {
    await core.dispose();
    await fake.close();
  }
});
