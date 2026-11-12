'use strict';
// Edit history: an append-only JSONL file (editor/history.jsonl). Two kinds of line:
//   {kind:'render', editId, sourceHash, styleId, musicId, musicSeed, sfx, captions, hook, platform, seconds, renderMs, ts}
//   {kind:'feedback', editId, rating, notes, ts}
// The variety rules read it: no style from the last 3 renders, no music from the last 8, and a hook must
// differ from the last 10 hooks. Feedback is joined onto the render lines when history is read.
const fs = require('node:fs');
const path = require('node:path');

const RECENT_STYLES = 3;
const RECENT_MUSIC = 8;
const RECENT_HOOKS = 10;
const HOOK_SIMILARITY = 0.5;
const STOP = new Set(['the', 'a', 'an', 'and', 'or', 'of', 'to', 'in', 'on', 'is', 'it', 'this', 'that', 'with', 'for', 'at', 'be', 'you', 'your', 'are', 'was']);

function tokens(text) {
  return new Set(String(text || '').toLowerCase().replace(/[^a-z0-9\s]/g, ' ').split(/\s+/).filter((w) => w.length > 1 && !STOP.has(w)));
}

// Jaccard similarity of word sets, 0..1. Same text after normalizing is 1.
function similarity(a, b) {
  const ta = tokens(a);
  const tb = tokens(b);
  if (!ta.size || !tb.size) return 0;
  let inter = 0;
  for (const w of ta) if (tb.has(w)) inter += 1;
  return inter / (ta.size + tb.size - inter);
}

function createHistory({ dataDir, logger }) {
  const dir = path.join(dataDir, 'editor');
  const file = path.join(dir, 'history.jsonl');
  let chain = Promise.resolve();

  async function append(entry) {
    const line = JSON.stringify({ ts: new Date().toISOString(), ...entry }) + '\n';
    const run = chain.catch(() => {}).then(async () => {
      await fs.promises.mkdir(dir, { recursive: true });
      await fs.promises.appendFile(file, line, 'utf8');
    });
    chain = run.catch(() => {});
    return run;
  }

  // All lines, oldest first. Malformed lines are skipped and counted.
  async function readAll() {
    let text = '';
    try { text = await fs.promises.readFile(file, 'utf8'); } catch (_) { return { lines: [], bad: 0 }; }
    const lines = [];
    let bad = 0;
    for (const raw of text.split('\n')) {
      if (!raw.trim()) continue;
      try { lines.push(JSON.parse(raw)); } catch (_) { bad += 1; }
    }
    if (bad) logger?.warn?.('editor history has malformed lines', { count: bad });
    return { lines, bad };
  }

  // Renders in order, each with its feedback (the latest rating and notes) merged in.
  async function renders() {
    const { lines } = await readAll();
    const feedback = new Map();
    for (const l of lines) if (l.kind === 'feedback') feedback.set(l.editId, { rating: l.rating, notes: l.notes || '', ts: l.ts });
    return lines.filter((l) => l.kind === 'render').map((r) => ({ ...r, feedback: feedback.get(r.editId) || null }));
  }

  async function history(n = 20) {
    const all = await renders();
    const limit = Math.min(Math.max(Number(n) || 20, 1), 500);
    return all.slice(-limit).reverse();
  }

  // Recent renders, newest first.
  async function recent(n) {
    return (await renders()).slice(-n).reverse();
  }

  async function recentStyles() { return (await recent(RECENT_STYLES)).map((r) => r.styleId); }
  async function recentMusic() { return (await recent(RECENT_MUSIC)).map((r) => r.musicId); }
  async function recentHooks() { return (await recent(RECENT_HOOKS)).map((r) => r.hook).filter(Boolean); }

  // Returns the first recent hook that is too close to `hook`, or null.
  async function hookClash(hook) {
    for (const old of await recentHooks()) {
      const score = similarity(hook, old);
      if (score >= HOOK_SIMILARITY) return { hook: old, similarity: Math.round(score * 100) / 100 };
    }
    return null;
  }

  async function feedbackFor(editId, rating, notes) {
    await append({ kind: 'feedback', editId, rating, notes });
  }

  return {
    append,
    readAll,
    renders,
    history,
    recent,
    recentStyles,
    recentMusic,
    recentHooks,
    hookClash,
    feedbackFor,
    file,
    constants: { RECENT_STYLES, RECENT_MUSIC, RECENT_HOOKS, HOOK_SIMILARITY }
  };
}

module.exports = { createHistory, similarity, tokens, RECENT_STYLES, RECENT_MUSIC, RECENT_HOOKS, HOOK_SIMILARITY };
