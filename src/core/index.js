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

const childOf = (logger, scope) => (logger && typeof logger.child === 'function' ? logger.child(scope) : logger);

// Creates every core service. All service methods are async and return JSON-serializable data.
// Triggers are not started here: call core.announce.triggers.start() from the shell.
function createCore({ dataDir, logger: externalLogger, fetchImpl } = {}) {
  if (!dataDir || typeof dataDir !== 'string') throw new Error('createCore: dataDir is required');
  fs.mkdirSync(dataDir, { recursive: true });

  const baseLogger = externalLogger || createLogger({ dataDir });
  const store = createStore({ dataDir, logger: childOf(baseLogger, 'store') });
  const getSettings = () => store.getSettings();

  const llm = createLlm({ getSettings, logger: childOf(baseLogger, 'llm'), fetchImpl });
  const scoring = createScoring({ store, getSettings });
  const leads = createLeads({ store, getSettings, logger: childOf(baseLogger, 'leads'), fetchImpl });
  const drafts = createDrafts({ store, llm, getSettings, logger: childOf(baseLogger, 'drafts') });

  const discordWebhook = createDiscordWebhook({ getSettings, logger: childOf(baseLogger, 'discord'), fetchImpl });
  const telegram = createTelegram({ getSettings, logger: childOf(baseLogger, 'telegram'), fetchImpl });
  const email = createEmail({ getSettings, logger: childOf(baseLogger, 'email') });
  const triggers = createTriggers({
    store, llm, getSettings,
    announce: { discordWebhook, telegram, email },
    logger: childOf(baseLogger, 'triggers')
  });

  const conversations = createConversations({ dataDir, logger: childOf(baseLogger, 'conversations') });
  const skills = createSkills({ dataDir, logger: childOf(baseLogger, 'skills') });
  const agent = createAgent({
    store, llm, getSettings, conversations, skills, leads, drafts, triggers,
    logger: childOf(baseLogger, 'agent')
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
      send: async (conversationId, text, opts) => agent.send(conversationId, text, opts),
      // Streaming: onEvent receives {type:'token'|'tool_call'|'tool_result'|'done'|'error'}.
      // Accepts a function as the 4th argument, so it is for the main process bridge only.
      sendStream: (conversationId, text, opts, onEvent) => agent.sendStream(conversationId, text, opts, onEvent)
    },
    // Page-side extractor script for the built-in browser (see leads/extractors.js).
    extractors: {
      script: async (hostname) => extractorScript(hostname)
    },
    dispose: async () => {
      await triggers.stop();
    }
  };
}

module.exports = { createCore };
