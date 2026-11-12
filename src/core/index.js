'use strict';
const fs = require('node:fs');
const { createLogger } = require('./logger');
const { createStore } = require('./store');
const { createLlm } = require('./llm');
const { createScoring } = require('./scoring');
const { createLeads } = require('./leads');
const { createDrafts } = require('./drafts');
const { createDiscordWebhook } = require('./announce/discordWebhook');
const { createTelegram } = require('./announce/telegram');
const { createEmail } = require('./announce/email');
const { createTriggers } = require('./announce/triggers');
const { createConversations } = require('./conversations');
const { createSkills } = require('./skills');
const { createAgent } = require('./agent');
const { extractorScript } = require('./leads/extractors');
const { createGateway } = require('./remote/gateway');
const { createTelegramBot } = require('./remote/telegramBot');
const { createDiscordBot } = require('./remote/discordBot');
const { createRemote } = require('./remote');
const { createVideo } = require('./video');
const { createEditing } = require('./editing');

const childOf = (logger, scope) => (logger && typeof logger.child === 'function' ? logger.child(scope) : logger);
// Upload limits for finished videos sent back to the owner in chat.
const TELEGRAM_VIDEO_MAX = 50 * 1024 * 1024;
const DISCORD_FILE_MAX = 25 * 1024 * 1024;

