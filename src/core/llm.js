'use strict';
const { fetchJson, defaultFetch } = require('./http');

const NUM_CTX = 8192;

// Removes qwen3 <think> blocks, including an unterminated trailing one.
function stripThink(text) {
  let out = String(text ?? '').replace(/<think>[\s\S]*?<\/think>/gi, '');
  const open = out.search(/<think>/i);
  if (open >= 0) out = out.slice(0, open);
  return out.replace(/<\/think>/gi, '').trim();
}

// Ollama client. chat() throws on any failure; callers fall back to templates.
function createLlm({ getSettings, logger, fetchImpl }) {
  const doFetch = fetchImpl || defaultFetch;

  async function base() {
    const s = await getSettings();
    return String(s.ollamaUrl || 'http://127.0.0.1:11434').replace(/\/+$/, '');
  }

  async function isAvailable() {
    try {
      const { ok } = await fetchJson(doFetch, `${await base()}/api/tags`, {}, { timeoutMs: 1500 });
      return ok;
    } catch {
      return false;
    }
  }

  async function listModels() {
    try {
      const { ok, data } = await fetchJson(doFetch, `${await base()}/api/tags`, {}, { timeoutMs: 3000 });
      if (!ok || !data) return [];
      return (data.models || []).map((m) => m.name || m.model).filter(Boolean);
    } catch {
      return [];
    }
  }

  // messages: optional full array (system/user/assistant/tool). tools: optional JSON-schema tool list.
  // Returns {content, toolCalls}. Plain chat(system, user) returns the content string.
  function buildBody(s, { messages, tools, temperature, stream, format }) {
    if (!s.ollamaModel) throw new Error('no Ollama model configured');
    const body = {
      model: s.ollamaModel,
      stream,
      think: false,
      options: { temperature, num_ctx: NUM_CTX },
      messages
    };
    if (tools && tools.length) body.tools = tools;
    // format: 'json' asks Ollama to emit only valid JSON (used by the video director).
    if (format) body.format = format;
    return body;
  }

  async function chatRaw({ messages, tools, timeoutMs = 90000, temperature = 0.7, signal, format } = {}) {
    const s = await getSettings();
    const body = buildBody(s, { messages, tools, temperature, stream: false, format });
    const url = `${await base()}/api/chat`;
    const { ok, status, data } = await fetchJson(doFetch, url, {
      method: 'POST',
      headers: { 'content-type': 'application/json' },
      body: JSON.stringify(body)
    }, { timeoutMs, signal });
    if (!ok) throw new Error(`Ollama returned HTTP ${status}`);
    const msg = data && data.message;
    if (!msg || (typeof msg.content !== 'string' && !Array.isArray(msg.tool_calls))) {
      throw new Error('Ollama response had no message');
    }
    const content = stripThink(msg.content || '');
    const toolCalls = Array.isArray(msg.tool_calls) ? msg.tool_calls : [];
    return { content, toolCalls };
  }

  // Streaming variant. onToken(text) is called per content delta; the result matches chatRaw.
  async function chatStream({ messages, tools, onToken, timeoutMs = 120000, temperature = 0.7, signal } = {}) {
    const s = await getSettings();
    const body = buildBody(s, { messages, tools, temperature, stream: true });
    const url = `${await base()}/api/chat`;
    const controller = new AbortController();
    let timedOut = false;
    const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
    const onAbort = () => controller.abort();
    if (signal) signal.addEventListener('abort', onAbort, { once: true });
    let content = '';
    const toolCalls = [];
    try {
      const res = await doFetch(url, {
        method: 'POST',
        headers: { 'content-type': 'application/json' },
        body: JSON.stringify(body),
        signal: controller.signal
      });
      if (!res.ok) throw new Error(`Ollama returned HTTP ${res.status}`);
      const decoder = new TextDecoder();
      let buffer = '';
      const handle = (line) => {
        if (!line.trim()) return;
        let chunk;
        try { chunk = JSON.parse(line); } catch { return; }
        const msg = chunk.message || {};
        if (typeof msg.content === 'string' && msg.content) {
          content += msg.content;
          if (onToken) onToken(msg.content);
        }
        if (Array.isArray(msg.tool_calls)) toolCalls.push(...msg.tool_calls);
      };
      for await (const part of res.body) {
        buffer += decoder.decode(part, { stream: true });
        let idx;
        while ((idx = buffer.indexOf('\n')) >= 0) {
          handle(buffer.slice(0, idx));
          buffer = buffer.slice(idx + 1);
        }
      }
      handle(buffer);
    } catch (err) {
      if (timedOut) throw new Error(`Ollama request timed out after ${timeoutMs} ms`);
      if (signal && signal.aborted) throw new Error('request aborted');
      throw err;
    } finally {
      clearTimeout(timer);
      if (signal) signal.removeEventListener('abort', onAbort);
    }
    return { content: stripThink(content), toolCalls };
  }

  async function chat(system, user, opts = {}) {
    const { content } = await chatRaw({
      ...opts,
      messages: [
        { role: 'system', content: String(system) },
        { role: 'user', content: String(user) }
      ]
    });
    if (!content) throw new Error('Ollama returned empty text');
    return content;
  }

  return { isAvailable, listModels, chat, chatRaw, chatStream };
}

module.exports = { createLlm, stripThink };
