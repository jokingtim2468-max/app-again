// The Axiom HUD: a docked sidebar with the bot's BUY / SELL coins, on axiom.trade pages only.
// It overlays the right edge (it pushes nothing) and collapses to a logo beside Axiom's search bar.
// Display and navigation only: it never clicks Axiom's buy or sell buttons, fills a trade form or touches a wallet.
// Shadow DOM, so Axiom's CSS cannot reach it. The feed comes from the background worker (not from the app).
// Open moves the same tab without a reload (page-nav.js, in the page's world), falling back to a normal load.
// The pure logic lives in hud-core.js and core.js (imported here, since content scripts are not modules).

// The background asks this tab to open a coin without a reload. It answers soft: true only when the page switched.
// Registered first, so it works even while the rest of the HUD is still starting.
if (window.top === window && typeof chrome !== "undefined" && chrome.runtime && chrome.runtime.onMessage) {
  chrome.runtime.onMessage.addListener((msg, _sender, reply) => {
    if (!msg || msg.target !== "hud" || msg.type !== "soft-open") return false;
    if (window.__cmSoftOpen) window.__cmSoftOpen(msg.url).then(soft => reply({ ok: true, soft }), () => reply({ ok: false }));
    else reply({ ok: false });
    return true;
  });
}

(async () => {
  if (window.top !== window) return;   // the main page only, not the frames inside it
  const asset = p => chrome.runtime.getURL(p);
  const [core, hud] = await Promise.all([import(asset("core.js")), import(asset("hud-core.js"))]);
  const { money, mcap, feedKey, freshItems, EXIT_REASONS } = core;
  const { sanitizeHud, hudView, minimize, restore, findSearchInput, logoSpot, sidebarBox, hudBadge,
          softNavOk, pathOf, SIDEBAR_W, LOGO_PX, NAV_WAIT_MS } = hud;
  const LOGO_URL = asset("icons/detective.svg");
  const reduce = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const view = () => ({ width: innerWidth, height: innerHeight });
  const headerEl = () => document.querySelector("header, [role=banner]");
  const rectOf = r => { const b = r.getBoundingClientRect(); return { left: b.left, top: b.top, right: b.right, bottom: b.bottom, width: b.width, height: b.height }; };

  // ---- soft navigation: the page's own router, then a check that the page really switched ----
  let navReady = null;
  function loadPageNav() {
    if (!navReady) navReady = new Promise(res => {
      const s = document.createElement("script");
      s.src = asset("page-nav.js");
      s.onload = () => { s.remove(); res(true); };
      s.onerror = () => { s.remove(); res(false); };   // the page's policy may refuse it: then we fall back
      (document.head || document.documentElement).append(s);
    });
    return navReady;
  }
  window.__cmSoftOpen = async url => {
    const want = pathOf(url);
    if (!want || location.pathname === want) return false;   // same page: nothing to switch
    const run = async () => {
      const title = document.title;
      let mutations = 0;
      const mo = new MutationObserver(list => { mutations += list.length; });
      mo.observe(document.body || document.documentElement, { childList: true, subtree: true, characterData: true });
      // loadPageNav resolves once page-nav.js has run in the page (its load event), so its listener is in place.
      const inPage = await loadPageNav();
      if (inPage) window.dispatchEvent(new CustomEvent("callout-master:navigate", { detail: url }));
      else {
        // the page refused the script: push the state from here (the router still listens for popstate)
        try { history.pushState(null, "", url); window.dispatchEvent(new PopStateEvent("popstate", { state: null })); } catch (e) { /* fall back */ }
      }
      await new Promise(r => setTimeout(r, NAV_WAIT_MS));
      mo.disconnect();
      return softNavOk({ wantPath: want, gotPath: location.pathname, titleChanged: document.title !== title, mutations });
    };
    const ok = await run();
    if (!ok) location.assign(url);   // the page did not really switch: a normal load
    return ok;
  };

  // A card's Open button in this tab.
  const openHere = url => {
    if (!/^https:\/\/axiom\.trade\//.test(url || "")) return;
    window.__cmSoftOpen(url).catch(() => { location.assign(url); });
  };

  const host = document.createElement("div");
  host.id = "callout-master-hud";
  host.style.cssText = "all:initial;position:fixed;left:0;top:0;width:0;height:0;z-index:2147483000";
  const root = host.attachShadow({ mode: "closed" });
  root.innerHTML = `<style>
    [hidden]{display:none !important}
    .panel{position:fixed;right:0;width:${SIDEBAR_W}px;background:#0b0b0b;border-left:1px solid #222;color:#f2f2f2;
      font:12px/1.35 "Segoe UI",system-ui,sans-serif;
      display:flex;flex-direction:column;box-sizing:border-box;box-shadow:-8px 0 24px rgba(0,0,0,.45)}
    .head{display:flex;align-items:center;gap:8px;padding:10px 10px 10px 12px;border-bottom:1px solid #222;flex:none}
    .head img{width:18px;height:18px;flex:none}
    .title{font-weight:600;flex:1;white-space:nowrap}
    .count{color:#8f8f8f;font:11px Consolas,ui-monospace,monospace;white-space:nowrap}
    .x{all:unset;cursor:pointer;color:#8f8f8f;font-size:17px;line-height:1;width:22px;height:22px;text-align:center;border-radius:5px}
    .x:hover{color:#f2f2f2;background:#1a1a1a}
    .status{padding:8px 12px;color:#8f8f8f;font-size:11px;border-bottom:1px solid #1a1a1a;flex:none}
    .list{flex:1;overflow:auto;min-height:0}
    .row{display:grid;grid-template-columns:34px 1fr;gap:9px;padding:10px 12px;border-bottom:1px solid #161616}
    .ico{width:34px;height:34px;border-radius:7px;border:1px solid #222;background:#000;display:flex;align-items:center;
      justify-content:center;font:600 9px Consolas,ui-monospace,monospace;color:#8f8f8f;overflow:hidden}
    .ico img{width:100%;height:100%;object-fit:cover}
    .l1{display:flex;align-items:center;gap:6px;min-width:0}
    .sym{font-family:"Segoe UI",system-ui,sans-serif;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;max-width:130px}
    .tag{font:600 9.5px Consolas,ui-monospace,monospace;letter-spacing:.5px;padding:1px 5px;border-radius:4px;border:1px solid #222;color:#f2f2f2}
    .tag.buy{color:#5fd39a;border-color:#5fd39a}
    .tag.sell{color:#ef6b7b;border-color:#ef6b7b}
    .meta{margin-top:3px;color:#8f8f8f;font:11px Consolas,ui-monospace,monospace;display:flex;gap:10px;white-space:nowrap}
    .profit{color:#5fd39a}.loss{color:#ef6b7b}
    .btns{display:flex;gap:6px;margin-top:7px;flex-wrap:wrap}
    button.b{font:500 11px system-ui,sans-serif;color:#f2f2f2;background:#000;border:1px solid #222;border-radius:6px;
      padding:4px 8px;cursor:pointer;white-space:nowrap}
    button.b:hover{border-color:#444}
    button.b:disabled{opacity:.5;cursor:default}
    button.b.p{background:#f2f2f2;color:#000;border-color:#f2f2f2;font-weight:600}
    .foot{padding:7px 12px;color:#5c5c5c;font-size:10.5px;border-top:1px solid #1a1a1a;flex:none}
    .empty{padding:24px 14px;text-align:center;color:#8f8f8f}
    .empty b{display:block;color:#f2f2f2;font-weight:600;margin-bottom:4px}
    .logo{position:fixed;width:${LOGO_PX}px;height:${LOGO_PX}px;padding:0;border-radius:8px;
      border:1px solid #222;background:#0b0b0b;cursor:pointer;display:flex;align-items:center;justify-content:center;
      box-shadow:0 4px 14px rgba(0,0,0,.45);box-sizing:border-box}
    .logo:hover{border-color:#444}
    .logo img{width:18px;height:18px}
    .badge{position:absolute;top:-6px;right:-6px;min-width:16px;height:16px;padding:0 4px;border-radius:8px;background:#f2f2f2;
      color:#000;font:600 10px Consolas,ui-monospace,monospace;display:flex;align-items:center;justify-content:center;box-sizing:border-box}
    .badge:empty{display:none}
    .logo.pulse{animation:pulse .9s ease-out 1}
    @keyframes pulse{0%{box-shadow:0 0 0 0 rgba(242,242,242,.55)}100%{box-shadow:0 0 0 12px rgba(242,242,242,0)}}
    @media (prefers-reduced-motion: reduce){.logo.pulse{animation:none}}
  </style>
  <aside class="panel" hidden>
    <div class="head"><img src="${LOGO_URL}" alt=""><span class="title">Callout Master</span><span class="count"></span>
      <button class="x" title="Collapse to the logo" aria-label="Collapse">×</button></div>
    <div class="status" hidden></div>
    <div class="list"></div>
    <div class="foot">Shows your bot's calls. Buy and sell on Axiom yourself.</div>
  </aside>
  <button class="logo" title="Callout Master: open the sidebar" aria-label="Open Callout Master" hidden>
    <img src="${LOGO_URL}" alt=""><span class="badge"></span></button>`;
  const $ = sel => root.querySelector(sel);
  const panel = $(".panel"), logo = $(".logo"), list = $(".list"), statusEl = $(".status");
  const countEl = $(".count"), badgeEl = $(".badge");

  let state = { minimized: false };
  let feed = null;
  let known = null;
  let listSig = "";

  const save = () => { try { chrome.storage.local.set({ hud: state }); } catch (e) { /* extension reloaded */ } };
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const initials = sym => String(sym || "?").slice(0, 4).toUpperCase();

  // ---- placement ----
  function placeSidebar() {
    const box = sidebarBox(headerEl() ? rectOf(headerEl()) : null, view());
    panel.style.top = box.top + "px";
    panel.style.height = box.height + "px";
    panel.style.width = box.width + "px";
  }

  // Axiom's "Search by token or CA" bar: the first visible input that says so. Else the page header's right side.
  function placeLogo() {
    const inputs = [...document.querySelectorAll("input")].filter(i => i.getBoundingClientRect().width > 0)
      .map(i => ({ placeholder: i.placeholder, label: i.getAttribute("aria-label"), el: i }));
    const hit = findSearchInput(inputs);
    const header = headerEl();
    const spot = logoSpot(hit ? rectOf(hit.el) : null, header ? rectOf(header) : null, view());
    logo.style.left = spot.left + "px";
    logo.style.top = spot.top + "px";
  }

  let raf = 0;
  const scheduleLayout = () => {
    if (raf) return;
    raf = requestAnimationFrame(() => {
      raf = 0;
      if (hudView(state).panel) placeSidebar();
      if (hudView(state).logo) placeLogo();
    });
  };

  // ---- the list ----
  function status() {
    if (!feed) return "Starting…";
    if (!feed.paired) return "Not paired. Paste the pairing code in the extension's options.";
    if (!feed.connected) return "The Callout Master app is not running. Values may be stale.";
    return "";
  }

  function row(item) {
    const sell = item.side === "SELL";
    const r = el("div", "row");
    r.dataset.mint = item.mint;
    r.dataset.side = item.side;
    if (/^https:\/\/axiom\.trade\//.test(item.axiom || "")) r.dataset.axiom = item.axiom;
    const ico = el("div", "ico");
    if (/^https:\/\//.test(item.icon || "")) {
      const img = el("img");
      img.alt = "";
      img.referrerPolicy = "no-referrer";
      img.onerror = () => { ico.textContent = initials(item.symbol); };
      img.src = item.icon;
      ico.append(img);
    } else {
      ico.textContent = initials(item.symbol);
    }
    const body = el("div");
    const l1 = el("div", "l1");
    const tag = el("span", "tag " + (sell ? "sell" : "buy"), sell ? "SELL" : "BUY");
    if (sell && EXIT_REASONS[item.reason]) tag.title = EXIT_REASONS[item.reason];
    l1.append(el("span", "sym", "$" + (item.symbol || "?")), tag);
    const meta = el("div", "meta");
    meta.append(el("span", "", "MC " + mcap(item.mcap)));
    if (item.wallet_gain_usd !== null && item.wallet_gain_usd !== undefined) {
      meta.append(el("span", Number(item.wallet_gain_usd) < 0 ? "loss" : "profit", "wallet " + money(item.wallet_gain_usd)));
    }
    const btns = el("div", "btns");
    const open = el("button", "b p", "Open");
    open.dataset.act = "open";
    open.title = "Open this coin on Axiom (no reload)";
    const gone = el("button", "b", sell ? "I already sold" : "I didn't take this");
    gone.dataset.act = "gone";
    btns.append(open, gone);
    body.append(l1, meta, btns);
    r.append(ico, body);
    return r;
  }

  function renderList() {
    const items = (feed && feed.items) || [];
    const text = status();
    const sig = JSON.stringify([items, text]);
    statusEl.hidden = !text;
    statusEl.textContent = text;
    countEl.textContent = feed && feed.paired && feed.connected && items.length ? items.length + " to act on" : "";
    if (sig === listSig) return;
    listSig = sig;
    list.replaceChildren();
    if (!items.length && !text) {
      const box = el("div", "empty");
      box.append(el("b", "", "Nothing to do right now"), "The bot will show calls here.");
      list.append(box);
    }
    for (const item of items) list.append(row(item));
  }

  function render() {
    const v = hudView(state);
    panel.hidden = !v.panel;
    logo.hidden = !v.logo;
    scheduleLayout();
    badgeEl.textContent = hudBadge(feed && feed.items ? feed.items.length : 0);
    renderList();
  }

  function pulse() {
    if (reduce) return;
    logo.classList.remove("pulse");
    void logo.offsetWidth;
    logo.classList.add("pulse");
  }
  logo.addEventListener("animationend", () => logo.classList.remove("pulse"));

  function onFeed(next) {
    feed = next || null;
    const items = (feed && feed.items) || [];
    const { fresh, keys } = freshItems(items, known);
    known = keys;
    if (fresh.length && hudView(state).logo) pulse();
    render();
  }

  // ---- clicks ----
  list.addEventListener("click", async e => {
    const btn = e.target.closest("button[data-act]");
    if (!btn) return;
    const r = btn.closest(".row");
    if (btn.dataset.act === "open") {
      if (r.dataset.axiom) openHere(r.dataset.axiom);   // this tab; still no trading action
      return;
    }
    btn.disabled = true;
    try {
      const res = await chrome.runtime.sendMessage({ target: "background",
        type: r.dataset.side === "SELL" ? "sold" : "dismiss", mint: r.dataset.mint });
      if (!res || !res.ok) throw new Error((res && res.error) || "failed");
      r.remove();
      listSig = "";
    } catch (err) {
      btn.disabled = false;
      statusEl.hidden = false;
      statusEl.textContent = "Could not reach the app. Try again.";
    }
  });

  // X collapses the sidebar to the logo; the logo brings it back.
  $(".x").addEventListener("click", () => { state = minimize(state); save(); render(); });
  logo.addEventListener("click", () => { state = restore(state); save(); render(); });

  addEventListener("resize", scheduleLayout);
  new MutationObserver(scheduleLayout).observe(document.documentElement, { childList: true, subtree: true });
  addEventListener("scroll", scheduleLayout, true);
  setInterval(scheduleLayout, 1500);

  // The other Axiom tabs: collapse or restore, or a new feed, shows here too.
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== "local") return;
    if (changes.hud) { state = sanitizeHud(changes.hud.newValue); render(); }
    if (changes.feed) onFeed(changes.feed.newValue);
  });

  // ---- start ----
  document.documentElement.append(host);
  try {
    const stored = await chrome.storage.local.get(["hud", "feed"]);
    state = sanitizeHud(stored.hud);
    feed = stored.feed || null;
    known = ((feed && feed.items) || []).map(feedKey);
    const reply = await chrome.runtime.sendMessage({ target: "background", type: "feed" });
    if (reply && reply.ok) feed = reply.feed || null;
  } catch (e) { /* the extension was reloaded: show what we have */ }
  render();
})().catch(() => { /* the HUD is optional: a failure never touches the page */ });