// Creates every core service. All service methods are async and return JSON-serializable data.
// Triggers are not started here: call core.remote.resume() or core.announce.triggers.start() from the shell.
// Options for tests: voice (a transcriber), discordClientFactory (a fake discord.js client), fetchImpl.
// Video options: videoRoot (the folder holding blender/run.py; the shell passes the unpacked path when
// packaged), onVideoEvent (receives {type:'record', record} as renders progress; the shell forwards it).
// Editor options: editorModule (tests: an object with createEditor; default: require('./editor')),
// onEditorEvent (receives {type:'progress'|'plan'|'done'|'watch'|'error', ...}; the shell forwards it).
function createCore({ dataDir, logger: externalLogger, fetchImpl, voice: voiceOverride, discordClientFactory, videoRoot, onVideoEvent, editorModule, onEditorEvent, editorWatch } = {}) {
  if (!dataDir || typeof dataDir !== 'string') throw new Error('createCore: dataDir is required');
  fs.mkdirSync(dataDir, { recursive: true });

  const baseLogger = externalLogger || createLogger({ dataDir });
  const store = createStore({ dataDir, logger: childOf(baseLogger, 'store') });
  const getSettings = () => store.getSettings();

  const llm = createLlm({ getSettings, logger: childOf(baseLogger, 'llm'), fetchImpl });
  const scoring = createScoring({ store, getSettings });
  const leads = createLeads({ store, getSettings, logger: childOf(baseLogger, 'leads'), fetchImpl });
  const drafts = createDrafts({ store, llm, getSettings, logger: childOf(baseLogger, 'drafts') });

  // Optional voice module (src/core/voice, built separately). The core works without it.
  let voice = null;
  let voiceLoadError = '';
  if (voiceOverride) {
    voice = voiceOverride;
  } else {
    try {
      const { createTranscriber } = require('./voice');
      voice = createTranscriber({ dataDir, logger: childOf(baseLogger, 'voice'), getSettings });
    } catch (err) {
      voice = null;
      voiceLoadError = err && err.message ? err.message : String(err);
      baseLogger.warn('voice module unavailable', { error: voiceLoadError });
    }
  }

  const discordWebhook = createDiscordWebhook({ getSettings, logger: childOf(baseLogger, 'discord'), fetchImpl });
  const telegram = createTelegram({ getSettings, logger: childOf(baseLogger, 'telegram'), fetchImpl });
  const email = createEmail({ getSettings, logger: childOf(baseLogger, 'email') });

  // Remote bots hand owner messages to the gateway. The gateway is created below, so these
  // handlers look it up at call time.
  let gateway = null;
  // Set below, before any bot can receive a message. Only read when a file is too large to download.
  let editing = null;
  const largeFileNote = (platform) => (editing
    ? editing.largeFileNote(platform)
    : 'That video is too large to download. Drop it into the watch folder instead.');
  const discordBot = createDiscordBot({
    getSettings,
    logger: childOf(baseLogger, 'discord-bot'),
    fetchImpl,
    clientFactory: discordClientFactory,
    handler: (args) => gateway.handleMessage(args),
    largeFileNote
  });
  const telegramBot = createTelegramBot({
    telegram,
    logger: childOf(baseLogger, 'telegram-bot'),
    handler: (args) => gateway.handleMessage(args),
    largeFileNote
  });

  const triggers = createTriggers({
    store, llm, getSettings,
    announce: { discordWebhook, telegram, email, discordBot },
    logger: childOf(baseLogger, 'triggers'),
    onTelegramOwnerMessage: (msg) => telegramBot.handleOwnerMessage(msg)
  });

  // Finished renders for remote owners go back to the owner's chat; too-large files get a note with the path.
  async function fileSize(file) {
    try { return (await fs.promises.stat(file)).size; } catch (_) { return 0; }
  }
  async function deliverVideo(record) {
    const s = await getSettings();
    const channel = record.notify && record.notify.channel;
    const done = record.status === 'done';
    const size = done ? await fileSize(record.output) : 0;
    const note = done
      ? `Video ready: ${record.title}`
      : `Video ${record.status}: ${record.error || record.message || ''}`.trim();
    if (channel === 'telegram') {
      if (done && size > 0 && size <= TELEGRAM_VIDEO_MAX) {
        const r = await telegram.sendOwnerVideo(record.output, note);
        if (r.ok) return;
      }
      const why = done && size > TELEGRAM_VIDEO_MAX ? ' It is too large for Telegram (50 MB max).' : '';
      await telegram.sendOwner(done ? `${note}.${why} Saved at: ${record.output}` : note);
      return;
    }
    if (channel === 'discord') {
      if (!s.discordOwnerUserId || !discordBot.isOnline()) return;
      if (done && size > 0 && size <= DISCORD_FILE_MAX) {
        try {
          await discordBot.sendFileDM(s.discordOwnerUserId, record.output, note);
          return;
        } catch (_) { /* fall through to the note */ }
      }
      const why = done && size > DISCORD_FILE_MAX ? ' It is too large to attach (25 MB max).' : '';
      await discordBot.sendDM(s.discordOwnerUserId, done ? `${note}.${why} Saved at: ${record.output}` : note);
    }
  }

  // Video: plans, Blender renders, captions and exports (see src/core/video).
  const video = createVideo({
    dataDir,
    videoRoot,
    getSettings,
    llm,
    logger: childOf(baseLogger, 'video'),
    onEvent: onVideoEvent,
    deliver: (record) => deliverVideo(record)
  });

  // Editing (raw gameplay recordings). The editor module (src/core/editor) is loaded lazily, inside a
  // try/catch: without it, the editor tools and the Editor view report "not available" and nothing else changes.
  const loadEditor = async () => {
    const mod = editorModule || require('./editor');
    return mod.createEditor({
      dataDir,
      logger: childOf(baseLogger, 'editor'),
      llm,
      voice: voiceApi,
      getSettings
    });
  };
  editing = createEditing({
    dataDir,
    getSettings,
    logger: childOf(baseLogger, 'editing'),
    loadEditor,
    telegram,
    discordBot,
    appendRemoteNote: (channel, ownerId, text) => (gateway ? gateway.appendNote(channel, ownerId, text) : null),
    onEvent: (evt) => { if (typeof onEditorEvent === 'function') onEditorEvent(evt); },
    watchOptions: editorWatch || {}
  });

  const conversations = createConversations({ dataDir, logger: childOf(baseLogger, 'conversations') });
  const skills = createSkills({ dataDir, logger: childOf(baseLogger, 'skills') });
  const agent = createAgent({
    store, llm, getSettings, conversations, skills, leads, drafts, triggers, video, editing,
    remote: { discord: discordBot },
    logger: childOf(baseLogger, 'agent')
  });

  gateway = createGateway({
    dataDir, conversations, skills, agent, editing,
    getVoice: () => voice,
    logger: childOf(baseLogger, 'remote')
  });

  // A file attached in the app chat becomes the most recent recording ("this video" means it).
  const noteChatAttachment = async (opts) => {
    const att = opts && opts.attachment;
    if (!att || !att.path) return;
    try {
      await editing.noteFile(att.path, 'chat');
    } catch (err) {
      baseLogger.warn('editor: chat attachment not noted', { error: err.message });
    }
  };

  const voiceApi = {
    status: async () => {
      if (!voice) return { available: false, reason: voiceLoadError || 'voice module not installed' };
      return typeof voice.status === 'function' ? voice.status() : { available: true };
    },
    warmup: async () => {
      if (!voice || typeof voice.warmup !== 'function') return { ok: false, reason: 'voice module not installed' };
      return voice.warmup();
    },
    transcribe: async (buffer, opts) => {
      if (!voice) throw new Error('voice module not installed');
      return voice.transcribe(buffer, opts);
    }
  };

  const remote = createRemote({
    store, triggers, discordBot, getSettings,
    getVoiceStatus: () => voiceApi.status(),
    logger: childOf(baseLogger, 'remote')
  });

  // The logger handed to the UI: every method is async, as the IPC bridge expects.
  const logger = {
    debug: async (msg, meta) => baseLogger.debug(msg, meta),
    info: async (msg, meta) => baseLogger.info(msg, meta),
    warn: async (msg, meta) => baseLogger.warn(msg, meta),
    error: async (msg, meta) => baseLogger.error(msg, meta),
    getRecent: async (n) => (typeof baseLogger.getRecent === 'function' ? baseLogger.getRecent(n) : [])
  };

  return {
    logger,
    store: {
      getSettings: async () => getSettings(),
      updateSettings: async (patch) => store.updateSettings(patch),
      list: async (collection) => store.list(collection),
      get: async (collection, id) => store.get(collection, id),
      upsert: async (collection, item) => store.upsert(collection, item),
      patch: async (collection, id, fields) => store.patch(collection, id, fields),
      remove: async (collection, id) => store.remove(collection, id),
      // In-process only (main process): takes a function, so not for IPC.
      transact: store.transact
    },
    llm: {
      isAvailable: async () => llm.isAvailable(),
      listModels: async () => llm.listModels(),
      chat: async (system, user, opts) => llm.chat(system, user, opts),
      chatRaw: llm.chatRaw
    },
    leads,
    scoring: {
      explain: async (lead) => scoring.explain(lead),
      rescoreAll: async () => scoring.rescoreAll()
    },
    drafts: {
      generate: async (leadId, opts) => drafts.generate(leadId, opts),
      list: async (filter) => drafts.list(filter),
      get: async (id) => drafts.get(id),
      update: async (id, fields) => drafts.update(id, fields),
      setStatus: async (id, status) => drafts.setStatus(id, status),
      remove: async (id) => drafts.remove(id)
    },
    announce: {
      discordWebhook: { send: async (content) => discordWebhook.send(content), test: async () => discordWebhook.test() },
      telegram: {
        sendChannel: async (text) => telegram.sendChannel(text),
        sendOwner: async (text) => telegram.sendOwner(text),
        test: async () => telegram.test()
      },
      email: {
        send: async (msg) => email.send(msg),
        test: async () => email.test()
      },
      triggers: {
        start: async () => triggers.start(),
        stop: async () => triggers.stop(),
        status: async () => triggers.status(),
        submit: async (text, source) => triggers.submit({ text, source: source || 'manual' }),
        list: async (filter) => triggers.list(filter),
        get: async (id) => triggers.get(id),
        publish: async (id) => triggers.publish(id),
        reject: async (id) => triggers.reject(id),
        updateText: async (id, text) => triggers.updateText(id, text)
      }
    },
    conversations: {
      list: async () => conversations.list(),
      get: async (id) => conversations.get(id),
      create: async (opts) => {
        const defaults = opts && Array.isArray(opts.skills) ? opts.skills : await skills.defaultIds();
        return conversations.create({ title: opts && opts.title, skills: defaults });
      },
      rename: async (id, title) => conversations.rename(id, title),
      remove: async (id) => conversations.remove(id),
      search: async (query) => conversations.search(query)
    },
    skills: {
      list: async () => skills.list(),
      get: async (id) => skills.get(id),
      save: async (id, md) => skills.save(id, md),
      remove: async (id) => skills.remove(id)
    },
    agent: {
      send: async (conversationId, text, opts) => {
        await noteChatAttachment(opts);
        return agent.send(conversationId, text, opts);
      },
      // Streaming: onEvent receives {type:'token'|'tool_call'|'tool_result'|'done'|'error'}.
      // Accepts a function as the 4th argument, so it is for the main process bridge only.
      // opts.attachment ({path, name}) is a video the owner attached in the chat.
      sendStream: async (conversationId, text, opts, onEvent) => {
        await noteChatAttachment(opts);
        return agent.sendStream(conversationId, text, opts, onEvent);
      }
    },
    // Remote agent: Telegram and Discord listeners. handleMessage takes a reply function, so it is
    // in-process only (the bots call it); the UI uses start, stop, resume and status.
    remote: {
      start: async () => remote.start(),
      stop: async () => remote.stop(),
      resume: async () => remote.resume(),
      status: async () => remote.status(),
      handleMessage: async (args) => gateway.handleMessage(args)
    },
    // Optional speech-to-text (src/core/voice). status() reports available:false when it is missing.
    voice: voiceApi,
    // Monkey videos: plan (shot list, no render), renderPlan (queues Blender jobs), list/status/cancel/remove,
    // addCaptions and exportForPlatform (ffmpeg), readiness (what is set up). See docs/CORE.md.
    video: {
      plan: async (args) => video.plan(args),
      renderPlan: async (planId, opts) => video.renderPlan(planId, opts),
      list: async (filter) => video.list(filter),
      status: async (id) => video.status(id),
      cancel: async (id) => video.cancel(id),
      remove: async (id) => video.remove(id),
      addCaptions: async (id, lines) => video.addCaptions(id, lines),
      exportForPlatform: async (id, platform) => video.exportForPlatform(id, platform),
      readiness: async () => video.readiness(),
      paths: async () => video.paths()
    },
    // Video editor (raw recordings -> posts). Flows: startEdit (edit_video), renderPlan (render_edit, runs in
    // the background and emits progress), restyle, feedback (rate_edit). The editor module is optional:
    // status().available says whether it loaded. See docs/CORE.md.
    editor: {
      status: async () => editing.status(),
      overview: async () => editing.overview(),
      paths: async () => editing.paths(),
      start: async () => editing.start(),
      stop: async () => editing.stop(),
      styles: async () => editing.styles(),
      list: async () => editing.list(),
      get: async (id) => editing.get(id),
      history: async (n) => editing.history(n),
      learned: async () => editing.learned(),
      analyze: async (file) => editing.analyze(file),
      plan: async (analysisId, opts) => editing.plan(analysisId, opts),
      cancel: async (id) => editing.cancel(id),
      // Only the fields the app may set. The source is always 'app'.
      startEdit: async (args) => {
        const a = args && typeof args === 'object' ? args : {};
        return editing.startEdit({ file: a.file, platform: a.platform, request: a.request, style: a.style, source: 'app' });
      },
      renderPlan: async (planId) => editing.renderPlan(planId, { channel: '' }),
      restyle: async (planId, opts) => editing.restyle(planId, { style: opts && opts.style }),
      planView: async (planId) => editing.planView(planId),
      recentPlans: async (n) => editing.recentPlans(n),
      feedback: async (editId, fields) => editing.feedback(editId, fields),
      noteFile: async (file, source) => editing.noteFile(file, source),
      exportTrainingSet: async () => editing.exportTrainingSet()
    },
    // Page-side extractor script for the built-in browser (see leads/extractors.js).
    extractors: {
      script: async (hostname) => extractorScript(hostname)
    },
    dispose: async () => {
      await video.dispose();
      await editing.dispose();
      await remote.stopListeners();
    }
  };
}

module.exports = { createCore };
