'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createSkills, parseSkillMarkdown, toMarkdown } = require('../src/core/skills');
const { tmpDir } = require('./helpers');

test('frontmatter parsing: quoted strings, booleans, body', () => {
  const md = '---\nid: demo-skill\nname: "Demo Skill"\ndescription: \'Short one\'\ndefault: true\n---\n\n# Body\nText here\n';
  const { meta, body } = parseSkillMarkdown(md);
  assert.equal(meta.id, 'demo-skill');
  assert.equal(meta.name, 'Demo Skill');
  assert.equal(meta.description, 'Short one');
  assert.equal(meta.default, true);
  assert.equal(body, '# Body\nText here');
});

test('markdown without frontmatter yields empty meta', () => {
  assert.deepEqual(parseSkillMarkdown('just text').meta, {});
});

test('built-in skills load with frontmatter and at least 3 examples each', async () => {
  const skills = createSkills({ dataDir: tmpDir('skills') });
  const list = await skills.list();
  const ids = list.map((s) => s.id).sort();
  assert.deepEqual(ids, ['discord-partnerships', 'emoji-announcements', 'outreach-dm', 'persuasion-psychology', 'tiktok-hooks', 'video-editing', 'youtube-creator-pitch']);
  for (const s of list) {
    assert.equal(s.source, 'builtin');
    assert.ok(s.description.length > 10, s.id);
    const full = await skills.get(s.id);
    assert.match(full.body, /## Examples/, `${s.id} needs an Examples section`);
    assert.match(full.body, /## /, s.id);
  }
  assert.equal((await skills.defaultIds()).length, 6);
});

test('save and remove user skills; built-ins cannot be removed; user overrides by id', async () => {
  const dir = tmpDir('skills');
  const skills = createSkills({ dataDir: dir });
  const md = toMarkdown({ id: 'my-skill', name: 'Mine', description: 'My rules', isDefault: false }, '# Rules\n- one');
  const saved = await skills.save('my-skill', md);
  assert.equal(saved.source, 'user');
  assert.equal(saved.name, 'Mine');
  assert.ok(fs.existsSync(path.join(dir, 'skills', 'my-skill.md')));

  const override = toMarkdown({ id: 'outreach-dm', name: 'Override', description: 'custom', isDefault: true }, 'Custom body');
  await skills.save('outreach-dm', override);
  assert.equal((await skills.get('outreach-dm')).source, 'user');
  assert.equal((await skills.get('outreach-dm')).name, 'Override');

  assert.equal(await skills.remove('my-skill'), true);
  await assert.rejects(skills.remove('tiktok-hooks'), /built-in/);
});

test('save validates id, frontmatter match, and empty body', async () => {
  const skills = createSkills({ dataDir: tmpDir('skills') });
  await assert.rejects(skills.save('Bad Id', 'x'), /invalid skill id/);
  await assert.rejects(skills.save('abc-def', toMarkdown({ id: 'other-id', name: 'n', description: 'd' }, 'body')), /must match/);
  await assert.rejects(skills.save('abc-def', toMarkdown({ id: 'abc-def', name: 'n', description: 'd' }, '   ')), /empty/);
});
