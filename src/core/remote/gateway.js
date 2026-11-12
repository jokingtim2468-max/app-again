'use strict';
const fs = require('node:fs');
const path = require('node:path');
const { writeAtomic } = require('../store');

const CHANNEL_TITLES = { telegram: 'Remote: Telegram', discord: 'Remote: Discord' };

// Routes owner messages from Telegram or Discord into the agent.
//  - One conversation per channel + owner, saved through conversations (so it shows in the sidebar).
//  - Voice notes are transcribed first, and the transcript is echoed as "heard: ...".
//  - Messages for the same conversation run one after another (per-conversation lock).
// Bots call handleMessage({channel, ownerId, text?, audio?: {buffer, mime, filename}, reply}).
function createGateway({ dataDir, conversations, skills, agent, getVoice, logger }) {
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

  async function handleMessage({ channel, ownerId, text = '', audio = null, reply } = {}) {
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
    if (!message) return { handled: false, reason: 'empty' };

    const convId = await conversationFor(channel, String(ownerId));
    return serialize(convId, async () => {
      try {
        const out = await agent.send(convId, message, { skills: await skills.defaultIds(), channel });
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

  return { handleMessage, conversationFor };
}

module.exports = { createGateway, CHANNEL_TITLES };
