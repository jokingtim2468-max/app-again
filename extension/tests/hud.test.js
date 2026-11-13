import { test } from "node:test";
import assert from "node:assert/strict";
import { openAction } from "../core.js";
import { findSearchInput, logoSpot, sidebarBox, sanitizeHud, hudView, minimize, restore, hudBadge,
         softNavOk, pathOf, LOGO_PX, SIDEBAR_W, NAV_WAIT_MS } from "../hud-core.js";

const rect = (left, top, width, height) => ({ left, top, width, height, right: left + width, bottom: top + height });
const VIEW = { width: 1280, height: 800 };

// ---- the anchor: Axiom's "Search by token or CA" bar ----
test("the search bar is the input whose placeholder says Search by token, in any case", () => {
  const inputs = [
    { placeholder: "Email", id: "a" },
    { placeholder: "SEARCH BY TOKEN OR CA", id: "b" },
    { placeholder: "search by token", id: "c" },
  ];
  assert.equal(findSearchInput(inputs).id, "b");                 // the first match, in page order
  assert.equal(findSearchInput([{ placeholder: "Search by token or CA" }]).placeholder, "Search by token or CA");
});

test("the search bar is also found by its aria label; no match gives null", () => {
  assert.equal(findSearchInput([{ placeholder: "", label: "Search by token or CA", id: "x" }]).id, "x");
  assert.equal(findSearchInput([{ placeholder: "Wallet address" }, { placeholder: "Amount" }]), null);
  assert.equal(findSearchInput([]), null);
  assert.equal(findSearchInput(undefined), null);
});

// ---- the collapsed logo's spot ----
test("the logo sits right of the search bar, centred on its height, at the logo's size", () => {
  const spot = logoSpot(rect(400, 12, 320, 36), rect(0, 0, 1280, 60), VIEW);
  assert.equal(spot.left, 400 + 320 + 8);
  assert.equal(spot.top, Math.round(12 + (36 - LOGO_PX) / 2));
  assert.equal(LOGO_PX, 28);
});

test("without the search bar the logo goes to the header's right side, then to the top-right corner", () => {
  const spot = logoSpot(null, rect(0, 0, 1280, 60), VIEW);
  assert.deepEqual(spot, { left: 1280 - LOGO_PX - 12, top: Math.round((60 - LOGO_PX) / 2) });
  assert.deepEqual(logoSpot(null, null, VIEW), { left: 1280 - LOGO_PX - 12, top: 12 });
  assert.deepEqual(logoSpot(rect(0, 0, 0, 0), null, VIEW), logoSpot(null, null, VIEW));   // hidden bar is not used
});

test("the logo stays inside the viewport even when the bar is at the far edge", () => {
  const spot = logoSpot(rect(1200, 0, 100, 36), null, VIEW);
  assert.ok(spot.left <= 1280 - LOGO_PX);
  assert.ok(spot.left >= 0 && spot.top >= 0);
});

// ---- the docked sidebar's box ----
test("the sidebar runs full height below Axiom's header, on the right, 300px wide", () => {
  assert.deepEqual(sidebarBox(rect(0, 0, 1280, 60), VIEW), { top: 60, height: 740, width: SIDEBAR_W });
  assert.equal(SIDEBAR_W, 300);
});

test("with no header the sidebar starts at the top; a narrow window caps its width", () => {
  assert.deepEqual(sidebarBox(null, VIEW), { top: 0, height: 800, width: 300 });
  assert.deepEqual(sidebarBox(rect(0, 0, 0, 0), VIEW), { top: 0, height: 800, width: 300 });   // zero-size header ignored
  assert.equal(sidebarBox(null, { width: 200, height: 500 }).width, 200);
});

test("a header taller than the window still leaves a visible sidebar", () => {
  const box = sidebarBox(rect(0, 0, 1280, 900), VIEW);
  assert.ok(box.height >= 1 && box.top < VIEW.height);
});

