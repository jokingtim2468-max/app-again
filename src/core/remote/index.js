'use strict';

// Remote agent controller: starts and stops the listeners (Telegram long-poll through triggers,
// and the Discord bot). start()/stop() persist remoteAgentEnabled; resume() only starts listeners,
// which is what the app does on launch. dispose uses stopListeners() so quitting keeps the flag.
function createRemote({ store, triggers, discordBot, getSettings, getVoiceStatus, logger }) {
  let listening = false;
  let startErrors = {};

  async function startListeners() {
    const s = await getSettings();
    startErrors = {};
    await triggers.start();
    if (s.discordBotToken && s.discordOwnerUserId) {
      try {
        await discordBot.start();
      } catch (err) {
        startErrors.discord = err.message;
        logger && logger.warn('remote: discord did not start', { error: err.message });
      }
    }
    listening = true;
    return status();
  }

  async function stopListeners() {
    await discordBot.stop();
    await triggers.stop();
    listening = false;
    return status();
  }

  async function start() {
    await store.updateSettings({ remoteAgentEnabled: true });
    return startListeners();
  }

  async function stop() {
    await store.updateSettings({ remoteAgentEnabled: false });
    return stopListeners();
  }

  async function resume() {
    const s = await getSettings();
    if (s.remoteAgentEnabled) return startListeners();
    return status();
  }

  async function status() {
    const s = await getSettings();
    const t = await triggers.status();
    const d = discordBot.status();
    let voice;
    try {
      voice = await getVoiceStatus();
    } catch (err) {
      voice = { available: false, reason: err.message };
    }
    return {
      listening,
      enabled: Boolean(s.remoteAgentEnabled),
      telegram: {
        configured: Boolean(s.telegramBotToken && s.telegramOwnerChatId),
        polling: Boolean(listening && t.running && s.telegramBotToken && s.telegramOwnerChatId)
      },
      discord: {
        configured: Boolean(s.discordBotToken && s.discordOwnerUserId),
        online: Boolean(d.online),
        username: d.username,
        lastError: startErrors.discord || d.lastError || ''
      },
      voice,
      whisperModel: s.whisperModel,
      whisperLanguage: s.whisperLanguage
    };
  }

  return { start, stop, resume, status, startListeners, stopListeners };
}

module.exports = { createRemote };
