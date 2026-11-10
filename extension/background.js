// Polls the Callout Master app on this PC, raises BUY / SELL / DEV SOLD notifications,
// watches dev wallets on-chain, and shares the open signals with the Axiom page panel.
import { DevWatch } from "./devwatch.js";

const DEFAULTS = { port: 8765, rpcHttp: "https://api.mainnet-beta.solana.com",
                   rpcWs: "wss://api.mainnet-beta.solana.com", devDropPct: 50, openAxiomOnDevSell: true };
const REASONS = { tp: "Take profit hit", trail: "Trailing stop: dropped off its high", sl: "Stop loss hit",
                  dev: "Dev sold", expired: "Time up: max hold reached" };

let settings = { ...DEFAULTS };
let known = null;          // callout id -> status, from the previous poll
let knownLeft = {};        // callout id -> share still held, to spot trims
let devSold = {};          // mint -> event
let watch = null;
let polling = null;

const price = n => "$" + Number(n).toPrecision(4);
const axiomUrl = (state, s) => (state.terminal_url || "https://axiom.trade/meme/{pair}")
  .replace("{pair}", s.pair || s.address).replace("{address}", s.address);

function notify(id, title, message, urgent) {
  chrome.notifications.create(id, { type: "basic", iconUrl: "icon.png", title, message,
                                    priority: urgent ? 2 : 1, requireInteraction: urgent });
}

async function openCoin(url) {
  const tabs = await chrome.tabs.query({ url: "https://axiom.trade/*" });
  const tab = tabs.find(t => t.url && t.url.split("?")[0] === url);
  if (tab) {
    await chrome.tabs.update(tab.id, { active: true });
    await chrome.windows.update(tab.windowId, { focused: true });
  } else {
    await chrome.tabs.create({ url, active: true });
  }
}

async function loadSettings() {
  settings = { ...DEFAULTS, ...(await chrome.storage.local.get("settings")).settings };
  watch = new DevWatch({ rpcHttp: settings.rpcHttp, rpcWs: settings.rpcWs, dropPct: settings.devDropPct, onDevSold });
}

async function onDevSold(ev) {
  devSold[ev.mint] = ev;
  const drop = ev.baseline ? Math.round(100 * (1 - ev.current / ev.baseline)) : 100;
  notify("dev:" + ev.mint, `🚨 DEV SOLD $${ev.symbol} - SELL NOW`,
         `Creator wallet dumped ${drop}% of its tokens. Opening the coin in Axiom.`, true);
  await chrome.storage.local.set({ devSold });
  const state = (await chrome.storage.local.get("snapshot")).snapshot;
  const sig = state && state.signals.find(s => s.address === ev.mint);
  if (settings.openAxiomOnDevSell && sig) openCoin(sig.axiom);
}

async function poll() {
  let state;
  try {
    const r = await fetch(`http://127.0.0.1:${settings.port}/api/state`, { cache: "no-store" });
    state = await r.json();
  } catch (e) {
    await chrome.storage.local.set({ snapshot: { connected: false, at: Date.now(), signals: [] } });
    chrome.action.setBadgeText({ text: "off" });
    chrome.action.setBadgeBackgroundColor({ color: "#ea3943" });
    return;
  }
  const plan = state.plan || {};
  const signals = state.callouts.map(c => ({ ...c, axiom: axiomUrl(state, c) }));
  const now = {}, left = {};
  for (const c of signals) { now[c.id] = c.status; left[c.id] = c.remaining; }
  const quiet = state.mode === "paper";  // paper-only mode: the app trades on paper, no pop-ups

  if (known && !quiet) {
    for (const c of signals) {
      if (known[c.id] === "open" && c.status === "open" && knownLeft[c.id] != null && c.remaining < knownLeft[c.id] - 1e-6) {
        notify("trim:" + c.id + ":" + c.trims, `✂️ TRIM $${c.symbol}`,
               `Sell ${Math.round((knownLeft[c.id] - c.remaining) * 100)}% of your original position now. ` +
               `${Math.round(c.remaining * 100)}% left, stop moved to break-even.`, true);
      }
      const before = known[c.id];
      if (before === undefined && c.status === "open" && c.category === "MY BAG") {
        notify("buy:" + c.id, `👜 Tracking your $${c.symbol}`,
               `Sell at ${price(c.entry_price * (1 + plan.take_profit_pct / 100))} · stop ${price(c.entry_price * (1 + plan.stop_loss_pct / 100))}. ` +
               `SELL NOW alerts will follow.`, false);
      } else if (before === undefined && c.status === "open") {
        notify("buy:" + c.id, `🟢 BUY $${c.symbol}${c.risky ? " (HIGH RISK)" : ""}`,
               `Near ${price(c.entry_price)} · sell at ${price(c.entry_price * (1 + plan.take_profit_pct / 100))} · ` +
               `stop ${price(c.entry_price * (1 + plan.stop_loss_pct / 100))}. Click to open in Axiom.`, false);
      } else if (before === "open" && c.status !== "open" && c.status !== "you") {
        notify("sell:" + c.id, `🔴 SELL $${c.symbol} NOW`,
               `${REASONS[c.status] || c.status} · ${c.result_pct >= 0 ? "+" : ""}${c.result_pct.toFixed(1)}% after costs`, true);
      }
    }
  }
  known = now;
  knownLeft = left;

  const open = signals.filter(c => c.status === "open" && c.chain === "solana");
  watch.sync(open).catch(() => {});
  chrome.action.setBadgeText({ text: open.length ? String(open.length) : "" });
  chrome.action.setBadgeBackgroundColor({ color: "#16c784" });
  await chrome.storage.local.set({ snapshot: {
    connected: true, at: Date.now(), plan, signals: signals.slice(0, 40), dev: watch.status(), devSold } });
}

chrome.notifications.onClicked.addListener(async id => {
  const [, ref] = id.split(":");
  const state = (await chrome.storage.local.get("snapshot")).snapshot;
  const sig = state && state.signals.find(s => String(s.id) === ref || s.address === ref);
  if (sig) openCoin(sig.axiom);
  chrome.notifications.clear(id);
});

chrome.storage.onChanged.addListener(async (changes, area) => {
  if (area === "local" && changes.settings) { await loadSettings(); known = null; }
});

async function start() {
  if (polling) return;
  await loadSettings();
  devSold = (await chrome.storage.local.get("devSold")).devSold || {};
  poll();
  polling = setInterval(poll, 2000);
}

// Chrome stops idle extension workers; the alarm wakes this one up again.
chrome.alarms.create("keepalive", { periodInMinutes: 0.5 });
chrome.alarms.onAlarm.addListener(start);
chrome.runtime.onStartup.addListener(start);
chrome.runtime.onInstalled.addListener(start);
start();
