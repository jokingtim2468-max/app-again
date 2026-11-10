// Watches creator wallets on-chain for open Solana signals and reports a dev sell.
//
// Subscribes to every transaction that touches the creator wallet (logsSubscribe at
// "processed", the earliest the network reports one), then re-reads the wallet's token
// balance. A drop of `dropPct` or more from the balance when watching started = dev sold.
// A slower balance poll covers dropped websocket messages.

export class DevWatch {
  constructor({ rpcHttp, rpcWs, onDevSold, dropPct = 50, pollMs = 10000,
                WebSocketImpl = globalThis.WebSocket, fetchImpl = (...a) => globalThis.fetch(...a),
                setTimer = (...a) => setTimeout(...a), setRepeat = (...a) => setInterval(...a) }) {
    Object.assign(this, { rpcHttp, rpcWs, onDevSold, dropPct, WebSocketImpl, fetchImpl, setTimer });
    this.watches = new Map();   // mint -> {mint, creator, symbol, baseline, current, state, subId, checking}
    this.pending = new Map();   // json-rpc id -> mint awaiting a subscription id
    this.bySub = new Map();     // subscription id -> mint
    this.nextId = 1;
    this.ws = null;
    this.backoff = 1000;
    setRepeat(() => this.pollAll(), pollMs);
  }

  status() {
    const out = {};
    for (const [mint, w] of this.watches) out[mint] = { state: w.state, baseline: w.baseline, current: w.current };
    return out;
  }

  /** signals: open Solana signals [{address, creator, symbol}]. Starts/stops watches to match. */
  async sync(signals) {
    const want = new Map(signals.filter(s => s.creator).map(s => [s.address, s]));
    for (const [mint, w] of this.watches) {
      if (!want.has(mint)) { this.unsubscribe(w); this.watches.delete(mint); }
    }
    for (const [mint, s] of want) {
      if (this.watches.has(mint)) continue;
      const w = { mint, creator: s.creator, symbol: s.symbol, baseline: null, current: null, state: "starting", subId: null, checking: false };
      this.watches.set(mint, w);
      try {
        w.baseline = w.current = await this.balance(w);
      } catch (e) {
        w.state = "rpc-error";
        continue;
      }
      if (!this.watches.has(mint)) continue;  // removed while we waited
      if (w.baseline <= 0) { w.state = "dev-holds-none"; continue; }
      w.state = "live";
      this.subscribe(w);
    }
  }

  async rpc(method, params) {
    const r = await this.fetchImpl(this.rpcHttp, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }),
    });
    const j = await r.json();
    if (j.error) throw new Error(j.error.message || "rpc error");
    return j.result;
  }

  async balance(w) {
    const res = await this.rpc("getTokenAccountsByOwner",
      [w.creator, { mint: w.mint }, { encoding: "jsonParsed", commitment: "processed" }]);
    return (res.value || []).reduce((sum, a) => sum + Number(a.account.data.parsed.info.tokenAmount.uiAmount || 0), 0);
  }

  async check(w) {
    if (w.checking || w.state !== "live") return;
    w.checking = true;
    try {
      w.current = await this.balance(w);
      if (w.current <= w.baseline * (1 - this.dropPct / 100)) {
        w.state = "dev-sold";
        this.unsubscribe(w);
        this.onDevSold({ mint: w.mint, symbol: w.symbol, creator: w.creator, baseline: w.baseline, current: w.current, at: Date.now() });
      }
    } catch (e) {
      // keep watching; the next transaction or poll retries
    } finally {
      w.checking = false;
    }
  }

  pollAll() { for (const w of this.watches.values()) this.check(w); }

  // ---- websocket ----
  connect() {
    if (this.ws || !this.WebSocketImpl) return;
    const ws = new this.WebSocketImpl(this.rpcWs);
    this.ws = ws;
    ws.onopen = () => {
      this.backoff = 1000;
      for (const w of this.watches.values()) if (w.state === "live") { w.subId = null; this.sendSubscribe(w); }
    };
    ws.onmessage = ev => this.onMessage(JSON.parse(ev.data));
    ws.onclose = () => {
      this.ws = null;
      this.bySub.clear();
      this.pending.clear();
      if ([...this.watches.values()].some(w => w.state === "live")) {
        this.setTimer(() => this.connect(), this.backoff);
        this.backoff = Math.min(this.backoff * 2, 30000);
      }
    };
  }

  subscribe(w) {
    if (!this.ws) return this.connect();  // onopen subscribes every live watch
    if (this.ws.readyState === 1) this.sendSubscribe(w);
  }

  sendSubscribe(w) {
    const id = this.nextId++;
    this.pending.set(id, w.mint);
    this.ws.send(JSON.stringify({ jsonrpc: "2.0", id, method: "logsSubscribe",
      params: [{ mentions: [w.creator] }, { commitment: "processed" }] }));
  }

  unsubscribe(w) {
    if (w.subId != null && this.ws && this.ws.readyState === 1) {
      this.ws.send(JSON.stringify({ jsonrpc: "2.0", id: this.nextId++, method: "logsUnsubscribe", params: [w.subId] }));
    }
    this.bySub.delete(w.subId);
    w.subId = null;
  }

  onMessage(msg) {
    if (msg.id != null && this.pending.has(msg.id)) {
      const w = this.watches.get(this.pending.get(msg.id));
      this.pending.delete(msg.id);
      if (w && typeof msg.result === "number") { w.subId = msg.result; this.bySub.set(msg.result, w.mint); }
      return;
    }
    if (msg.method === "logsNotification") {
      const w = this.watches.get(this.bySub.get(msg.params.subscription));
      if (w) this.check(w);
    }
  }
}
