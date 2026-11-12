'use strict';
// Editor integration: the agent tools, the yes gate, ratings, remote uploads, the watch folder and
// the settings. The editor itself is a fake (src/core/editor is built separately); Ollama, Telegram
// and Discord are fakes too. No network, no ffmpeg.
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createCore } = require('../src/core');
const { createIntake } = require('../src/core/editingWatch');
const { createTelegramBot } = require('../src/core/remote/telegramBot');
const { createDiscordBot } = require('../src/core/remote/discordBot');
const { createStore } = require('../src/core/store');
const { tmpDir, startFakeOllama, sendJson, hasToolMessage } = require('./helpers');

const MB = 1024 * 1024;
const quiet = { debug() {}, info() {}, warn() {}, error() {} };

// A logger that keeps what it was given, so tests can check the log lines.
function capturingLogger() {
  const lines = [];
  const add = (level) => (msg, meta) => lines.push({ level, msg, meta });
  return { lines, debug: add('debug'), info: add('info'), warn: add('warn'), error: add('error') };
}

// The fake editor. analyze/plan/render/... record their calls; styles are fixed.
function fakeEditor() {
  const calls = { analyze: [], plan: [], render: [], feedback: [] };
  const styles = [{ id: 'hype', name: 'Hype' }, { id: 'calm', name: 'Calm' }, { id: 'mono', name: 'Mono' }];
  let n = 0;
  const editor = {
    platforms: ['tiktok'],
    analyze: async (file) => { calls.analyze.push(file); return { id: `an-${++n}` }; },
    plan: async (analysisId, opts) => {
      calls.plan.push({ analysisId, opts });
      const styleId = opts.styleId || 'hype';
      return {
        id: `plan-${++n}`,
        styleId,
        styleName: (styles.find((s) => s.id === styleId) || {}).name || styleId,
        hook: 'Wait for the boss',
        segments: [{ start: 0, duration: 2, speed: 1.5, zoom: 1.3 }, { start: 2, duration: 3, speed: 0.5, zoom: 1 }],
        music: { mood: 'tense' },
        durationSec: 5,
      };
    },
    render: async (planId, onProgress) => {
      calls.render.push(planId);
      onProgress({ percent: 50, message: 'half way' });
      return { editId: `ed-${++n}` };
    },
    get: async (id) => ({ id, output: path.join(process.env.TMPDIR || '/tmp', `${id}.mp4`), title: 'Boss edit' }),
    list: async () => [],
    history: async () => [],
    styles: async () => styles,
    feedback: async (editId, fields) => { calls.feedback.push({ editId, fields }); return { ok: true }; },
    cancel: async () => true,
    exportTrainingSet: async () => ({ path: '/tmp/training.jsonl' }),
  };
  return { editor, calls, createEditor: () => editor };
}

const lastUserText = (body) => {
  const users = (body.messages || []).filter((m) => m.role === 'user');
  return users.length ? String(users[users.length - 1].content) : '';
};
const isTitleRequest = (body) => String((body.messages && body.messages[0] && body.messages[0].content) || '').startsWith('Write a 3-6 word title');
const toolCall = (name, args) => ({ message: { role: 'assistant', content: '', tool_calls: [{ function: { name, arguments: args } }] } });
const sayText = (text) => ({ message: { role: 'assistant', content: text } });

// The app notes a recording when it is picked or dropped; tests do the same before starting an edit.
async function startFrom(core, dataDir, name) {
  const file = writeRecording(dataDir, name);
  await core.editor.noteFile(file, 'app');
  return core.editor.startEdit({ file });
}

async function waitFor(check, ms = 4000) {
  const started = Date.now();
  while (!check()) {
    if (Date.now() - started > ms) throw new Error('timed out waiting');
    await new Promise((r) => setTimeout(r, 15));
  }
}

async function coreWith(url, fake, extra = {}) {
  const dataDir = tmpDir('editor-int');
  const events = [];
  const logger = extra.logger || quiet;
  const core = createCore({
    dataDir,
    logger,
    editorModule: { createEditor: fake.createEditor },
    onEditorEvent: (evt) => events.push(evt),
    editorWatch: extra.editorWatch,
  });
  await core.store.updateSettings({ ollamaUrl: url, gameName: 'Monkee Mystery' });
  return { core, dataDir, events };
}

