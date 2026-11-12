'use strict';

const MAX_AUDIO_BYTES = 20 * 1024 * 1024;

// Telegram side of the remote agent. The long-poll lives in announce/triggers.js, which has already
// checked that the sender is the owner chat before it calls handleOwnerMessage.
function createTelegramBot({ telegram, handler, logger }) {
  if (typeof handler !== 'function') throw new Error('createTelegramBot: handler is required');

  async function handleOwnerMessage(msg) {
    const ownerId = String(msg.chat && msg.chat.id);
    const reply = (t) => telegram.sendOwner(t);

    if (typeof msg.text === 'string' && msg.text.trim()) {
      return handler({ channel: 'telegram', ownerId, text: msg.text, reply });
    }

    const media = msg.voice || msg.audio;
    if (!media || !media.file_id) return { handled: false, reason: 'unsupported' };
    if (media.file_size && Number(media.file_size) > MAX_AUDIO_BYTES) {
      await reply('That voice note is too large (20 MB max).');
      return { handled: false, reason: 'too-large' };
    }
    let buffer;
    try {
      buffer = await telegram.downloadFile(media.file_id, { maxBytes: MAX_AUDIO_BYTES });
    } catch (err) {
      logger && logger.warn('telegram: voice download failed', { error: err.message });
      await reply(`Could not download that voice note: ${err.message}`);
      return { handled: false, reason: 'download-failed' };
    }
    const isVoice = Boolean(msg.voice);
    return handler({
      channel: 'telegram',
      ownerId,
      audio: {
        buffer,
        mime: media.mime_type || (isVoice ? 'audio/ogg' : 'audio/mpeg'),
        filename: media.file_name || (isVoice ? 'voice.ogg' : 'audio.mp3')
      },
      reply
    });
  }

  return { handleOwnerMessage };
}

module.exports = { createTelegramBot, MAX_AUDIO_BYTES };
