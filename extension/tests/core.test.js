import { test } from "node:test";
import assert from "node:assert/strict";
import { mergeSettings, cleanToken, pairingLooksValid, freshItems, feedKey, alertFor, devSoldAlert,
         badgeFor, money, gainClass, mcap, toneFor, TONES, DEFAULT_SETTINGS } from "../core.js";

const BUY = { id: 7, side: "BUY", mint: "M".repeat(44), symbol: "MOON", name: "Moon", mcap: 2.5e6, risky: false, at: 1 };
const SELL = { id: 9, side: "SELL", mint: "S".repeat(44), symbol: "DOGE", name: "Doge", mcap: null, reason: "tp",
               wallet_gain_usd: 123.4, at: 2 };

test("the first poll after pairing only remembers the feed; it does not replay it", () => {
  const first = freshItems([BUY, SELL], null);
  assert.deepEqual(first.fresh, []);
  assert.deepEqual(first.keys, ["BUY:7", "SELL:9"]);
  const next = freshItems([BUY, SELL, { ...BUY, id: 8 }], first.keys);
  assert.deepEqual(next.fresh.map(feedKey), ["BUY:8"]);       // only what is new alerts
  assert.deepEqual(freshItems([SELL], next.keys).fresh, []);   // leaving the feed alerts nothing
});

test("a BUY and a SELL on the same call are separate alerts", () => {
  assert.notEqual(feedKey({ side: "BUY", id: 3 }), feedKey({ side: "SELL", id: 3 }));
});

test("alerts follow the switches and pick the sound slot", () => {
  const all = { buy: true, sell: true, devSold: true, trim: true };
  const buy = alertFor(BUY, all);
  assert.equal(buy.slot, "buy");
  assert.equal(buy.urgent, false);
  assert.match(buy.title, /BUY \$MOON/);
  const sell = alertFor(SELL, all);
  assert.equal(sell.slot, "sell");
  assert.equal(sell.urgent, true);
  assert.match(sell.message, /Take profit hit/);
  assert.match(sell.message, /\+\$123\.40/);                  // dollars, as in the feed
  assert.equal(alertFor(BUY, { ...all, buy: false }), null);
  assert.equal(alertFor(SELL, { ...all, sell: false }), null);
});

test("the dev-sold alarm goes to the vip slot and says how much was dumped", () => {
  const a = devSoldAlert({ symbol: "MOON", baseline: 1000, current: 100 });
  assert.equal(a.slot, "vip");
  assert.equal(a.urgent, true);
  assert.match(a.message, /dumped 90%/);
});

test("badge: count when paired and connected, off when the app is down, ! when unpaired", () => {
  assert.deepEqual(badgeFor({ count: 3 }), { text: "3", color: "#5fd39a" });
  assert.deepEqual(badgeFor({ count: 0 }).text, "");
  assert.equal(badgeFor({ connected: false }).text, "off");
  assert.equal(badgeFor({ paired: false }).text, "!");
});

test("money and gain colours: dollars, signed, muted when unknown", () => {
  assert.equal(money(123.4), "+$123.40");
  assert.equal(money(-4), "-$4.00");
  assert.equal(money(0), "$0.00");
  assert.equal(money(null), "—");
  assert.equal(gainClass(5), "profit");
  assert.equal(gainClass(-5), "loss");
  assert.equal(gainClass(null), "muted");
});

test("market cap is abbreviated", () => {
  assert.equal(mcap(2.5e6), "$2.5M");
  assert.equal(mcap(12_300), "$12.3K");
  assert.equal(mcap(null), "—");
});

test("settings merge over the defaults and keep the alert switches complete", () => {
  const s = mergeSettings({ port: 9000, alerts: { sell: false } });
  assert.equal(s.port, 9000);
  assert.deepEqual(s.alerts, { ...DEFAULT_SETTINGS.alerts, sell: false });
  assert.equal(mergeSettings(undefined).port, 8765);
});

test("pasted pairing codes are cleaned and checked", () => {
  assert.equal(cleanToken('  "abcDEF123_-abcDEF123"\n '), "abcDEF123_-abcDEF123");
  assert.equal(pairingLooksValid("abcDEF123_-abcDEF123"), true);
  assert.equal(pairingLooksValid("short"), false);
  assert.equal(pairingLooksValid("has spaces in it ok 1234567890"), false);
});

test("built-in tones: BUY rises, SELL falls, every slot has notes", () => {
  const buy = toneFor("buy");
  assert.ok(buy[1].f > buy[0].f);
  const sell = toneFor("sell");
  assert.ok(sell[sell.length - 1].f < sell[0].f);
  for (const slot of ["buy", "sell", "vip"]) assert.ok(TONES[slot].length >= 2);
  assert.deepEqual(toneFor("nope"), TONES.buy);
});
