const $ = id => document.getElementById(id);
const FIELDS = ["port", "rpcHttp", "rpcWs", "devDropPct", "openAxiomOnDevSell"];
const DEFAULTS = { port: 8765, rpcHttp: "https://api.mainnet-beta.solana.com", rpcWs: "wss://api.mainnet-beta.solana.com", devDropPct: 50, openAxiomOnDevSell: true };

async function show() {
  const { snapshot, devSold } = await chrome.storage.local.get(["snapshot", "devSold"]);
  $("conn").textContent = !snapshot ? "starting…" : snapshot.connected ? "connected" : "app not running";
  $("conn").className = snapshot && snapshot.connected ? "g" : "d";
  const list = $("list"); list.replaceChildren();
  const open = ((snapshot && snapshot.signals) || []).filter(s => s.status === "open");
  if (!open.length) { const e = document.createElement("div"); e.className = "m"; e.textContent = "No open signals."; list.append(e); }
  for (const s of open) {
    const r = document.createElement("div"); r.className = "s";
    const a = document.createElement("span"); a.textContent = "$" + s.symbol + ((devSold || {})[s.address] ? "  DEV SOLD" : "");
    const pct = (s.last_price / s.entry_price - 1) * 100;
    const b = document.createElement("span"); b.className = pct >= 0 ? "g" : "d"; b.textContent = (pct >= 0 ? "+" : "") + pct.toFixed(1) + "%";
    r.append(a, b); r.onclick = () => chrome.tabs.create({ url: s.axiom }); list.append(r);
  }
}

(async () => {
  const s = { ...DEFAULTS, ...(await chrome.storage.local.get("settings")).settings };
  for (const f of FIELDS) $(f)[typeof s[f] === "boolean" ? "checked" : "value"] = s[f];
  show();
})();
$("save").onclick = async () => {
  const s = {};
  for (const f of FIELDS) s[f] = typeof DEFAULTS[f] === "boolean" ? $(f).checked : typeof DEFAULTS[f] === "number" ? Number($(f).value) : $(f).value.trim();
  await chrome.storage.local.set({ settings: s });
  $("saved").textContent = "Saved";
};
chrome.storage.onChanged.addListener(show);
