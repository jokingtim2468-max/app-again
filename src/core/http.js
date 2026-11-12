'use strict';

const defaultFetch = (...args) => globalThis.fetch(...args);

// fetch with a timeout (and optional external abort signal). Returns {ok, status, data}.
// Errors never include the request URL, so tokens in URLs cannot leak into messages.
async function fetchJson(fetchImpl, url, init = {}, { timeoutMs = 20000, signal } = {}) {
  const doFetch = fetchImpl || defaultFetch;
  const controller = new AbortController();
  let timedOut = false;
  const timer = setTimeout(() => { timedOut = true; controller.abort(); }, timeoutMs);
  const onAbort = () => controller.abort();
  if (signal) {
    if (signal.aborted) controller.abort();
    else signal.addEventListener('abort', onAbort, { once: true });
  }
  try {
    const res = await doFetch(url, { ...init, signal: controller.signal });
    const text = await res.text();
    let data = null;
    if (text) {
      try { data = JSON.parse(text); } catch { data = null; }
    }
    return { ok: res.ok, status: res.status, data };
  } catch (err) {
    if (timedOut) throw Object.assign(new Error(`request timed out after ${timeoutMs} ms`), { code: 'ETIMEOUT' });
    if (signal && signal.aborted) throw Object.assign(new Error('request aborted'), { code: 'EABORT' });
    const code = (err && err.cause && err.cause.code) || (err && err.code) || (err && err.name) || 'EFETCH';
    throw Object.assign(new Error(`request failed (${code})`), { code: String(code) });
  } finally {
    clearTimeout(timer);
    if (signal) signal.removeEventListener('abort', onAbort);
  }
}

module.exports = { fetchJson, defaultFetch };
