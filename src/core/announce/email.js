'use strict';
const { redactText } = require('../logger');
const { oneLine } = require('../util');

function loadModule(name) {
  try {
    return require(name);
  } catch (err) {
    if (err.code === 'MODULE_NOT_FOUND') throw new Error(`${name} is not installed`);
    throw err;
  }
}

const normalizeAddr = (a) => String(a || '').trim().toLowerCase();

// ---- MIME helpers (pure, tested) ----

function splitHeaders(raw) {
  const m = /\r?\n\r?\n/.exec(raw);
  const headerText = m ? raw.slice(0, m.index) : raw;
  const body = m ? raw.slice(m.index + m[0].length) : '';
  const headers = {};
  let last = null;
  for (const line of headerText.split(/\r?\n/)) {
    if (/^[ \t]/.test(line) && last) { headers[last] += ' ' + line.trim(); continue; }
    const idx = line.indexOf(':');
    if (idx > 0) {
      last = line.slice(0, idx).trim().toLowerCase();
      headers[last] = line.slice(idx + 1).trim();
    }
  }
  return { headers, body };
}

function decodeBody(body, encoding) {
  const enc = String(encoding || '7bit').toLowerCase();
  if (enc === 'base64') return Buffer.from(body.replace(/\s+/g, ''), 'base64').toString('utf8');
  if (enc === 'quoted-printable') {
    // Escapes are raw bytes (UTF-8 may span several), so collect bytes and decode once.
    const parts = body.replace(/=\r?\n/g, '').split(/(=[0-9A-Fa-f]{2})/);
    return Buffer.concat(parts.map((p) => (/^=[0-9A-Fa-f]{2}$/.test(p)
      ? Buffer.from([parseInt(p.slice(1), 16)])
      : Buffer.from(p, 'utf8')))).toString('utf8');
  }
  return body;
}

// Drops quoted reply lines and everything after an "On ... wrote:" line.
function stripQuoted(text) {
  const lines = String(text).split(/\r?\n/);
  const out = [];
  for (const line of lines) {
    if (/^On .+wrote:\s*$/i.test(line.trim())) break;
    if (/^\s*>/.test(line)) continue;
    out.push(line);
  }
  return out.join('\n').trim();
}

// Returns the first text/plain part of a raw RFC 822 message (quoted replies removed).
function extractPlainText(raw) {
  const text = extractPart(String(raw ?? ''));
  return stripQuoted(text);
}

function extractPart(raw) {
  const { headers, body } = splitHeaders(raw.replace(/^\r?\n/, ''));
  const ct = headers['content-type'] || 'text/plain';
  if (/^multipart\//i.test(ct)) {
    const m = /boundary="?([^";]+)"?/i.exec(ct);
    if (!m) return '';
    for (const part of body.split('--' + m[1]).slice(1)) {
      if (part.startsWith('--')) break;
      const t = extractPart(part);
      if (t) return t;
    }
    return '';
  }
  if (/^text\/plain/i.test(ct)) return decodeBody(body, headers['content-transfer-encoding']);
  return '';
}

function createEmail({ getSettings, logger }) {
  // Sends one plain-text email. Never throws.
  async function send({ to, subject, text }) {
    const s = await getSettings();
    if (!s.smtp.host) return { ok: false, error: 'SMTP host is not set' };
    if (!to) return { ok: false, error: 'no recipient' };
    let transport;
    try {
      const nodemailer = loadModule('nodemailer');
      transport = nodemailer.createTransport({
        host: s.smtp.host,
        port: Number(s.smtp.port) || 587,
        secure: Number(s.smtp.port) === 465,
        auth: s.smtp.user ? { user: s.smtp.user, pass: s.smtp.pass } : undefined,
        connectionTimeout: 15000,
        greetingTimeout: 15000,
        socketTimeout: 30000
      });
      await transport.sendMail({
        from: s.smtp.from || s.smtp.user,
        to,
        subject: oneLine(subject, 200),
        text: String(text ?? '').slice(0, 20000)
      });
      return { ok: true };
    } catch (err) {
      logger && logger.warn('email send failed', { error: err.message });
      return { ok: false, error: redactText(err.message) };
    } finally {
      if (transport && transport.close) transport.close();
    }
  }

  // Fetches unseen mail from the allowed sender only, marks it seen, returns plain text.
  async function fetchCommands() {
    const s = await getSettings();
    const allowed = normalizeAddr(s.allowedEmailSender);
    if (!allowed || !s.imap.host || !s.imap.user) return [];
    const { ImapFlow } = loadModule('imapflow');
    const port = Number(s.imap.port) || 993;
    const client = new ImapFlow({
      host: s.imap.host,
      port,
      secure: port !== 143,
      auth: { user: s.imap.user, pass: s.imap.pass },
      logger: false,
      socketTimeout: 60000
    });
    await client.connect();
    const out = [];
    try {
      const lock = await client.getMailboxLock('INBOX');
      try {
        const found = await client.search({ seen: false, from: allowed }, { uid: true });
        const uids = Array.isArray(found) ? found : [];
        if (uids.length) {
          for await (const msg of client.fetch(uids, { uid: true, envelope: true, source: true }, { uid: true })) {
            const from = normalizeAddr(msg.envelope && msg.envelope.from && msg.envelope.from[0] && msg.envelope.from[0].address);
            if (from !== allowed) continue;
            const raw = msg.source ? msg.source.toString('utf8') : '';
            out.push({
              uid: msg.uid,
              from,
              subject: (msg.envelope && msg.envelope.subject) || '',
              text: extractPlainText(raw)
            });
          }
          await client.messageFlagsAdd(uids, ['\\Seen'], { uid: true });
        }
      } finally {
        lock.release();
      }
    } finally {
      await client.logout().catch(() => {});
    }
    return out;
  }

  // Checks SMTP and IMAP connectivity. Never throws.
  async function test() {
    const s = await getSettings();
    const result = { smtp: { ok: false }, imap: { ok: false } };
    try {
      const nodemailer = loadModule('nodemailer');
      const t = nodemailer.createTransport({ host: s.smtp.host, port: Number(s.smtp.port) || 587, secure: Number(s.smtp.port) === 465, auth: s.smtp.user ? { user: s.smtp.user, pass: s.smtp.pass } : undefined, connectionTimeout: 10000 });
      await t.verify();
      result.smtp.ok = true;
      t.close();
    } catch (err) {
      result.smtp.error = redactText(err.message);
    }
    try {
      const { ImapFlow } = loadModule('imapflow');
      const port = Number(s.imap.port) || 993;
      const c = new ImapFlow({ host: s.imap.host, port, secure: port !== 143, auth: { user: s.imap.user, pass: s.imap.pass }, logger: false });
      await c.connect();
      await c.logout().catch(() => {});
      result.imap.ok = true;
    } catch (err) {
      result.imap.error = redactText(err.message);
    }
    return result;
  }

  return { send, fetchCommands, test, extractPlainText, stripQuoted };
}

module.exports = { createEmail, extractPlainText, stripQuoted, splitHeaders, decodeBody };
