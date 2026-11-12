'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createStore, defaultSettings } = require('../src/core/store');
const { tmpDir } = require('./helpers');

const silentLogger = { error() {}, warn() {}, info() {}, debug() {} };

test('settings default when no file exists and match the spec', async () => {
  const store = createStore({ dataDir: tmpDir(), logger: silentLogger });
  const s = await store.getSettings();
  assert.equal(s.gameName, 'Monkee Mystery');
  assert.equal(s.ollamaUrl, 'http://127.0.0.1:11434');
  assert.equal(s.ollamaModel, 'qwen3:4b');
  assert.equal(s.autoPostAnnouncements, false);
  assert.deepEqual(s.keywords, ['roblox horror', 'mystery game', 'indie game', 'monkey game']);
  assert.deepEqual(Object.keys(s.smtp).sort(), ['from', 'host', 'pass', 'port', 'user']);
  assert.deepEqual(defaultSettings().imap, { host: '', port: 993, user: '', pass: '' });
});

test('updateSettings merges nested smtp and drops unknown keys', async () => {
  const store = createStore({ dataDir: tmpDir(), logger: silentLogger });
  await store.updateSettings({ smtp: { host: 'smtp.example.com', port: 465 }, bogus: 'x', gameName: 'Test Game' });
  await store.updateSettings({ smtp: { user: 'me@example.com' } });
  const s = await store.getSettings();
  assert.equal(s.smtp.host, 'smtp.example.com');
  assert.equal(s.smtp.port, 465);
  assert.equal(s.smtp.user, 'me@example.com');
  assert.equal(s.gameName, 'Test Game');
  assert.equal('bogus' in s, false);
});

test('updateSettings validates ports and keywords', async () => {
  const store = createStore({ dataDir: tmpDir(), logger: silentLogger });
  await assert.rejects(store.updateSettings({ imap: { port: 70000 } }), /invalid port/);
  await store.updateSettings({ keywords: [' indie game ', 'Indie Game', '', 'horror'], autoPostAnnouncements: 'true' });
  const s = await store.getSettings();
  assert.deepEqual(s.keywords, ['indie game', 'horror']);
  assert.equal(s.autoPostAnnouncements, true);
});

test('atomic writes leave no temp files behind', async () => {
  const dir = tmpDir();
  const store = createStore({ dataDir: dir, logger: silentLogger });
  for (let i = 0; i < 5; i++) await store.upsert('leads', { id: `l${i}`, platform: 'tiktok', handle: `h${i}` });
  const files = fs.readdirSync(path.join(dir, 'data'));
  assert.deepEqual(files.filter((f) => f.endsWith('.tmp')), []);
  assert.ok(files.includes('leads.json'));
  const parsed = JSON.parse(fs.readFileSync(path.join(dir, 'data', 'leads.json'), 'utf8'));
  assert.equal(parsed.length, 5);
});

test('concurrent upserts are all kept (serialized writes)', async () => {
  const store = createStore({ dataDir: tmpDir(), logger: silentLogger });
  await Promise.all(Array.from({ length: 25 }, (_, i) => store.upsert('drafts', { id: `d${i}`, body: String(i) })));
  const all = await store.list('drafts');
  assert.equal(all.length, 25);
});

test('upsert keeps createdAt, patch and remove work, missing patch throws', async () => {
  const store = createStore({ dataDir: tmpDir(), logger: silentLogger });
  const a = await store.upsert('announcements', { id: 'a1', text: 'one' });
  const b = await store.upsert('announcements', { id: 'a1', text: 'two' });
  assert.equal(b.createdAt, a.createdAt);
  assert.equal((await store.get('announcements', 'a1')).text, 'two');
  await store.patch('announcements', 'a1', { status: 'posted' });
  assert.equal((await store.get('announcements', 'a1')).status, 'posted');
  assert.equal(await store.remove('announcements', 'a1'), true);
  assert.equal(await store.remove('announcements', 'a1'), false);
  await assert.rejects(store.patch('announcements', 'nope', { status: 'x' }), /not found/);
});

test('corrupt JSON is moved aside and the store recovers', async () => {
  const dir = tmpDir();
  fs.mkdirSync(path.join(dir, 'data'), { recursive: true });
  fs.writeFileSync(path.join(dir, 'data', 'leads.json'), '{not json');
  const store = createStore({ dataDir: dir, logger: silentLogger });
  assert.deepEqual(await store.list('leads'), []);
  const files = fs.readdirSync(path.join(dir, 'data'));
  assert.ok(files.some((f) => f.startsWith('leads.json.corrupt-')));
});

test('unknown collections are rejected', async () => {
  const store = createStore({ dataDir: tmpDir(), logger: silentLogger });
  await assert.rejects(store.list('settings'), /unknown collection/);
  await assert.rejects(store.transact('nope', () => 1), /unknown collection/);
});
