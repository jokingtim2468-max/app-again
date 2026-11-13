// Callout Master service worker. Polls the app on this PC every 2 seconds:
//  - /api/ext/feed (paired with the pairing code): the coins that need a click. New ones alert,
//    the toolbar badge shows how many there are. It also lists "open on Axiom" requests from the app,
//    which this worker opens (reusing an Axiom tab) and then acknowledges.
//  - /api/state: trim alerts and the dev-sell watch on the creator wallets (devwatch.js).
// The Axiom HUD (hud.js) asks this worker for the feed and for "I didn't take this" / "I already sold",
// because only the worker may talk to the app. Sounds play in an offscreen document.
// Nothing here trades, signs or touches keys.
import { DevWatch } from "./devwatch.js";
import { mergeSettings, freshItems, alertFor, devSoldAlert, badgeFor, feedKey, openAction } from "./core.js";

const POLL_MS = 2000;
let settings = mergeSettings();
let known = null;          // callout id -> status, from the previous state poll
let knownLeft = {};        // callout id -> share still held, to spot trims
let devSold = {};          // mint -> event
let watch = null;
let polling = null;
let busy = false;
let seen = null;           // feed keys already handled (null until the first feed poll)
let offscreenReady = null;
const handledOpens = new Set();   // "open on Axiom" request ids already opened (until the feed drops them)

const base = () => `http://127.0.0.1:${settings.port}`;
const price = n => "$" + Number(n).toPrecision(4);
const axiomUrl = (state, s) => (state.terminal_url || "https://axiom.trade/meme/{pair}")
  .replace("{pair}", s.pair || s.address).replace("{address}", s.address);

function notify(id, title, message, urgent) {
  chrome.notifications.create(id, { type: "basic", iconUrl: "icons/icon128.png", title, message,
                                    priority: urgent ? 2 : 1, requireInteraction: urgent });
}

// Opens a coin on Axiom: reuses an Axiom tab when one is open (no second tab), else a new one.
async function openCoin(url) {
  const tabs = await chrome.tabs.query({ url: "https://axiom.trade/*" });
  const d = openAction(tabs, url);
  if (d.action === "create") {
    await chrome.tabs.create({ url, active: true });
    return;
  }
  await chrome.tabs.update(d.tabId, { active: true });
  if (d.action === "navigate") {
    // the HUD in that tab moves the page without a reload; no answer (no HUD there) means a normal load
    const r = await chrome.tabs.sendMessage(d.tabId, { target: "hud", type: "soft-open", url }).catch(() => null);
    if (!r || !r.ok) await chrome.tabs.update(d.tabId, { url });
  }
  await chrome.windows.update(d.windowId, { focused: true });
}

