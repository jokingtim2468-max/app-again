'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { parseTiktokLine, parseTiktokText, buildSearchUrls } = require('../src/core/leads/tiktok');
const { parseDiscordLine, parseDiscordText } = require('../src/core/leads/discord');
const { parseCount } = require('../src/core/leads/extractors');
const { normalizeCandidate } = require('../src/core/leads/repo');
const { parseChannels } = require('../src/core/leads/youtube');
const { createCore } = require('../src/core');
const { tmpDir } = require('./helpers');

test('tiktok: profile URL, @handle, bare handle and CSV lines', () => {
  assert.equal(parseTiktokLine('https://www.tiktok.com/@Moss.Box/video/123').handle, 'moss.box');
  assert.equal(parseTiktokLine('@lantern_ok').handle, 'lantern_ok');
  assert.equal(parseTiktokLine('lantern_ok').handle, 'lantern_ok');
  const csv = parseTiktokLine('@mossbox, 12.3K, dana@mail.com, weekly horror');
  assert.equal(csv.handle, 'mossbox');
  assert.equal(csv.followers, 12300);
  assert.equal(csv.contact, 'dana@mail.com');
  assert.equal(csv.notes, 'weekly horror');
});

test('tiktok: headers, comments and blank lines are skipped, bad lines reported', () => {
  const { candidates, errors } = parseTiktokText('handle,followers\n\n# comment\n@one_ok\nno handle here at all\ntiktok.com/@two_ok 1.2M followers');
  assert.deepEqual(candidates.map((c) => c.handle), ['one_ok', 'two_ok']);
  assert.equal(candidates[1].followers, 1200000);
  assert.equal(errors.length, 1);
  assert.equal(errors[0].line, 5);
});

test('tiktok: search and tag URLs are built, not fetched', () => {
  const urls = buildSearchUrls(['roblox horror', 'roblox horror']);
  assert.equal(urls.length, 2);
  assert.equal(urls[0].url, 'https://www.tiktok.com/search?q=roblox%20horror');
  assert.equal(urls[1].url, 'https://www.tiktok.com/tag/robloxhorror');
});

test('discord: invite link, name before, notes and member count after', () => {
  const r = parseDiscordLine('Clue Hunters | https://discord.gg/abc123 | 4.2K members | daily puzzles');
  assert.equal(r.handle, 'abc123');
  assert.equal(r.name, 'Clue Hunters');
  assert.equal(r.followers, 4200);
  assert.equal(r.notes, 'daily puzzles');
  assert.equal(r.url, 'https://discord.gg/abc123');
});

test('discord: discord.com/invite and line without invite', () => {
  assert.equal(parseDiscordLine('https://discord.com/invite/zzz9').handle, 'zzz9');
  const { candidates, errors } = parseDiscordText('Fine server - discord.gg/okay1\njust words');
  assert.equal(candidates.length, 1);
  assert.equal(errors[0].error, 'no discord.gg invite link found');
});

test('parseCount handles K, M, separators and junk', () => {
  assert.equal(parseCount('12.3K'), 12300);
  assert.equal(parseCount('1.2M'), 1200000);
  assert.equal(parseCount('4,512'), 4512);
  assert.equal(parseCount('900'), 900);
  assert.equal(parseCount('1.5B'), 1500000000);
  assert.equal(parseCount('4.512'), 4512);
  assert.equal(parseCount('abc'), null);
  assert.equal(parseCount(''), null);
  assert.equal(parseCount(42), 42);
});

test('normalizeCandidate rejects unsafe urls and derives handle from url', () => {
  const n = normalizeCandidate({ url: 'https://www.tiktok.com/@Dana_Ok', name: 'Dana' });
  assert.equal(n.platform, 'tiktok');
  assert.equal(n.handle, 'dana_ok');
  assert.equal(n.url, 'https://www.tiktok.com/@Dana_Ok');
  const bad = normalizeCandidate({ platform: 'tiktok', handle: 'x_ok', url: 'javascript:alert(1)' });
  assert.equal(bad.url, 'https://www.tiktok.com/@x_ok');
  assert.equal(normalizeCandidate({ platform: 'myspace', handle: 'nope' }), null);
});

test('youtube parseChannels filters the subscriber range and skips hidden counts', () => {
  const items = [
    { id: 'UC1', snippet: { title: 'In range', customUrl: '@inrange', description: 'Contact: hi@chan.com' }, statistics: { subscriberCount: '5000' } },
    { id: 'UC2', snippet: { title: 'Too big' }, statistics: { subscriberCount: '900000' } },
    { id: 'UC3', snippet: { title: 'Hidden' }, statistics: { hiddenSubscriberCount: true, subscriberCount: '5000' } }
  ];
  const out = parseChannels(items, { minSubscribers: 1000, maxSubscribers: 200000 });
  assert.equal(out.length, 1);
  assert.equal(out[0].contact, 'hi@chan.com');
  assert.equal(out[0].url, 'https://www.youtube.com/@inrange');
});

test('importCaptured dedupes by platform+handle and by url, and scores', async () => {
  const core = createCore({ dataDir: tmpDir('leads'), logger: { debug() {}, info() {}, warn() {}, error() {} } });
  const first = await core.leads.importCaptured([
    { platform: 'tiktok', handle: '@Mossbox', followers: '12.3K', name: 'Moss' },
    { platform: 'tiktok', url: 'https://www.tiktok.com/@other_one' },
    { platform: 'discord', url: 'https://discord.gg/xyz123', name: 'Server', followers: '1.2K', notes: ['tag a', 'tag b'] }
  ]);
  assert.equal(first.added.length, 3);
  assert.ok(first.added.every((l) => typeof l.score === 'number'));
  const second = await core.leads.importCaptured([
    { platform: 'tiktok', handle: 'mossbox' },
    { platform: 'tiktok', url: 'https://www.tiktok.com/@other_one' },
    { platform: 'tiktok', handle: 'mossbox' }
  ]);
  assert.equal(second.added.length, 0);
  assert.equal(second.skipped, 3);
  const discord = (await core.leads.listAll({ platform: 'discord' }))[0];
  assert.equal(discord.handle, 'xyz123');
  assert.equal(discord.notes, 'tag a, tag b');
  await core.dispose();
});
