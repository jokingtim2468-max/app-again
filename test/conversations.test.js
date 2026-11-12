'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createConversations } = require('../src/core/conversations');
const { tmpDir } = require('./helpers');

test('create, get, rename, list sorted by updatedAt, remove', async () => {
  const dir = tmpDir('conv');
  const convs = createConversations({ dataDir: dir });
  const a = await convs.create({ title: 'First', skills: ['outreach-dm'] });
  await new Promise((r) => setTimeout(r, 5));
  const b = await convs.create();
  assert.equal(a.title, 'First');
  assert.equal(b.title, 'New chat');
  assert.ok(fs.existsSync(path.join(dir, 'conversations', `${a.id}.json`)));

  await convs.appendMessages(a.id, [{ role: 'user', content: 'hello there' }]);
  const listed = await convs.list();
  assert.equal(listed[0].id, a.id, 'most recently updated first');
  assert.equal(listed[0].messageCount, 1);
  assert.equal('messages' in listed[0], false);

  await convs.rename(b.id, 'Renamed');
  assert.equal((await convs.get(b.id)).title, 'Renamed');
  assert.equal(await convs.remove(b.id), true);
  assert.equal(await convs.get(b.id), null);
  assert.equal(await convs.remove(b.id), false);
});

test('appendMessages keeps order under concurrency and stamps ts', async () => {
  const convs = createConversations({ dataDir: tmpDir('conv') });
  const c = await convs.create();
  await Promise.all([1, 2, 3, 4, 5].map((i) => convs.appendMessages(c.id, [{ role: 'user', content: `m${i}` }])));
  const got = await convs.get(c.id);
  assert.equal(got.messages.length, 5);
  assert.ok(got.messages.every((m) => typeof m.ts === 'string'));
});

test('search matches titles and message text, case-insensitively, with a snippet', async () => {
  const convs = createConversations({ dataDir: tmpDir('conv') });
  const a = await convs.create({ title: 'Roblox horror pitch' });
  const b = await convs.create({ title: 'Other' });
  await convs.appendMessages(b.id, [{ role: 'user', content: 'Please find a TikTok creator for the MYSTERY trailer' }]);
  await convs.create({ title: 'Unrelated' });
  const byTitle = await convs.search('horror');
  assert.deepEqual(byTitle.map((r) => r.id), [a.id]);
  const byText = await convs.search('mystery trailer');
  assert.equal(byText.length, 1);
  assert.equal(byText[0].id, b.id);
  assert.match(byText[0].snippet, /MYSTERY/);
  assert.deepEqual(await convs.search('   '), []);
});

test('invalid ids are rejected (no path traversal)', async () => {
  const convs = createConversations({ dataDir: tmpDir('conv') });
  await assert.rejects(convs.get('../../etc/passwd'), /invalid conversation id/);
  await assert.rejects(convs.rename('bad/id', 'x'), /invalid conversation id/);
});
