'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { writeAtomic } = require('../store');

const CHANNEL_TITLES = { telegram: 'Remote: Telegram', discord: 'Remote: Discord' };

// Routes owner messages from Telegram or Discord into the agent.
//  - One conversation per channel + owner, saved through conversations (so it shows in the sidebar).
//  - Voice notes are transcribed first, and the transcript is echoed as "heard: ...".
//  - Messages for the same conversation run one after another (per-conversation lock).
// Bots call handleMessage({channel, ownerId, text?, audio?: {buffer, mime, filename}, upload?: {buffer, filename, mime}, reply}).
// An upload (a video) is saved by the editing service and sent to the agent as "[attached video: name]".
function createGateway({ dataDir, conversations, skills, agent, getVoice, editing, logger }) {
  if (!dataDir) throw new Error('createGateway: dataDir is required');
  const mapFile = path.join(dataDir, 'remote', 'conversations.json');
  const locks = new Map();
  let mapChain = Promise.resolve();

  async function readMap() {
    try {
      const v = JSON.parse(await fs.promises.readFile(mapFile, 'utf8'));
      return v && typeof v === 'object' && !Array.isArray(v) ? v : {};
    } catch {
      return {};
    }
  }

  // Serialized so two first messages cannot create two conversations for one owner.
  function conversationFor(channel, ownerId) {
    if (!CHANNEL_TITLES[channel]) throw new Error('unknown remote channel');
    const key = `${channel}:${ownerId}`;
    const run = mapChain.catch(() => {}).then(async () => {
      const map = await readMap();
      if (map[key]) {
        const existing = await conversations.get(map[key]).catch(() => null);
        if (existing) return existing.id;
      }
      const conv = await conversations.create({ title: CHANNEL_TITLES[channel], skills: await skills.defaultIds() });
      map[key] = conv.id;
      await writeAtomic(mapFile, JSON.stringify(map, null, 2));
      return conv.id;
    });
    mapChain = run.catch(() => {});
    return run;
  }

  function serialize(convId, fn) {
    const prev = locks.get(convId) || Promise.resolve();
    const run = prev.catch(() => {}).then(fn);
    locks.set(convId, run.catch(() => {}));
    return run;
  }

  // Adds a note to the owner's remote conversation (used when an edit is delivered, so a rating reply has context).
  async function appendNote(channel, ownerId, text) {
    if (!CHANNEL_TITLES[channel]) return;
    const convId = await conversationFor(channel, String(ownerId));
    await conversations.appendMessages(convId, [{ role: 'assistant', content: String(text) }]);
  }

  async function handleMessage({ channel, ownerId, text = '', audio = null, upload = null, reply } = {}) {
    if (!CHANNEL_TITLES[channel]) throw new Error('unknown remote channel');
    if (ownerId === undefined || ownerId === null || ownerId === '') throw new Error('ownerId is required');
    const say = async (t) => {
      if (typeof reply !== 'function') return;
      try {
        await reply(String(t));
      } catch (err) {
        logger && logger.warn('remote: reply failed', { channel, error: err.message });
      }
    };

    let message = String(text || '').trim();
    if (audio) {
      const voice = typeof getVoice === 'function' ? getVoice() : null;
      if (!voice) {
        await say('Voice notes are not available: the local speech model is not installed. Send text instead.');
        return { handled: false, reason: 'no-voice' };
      }
      let heard = '';
      try {
        const r = await voice.transcribe(audio.buffer, { mime: audio.mime, filename: audio.filename });
        heard = String((r && r.text) || '').trim();
      } catch (err) {
        logger && logger.warn('remote: transcription failed', { channel, error: err.message });
        await say(`Could not transcribe that voice note: ${err.message}`);
        return { handled: false, reason: 'transcribe-failed' };
      }
      if (!heard) {
        await say('🎙️ I could not hear any speech in that voice note.');
        return { handled: false, reason: 'empty-transcript' };
      }
      await say(`🎙️ heard: ${heard}`);
      message = heard;
    }
    let attachment = null;
    if (upload) {
      if (!editing) {
        await say('Video editing is not available in this build.');
        return { handled: false, reason: 'no-editor' };
      }
      let saved;
      try {
        saved = await editing.saveUpload({ channel, buffer: upload.buffer, filename: upload.filename, mime: upload.mime });
      } catch (err) {
        logger && logger.warn('remote: upload refused', { channel, error: err.message });
        await say(`Could not save that video: ${err.message}`);
        return { handled: false, reason: 'save-failed' };
      }
      logger && logger.info('remote: upload', { channel, uploadId: saved.uploadId, file: saved.name, hasRequest: Boolean(message) });
      if (!message) {
        await say(`Saved ${saved.name}. Tell me what to do with it, for example "edit this for posting".`);
        return { handled: true, reason: 'saved', file: saved.name };
      }
      message = `${message}\n[attached video: ${saved.name}]`;
      attachment = { path: saved.path, name: saved.name };
    }
    if (!message) return { handled: false, reason: 'empty' };

    const convId = await conversationFor(channel, String(ownerId));
    return serialize(convId, async () => {
      try {
        const out = await agent.send(convId, message, { skills: await skills.defaultIds(), channel, attachment });
        const last = [...out.messages].reverse().find((m) => m.role === 'assistant' && String(m.content || '').trim());
        const answer = last ? String(last.content) : 'Done.';
        await say(answer);
        return { handled: true, conversationId: convId, reply: answer };
      } catch (err) {
        logger && logger.warn('remote: agent failed', { channel, error: err.message });
        await say(`Something went wrong: ${err.message}`);
        return { handled: false, conversationId: convId, reason: 'agent-failed' };
      }
    });
  }

  return { handleMessage, conversationFor, appendNote };
}

module.exports = { createGateway, CHANNEL_TITLES };
