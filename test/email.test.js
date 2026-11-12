'use strict';
const { test } = require('node:test');
const assert = require('node:assert/strict');
const { extractPlainText, decodeBody } = require('../src/core/announce/email');

test('plain text message body', () => {
  const raw = 'From: owner@example.com\r\nSubject: hi\r\nContent-Type: text/plain; charset=utf-8\r\n\r\nupdate: trailer on Friday\r\n';
  assert.equal(extractPlainText(raw), 'update: trailer on Friday');
});

test('multipart picks text/plain, decodes base64, ignores html', () => {
  const b64 = Buffer.from('partner: Clue Lab - https://discord.gg/abc').toString('base64');
  const raw = [
    'From: owner@example.com',
    'Content-Type: multipart/alternative; boundary="XYZ"',
    '',
    '--XYZ',
    'Content-Type: text/html',
    '',
    '<p>partner: html version</p>',
    '--XYZ',
    'Content-Type: text/plain',
    'Content-Transfer-Encoding: base64',
    '',
    b64,
    '--XYZ--',
    ''
  ].join('\r\n');
  assert.equal(extractPlainText(raw), 'partner: Clue Lab - https://discord.gg/abc');
});

test('quoted-printable decoding and reply quotes are removed', () => {
  assert.equal(decodeBody('caf=C3=A9 =\nnow', 'quoted-printable'), 'café now');
  const raw = 'Content-Type: text/plain\r\n\r\nupdate: new level\r\n> old quoted line\r\nOn Mon, owner wrote:\r\nignored';
  assert.equal(extractPlainText(raw), 'update: new level');
});
