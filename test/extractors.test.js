'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const { extractorScript, extractorKind } = require('../src/core/leads/extractors');

// Minimal fake DOM: anchors with href/text, and parentElement links for "cards".
function node(text, parent = null) {
  return { textContent: text, parentElement: parent, getAttribute: () => null };
}
function anchor(href, text, parent) {
  return { href, textContent: text, parentElement: parent, getAttribute(name) { return name === 'href' ? href : null; } };
}
function run(hostname, href, anchors) {
  const doc = { querySelectorAll: () => anchors };
  const script = extractorScript(hostname);
  return vm.runInNewContext(script, { document: doc, location: { href }, URL });
}

test('every extractor script is valid JavaScript and self-contained', () => {
  for (const host of ['www.tiktok.com', 'www.youtube.com', 'disboard.org', 'top.gg', 'discord.com', 'example.org']) {
    const script = extractorScript(host);
    assert.doesNotThrow(() => new Function(`return ${script};`), host);
    assert.ok(!/require\(|import\s/.test(script), host);
  }
  assert.equal(extractorKind('m.tiktok.com'), 'tiktok');
  assert.equal(extractorKind('example.org'), null);
});

test('tiktok extractor reads profile links and follower text', () => {
  const card1 = node('Dana Moss 12.3K Followers 40 Following');
  const card2 = node('Lantern 800 Followers');
  const anchors = [
    anchor('/@mossbox', 'Dana Moss', card1),
    anchor('/@mossbox/video/1', '', card1),
    anchor('/@lantern', 'Follow', card2),
    anchor('/tag/horror', 'horror', card2)
  ];
  const out = run('www.tiktok.com', 'https://www.tiktok.com/search?q=horror', anchors);
  assert.equal(out.length, 2);
  assert.equal(out[0].platform, 'tiktok');
  assert.equal(out[0].handle, 'mossbox');
  assert.equal(out[0].followers, 12300);
  assert.equal(out[0].url, 'https://www.tiktok.com/@mossbox');
  assert.equal(out[1].handle, 'lantern');
  assert.equal(out[1].name, 'lantern');
  assert.equal(out[1].followers, 800);
});

test('youtube extractor reads @handle and channel links with subscriber text', () => {
  const card = node('Clue Lab @cluelab 45K subscribers Watch');
  const anchors = [anchor('/@cluelab', 'Clue Lab', card), anchor('/watch?v=abc', 'A video', node('nothing'))];
  const out = run('www.youtube.com', 'https://www.youtube.com/results?search_query=x', anchors);
  assert.equal(out.length, 1);
  assert.equal(out[0].handle, 'cluelab');
  assert.equal(out[0].followers, 45000);
  assert.equal(out[0].url, 'https://www.youtube.com/@cluelab');
});

test('disboard extractor reads listing, invite, member count and tags', () => {
  const card = node('Clue Hunters 4.2K members puzzles horror');
  const tagA = anchor('/tags/puzzles', 'puzzles', card);
  const listing = anchor('/server/12345abc', 'Clue Hunters', card);
  const invite = anchor('https://discord.gg/clue99', 'Join', card);
  const out = run('disboard.org', 'https://disboard.org/servers/mystery', [listing, invite, tagA]);
  assert.equal(out.length, 1);
  assert.equal(out[0].platform, 'discord');
  assert.equal(out[0].handle, 'clue99');
  assert.equal(out[0].url, 'https://discord.gg/clue99');
  assert.equal(out[0].name, 'Clue Hunters');
  assert.equal(out[0].followers, 4200);
  assert.equal(out[0].notes, 'puzzles');
});

test('top.gg extractor works with a listing without invite and returns [] on a broken document', () => {
  const card = node('Night Club 900 members');
  const out = run('top.gg', 'https://top.gg/servers', [anchor('/servers/123456789', 'Night Club', card)]);
  assert.equal(out[0].handle, '123456789');
  assert.equal(out[0].followers, 900);
  assert.equal(out[0].url, 'https://top.gg/servers/123456789');
  const broken = vm.runInNewContext(extractorScript('www.tiktok.com'), { document: { querySelectorAll() { throw new Error('boom'); } }, location: { href: 'https://www.tiktok.com/' }, URL });
  assert.equal(Array.isArray(broken) && broken.length, 0);
});

test('unsupported hosts get a no-op script returning []', () => {
  const out = vm.runInNewContext(extractorScript('example.org'), {});
  assert.equal(Array.isArray(out) && out.length, 0);
});