function writeRecording(dir, name) {
  fs.mkdirSync(dir, { recursive: true });
  const file = path.join(dir, name);
  fs.writeFileSync(file, 'not really an mp4, but the editor is fake');
  return file;
}

test('edit_video plans from the most recent recording and asks before rendering', async () => {
  const fake = fakeEditor();
  const ollama = await startFakeOllama((body, res) => {
    if (isTitleRequest(body)) return sendJson(res, sayText('Edit a boss clip'));
    if (hasToolMessage(body)) return sendJson(res, sayText('Planned: "Wait for the boss", 2 segments, 5 s. Render it?'));
    return sendJson(res, toolCall('edit_video', { request: 'edit this for posting' }));
  });
  const { core, dataDir } = await coreWith(ollama.url, fake);
  try {
    const file = writeRecording(dataDir, 'chat-clip.mp4');
    await core.editor.noteFile(file, 'chat');
    const conv = await core.conversations.create({ skills: [] });
    const out = await core.agent.send(conv.id, 'edit this for posting');
    assert.equal(fake.calls.analyze.length, 1);
    assert.equal(fake.calls.analyze[0], file);
    assert.equal(fake.calls.plan.length, 1);
    assert.equal(fake.calls.render.length, 0, 'nothing renders before the owner says yes');
    assert.match(out.messages[out.messages.length - 1].content, /Render it\?/);
    // The tool result handed back to the model says it is not rendered.
    const toolResult = ollama.requests.find(hasToolMessage).messages.find((m) => m.role === 'tool');
    assert.match(toolResult.content, /"rendering":false/);
  } finally {
    await core.dispose();
    await ollama.close();
  }
});

test('edit_video refuses a file the owner did not give (no arbitrary paths)', async () => {
  const fake = fakeEditor();
  const ollama = await startFakeOllama((body, res) => sendJson(res, sayText('ok')));
  const { core } = await coreWith(ollama.url, fake);
  try {
    await assert.rejects(core.editor.startEdit({ file: '/etc/passwd' }), /I can only edit recordings/);
    await assert.rejects(core.editor.startEdit({ file: 'missing-clip.mp4' }), /cannot find the recording/);
    assert.equal(fake.calls.analyze.length, 0);
  } finally {
    await core.dispose();
    await ollama.close();
  }
});

test('render_edit refuses without the owner\'s yes, and renders on yes', async () => {
  const fake = fakeEditor();
  let planId = '';
  const ollama = await startFakeOllama((body, res) => {
    if (isTitleRequest(body)) return sendJson(res, sayText('Render a plan'));
    if (hasToolMessage(body)) return sendJson(res, sayText('Done.'));
    return sendJson(res, toolCall('render_edit', { planId }));
  });
  const { core, dataDir, events } = await coreWith(ollama.url, fake);
  try {
    const started = await startFrom(core, dataDir, 'raw.mp4');
    planId = started.planId;
    const conv = await core.conversations.create({ skills: [] });

    await core.agent.send(conv.id, 'render it please');
    assert.equal(fake.calls.render.length, 0, 'a request that is not a whole-message yes does not render');
    const refused = ollama.requests.filter(hasToolMessage).map((b) => b.messages.find((m) => m.role === 'tool').content);
    assert.ok(refused.some((c) => /needsConfirmation/.test(c)), 'the tool says the owner must say yes');

    await core.agent.send(conv.id, 'yes');
    await waitFor(() => fake.calls.render.length === 1);
    assert.equal(fake.calls.render[0], planId);
    await waitFor(() => events.some((e) => e.type === 'done'));
    const done = events.find((e) => e.type === 'done');
    assert.equal(done.planId, planId);
    assert.match(done.editId, /^ed-/);
  } finally {
    await core.dispose();
    await ollama.close();
  }
});