// The app's "Open" buttons: each queued request opens once, then is acknowledged so the app drops it.
async function serveOpens(feed) {
  const pending = feed.open || [];
  for (const o of pending) {
    if (handledOpens.has(o.id)) continue;
    handledOpens.add(o.id);
    if (/^https:\/\//.test(o.url || "")) await openCoin(o.url).catch(() => {});
  }
  for (const id of [...handledOpens]) if (!pending.some(o => o.id === id)) handledOpens.delete(id);
  if (pending.length) {
    fetch(`${base()}/api/ext/open/ack`, { method: "POST", headers: { "Content-Type": "application/json", "X-Ext-Token": settings.token },
      body: JSON.stringify({ ids: pending.map(o => o.id) }) }).catch(() => {});
  }
}

// "I didn't take this" / "I already sold" for the HUD (the same calls the popup makes).
async function markCoin(kind, mint) {
  const path = kind === "sold" ? "/api/ext/sold" : "/api/ext/dismiss";
  const r = await fetch(`${base()}${path}`, { method: "POST",
    headers: { "Content-Type": "application/json", "X-Ext-Token": settings.token }, body: JSON.stringify({ mint }) });
  if (!r.ok) throw new Error(String(r.status));
  tick();
}

// ---- sounds: the offscreen document plays the app's custom sound for the slot, or a built-in tone ----
async function ensureOffscreen() {
  if (offscreenReady) return offscreenReady;
  offscreenReady = (async () => {
    if (!(await chrome.offscreen.hasDocument())) {
      await chrome.offscreen.createDocument({ url: "offscreen.html", reasons: ["AUDIO_PLAYBACK"],
        justification: "Play the alert sound when a coin needs a click." });
    }
  })().finally(() => { offscreenReady = null; });
  return offscreenReady;
}

async function playSound(slot) {
  if (!(settings.volume > 0)) return;
  try {
    await ensureOffscreen();
    await chrome.runtime.sendMessage({ target: "offscreen", type: "play", slot,
      volume: settings.volume / 100, url: `${base()}/api/sounds/${slot}`, token: settings.token });
  } catch (e) {
    // the sound is a bonus: a failed play never stops the alert itself
  }
}

// ---- the feed ----
async function alertItem(item) {
  const a = alertFor(item, settings.alerts);
  if (!a) return;
  notify(`feed:${feedKey(item)}`, a.title, a.message, a.urgent);
  playSound(a.slot);
}

async function pollFeed() {
  if (busy) return;
  busy = true;
  try {
    if (!settings.token) {
      await chrome.storage.local.set({ feed: { paired: false, connected: false, items: [], count: 0 } });
      const b = badgeFor({ paired: false });
      chrome.action.setBadgeText({ text: b.text });
      chrome.action.setBadgeBackgroundColor({ color: b.color });
      return;
    }
    let feed;
    try {
      const r = await fetch(`${base()}/api/ext/feed`, { cache: "no-store", headers: { "X-Ext-Token": settings.token } });
      if (r.status === 403) {
        await chrome.storage.local.set({ feed: { paired: false, connected: true, items: [], count: 0 } });
        chrome.action.setBadgeText({ text: "!" });
        chrome.action.setBadgeBackgroundColor({ color: "#8f8f8f" });
        return;
      }
      feed = await r.json();
    } catch (e) {
      await chrome.storage.local.set({ feed: { paired: true, connected: false, at: Date.now(), items: [], count: 0 } });
      const b = badgeFor({ connected: false });
      chrome.action.setBadgeText({ text: b.text });
      chrome.action.setBadgeBackgroundColor({ color: b.color });
      return;
    }
    const { fresh, keys } = freshItems(feed.items || [], seen);
    seen = keys;
    for (const item of fresh) await alertItem(item);
    await serveOpens(feed);
    await chrome.storage.local.set({ seen, feed: { paired: true, connected: true, at: Date.now(), items: feed.items || [], count: feed.count || 0 } });
    const b = badgeFor({ count: feed.count || 0 });
    chrome.action.setBadgeText({ text: b.text });
    chrome.action.setBadgeBackgroundColor({ color: b.color });
  } finally {
    busy = false;
  }
}

// ---- the app state: trims and the dev-sell watch (unchanged behaviour) ----
async function loadSettings() {
  settings = mergeSettings((await chrome.storage.local.get("settings")).settings);
  watch = new DevWatch({ rpcHttp: settings.rpcHttp, rpcWs: settings.rpcWs, dropPct: settings.devDropPct, onDevSold });
}

async function onDevSold(ev) {
  devSold[ev.mint] = ev;
  await chrome.storage.local.set({ devSold });
  if (settings.alerts.devSold) {
    const a = devSoldAlert(ev);
    notify("dev:" + ev.mint, a.title, a.message, true);
    playSound(a.slot);
  }
  const state = (await chrome.storage.local.get("snapshot")).snapshot;
  const sig = state && state.signals.find(s => s.address === ev.mint);
  if (settings.openAxiomOnDevSell && sig) openCoin(sig.axiom);
}

async function pollState() {
  let state;
  try {
    const r = await fetch(`${base()}/api/state`, { cache: "no-store" });
    state = await r.json();
  } catch (e) {
    await chrome.storage.local.set({ snapshot: { connected: false, at: Date.now(), signals: [] } });
    return;
  }
  const plan = state.plan || {};
  const signals = state.callouts.map(c => ({ ...c, axiom: axiomUrl(state, c) }));
  const now = {}, left = {};
  for (const c of signals) { now[c.id] = c.status; left[c.id] = c.remaining; }
  const quiet = state.mode === "paper";  // paper-only mode: the app trades on paper, no pop-ups

  if (known && !quiet && settings.alerts.trim) {
    for (const c of signals) {
      if (known[c.id] === "open" && c.status === "open" && knownLeft[c.id] != null && c.remaining < knownLeft[c.id] - 1e-6) {
        notify("trim:" + c.id + ":" + c.trims, `✂️ TRIM $${c.symbol}`,
               `Sell ${Math.round((knownLeft[c.id] - c.remaining) * 100)}% of your original position now. ` +
               `${Math.round(c.remaining * 100)}% left, stop moved to break-even.`, true);
      }
    }
  }
  known = now;
  knownLeft = left;

  const open = signals.filter(c => c.status === "open" && c.chain === "solana");
  watch.sync(open).catch(() => {});
  await chrome.storage.local.set({ snapshot: {
    connected: true, at: Date.now(), plan, signals: signals.slice(0, 40), dev: watch.status(), devSold } });
}

function tick() {
  pollFeed().catch(() => {});
  pollState().catch(() => {});
}

chrome.notifications.onClicked.addListener(async id => {
  const parts = id.split(":");
  const feed = (await chrome.storage.local.get("feed")).feed;
  if (parts[0] === "feed") {
    const item = feed && feed.items.find(i => feedKey(i) === parts.slice(1).join(":"));
    if (item) openCoin(item.axiom);
  } else {
    const state = (await chrome.storage.local.get("snapshot")).snapshot;
    const sig = state && state.signals.find(s => String(s.id) === parts[1] || s.address === parts[1]);
    if (sig) openCoin(sig.axiom);
  }
  chrome.notifications.clear(id);
});

chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
  if (!msg || msg.target !== "background") return false;
  handleMessage(msg).then(reply, e => reply({ ok: false, error: String((e && e.message) || e) }));
  return true;   // the reply is sent after an await
});

async function handleMessage(msg) {
  if (msg.type === "refresh") tick();
  if (msg.type === "test-sound") playSound(msg.slot);
  if (msg.type === "open" && /^https:\/\//.test(msg.url || "")) await openCoin(msg.url);
  if (msg.type === "feed") return { ok: true, feed: (await chrome.storage.local.get("feed")).feed || null };
  if (msg.type === "dismiss" || msg.type === "sold") await markCoin(msg.type, String(msg.mint || ""));
  return { ok: true };
}

chrome.storage.onChanged.addListener(async (changes, area) => {
  if (area === "local" && changes.settings) { await loadSettings(); known = null; }
});

async function start() {
  if (polling) return;
  await loadSettings();
  devSold = (await chrome.storage.local.get("devSold")).devSold || {};
  seen = (await chrome.storage.local.get("seen")).seen || null;
  tick();
  polling = setInterval(tick, POLL_MS);
}

// Chrome stops idle extension workers; the alarm wakes this one up again.
chrome.alarms.create("keepalive", { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener(start);
chrome.runtime.onStartup.addListener(start);
chrome.runtime.onInstalled.addListener(start);
start();

