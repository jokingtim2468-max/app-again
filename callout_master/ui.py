"""The app page. One self-contained document; all data is rendered with textContent
(token names and tweets are untrusted text) and only https links are made clickable."""

PAGE = r"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Callout Master</title>
<style>
:root{--bg:#0b0e14;--panel:#131823;--line:#222a39;--text:#d7dce5;--mute:#7d8799;
--green:#2fd08a;--red:#ff5d6c;--amber:#ffb347;--blue:#5aa9ff;--purple:#b28cff}
*{box-sizing:border-box}
html,body{height:100%;margin:0}
body{background:var(--bg);color:var(--text);font:13px/1.45 "Segoe UI",system-ui,sans-serif;display:flex;flex-direction:column}
header{display:flex;flex-wrap:wrap;gap:10px 16px;align-items:center;padding:10px 16px;border-bottom:1px solid var(--line)}
h1{font-size:16px;margin:0;letter-spacing:.3px}
h1 small{color:var(--mute);font-weight:400;margin-left:6px}
#status{color:var(--mute)}
#status.stale{color:var(--red)}
.spacer{flex:1}
input,select,button{font:inherit;color:var(--text);background:#0e131c;border:1px solid var(--line);border-radius:6px;padding:6px 9px}
button{cursor:pointer;background:#1a2231}
button:hover{border-color:var(--blue)}
button.primary{background:var(--blue);color:#06101d;border-color:var(--blue);font-weight:600}
#add{width:300px}
#stats{display:flex;flex-wrap:wrap;gap:8px;padding:8px 16px;border-bottom:1px solid var(--line)}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:8px;padding:5px 10px}
.stat b{display:block;font-size:11px;color:var(--mute);font-weight:600;letter-spacing:.5px}
main{flex:1;min-height:0;display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:10px;padding:10px 16px 14px}
@media(max-width:1100px){main{grid-template-columns:repeat(2,minmax(0,1fr));overflow:auto}section{min-height:420px}}
section{background:var(--panel);border:1px solid var(--line);border-radius:10px;display:flex;flex-direction:column;min-height:0}
section h2{font-size:12px;letter-spacing:.8px;text-transform:uppercase;margin:0;padding:10px 12px;border-bottom:1px solid var(--line);display:flex;justify-content:space-between}
section h2 span{color:var(--mute);font-weight:400;text-transform:none;letter-spacing:0}
.list{overflow:auto;flex:1;min-height:0}
h3{font-size:11px;color:var(--mute);letter-spacing:.6px;text-transform:uppercase;margin:0;padding:8px 12px 4px}
.row{padding:8px 12px;border-bottom:1px solid var(--line);cursor:default}
.row:hover{background:#171d2a}
.top{display:flex;gap:6px;align-items:center;flex-wrap:wrap}
.sym{font-weight:700;font-size:14px}
.sub{color:var(--mute);margin-top:2px;overflow-wrap:anywhere}
.badge{font-size:10px;font-weight:700;letter-spacing:.4px;border-radius:4px;padding:1px 5px;border:1px solid var(--line);color:var(--mute)}
.b-MIGRATED,.b-MIGRATION{color:var(--purple);border-color:var(--purple)}
.b-NEW{color:var(--blue);border-color:var(--blue)}
.b-PRE-MIGRATION,.b-BONDING{color:var(--amber);border-color:var(--amber)}
.b-risk,.b-sl,.b-dev{color:var(--red);border-color:var(--red)}
.b-call,.b-tp{color:var(--green);border-color:var(--green)}
.b-open{color:var(--blue);border-color:var(--blue)}
.score{margin-left:auto;font-weight:700;font-variant-numeric:tabular-nums}
.bar{height:3px;background:#1d2534;border-radius:2px;margin-top:6px;overflow:hidden}
.bar i{display:block;height:100%;background:var(--blue)}
.bar i.hot{background:var(--green)}.bar i.amber{background:var(--amber)}
.up{color:var(--green);white-space:nowrap}.down{color:var(--red);white-space:nowrap}
.links{display:flex;gap:10px;margin-top:4px}
.links a,.links button{color:var(--blue);text-decoration:none;background:none;border:0;padding:0;font-size:12px;cursor:pointer}
.why{margin:6px 0 0;padding:0;list-style:none;color:var(--mute);display:none}
.row.openrow .why{display:block}
.why li.good::before{content:"+ ";color:var(--green)}
.why li.warn::before{content:"! ";color:var(--amber)}
.empty{color:var(--mute);padding:16px 12px}
.log{white-space:pre-wrap;overflow-wrap:anywhere}
dialog{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:12px;width:560px;max-width:92vw;padding:18px}
dialog::backdrop{background:rgba(0,0,0,.6)}
dialog h2{margin:0 0 10px;font-size:15px}
dialog label{display:block;color:var(--mute);margin-top:10px}
dialog input,dialog select{width:100%;margin-top:3px}
.grid2{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}
.actions{display:flex;justify-content:flex-end;gap:8px;margin-top:16px}
#msg{color:var(--amber)}
</style></head><body>
<header>
  <h1>Callout Master<small id="ver"></small></h1>
  <span id="status">starting…</span>
  <span class="spacer"></span>
  <span id="msg"></span>
  <input id="add" placeholder="Paste a contract address to watch">
  <button id="addBtn">Watch</button>
  <label><input type="checkbox" id="sound" checked> Sound</label>
  <button id="settingsBtn">Settings</button>
</header>
<div id="stats"></div>
<main>
  <section><h2>Radar <span id="radarN"></span></h2><div class="list" id="radar"></div></section>
  <section><h2>Callouts &amp; flagged <span id="calloutN"></span></h2><div class="list" id="callouts"></div></section>
  <section><h2>Migrations</h2><div class="list" id="migs"></div></section>
  <section><h2>Twitter callers <span id="xN"></span></h2><div class="list" id="tweets"></div>
    <h2>Alert log</h2><div class="list" id="log"></div></section>
</main>
<dialog id="dlg"><h2>Settings</h2>
  <form id="form" method="dialog">
    <label>Discord webhook URL<input name="discord_webhook_url"></label>
    <div class="grid2">
      <label>Telegram bot token<input name="telegram_bot_token"></label>
      <label>Telegram chat ID<input name="telegram_chat_id"></label>
    </div>
    <label>X (Twitter) API bearer token<input name="x_bearer_token"></label>
    <label>Caller accounts to follow (comma separated, no @)<input name="x_accounts"></label>
    <div class="grid2">
      <label>Callers needed before a coin is watched<input name="x_min_mentions" type="number" min="1"></label>
      <label>Callout score (0–100)<input name="callout_score" type="number" min="0" max="100"></label>
      <label>Fresh-migration callout score<input name="migration_min_score" type="number" min="0" max="100"></label>
      <label>About-to-migrate alert at (% of curve)<input name="near_migration_pct" type="number" min="50" max="100"></label>
      <label>Minimum liquidity (USD)<input name="min_liquidity_usd" type="number" min="0"></label>
      <label>Coins RugCheck marks dangerous<select name="rug_mode"><option value="flag">Call out as HIGH RISK</option><option value="reject">Never call out</option></select></label>
      <label>Paper take profit (%)<input name="take_profit_pct" type="number"></label>
      <label>Paper stop loss (%)<input name="stop_loss_pct" type="number"></label>
    </div>
    <label>Trade link for Solana coins ({pair} or {address})<input name="terminal_url"></label>
    <div class="actions"><button type="button" id="cancel">Cancel</button><button class="primary" id="save" type="button">Save</button></div>
  </form>
</dialog>
<script>
const TOKEN = "__TOKEN__";
const $ = id => document.getElementById(id);
const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
const money = n => n >= 1e9 ? "$" + (n/1e9).toFixed(2) + "B" : n >= 1e6 ? "$" + (n/1e6).toFixed(2) + "M" : n >= 1e3 ? "$" + (n/1e3).toFixed(1) + "K" : "$" + Math.round(n || 0);
const price = n => "$" + Number(n).toPrecision(4);
const pct = n => (n >= 0 ? "+" : "") + Number(n).toFixed(1) + "%";
const ago = t => { const s = Date.now()/1000 - t; return s < 90 ? Math.round(s) + "s ago" : s < 5400 ? Math.round(s/60) + "m ago" : (s/3600).toFixed(1) + "h ago"; };
const openRows = new Set(); let seenAlerts = null, termUrl = "";

function pctSpan(n, label) { const s = el("span", n >= 0 ? "up" : "down", pct(n)); if (label) s.textContent = label + " " + s.textContent; return s; }
function badge(text, kind) { return el("span", "badge b-" + kind, text); }
function catBadge(c) { return badge(c, c === "NEW PAIR" ? "NEW" : c); }
function links(row, o) {
  const box = el("div", "links");
  const add = (label, url) => { if (typeof url === "string" && url.startsWith("https://")) { const a = el("a", "", label); a.href = url; a.target = "_blank"; a.rel = "noopener noreferrer"; box.append(a); } };
  add("DexScreener", o.url);
  if (o.chain === "solana" && termUrl && (o.pair || o.address)) add("Trade", termUrl.replace("{pair}", o.pair || o.address).replace("{address}", o.address));
  const copy = el("button", "", "Copy CA"); copy.onclick = ev => { ev.stopPropagation(); navigator.clipboard.writeText(o.address); copy.textContent = "Copied"; setTimeout(() => copy.textContent = "Copy CA", 1200); };
  box.append(copy); row.append(box);
}
function fill(id, items, make, emptyText) {
  const box = $(id), top = box.scrollTop; box.replaceChildren();
  if (!items.length) box.append(el("div", "empty", emptyText));
  for (const it of items) box.append(make(it));
  box.scrollTop = top;
}
function expandable(row, key) { if (openRows.has(key)) row.classList.add("openrow"); row.onclick = () => { openRows.has(key) ? openRows.delete(key) : openRows.add(key); row.classList.toggle("openrow"); }; }

function radarRow(r) {
  const row = el("div", "row"), top = el("div", "top");
  top.append(el("span", "sym", "$" + r.symbol), badge(r.chain, "chain"), catBadge(r.category));
  if (r.risky) top.append(badge("HIGH RISK", "risk"));
  if (r.level) top.append(badge(r.level.replace("HIGH RISK ", ""), "call"));
  if (r.mentions) top.append(badge("X ×" + r.mentions, "NEW"));
  top.append(el("span", "score", r.score.toFixed(0)));
  const sub = el("div", "sub");
  sub.append(price(r.price) + " · MC " + money(r.mcap) + " · Liq " + money(r.liq) + " · " + (r.age_h < 1 ? Math.round(r.age_h*60) + "m" : r.age_h.toFixed(1) + "h") + " old · ", pctSpan(r.c5, "5m"), " ", pctSpan(r.c1h, "1h"));
  const bar = el("div", "bar"), fillBar = el("i", r.score >= 65 ? "hot" : ""); fillBar.style.width = r.score + "%"; bar.append(fillBar);
  const why = el("ul", "why");
  for (const x of r.reasons) why.append(el("li", "good", x));
  for (const x of r.warnings) why.append(el("li", "warn", x));
  if (!r.reasons.length && !r.warnings.length) why.append(el("li", "", "No strong signals yet."));
  row.append(top, sub, bar, why); links(row, r); expandable(row, "r" + r.address); return row;
}
function calloutRow(c) {
  const row = el("div", "row"), top = el("div", "top");
  top.append(el("span", "sym", "$" + c.symbol), badge(c.chain, "chain"), catBadge(c.category || "?"));
  if (c.risky) top.append(badge("HIGH RISK", "risk"));
  top.append(badge({open: "OPEN", tp: "TAKE PROFIT", sl: "STOPPED", dev: "DEV SOLD", expired: "EXPIRED"}[c.status] || c.status, c.status));
  const now = c.status === "open" ? (c.last_price / c.entry_price - 1) * 100 : c.result_pct;
  const score = el("span", "score " + (now >= 0 ? "up" : "down"), pct(now)); top.append(score);
  const sub = el("div", "sub", "Called " + ago(c.called_at) + " at " + price(c.entry_price) + " · " + (c.category === "PRE-MIGRATION" ? "curve " + Math.round(c.score) + "%" : "score " + Math.round(c.score)) + " · peak " + pct((c.peak_price / c.entry_price - 1) * 100));
  row.append(top, sub); links(row, c); return row;
}
function nearRow(p) {
  const row = el("div", "row"), top = el("div", "top");
  top.append(el("span", "sym", "$" + p.symbol), badge("pump.fun", "BONDING"), el("span", "score", "~" + p.progress.toFixed(0) + "%"));
  const sub = el("div", "sub", "MC " + money(p.mcap) + " · 1h vol " + money(p.v1h) + " · " + p.buys1h + " buys / " + p.sells1h + " sells");
  const bar = el("div", "bar"), f = el("i", p.progress >= 85 ? "hot" : "amber"); f.style.width = p.progress + "%"; bar.append(f);
  row.append(top, sub, bar); links(row, {url: p.url, address: p.address, pair: p.pool, chain: "solana"}); return row;
}
function migRow(m) {
  const row = el("div", "row"), top = el("div", "top");
  top.append(el("span", "sym", "$" + m.symbol), badge(m.chain, "chain"), badge(m.dex, "MIGRATED"), el("span", "score", ago(m.time)));
  row.append(top, el("div", "sub", "Migrated " + m.age_min + "m before we saw it · MC " + money(m.mcap) + " · Liq " + money(m.liq) + " · " + m.note));
  links(row, m); return row;
}
function tweetRow(t) {
  const row = el("div", "row"), top = el("div", "top");
  top.append(el("span", "sym", "@" + t.user), el("span", "score", t.time ? new Date(t.time).toLocaleTimeString() : ""));
  row.append(top, el("div", "sub", t.text));
  const box = el("div", "links");
  if (t.url.startsWith("https://x.com/")) { const a = el("a", "", "Open post"); a.href = t.url; a.target = "_blank"; a.rel = "noopener noreferrer"; box.append(a); }
  for (const addr of t.addresses) { const b = el("button", "", "Watch " + addr.slice(0, 6) + "…"); b.onclick = () => watch(addr); box.append(b); }
  row.append(box); return row;
}
function statChip(name, s) {
  const d = el("div", "stat"); d.append(el("b", "", name));
  d.append(s.closed ? s.closed + " closed · " + s.win_rate_pct + "% win · avg " : s.total + " called · " + s.open + " open");
  if (s.closed) d.append(pctSpan(s.avg_result_pct));
  return d;
}
function beep() { try { const a = new AudioContext(), o = a.createOscillator(), g = a.createGain(); o.connect(g); g.connect(a.destination); o.frequency.value = 880; g.gain.value = .08; o.start(); o.stop(a.currentTime + .18); } catch (e) {} }

function render(s) {
  termUrl = s.terminal_url || "";
  $("ver").textContent = "v" + s.version;
  const stale = s.updated && Date.now()/1000 - s.updated > 120;
  $("status").className = stale ? "stale" : "";
  $("status").textContent = !s.updated ? "First scan running…" : (stale ? "No update for " + ago(s.updated).replace(" ago", "") + " — check your connection · " : "Updated " + ago(s.updated) + " · ") + "watching " + s.watching + " coins";
  const stats = $("stats"); stats.replaceChildren(statChip("ALL CALLOUTS", s.stats.all));
  for (const [k, v] of Object.entries(s.stats.by_type)) stats.append(statChip(k, v));
  if (s.stats.by_risk.high_risk) stats.append(statChip("HIGH RISK", s.stats.by_risk.high_risk));
  $("radarN").textContent = s.radar.length + " passing safety filters"; $("calloutN").textContent = s.callouts.length ? s.callouts.length + " total" : "";
  fill("radar", s.radar, radarRow, "No coin passes the safety filters right now. New pools are scanned every minute.");
  fill("callouts", s.callouts, calloutRow, "No callouts yet. Coins scoring high enough appear here and are tracked for 24h.");
  const migs = $("migs"), top = migs.scrollTop; migs.replaceChildren(el("h3", "", "About to migrate (pump.fun, estimated)"));
  if (!s.near.length) migs.append(el("div", "empty", "No active coin is past 50% of its curve."));
  s.near.forEach(p => migs.append(nearRow(p)));
  migs.append(el("h3", "", "Just migrated"));
  if (!s.migrations.length) migs.append(el("div", "empty", "No fresh migrations seen yet."));
  s.migrations.forEach(m => migs.append(migRow(m))); migs.scrollTop = top;
  const x = s.twitter; $("xN").textContent = x.enabled ? x.accounts + " followed" : "";
  fill("tweets", s.tweets, tweetRow, x.error || (x.enabled ? "No new posts from your callers yet." : "Add an X API token and the caller accounts you follow in Settings to turn this feed on."));
  fill("log", s.log, l => { const r = el("div", "row"); r.append(el("div", "sub", ago(l.time)), el("div", "log", l.text)); return r; }, "Alerts will be listed here.");
  const newest = s.log.length ? s.log[0].time : 0;
  if (seenAlerts !== null && newest > seenAlerts) { if ($("sound").checked) beep(); document.title = "● New alert — Callout Master"; }
  seenAlerts = newest;
}
window.onfocus = () => document.title = "Callout Master";
async function refresh() { try { render(await (await fetch("/api/state")).json()); } catch (e) { $("status").className = "stale"; $("status").textContent = "Engine not responding"; } }
async function post(path, body) {
  const r = await fetch(path, {method: "POST", headers: {"Content-Type": "application/json", "X-Token": TOKEN}, body: JSON.stringify(body)});
  const j = await r.json(); if (!r.ok) throw new Error(j.error || "failed"); return j;
}
function say(text) { $("msg").textContent = text; setTimeout(() => $("msg").textContent = "", 4000); }
async function watch(addr) { try { await post("/api/watch", {address: addr}); say("Watching — it shows on the radar once it passes the safety filters."); } catch (e) { say(e.message); } }
$("addBtn").onclick = () => { const v = $("add").value.trim(); if (v) { watch(v); $("add").value = ""; } };
$("add").onkeydown = e => { if (e.key === "Enter") $("addBtn").click(); };
$("settingsBtn").onclick = async () => {
  const cfg = await (await fetch("/api/config", {headers: {"X-Token": TOKEN}})).json();
  for (const f of $("form").elements) if (f.name) f.value = Array.isArray(cfg[f.name]) ? cfg[f.name].join(", ") : cfg[f.name];
  $("dlg").showModal();
};
$("cancel").onclick = () => $("dlg").close();
$("save").onclick = async () => {
  const body = {}; for (const f of $("form").elements) if (f.name) body[f.name] = f.value;
  try { await post("/api/config", body); $("dlg").close(); say("Settings saved."); } catch (e) { say(e.message); }
};
refresh(); setInterval(refresh, 3000);
</script></body></html>
"""