// ---- sidebar state machine: open shows the panel, collapsed shows only the logo ----
test("open shows the sidebar; collapsed shows only the logo", () => {
  const open = sanitizeHud(null);
  assert.deepEqual(hudView(open), { panel: true, logo: false });
  const folded = minimize(open);
  assert.deepEqual(hudView(folded), { panel: false, logo: true });
  assert.deepEqual(hudView(restore(folded)), { panel: true, logo: false });
});

test("collapse and restore toggle only the minimized flag, and never leave a stray state", () => {
  let s = sanitizeHud(null);
  s = minimize(minimize(s));                       // twice in a row: still collapsed once
  assert.equal(s.minimized, true);
  s = restore(restore(s));
  assert.equal(s.minimized, false);
  assert.deepEqual(Object.keys(s), ["minimized"]); // no leftover position from the old floating panel
});

test("a stored state that is missing or broken opens the sidebar", () => {
  assert.deepEqual(sanitizeHud(undefined), { minimized: false });
  assert.deepEqual(sanitizeHud({ minimized: "yes" }), { minimized: false });
  assert.deepEqual(sanitizeHud({ minimized: true }), { minimized: true });
});

test("the logo badge shows the number of coins that need a click", () => {
  assert.equal(hudBadge(0), "");
  assert.equal(hudBadge(3), "3");
  assert.equal(hudBadge(120), "99+");
  assert.equal(hudBadge(undefined), "");
});

// ---- soft navigation: did the page actually switch? ----
test("a soft navigation counts only when the path matches and the page reacted", () => {
  const base = { wantPath: "/meme/PAIR1", gotPath: "/meme/PAIR1" };
  assert.equal(softNavOk({ ...base, titleChanged: true, mutations: 0 }), true);
  assert.equal(softNavOk({ ...base, titleChanged: false, mutations: 12 }), true);
  assert.equal(softNavOk({ ...base, titleChanged: false, mutations: 0 }), false);   // URL moved, page did not
  assert.equal(softNavOk({ ...base, gotPath: "/pulse", titleChanged: true, mutations: 5 }), false);
  assert.equal(softNavOk({ wantPath: null, gotPath: null, titleChanged: true, mutations: 1 }), false);
});

test("paths are compared without the host and query", () => {
  assert.equal(pathOf("https://axiom.trade/meme/PAIR1?tab=x"), "/meme/PAIR1");
  assert.equal(pathOf("not a url"), null);
  assert.ok(NAV_WAIT_MS >= 500 && NAV_WAIT_MS <= 1500);
});

// ---- open on Axiom: reuse the Axiom tab, or open one ----
const LINK = "https://axiom.trade/meme/PAIR1";

test("no Axiom tab open: a new tab", () => {
  assert.deepEqual(openAction([], LINK), { action: "create", url: LINK });
  assert.deepEqual(openAction([{ id: 1, windowId: 1, url: "https://example.com/" }], LINK), { action: "create", url: LINK });
});

test("the Axiom tab already on this coin is only brought forward (no reload)", () => {
  const tabs = [{ id: 4, windowId: 2, url: "https://axiom.trade/meme/PAIR1#top", active: false }];
  assert.deepEqual(openAction(tabs, LINK), { action: "activate", tabId: 4, windowId: 2 });
});

test("an Axiom tab on another coin is reused for this one: the active one first", () => {
  const tabs = [
    { id: 4, windowId: 2, url: "https://axiom.trade/meme/OTHER", active: false },
    { id: 9, windowId: 3, url: "https://axiom.trade/pulse", active: true },
  ];
  assert.deepEqual(openAction(tabs, LINK), { action: "navigate", tabId: 9, windowId: 3, url: LINK });
  assert.deepEqual(openAction([tabs[0]], LINK), { action: "navigate", tabId: 4, windowId: 2, url: LINK });
});

test("tabs that are not Axiom, or have no id, are never reused", () => {
  const tabs = [{ id: 1, windowId: 1, url: "http://axiom.trade.evil.example/x", active: true },
                { windowId: 1, url: "https://axiom.trade/meme/A", active: true }];
  assert.deepEqual(openAction(tabs, LINK), { action: "create", url: LINK });
});
