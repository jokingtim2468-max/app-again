'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { parseCommand, templateAnnouncement } = require('../src/core/announce/triggers');
const { createCore } = require('../src/core');
const { tmpDir, closedPortUrl } = require('./helpers');

const quiet = { debug() {}, info() {}, warn() {}, error() {} };

test('parseCommand: partner with link', () => {
  assert.deepEqual(parseCommand('partner: Cool Channel - https://discord.gg/abc'), { type: 'partner', name: 'Cool Channel', link: 'https://discord.gg/abc' });
});

test('parseCommand: partner without link and case-insensitive', () => {
  assert.deepEqual(parseCommand('PARTNER: Foo Bar'), { type: 'partner', name: 'Foo Bar', link: null });
});

test('parseCommand: schemeless link is normalized', () => {
  const c = parseCommand('partner: Clue Lab - discord.gg/clue');
  assert.equal(c.name, 'Clue Lab');
  assert.equal(c.link, 'https://discord.gg/clue');
});

test('parseCommand: partner with empty name', () => {
  assert.deepEqual(parseCommand('partner:'), { type: 'partner', name: '', link: null });
});

test('parseCommand: update and free text', () => {
  assert.deepEqual(parseCommand('update: New trailer on Friday'), { type: 'update', text: 'New trailer on Friday' });
  assert.deepEqual(parseCommand('update:\nline one\nline two'), { type: 'update', text: 'line one\nline two' });
  assert.deepEqual(parseCommand('hello there'), { type: 'free', text: 'hello there' });
  assert.deepEqual(parseCommand('update:'), { type: 'update', text: '' });
});

test('templateAnnouncement uses the game name from settings', () => {
  const text = templateAnnouncement('partner', { name: 'Clue Lab', link: 'https://x.y' }, { gameName: 'Monkee Mystery' });
  assert.match(text, /^Monkee Mystery has a new partner: Clue Lab/);
});

test('submit saves a pending announcement and does not publish when autoPost is off', async () => {
  const core = createCore({ dataDir: tmpDir('trig'), logger: quiet });
  await core.store.updateSettings({ ollamaUrl: await closedPortUrl(), discordWebhookUrl: 'https://discord.com/api/webhooks/123/abc', autoPostAnnouncements: false });
  const r = await core.announce.triggers.submit('update: Devlog is up', 'telegram');
  assert.equal(r.ok, true);
  assert.equal(r.announcement.status, 'pending');
  assert.match(r.reply, /pending/);
  const list = await core.announce.triggers.list({ status: 'pending' });
  assert.equal(list.length, 1);
  await core.dispose();
});

test('submit rejects an empty partner command with a usage reply', async () => {
  const core = createCore({ dataDir: tmpDir('trig2'), logger: quiet });
  const r = await core.announce.triggers.submit('partner:', 'email');
  assert.equal(r.ok, false);
  assert.match(r.reply, /Usage: partner/);
  await core.dispose();
});

test('publish without any destination fails clearly', async () => {
  const core = createCore({ dataDir: tmpDir('trig3'), logger: quiet });
  const r = await core.announce.triggers.submit('hello world', 'manual');
  await assert.rejects(core.announce.triggers.publish(r.announcement.id), /no destinations/);
  await core.dispose();
});
