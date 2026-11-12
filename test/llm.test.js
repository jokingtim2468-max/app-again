'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { createLlm, stripThink } = require('../src/core/llm');
const { createDrafts } = require('../src/core/drafts');
const { createStore, defaultSettings } = require('../src/core/store');
const { tmpDir, closedPortUrl, startFakeOllama, sendJson } = require('./helpers');

const silentLogger = { error() {}, warn() {}, info() {}, debug() {} };

test('stripThink removes think blocks, including an unterminated one', () => {
  assert.equal(stripThink('<think>plan the reply</think>Hello there'), 'Hello there');
  assert.equal(stripThink('Hi <think>never closed'), 'Hi');
  assert.equal(stripThink('<think>a</think>\n\nDone'), 'Done');
});

test('closed Ollama port: isAvailable is false, chat rejects, drafts fall back to templates', async () => {
  const dir = tmpDir();
  const store = createStore({ dataDir: dir, logger: silentLogger });
  await store.updateSettings({ ollamaUrl: await closedPortUrl(), gameName: 'Monkee Mystery' });
  const getSettings = () => store.getSettings();
  const llm = createLlm({ getSettings, logger: silentLogger });
  assert.equal(await llm.isAvailable(), false);
  await assert.rejects(llm.chat('sys', 'user', { timeoutMs: 2000 }));

  const lead = await store.upsert('leads', { id: 'lead1', platform: 'tiktok', handle: 'mossbox', name: 'Moss', notes: '' });
  const drafts = createDrafts({ store, llm, getSettings, logger: silentLogger });
  const draft = await drafts.generate(lead.id);
  assert.equal(draft.generatedBy, 'template');
  assert.match(draft.body, /Monkee Mystery/);
  assert.match(draft.body, /@mossbox/);
});

test('email drafts use a Subject line from the template', async () => {
  const store = createStore({ dataDir: tmpDir(), logger: silentLogger });
  await store.updateSettings({ ollamaUrl: await closedPortUrl() });
  const llm = createLlm({ getSettings: () => store.getSettings(), logger: silentLogger });
  const drafts = createDrafts({ store, llm, getSettings: () => store.getSettings(), logger: silentLogger });
  const lead = await store.upsert('leads', { id: 'yt1', platform: 'youtube', handle: 'cluelab', name: 'Clue Lab' });
  const d = await drafts.generate(lead.id);
  assert.match(d.subject, /Monkee Mystery/);
  assert.ok(d.body.length > 20);
});

test('chat returns stripped text from a fake Ollama and sends think:false', async () => {
  const fake = await startFakeOllama((body, res) => sendJson(res, { message: { role: 'assistant', content: '<think>hmm</think>Hello there' } }));
  try {
    const store = createStore({ dataDir: tmpDir(), logger: silentLogger });
    await store.updateSettings({ ollamaUrl: fake.url });
    const llm = createLlm({ getSettings: () => store.getSettings(), logger: silentLogger });
    assert.equal(await llm.chat('sys', 'hi'), 'Hello there');
    assert.equal(fake.requests[0].think, false);
    assert.equal(fake.requests[0].model, 'qwen3:4b');
    assert.equal(await llm.isAvailable(), true);
    assert.deepEqual(await llm.listModels(), ['qwen3:4b']);
  } finally {
    await fake.close();
  }
});

test('chat times out via AbortController when Ollama never answers', async () => {
  const fake = await startFakeOllama(() => { /* never respond */ });
  try {
    const store = createStore({ dataDir: tmpDir(), logger: silentLogger });
    await store.updateSettings({ ollamaUrl: fake.url });
    const llm = createLlm({ getSettings: () => store.getSettings(), logger: silentLogger });
    await assert.rejects(llm.chat('sys', 'hi', { timeoutMs: 200 }), /timed out/);
  } finally {
    fake.close();
  }
});
