'use strict';

const MAX_AUDIO_BYTES = 20 * 1024 * 1024;
// Bot API getFile downloads are capped at 20 MB, so larger recordings go through the watch folder.
const MAX_UPLOAD_BYTES = 20 * 1024 * 1024;
const VIDEO_NAME_RE = /\.(mp4|mov|mkv|webm|m4v)$/i;

function isVideoDocument(doc) {
  if (!doc) return false;
  return String(doc.mime_type || '').toLowerCase().startsWith('video/') || VIDEO_NAME_RE.test(String(doc.file_name || ''));
}

// Telegram side of the remote agent. The long-poll lives in announce/triggers.js, which has already
// checked that the sender is the owner chat before it calls handleOwnerMessage.
// largeFileNote(platform) -> text for a file that is too big to download (the watch-folder message).
function createTelegramBot({ telegram, handler, logger, largeFileNote, uploadLimit = MAX_UPLOAD_BYTES }) {
  if (typeof handler !== 'function') throw new Error('createTelegramBot: handler is required');

  async function handleVideoUpload(msg, media, ownerId, reply) {
    const size = Number(media.file_size) || 0;
    if (size > uploadLimit) {
      const note = typeof largeFileNote === 'function'
        ? await largeFileNote('telegram')
        : 'That video is over 20 MB. Drop it into the watch folder instead.';
      await reply(note);
      return { handled: false, reason: 'too-large' };
    }
    let buffer;
    try {
      buffer = await telegram.downloadFile(media.file_id, { maxBytes: uploadLimit });
    } catch (err) {
      logger && logger.warn('telegram: video download failed', { error: err.message });
      await reply(`Could not download that video: ${err.message}`);
      return { handled: false, reason: 'download-failed' };
    }
    const mime = String(media.mime_type || 'video/mp4');
    return handler({
      channel: 'telegram',
      ownerId,
      text: String(msg.caption || '').trim(),
      upload: { buffer, filename: media.file_name || 'video.mp4', mime, kind: 'video' },
      reply
    });
  }

  async function handleOwnerMessage(msg) {
    const ownerId = String(msg.chat && msg.chat.id);
    const reply = (t) => telegram.sendOwner(t);

    if (typeof msg.text === 'string' && msg.text.trim()) {
      return handler({ channel: 'telegram', ownerId, text: msg.text, reply });
    }

    if (msg.video) return handleVideoUpload(msg, msg.video, ownerId, reply);
    if (msg.document) {
      if (isVideoDocument(msg.document)) return handleVideoUpload(msg, msg.document, ownerId, reply);
      if (!msg.voice && !msg.audio) {
        await reply('To edit a recording, send it as a video (mp4, mov, mkv or webm).');
        return { handled: false, reason: 'not-video' };
      }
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
