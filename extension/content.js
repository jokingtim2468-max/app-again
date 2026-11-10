// On Axiom coin pages: shows the signal's exit plan (target, stop, time left, dev watch)
// and turns red when it is time to sell. Reads only what the extension stores; never
// clicks or changes anything on Axiom.
(() => {
  const host = document.createElement("div");
  host.style.cssText = "position:fixed;right:16px;bottom:16px;z-index:2147483647";
  const root = host.attachShadow({ mode: "closed" });
  root.innerHTML = `<style>
    .p{font:12px/1.45 Inter,"Segoe UI",system-ui,sans-serif;color:#e4e6eb;background:#0b0c10;border:1px solid #1f222a;
       border-radius:10px;padding:10px 12px;width:290px;box-shadow:0 8px 30px rgba(0,0,0,.6)}
    .h{display:flex;justify-content:space-between;align-items:center;margin-bottom:6px}
    .t{font-weight:600}.m{color:#6b7180;font-size:11px}
    .r{display:flex;justify-content:space-between;align-items:center;font-family:Consolas,ui-monospace,monospace;font-size:12px;margin:3px 0}
    .g{color:#16c784}.d{color:#ea3943}.a{color:#f0b90b}
    button{font:inherit;font-size:10px;color:#9aa0ac;background:#14161c;border:1px solid #1f222a;border-radius:4px;padding:1px 6px;cursor:pointer;margin-left:6px}
    button:hover{color:#fff}
    .alarm{background:#3a0d12;border-color:#ea3943;animation:f .6s steps(2) infinite}
    .big{font-weight:700;font-size:14px;color:#fff;margin:2px 0 6px}
    @keyframes f{50%{background:#0b0c10}}
    .x{background:none;border:0;color:#454a55;font-size:14px;padding:0}
  </style><div class="p"></div>`;
  const panel = root.querySelector(".p");
  let hiddenFor = null;

  const price = n => "$" + Number(n).toPrecision(4);
  const el = (tag, cls, text) => { const e = document.createElement(tag); if (cls) e.className = cls; if (text != null) e.textContent = text; return e; };
  const REASONS = { tp: "TAKE PROFIT hit", trail: "TRAILING STOP hit", sl: "STOP LOSS hit", dev: "DEV SOLD", expired: "TIME UP" };
  const done = s => s.status === "you";  // you already sold: no alarm

  function row(label, value, cls, copy) {
    const r = el("div", "r"); const v = el("span", cls, value);
    r.append(el("span", "m", label));
    const right = el("span"); right.append(v);
    if (copy) { const b = el("button", "", "copy"); b.onclick = () => { navigator.clipboard.writeText(copy); b.textContent = "copied"; setTimeout(() => b.textContent = "copy", 1000); }; right.append(b); }
    r.append(right); return r;
  }

  async function render() {
    const m = location.pathname.match(/\/meme\/([1-9A-HJ-NP-Za-km-z]{32,44})/);
    const { snapshot, devSold } = await chrome.storage.local.get(["snapshot", "devSold"]);
    const sig = m && snapshot && snapshot.signals.find(s => s.pair === m[1] || s.address === m[1]);
    if (!sig || hiddenFor === sig.id) { host.remove(); return; }
    if (!host.isConnected) document.documentElement.append(host);

    const plan = snapshot.plan || {}, dev = (snapshot.dev || {})[sig.address], sold = (devSold || {})[sig.address];
    const target = sig.entry_price * (1 + plan.take_profit_pct / 100), stop = sig.entry_price * (1 + plan.stop_loss_pct / 100);
    const sellNow = !done(sig) && (sold || sig.status !== "open");
    panel.className = "p" + (sellNow ? " alarm" : "");
    panel.replaceChildren();
    const head = el("div", "h"); head.append(el("span", "t", "Callout Master · $" + sig.symbol));
    const close = el("button", "x", "×"); close.title = "Hide for this coin"; close.onclick = () => { hiddenFor = sig.id; host.remove(); };
    head.append(close); panel.append(head);

    if (sellNow) {
      panel.append(el("div", "big", "SELL NOW · " + (sold && sig.status === "open" ? "DEV SOLD" : REASONS[sig.status] || sig.status)));
    }
    if (sig.status === "open") {
      const left = Math.max(0, Math.round((sig.called_at + plan.track_hours * 3600 - Date.now() / 1000) / 60));
      panel.append(
        row("Bought near", price(sig.entry_price), "", String(sig.entry_price)),
        row("Take profit +" + plan.take_profit_pct + "%", price(target), "g", target.toPrecision(6)),
        row("Stop loss " + plan.stop_loss_pct + "%", price(stop), "d", stop.toPrecision(6)),
        ...(sig.size_usd ? [row("Suggested size", "$" + sig.size_usd.toFixed(2), "", sig.size_usd.toFixed(2))] : []),
        row("Now", price(sig.last_price) + "  " + ((sig.last_price / sig.entry_price - 1) * 100).toFixed(1) + "%", sig.last_price >= sig.entry_price ? "g" : "d"),
        row("Time left", left + "m", left < 10 ? "a" : ""),
        row("Dev wallet", sold ? "SOLD " + Math.round(100 * (1 - sold.current / sold.baseline)) + "% of its tokens" : !dev ? (sig.creator ? "connecting…" : "unknown") :
            dev.state === "live" ? "watching on-chain" : dev.state === "dev-holds-none" ? "already holds 0" :
            dev.state === "dev-sold" ? "SOLD" : dev.state, sold || (dev && dev.state === "dev-sold") ? "d" : dev && dev.state === "live" ? "g" : "a"));
    } else {
      panel.append(row("Result", (sig.result_pct >= 0 ? "+" : "") + sig.result_pct.toFixed(1) + "%", sig.result_pct >= 0 ? "g" : "d"));
    }
    if (snapshot.connected === false) panel.append(el("div", "m", "App not running: values may be stale."));
  }

  render();
  setInterval(render, 1000);  // Axiom changes pages without reloading
  chrome.storage.onChanged.addListener(render);
})();