test('rate_edit maps "that was perfect" to a 5 (fake model tool call) on the last edit', async () => {
  const fake = fakeEditor();
  const ollama = await startFakeOllama((body, res) => {
    if (isTitleRequest(body)) return sendJson(res, sayText('Rate an edit'));
    if (hasToolMessage(body)) return sendJson(res, sayText('Saved. Thanks.'));
    if (/perfect/i.test(lastUserText(body))) {
      return sendJson(res, toolCall('rate_edit', { rating: 5, notes: 'that was perfect' }));
    }
    return sendJson(res, sayText('ok'));
  });
  const { core, dataDir, events } = await coreWith(ollama.url, fake);
  try {
    const started = await startFrom(core, dataDir, 'raw.mp4');
    await core.editor.renderPlan(started.planId);
    await waitFor(() => events.some((e) => e.type === 'done'));
    const editId = events.find((e) => e.type === 'done').editId;

    const conv = await core.conversations.create({ skills: [] });
    await core.agent.send(conv.id, 'that was perfect');
    assert.equal(fake.calls.feedback.length, 1);
    assert.equal(fake.calls.feedback[0].editId, editId, 'no editId given: the last edit is rated');
    assert.equal(fake.calls.feedback[0].fields.rating, 5);
  } finally {
    await core.dispose();
    await ollama.close();
  }
});

test('restyle_edit re-plans with a different style', async () => {
  const fake = fakeEditor();
  const ollama = await startFakeOllama((body, res) => sendJson(res, sayText('ok')));
  const { core, dataDir } = await coreWith(ollama.url, fake);
  try {
    const first = await startFrom(core, dataDir, 'raw.mp4');
    const firstStyle = fake.calls.plan[0].opts.styleId;
    assert.ok(firstStyle, 'auto style picks one of the listed styles');

    const again = await core.editor.restyle(first.planId, {});
    assert.equal(fake.calls.plan.length, 2);
    const secondStyle = fake.calls.plan[1].opts.styleId;
    assert.notEqual(secondStyle, firstStyle, 'restyle calls plan with a different style');
    assert.equal(again.previousPlanId, first.planId);
    assert.equal(fake.calls.render.length, 0, 'restyle renders nothing');

    await assert.rejects(core.editor.restyle(first.planId, { style: 'Nope' }), /Unknown style/);
  } finally {
    await core.dispose();
    await ollama.close();
  }
});

test('Telegram: a video over 20 MB gets the watch-folder message; a smaller one is handed to the agent', async () => {
  const replies = [];
  const downloads = [];
  let handed = null;
  const telegram = {
    downloadFile: async (id, opts) => { downloads.push({ id, opts }); return Buffer.from('video bytes'); },
    sendOwner: async (t) => { replies.push(t); },
  };
  const watchNote = 'Drop the file into the watch folder instead: /data/editor/watch.';
  const bot = createTelegramBot({
    telegram,
    handler: async (args) => { handed = args; return { handled: true }; },
    largeFileNote: async () => watchNote,
  });

  const big = await bot.handleOwnerMessage({ chat: { id: 1 }, caption: 'edit this', video: { file_id: 'big', file_size: 25 * MB, file_name: 'big.mp4' } });
  assert.equal(big.reason, 'too-large');
  assert.equal(downloads.length, 0, 'a file over 20 MB is never downloaded');
  assert.equal(handed, null);
  assert.match(replies[0], /watch folder/);
  assert.match(replies[0], /\/data\/editor\/watch/);

  await bot.handleOwnerMessage({ chat: { id: 1 }, caption: 'edit this for posting', video: { file_id: 'small', file_size: 5 * MB, file_name: 'raw.mp4', mime_type: 'video/mp4' } });
  assert.equal(downloads.length, 1);
  assert.equal(downloads[0].opts.maxBytes, 20 * MB);
  assert.equal(handed.channel, 'telegram');
  assert.equal(handed.text, 'edit this for posting');
  assert.equal(handed.upload.filename, 'raw.mp4');
  assert.equal(handed.upload.buffer.toString(), 'video bytes');
});

