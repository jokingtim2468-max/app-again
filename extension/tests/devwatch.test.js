import { test } from "node:test";
import assert from "node:assert/strict";
import { DevWatch } from "../devwatch.js";

const MINT = "DDDfDJGreM6pYbKEiB8NqkZ3RhgG9Q1zKK58SvcHpump", DEV = "DevWa11et1111111111111111111111111111111111";

function harness({ balance = 1000 } = {}) {
  const env = { balance, sockets: [], timers: [], rpcCalls: 0, sold: [], failRpc: false };
  class FakeWS {
    constructor(url) { this.url = url; this.sent = []; this.readyState = 0; env.sockets.push(this); }
    send(d) { this.sent.push(JSON.parse(d)); }
    open() { this.readyState = 1; this.onopen(); }
    reply(id, result) { this.onmessage({ data: JSON.stringify({ jsonrpc: "2.0", id, result }) }); }
    notify(sub) { this.onmessage({ data: JSON.stringify({ method: "logsNotification", params: { subscription: sub, result: {} } }) }); }
    close() { this.readyState = 3; this.onclose(); }
  }
  const fetchImpl = async (url, init) => {
    env.rpcCalls++;
    const body = JSON.parse(init.body);
    assert.equal(body.method, "getTokenAccountsByOwner");
    assert.deepEqual(body.params.slice(0, 2), [DEV, { mint: MINT }]);
    if (env.failRpc) return { json: async () => ({ error: { message: "rate limited" } }) };
    const value = env.balance === null ? [] : [{ account: { data: { parsed: { info: { tokenAmount: { uiAmount: env.balance } } } } } }];
    return { json: async () => ({ result: { value } }) };
  };
  const w = new DevWatch({ rpcHttp: "https://rpc", rpcWs: "wss://rpc", WebSocketImpl: FakeWS, fetchImpl,
    onDevSold: e => env.sold.push(e), setTimer: (fn, ms) => env.timers.push({ fn, ms }), setRepeat: fn => { env.poll = fn; } });
  return { w, env };
}
const tick = () => new Promise(r => setTimeout(r, 0));
const SIG = { address: MINT, creator: DEV, symbol: "MOON" };

test("subscribes to the dev wallet at processed and fires once on a dump", async () => {
  const { w, env } = harness();
  await w.sync([SIG]);
  const ws = env.sockets[0];
  ws.open();
  assert.deepEqual(ws.sent[0].params, [{ mentions: [DEV] }, { commitment: "processed" }]);
  ws.reply(ws.sent[0].id, 77);
  assert.equal(w.status()[MINT].state, "live");

  env.balance = 900; ws.notify(77); await tick();           // small sell: below threshold
  assert.equal(env.sold.length, 0);
  env.balance = 0; ws.notify(77); await tick();             // dumps everything
  assert.equal(env.sold.length, 1);
  assert.deepEqual([env.sold[0].symbol, env.sold[0].baseline, env.sold[0].current], ["MOON", 1000, 0]);
  assert.equal(ws.sent.at(-1).method, "logsUnsubscribe");
  ws.notify(77); env.poll(); await tick();
  assert.equal(env.sold.length, 1);                         // never twice
});

test("threshold is half by default; 50% exactly counts", async () => {
  const { w, env } = harness();
  await w.sync([SIG]); env.sockets[0].open(); env.sockets[0].reply(1, 5);
  env.balance = 500; env.poll(); await tick();
  assert.equal(env.sold.length, 1);
});

test("poll catches a sell when the websocket missed it", async () => {
  const { w, env } = harness();
  await w.sync([SIG]); env.sockets[0].open();
  env.balance = 10; env.poll(); await tick();
  assert.equal(env.sold.length, 1);
});

test("dev holding nothing is reported, not watched", async () => {
  const { w, env } = harness({ balance: null });
  await w.sync([SIG]);
  assert.equal(w.status()[MINT].state, "dev-holds-none");
  assert.equal(env.sockets.length, 0);
});

test("rpc failure at start shows an error; failures later keep watching", async () => {
  const { w, env } = harness();
  env.failRpc = true;
  await w.sync([SIG]);
  assert.equal(w.status()[MINT].state, "rpc-error");

  const h = harness();
  await h.w.sync([SIG]); h.env.sockets[0].open();
  h.env.failRpc = true; h.env.poll(); await tick();
  assert.equal(h.w.status()[MINT].state, "live");
  h.env.failRpc = false; h.env.balance = 0; h.env.poll(); await tick();
  assert.equal(h.env.sold.length, 1);
});

test("reconnects with backoff and resubscribes", async () => {
  const { w, env } = harness();
  await w.sync([SIG]);
  env.sockets[0].open(); env.sockets[0].reply(1, 5);
  env.sockets[0].close();
  assert.equal(env.timers[0].ms, 1000);
  env.timers[0].fn();
  const ws2 = env.sockets[1]; ws2.open();
  assert.equal(ws2.sent[0].method, "logsSubscribe");
  ws2.reply(ws2.sent[0].id, 9);
  env.balance = 0; ws2.notify(9); await tick();
  assert.equal(env.sold.length, 1);
  ws2.notify(5);  // old subscription id from the dead socket is ignored
});

test("closed signals stop being watched; signals without a creator are skipped", async () => {
  const { w, env } = harness();
  await w.sync([SIG, { address: "Other", creator: null, symbol: "X" }]);
  env.sockets[0].open(); env.sockets[0].reply(1, 5);
  assert.deepEqual(Object.keys(w.status()), [MINT]);
  await w.sync([]);
  assert.deepEqual(w.status(), {});
  assert.equal(env.sockets[0].sent.at(-1).method, "logsUnsubscribe");
});
