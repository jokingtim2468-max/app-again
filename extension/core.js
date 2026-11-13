// Pure logic for the Callout Master extension: no chrome.* calls, so node can test it.
// The extension only shows alerts and the coins that need a click. It never trades.

export const DEFAULT_SETTINGS = {
  port: 8765,
  token: "",                 // the pairing code from the app's Settings, pasted once
  volume: 80,                // 0-100
  alerts: { buy: true, sell: true, devSold: true, trim: true },
  rpcHttp: "https://api.mainnet-beta.solana.com",
  rpcWs: "wss://api.mainnet-beta.solana.com",
  devDropPct: 50,
  openAxiomOnDevSell: true,
};

export const EXIT_REASONS = {
  tp: "Take profit hit", trail: "Trailing stop: dropped off its high", sl: "Stop loss hit",
  dev: "Dev sold", expired: "Time up: max hold reached", safety: "Safety check found a rug sign",
  sellers: "Sellers took over from buyers",
};

export function mergeSettings(stored) {
  const s = stored || {};
  return { ...DEFAULT_SETTINGS, ...s, alerts: { ...DEFAULT_SETTINGS.alerts, ...(s.alerts || {}) } };
}

// A pasted pairing code: surrounding spaces, quotes or a trailing newline are dropped.
export function cleanToken(text) {
  return String(text || "").trim().replace(/^["']|["']$/g, "").trim();
}

export function pairingLooksValid(token) {
  return /^[A-Za-z0-9_-]{20,}$/.test(token || "");
}

export const feedKey = item => `${item.side}:${item.id}`;

// Items that were not in the previous feed. prev = null means the first poll after pairing:
// remember what is there without alerting, so opening the extension does not replay the whole feed.
export function freshItems(items, prev) {
  const keys = items.map(feedKey);
  if (!Array.isArray(prev)) return { fresh: [], keys };
  const before = new Set(prev);
  return { fresh: items.filter(i => !before.has(feedKey(i))), keys };
}

export function money(value) {
  if (value === null || value === undefined || value === "" || Number.isNaN(Number(value))) return "—";
  const n = Number(value);
  const sign = n > 0 ? "+" : n < 0 ? "-" : "";
  return `${sign}$${Math.abs(n).toLocaleString("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
}

export function gainClass(value) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) return "muted";
  return Number(value) > 0 ? "profit" : Number(value) < 0 ? "loss" : "muted";
}

export function mcap(value) {
  const n = Number(value);
  if (!value || Number.isNaN(n)) return "—";
  if (n >= 1e9) return `$${(n / 1e9).toFixed(1)}B`;
  if (n >= 1e6) return `$${(n / 1e6).toFixed(1)}M`;
  if (n >= 1e3) return `$${(n / 1e3).toFixed(1)}K`;
  return `$${Math.round(n)}`;
}

// What to show and play for one feed item, or null when that alert is switched off.
export function alertFor(item, alerts) {
  if (item.side === "BUY") {
    if (!alerts.buy) return null;
    return { slot: "buy", urgent: false, title: `BUY $${item.symbol}${item.risky ? " (HIGH RISK)" : ""}`,
             message: `Market cap ${mcap(item.mcap)}. Not taken yet. Click to open it on Axiom.` };
  }
  if (item.side === "SELL") {
    if (!alerts.sell) return null;
    return { slot: "sell", urgent: true, title: `SELL $${item.symbol} NOW`,
             message: `${EXIT_REASONS[item.reason] || "The bot called the exit"}. Wallet gain on it: ${money(item.wallet_gain_usd)}.` };
  }
  return null;
}

export function devSoldAlert(event) {
  const drop = event.baseline ? Math.round(100 * (1 - event.current / event.baseline)) : 100;
  return { slot: "vip", urgent: true, title: `DEV SOLD $${event.symbol} - SELL NOW`,
           message: `Creator wallet dumped ${drop}% of its tokens. Opening the coin in Axiom.` };
}

// The toolbar badge: the number of coins that need a click.
export function badgeFor({ count = 0, paired = true, connected = true }) {
  if (!paired) return { text: "!", color: "#8f8f8f" };
  if (!connected) return { text: "off", color: "#ef6b7b" };
  return { text: count > 0 ? String(count) : "", color: "#5fd39a" };
}

export const TONES = {
  buy: [{ f: 660, t: 0, d: 0.12 }, { f: 880, t: 0.14, d: 0.16 }],
  sell: [{ f: 880, t: 0, d: 0.12 }, { f: 660, t: 0.14, d: 0.12 }, { f: 440, t: 0.28, d: 0.22 }],
  vip: [{ f: 988, t: 0, d: 0.1 }, { f: 988, t: 0.14, d: 0.1 }, { f: 1319, t: 0.28, d: 0.3 }],
};

export function toneFor(slot) {
  return TONES[slot] || TONES.buy;
}

export const SOUND_SLOTS = ["buy", "sell", "vip"];

// ---- Open on Axiom: reuse an Axiom tab when one is open, otherwise open a new tab ----
// tabs = chrome.tabs.query results. Returns what the background should do:
//  {action: "activate", tabId, windowId}          an Axiom tab already shows this link: just bring it forward
//  {action: "navigate", tabId, windowId, url}     reuse an Axiom tab (the active one if there is one) for the link
//  {action: "create", url}                        no Axiom tab is open
const hashless = u => String(u || "").split("#")[0];
export function openAction(tabs, url) {
  const axiom = (tabs || []).filter(t => t && t.id != null && /^https:\/\/axiom\.trade\//.test(t.url || ""));
  if (!axiom.length) return { action: "create", url };
  const same = axiom.find(t => hashless(t.url) === hashless(url));
  if (same) return { action: "activate", tabId: same.id, windowId: same.windowId };
  const pick = axiom.find(t => t.active) || axiom[0];
  return { action: "navigate", tabId: pick.id, windowId: pick.windowId, url };
}
