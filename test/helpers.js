'use strict';
// Shared test helpers. Not a test file itself (exports only).
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const http = require('node:http');
const net = require('node:net');

function tmpDir(label = 'mm') {
  return fs.mkdtempSync(path.join(os.tmpdir(), `${label}-`));
}

// A port that is guaranteed closed (bound then released).
async function closedPortUrl() {
  const srv = net.createServer();
  await new Promise((r) => srv.listen(0, '127.0.0.1', r));
  const port = srv.address().port;
  await new Promise((r) => srv.close(r));
  return `http://127.0.0.1:${port}`;
}

// Fake Ollama. handler(body, res, req) decides the reply for /api/chat.
// /api/tags always answers with one model.
async function startFakeOllama(handler) {
  const requests = [];
  const server = http.createServer((req, res) => {
    let raw = '';
    req.on('data', (c) => { raw += c; });
    req.on('end', () => {
      if (req.url === '/api/tags') {
        res.writeHead(200, { 'content-type': 'application/json' });
        res.end(JSON.stringify({ models: [{ name: 'qwen3:8b' }] }));
        return;
      }
      const body = raw ? JSON.parse(raw) : {};
      requests.push(body);
      handler(body, res, req);
    });
  });
  await new Promise((r) => server.listen(0, '127.0.0.1', r));
  const url = `http://127.0.0.1:${server.address().port}`;
  return { url, requests, close: () => new Promise((r) => server.close(r)) };
}

function sendJson(res, obj) {
  res.writeHead(200, { 'content-type': 'application/json' });
  res.end(JSON.stringify(obj));
}

// Streams NDJSON chunks: each item is a chunk object.
function sendNdjson(res, chunks) {
  res.writeHead(200, { 'content-type': 'application/x-ndjson' });
  for (const c of chunks) res.write(JSON.stringify(c) + '\n');
  res.end();
}

const hasToolMessage = (body) => (body.messages || []).some((m) => m.role === 'tool');

module.exports = { tmpDir, closedPortUrl, startFakeOllama, sendJson, sendNdjson, hasToolMessage };
