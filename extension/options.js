// Options: pairing code, port, volume, which alerts are on, and the dev-sell watch settings.
import { mergeSettings, cleanToken, pairingLooksValid } from "./core.js";

const $ = id => document.getElementById(id);

function say(text, cls = "") {
  $("msg").textContent = text;
  $("msg").className = cls;
}

async function load() {
  const s = mergeSettings((await chrome.storage.local.get("settings")).settings);
  $("token").value = s.token;
  $("port").value = s.port;
  $("volume").value = s.volume;
  $("volLabel").textContent = `${s.volume}%`;
  $("alertBuy").checked = s.alerts.buy;
  $("alertSell").checked = s.alerts.sell;
  $("alertDevSold").checked = s.alerts.devSold;
  $("alertTrim").checked = s.alerts.trim;
  $("rpcHttp").value = s.rpcHttp;
  $("rpcWs").value = s.rpcWs;
  $("devDropPct").value = s.devDropPct;
  $("openAxiomOnDevSell").checked = s.openAxiomOnDevSell;
}

$("volume").addEventListener("input", () => { $("volLabel").textContent = `${$("volume").value}%`; });

$("save").addEventListener("click", async () => {
  const token = cleanToken($("token").value);
  if (token && !pairingLooksValid(token)) {
    say("That does not look like a pairing code. Copy it again from the app's Settings.", "bad");
    return;
  }
  const port = Number($("port").value);
  if (!Number.isInteger(port) || port < 1 || port > 65535) {
    say("The port must be a number from 1 to 65535.", "bad");
    return;
  }
  const next = {
    port, token,
    volume: Number($("volume").value),
    alerts: { buy: $("alertBuy").checked, sell: $("alertSell").checked, devSold: $("alertDevSold").checked, trim: $("alertTrim").checked },
    rpcHttp: $("rpcHttp").value.trim(),
    rpcWs: $("rpcWs").value.trim(),
    devDropPct: Number($("devDropPct").value),
    openAxiomOnDevSell: $("openAxiomOnDevSell").checked,
  };
  await chrome.storage.local.set({ settings: next });
  say("Saved", "ok");
});

$("test").addEventListener("click", async () => {
  const s = mergeSettings((await chrome.storage.local.get("settings")).settings);
  $("conn").textContent = "checking…";
  try {
    const r = await fetch(`http://127.0.0.1:${s.port}/api/ext/feed`, { cache: "no-store", headers: { "X-Ext-Token": cleanToken($("token").value) || s.token } });
    if (r.status === 403) { $("conn").textContent = "The app is running but the pairing code is wrong."; return; }
    if (!r.ok) { $("conn").textContent = `The app answered ${r.status}.`; return; }
    const feed = await r.json();
    $("conn").textContent = `Paired. ${feed.count} coin${feed.count === 1 ? "" : "s"} need a click now.`;
  } catch (e) {
    $("conn").textContent = "The app is not running on this PC, or the port is wrong.";
  }
});

$("testSound").addEventListener("click", () => {
  chrome.runtime.sendMessage({ target: "background", type: "test-sound", slot: $("testSlot").value }).catch(() => {});
});

load();