test('Discord: an owner video over the attachment limit gets the watch-folder message', async () => {
  const sent = [];
  let handed = null;
  const client = { user: { id: 'bot', username: 'mm' } };
  const bot = createDiscordBot({
    getSettings: async () => ({ discordOwnerUserId: '555', discordGuildId: '' }),
    handler: async (args) => { handed = args; return { handled: true }; },
    logger: quiet,
    fetchImpl: async () => ({ ok: true, status: 200, headers: new Map(), arrayBuffer: async () => new Uint8Array([1, 2, 3]).buffer }),
    largeFileNote: async () => 'Too big for Discord. Use the watch folder.',
    clientFactory: () => ({ user: client.user }),
  });
  const channel = { send: async ({ content }) => { sent.push(content); return { id: `m${sent.length}` }; } };
  const attachments = new Map([['a1', { url: 'https://cdn.example/big.mp4', name: 'big.mp4', contentType: 'video/mp4', size: 30 * MB }]]);
  const r = await bot.handleMessage({ author: { id: '555', bot: false }, content: 'edit this', attachments, channel, flags: 0 });
  assert.equal(r.reason, 'too-large');
  assert.equal(handed, null);
  assert.match(sent[0], /watch folder/);

  const small = new Map([['a2', { url: 'https://cdn.example/raw.mp4', name: 'raw.mp4', contentType: 'video/mp4', size: 1000 }]]);
  await bot.handleMessage({ author: { id: '555', bot: false }, content: 'edit this', attachments: small, channel, flags: 0 });
  assert.equal(handed.upload.filename, 'raw.mp4');
  assert.equal(handed.upload.buffer.length, 3);
  assert.equal(handed.text, 'edit this');
});

test('remote upload: saved to the inbox, logged, noted, and edited on the next message', async () => {
  const fake = fakeEditor();
  const logger = capturingLogger();
  const ollama = await startFakeOllama((body, res) => {
    if (isTitleRequest(body)) return sendJson(res, sayText('Edit a clip'));
    if (hasToolMessage(body)) return sendJson(res, sayText('Planned: "Wait for the boss". Render it?'));
    return sendJson(res, toolCall('edit_video', {}));
  });
  const { core, dataDir } = await coreWith(ollama.url, fake, { logger });
  try {
    const replies = [];
    const reply = async (t) => { replies.push(t); };
    const upload = { buffer: Buffer.from('video bytes'), filename: 'raw clip.mp4', mime: 'video/mp4' };

    await core.remote.handleMessage({ channel: 'telegram', ownerId: '42', text: '', upload, reply });
    assert.match(replies[0], /^Saved /);
    assert.match(replies[0], /edit this for posting/);
    assert.equal(fake.calls.analyze.length, 0, 'no edit without a request');

    const inbox = path.join(dataDir, 'editor', 'inbox');
    const saved = fs.readdirSync(inbox);
    assert.equal(saved.length, 1);
    assert.match(saved[0], /raw_clip\.mp4$/);

    const r = await core.remote.handleMessage({ channel: 'telegram', ownerId: '42', text: 'edit this for posting', upload, reply });
    assert.equal(r.handled, true);
    assert.equal(fake.calls.analyze.length, 1);
    assert.equal(path.dirname(fake.calls.analyze[0]), inbox, 'the uploaded file is the recording that was edited');
    assert.match(replies[replies.length - 1], /Render it\?/);

    const uploadLogs = logger.lines.filter((l) => l.msg === 'remote: upload');
    assert.equal(uploadLogs.length, 2, 'every remote upload is logged');
    assert.ok(uploadLogs.every((l) => l.meta.uploadId && l.meta.channel === 'telegram'));
    const editorLogs = logger.lines.filter((l) => l.msg === 'editor: planned');
    assert.equal(editorLogs.length, 1);
  } finally {
    await core.dispose();
    await ollama.close();
  }
});

test('remote upload: a file that is not a video is refused with a reply', async () => {
  const fake = fakeEditor();
  const ollama = await startFakeOllama((body, res) => sendJson(res, sayText('ok')));
  const { core } = await coreWith(ollama.url, fake);
  try {
    const replies = [];
    const r = await core.remote.handleMessage({
      channel: 'discord', ownerId: '9', text: 'edit this',
      upload: { buffer: Buffer.from('hello'), filename: 'notes.txt', mime: 'text/plain' },
      reply: async (t) => replies.push(t),
    });
    assert.equal(r.reason, 'save-failed');
    assert.match(replies[0], /Send a video file/);
    assert.equal(fake.calls.analyze.length, 0);
  } finally {
    await core.dispose();
    await ollama.close();
  }
});

