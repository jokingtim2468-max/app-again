'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { scoreLead } = require('../src/core/scoring');
const { defaultSettings } = require('../src/core/store');

const settings = defaultSettings();

test('score is deterministic and within 0-100', () => {
  const lead = { name: 'Mystery Horror Hub', handle: 'mh', followers: 15000, contact: 'a@b.co', url: 'https://x', notes: 'posts weekly' };
  const a = scoreLead(lead, settings);
  const b = scoreLead(lead, settings);
  assert.deepEqual(a, b);
  assert.ok(a.score >= 0 && a.score <= 100);
  assert.ok(Array.isArray(a.explanation) && a.explanation.length > 0);
});

test('a strong lead scores high, an empty lead scores low', () => {
  const strong = scoreLead({ name: 'Roblox horror mystery game channel', handle: 'x', followers: 20000, contact: 'a@b.co', url: 'https://x', notes: 'active daily uploads' }, settings);
  const weak = scoreLead({ name: 'cats', handle: 'cats', followers: 50000000, url: '', notes: '' }, settings);
  assert.ok(strong.score >= 75, `strong scored ${strong.score}`);
  assert.ok(weak.score <= 20, `weak scored ${weak.score}`);
  assert.ok(strong.score > weak.score);
});

test('size sweet spot 1k-200k beats tiny and huge audiences', () => {
  const base = { name: 'x', handle: 'x', url: '', notes: '' };
  const sweet = scoreLead({ ...base, followers: 5000 }, settings).breakdown.size;
  const tiny = scoreLead({ ...base, followers: 20 }, settings).breakdown.size;
  const huge = scoreLead({ ...base, followers: 5000000 }, settings).breakdown.size;
  assert.ok(sweet > tiny && sweet > huge);
});

test('unknown followers score zero size points and explanation says so', () => {
  const r = scoreLead({ name: 'x', handle: 'x', followers: null }, settings);
  assert.equal(r.breakdown.size, 0);
  assert.ok(r.explanation.some((e) => /unknown/.test(e)));
});

test('niche keyword match raises the niche part, capped at 40', () => {
  const kws = ['roblox horror', 'mystery game', 'indie game', 'monkey game'];
  const r = scoreLead({ name: 'roblox horror mystery game indie game monkey game', handle: 'h', followers: null }, { keywords: kws });
  assert.equal(r.breakdown.niche, 40);
  const none = scoreLead({ name: 'cooking', handle: 'c', followers: null }, { keywords: kws });
  assert.equal(none.breakdown.niche, 0);
});
