'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { createLogger, redactText, KEEP_FILES } = require('../src/core/logger');
const { tmpDir } = require('./helpers');

test('writes JSON lines to logs/app-YYYY-MM-DD.log and reads them back', () => {
  const dir = tmpDir('log');
  const log = createLogger({ dataDir: dir, level: 'debug', console: false });
  log.info('hello', { a: 1 });
  log.warn('careful');
  const files = fs.readdirSync(path.join(dir, 'logs'));
  assert.equal(files.length, 1);
  assert.match(files[0], /^app-\d{4}-\d{2}-\d{2}\.log$/);
  const recent = log.getRecent(10);
  assert.deepEqual(recent.map((e) => [e.level, e.msg]), [['info', 'hello'], ['warn', 'careful']]);
  assert.equal(recent[0].meta.a, 1);
});

test('getRecent(n) returns the last n entries in order', () => {
  const dir = tmpDir('log');
  const log = createLogger({ dataDir: dir, level: 'debug', console: false });
  for (let i = 0; i < 10; i++) log.info(`m${i}`);
  assert.deepEqual(log.getRecent(3).map((e) => e.msg), ['m7', 'm8', 'm9']);
});

test('keeps only the newest 14 log files', () => {
  const dir = tmpDir('log');
  const logDir = path.join(dir, 'logs');
  fs.mkdirSync(logDir, { recursive: true });
  for (let i = 1; i <= 20; i++) {
    const d = `2020-01-${String(i).padStart(2, '0')}`;
    fs.writeFileSync(path.join(logDir, `app-${d}.log`), '{"msg":"old"}\n');
  }
  const log = createLogger({ dataDir: dir, level: 'debug', console: false });
  log.info('today');
  const files = fs.readdirSync(logDir).filter((f) => /^app-/.test(f));
  assert.equal(files.length, KEEP_FILES);
  assert.ok(!files.includes('app-2020-01-01.log'));
});

test('secrets are redacted from messages and meta', () => {
  const dir = tmpDir('log');
  const log = createLogger({ dataDir: dir, level: 'debug', console: false });
  log.info('token 123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZ0123 used', {
    telegramBotToken: 'abc', youtubeApiKey: 'k', discordWebhookUrl: 'https://discord.com/api/webhooks/1/xyz', keywords: ['ok']
  });
  const [e] = log.getRecent(1);
  const raw = fs.readFileSync(path.join(dir, 'logs', fs.readdirSync(path.join(dir, 'logs'))[0]), 'utf8');
  assert.ok(!raw.includes('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123'));
  assert.ok(!raw.includes('discord.com/api/webhooks'));
  assert.equal(e.meta.telegramBotToken, '[redacted]');
  assert.equal(e.meta.youtubeApiKey, '[redacted]');
  assert.deepEqual(e.meta.keywords, ['ok']);
});

test('redactText covers key query params', () => {
  assert.equal(redactText('https://x.test/a?key=SECRET&q=1'), 'https://x.test/a?key=[redacted]&q=1');
});

test('child loggers add a scope', () => {
  const dir = tmpDir('log');
  const log = createLogger({ dataDir: dir, level: 'debug', console: false });
  log.child('llm').warn('down');
  assert.equal(log.getRecent(1)[0].scope, 'llm');
});