test('watch folder: a stable file is queued once, and a file already there is not', async () => {
  const dir = tmpDir('watch-unit');
  fs.writeFileSync(path.join(dir, 'already-there.mp4'), 'old');
  const ready = [];
  const intake = createIntake({ dir, stableMs: 150, debounceMs: 20, onReady: (p) => ready.push(path.basename(p)) });
  intake.start();
  try {
    const file = path.join(dir, 'raw.mp4');
    // A recording still being copied: the size keeps changing, so nothing is queued yet.
    fs.writeFileSync(file, 'a');
    for (let i = 0; i < 6; i++) {
      await new Promise((r) => setTimeout(r, 40));
      fs.appendFileSync(file, 'b');
    }
    assert.deepEqual(ready, [], 'a partial file is not queued');
    await waitFor(() => ready.length === 1, 3000);
    assert.deepEqual(ready, ['raw.mp4']);

    // More events for the same file (and a rescan) do not queue it again.
    fs.appendFileSync(file, 'c');
    intake.scan();
    await new Promise((r) => setTimeout(r, 400));
    assert.deepEqual(ready, ['raw.mp4'], 'queued once');
  } finally {
    intake.stop();
  }
});

test('watch folder through the core: a dropped recording is planned, not rendered', async () => {
  const fake = fakeEditor();
  const ollama = await startFakeOllama((body, res) => sendJson(res, sayText('ok')));
  const { core, dataDir, events } = await coreWith(ollama.url, fake, { editorWatch: { stableMs: 150, debounceMs: 20 } });
  try {
    await core.editor.start();
    const watchDir = path.join(dataDir, 'editor', 'watch');
    writeRecording(watchDir, 'dropped.mp4');
    await waitFor(() => fake.calls.plan.length === 1, 4000);
    assert.equal(fake.calls.analyze.length, 1);
    assert.equal(fake.calls.render.length, 0, 'auto render is off: the watch folder only plans');
    assert.ok(events.some((e) => e.type === 'watch' && e.file === 'dropped.mp4'));
    const plans = await core.editor.recentPlans(5);
    assert.equal(plans.length, 1);
    assert.equal(plans[0].fileName, 'dropped.mp4');
    assert.equal(plans[0].rendered, false);
  } finally {
    await core.dispose();
    await ollama.close();
  }
});

test('the core works without the editor module, and the editor tools say so', async () => {
  const dataDir = tmpDir('no-editor');
  const core = createCore({ dataDir, logger: quiet, editorModule: { createEditor() { throw new Error('the editor module is missing'); } } });
  try {
    const status = await core.editor.status();
    assert.equal(status.available, false);
    assert.match(status.reason, /missing/);
    await assert.rejects(core.editor.startEdit({ file: '/x.mp4' }), /not available/);
    assert.deepEqual(await core.editor.styles(), []);
    assert.deepEqual(await core.editor.list(), []);
    // Everything else still answers.
    assert.equal(typeof (await core.store.getSettings()).gameName, 'string');
  } finally {
    await core.dispose();
  }
});

test('settings: editor defaults, validation and the auto-render flag', async () => {
  const dir = tmpDir('editor-settings');
  const store = createStore({ dataDir: dir });
  const s = await store.getSettings();
  assert.equal(s.editorDefaultPlatform, 'tiktok');
  assert.equal(s.editorAutoRender, false);
  assert.equal(s.musicDir, '');
  assert.equal(s.editorWatchDir, '');

  await store.updateSettings({ editorDefaultPlatform: ' YouTube_Shorts ', editorAutoRender: 'true', musicDir: '/music/free', editorWatchDir: '/rec' });
  const u = await store.getSettings();
  assert.equal(u.editorDefaultPlatform, 'youtube_shorts');
  assert.equal(u.editorAutoRender, true);
  assert.equal(u.musicDir, '/music/free');
  assert.equal(u.editorWatchDir, '/rec');

  await assert.rejects(store.updateSettings({ editorDefaultPlatform: 'bad platform!' }), /short platform name/);
  await store.updateSettings({ editorDefaultPlatform: '' });
  assert.equal((await store.getSettings()).editorDefaultPlatform, 'tiktok');
});

test('the agent offers the editor tools and keeps the existing ones', () => {
  const { TOOLS } = require('../src/core/agent');
  const names = TOOLS.map((t) => t.function.name);
  for (const n of ['edit_video', 'render_edit', 'restyle_edit', 'rate_edit', 'list_edit_styles']) assert.ok(names.includes(n), n);
  for (const n of ['make_video', 'render_video', 'list_leads', 'post_announcement', 'get_settings']) assert.ok(names.includes(n), n);
  const rate = TOOLS.find((t) => t.function.name === 'rate_edit').function.parameters;
  assert.deepEqual(rate.required, ['rating']);
  assert.equal(rate.properties.rating.maximum, 5);
});
