// The popup: the coins that need a click right now. Reads what the background stored. Its buttons
// only open Axiom, or tell the app "I didn't take this trade" / "I already sold".
import { money, gainClass, mcap, mergeSettings, EXIT_REASONS } from "./core.js";

const $ = id => document.getElementById(id);
const esc = s => String(s ?? "").replace(/[&<>"']/g, c => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const clock = ms => new Date(ms).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

async function settings() {
  return mergeSettings((await chrome.storage.local.get("settings")).settings);
}

function iconHtml(item) {
  const letters = esc(String(item.symbol || "?").slice(0, 4));
  if (!item.icon) return `<div class="icon">${letters}</div>`;
  return `<img class="icon" src="${esc(item.icon)}" alt="" referrerpolicy="no-referrer" data-fallback="${letters}">`;
}

function row(item) {
  const sell = item.side === "SELL";
  const gain = item.wallet_gain_usd;
  const why = sell ? ` · ${esc(EXIT_REASONS[item.reason] || item.reason)}` : "";
  return `<div class="row" data-mint="${esc(item.mint)}" data-axiom="${esc(item.axiom)}" data-side="${esc(item.side)}">
    ${iconHtml(item)}
    <div>
      <div class="name"><b>$${esc(item.symbol)}</b><span>${esc(item.name)}</span></div>
      <div class="meta">
        <span class="tag ${sell ? "sell" : "buy"}">${sell ? "SELL" : "BUY"}</span>
        <span>MC ${mcap(item.mcap)}</span>
        <span>${clock(item.at * 1000)}</span>
        <span class="${gainClass(gain)}">wallet ${gain === null || gain === undefined ? "—" : money(gain)}</span>${why ? `<span>${why}</span>` : ""}
      </div>
      <div class="btns">
        <button class="primary" data-act="open">Open on Axiom</button>
        <button data-act="gone">${sell ? "I already sold" : "I didn't take this trade"}</button>
      </div>
    </div>
  </div>`;
}

function setStatus(text, cls) {
  $("status").textContent = text;
  $("status").className = `status ${cls}`;
}

async function render() {
  const { feed } = await chrome.storage.local.get("feed");
  const list = $("list");
  if (!feed) {
    setStatus("starting…", "");
    list.innerHTML = "";
    return;
  }
  if (!feed.paired) {
    setStatus("not paired", "off");
    list.innerHTML = `<div class="empty"><b>Not paired yet</b>Open Options and paste the pairing code from the app's Settings.</div>`;
    return;
  }
  if (!feed.connected) {
    setStatus("app not running", "off");
    list.innerHTML = `<div class="empty"><b>The Callout Master app is not running</b>Open the app on this PC and the coins will show here.</div>`;
    return;
  }
  setStatus("connected", "ok");
  $("when").textContent = feed.at ? `updated ${clock(feed.at)}` : "";
  if (!feed.items.length) {
    list.innerHTML = `<div class="empty"><b>Nothing to do right now — the bot will ping you.</b></div>`;
    return;
  }
  list.innerHTML = feed.items.map(row).join("");
  for (const img of list.querySelectorAll("img[data-fallback]")) {
    img.addEventListener("error", () => {
      const box = document.createElement("div");
      box.className = "icon";
      box.textContent = img.dataset.fallback;
      img.replaceWith(box);
    }, { once: true });
  }
}

$("list").addEventListener("click", async e => {
  const btn = e.target.closest("button[data-act]");
  if (!btn) return;
  const el = btn.closest(".row");
  if (btn.dataset.act === "open") {   // the worker opens or reuses the Axiom tab
    chrome.runtime.sendMessage({ target: "background", type: "open", url: el.dataset.axiom }).catch(() => {});
    return;
  }
  const s = await settings();
  const path = el.dataset.side === "SELL" ? "/api/ext/sold" : "/api/ext/dismiss";
  btn.disabled = true;
  try {
    const r = await fetch(`http://127.0.0.1:${s.port}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-Ext-Token": s.token },
      body: JSON.stringify({ mint: el.dataset.mint }),
    });
    if (!r.ok) throw new Error(String(r.status));
    el.remove();
    chrome.runtime.sendMessage({ target: "background", type: "refresh" }).catch(() => {});
    if (!$("list").children.length) render();
  } catch (err) {
    btn.disabled = false;
    $("when").textContent = "could not reach the app";
  }
});

$("options").addEventListener("click", e => {
  e.preventDefault();
  chrome.runtime.openOptionsPage();
});

chrome.storage.onChanged.addListener((changes, area) => {
  if (area === "local" && changes.feed) render();
});
render();
