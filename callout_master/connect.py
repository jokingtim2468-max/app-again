"""The local wallet-link page, served at GET /connect on 127.0.0.1 only.

It asks the wallet the user picks (Phantom or Jupiter, both browser extensions) to connect and to
sign ONE harmless message with a one-time nonce. It never sees or asks for a private key or seed
phrase; only the public address, the wallet kind and the signature go back to the app.
"""

CONNECT_HTML = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Connect wallet - Callout Master</title>
<style>
:root{--bg:#f6f6f6;--card:#ffffff;--ink:#111111;--muted:#6b6b6b;--line:#dcdcdc;--ok:#1d6b34;--bad:#8a1c1c}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--bg:#111111;--card:#1b1b1b;--ink:#f2f2f2;--muted:#9a9a9a;--line:#333333;--ok:#7fd49a;--bad:#f08a8a}}
:root[data-theme="dark"]{--bg:#111111;--card:#1b1b1b;--ink:#f2f2f2;--muted:#9a9a9a;--line:#333333;--ok:#7fd49a;--bad:#f08a8a}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;min-height:100vh;display:flex;align-items:center;justify-content:center;padding:16px}
main{width:100%;max-width:520px;background:var(--card);border:1px solid var(--line);border-radius:12px;padding:24px}
h1{font-size:1.3rem;margin:0 0 6px}
p{margin:8px 0;color:var(--muted)}
.safe{border-left:3px solid var(--ink);padding:8px 12px;background:var(--bg);color:var(--ink);margin:14px 0}
button{font:inherit;background:var(--ink);color:var(--card);border:0;border-radius:8px;padding:12px 18px;cursor:pointer;width:100%;margin-top:10px}
button:disabled{opacity:.5;cursor:default}
button.ghost{background:transparent;color:var(--ink);border:1px solid var(--line)}
.opt{border:1px solid var(--line);border-radius:10px;padding:10px 12px;margin-top:12px}
.opt .hint{font-size:.9rem;color:var(--muted);margin:4px 0 0}
.opt .hint a{color:var(--ink)}
#status{min-height:1.5em;margin-top:14px;font-weight:600}
#status.ok{color:var(--ok)} #status.bad{color:var(--bad)}
code{font-family:ui-monospace,Consolas,monospace;word-break:break-all;font-size:.85rem}
ol{padding-left:20px;color:var(--muted)} li{margin:4px 0}
</style></head>
<body><main>
<h1>Connect your wallet</h1>
<p>This page only reads your <b>public address</b>, so the app can match your buys and sells to its calls.
Only <b>one</b> wallet is linked at a time: connecting another one replaces the first.</p>
<div class="safe">Your wallet will ask you to <b>sign a message</b>. The message is harmless: it proves you own the address.
It never moves money. <b>Never paste a private key or seed phrase anywhere, including this page.</b></div>
<ol>
  <li>Press the button for your wallet.</li>
  <li>Approve the connection in your wallet.</li>
  <li>Approve the message signature in your wallet.</li>
</ol>
<div class="opt">
  <button id="go-phantom" data-kind="phantom" disabled>Connect with Phantom</button>
  <div class="hint" id="hint-phantom">Checking for Phantom...</div>
</div>
<div class="opt">
  <button id="go-jupiter" data-kind="jupiter" disabled>Connect with Jupiter</button>
  <div class="hint" id="hint-jupiter">Checking for Jupiter...</div>
</div>
<button id="done" class="ghost" style="display:none" onclick="window.close()">Close this page</button>
<div id="status" role="status"></div>
</main>
<script>
const TOKEN = "__TOKEN__";
const B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
const $ = id => document.getElementById(id);
const KINDS = ["phantom", "jupiter"];
const NAMES = {phantom: "Phantom", jupiter: "Jupiter"};
const INSTALL = {
  phantom: {href: "https://phantom.app", text: "Phantom is not installed. Get it at phantom.app, then reload this page."},
  jupiter: {href: "https://jup.ag/mobile", text: "Jupiter Wallet is not installed in this browser. Get it at jup.ag/mobile, then reload this page."}
};
function say(text, cls) { const s = $("status"); s.textContent = text; s.className = cls || ""; }
function b58(bytes) {
  let zeros = 0; while (zeros < bytes.length && bytes[zeros] === 0) zeros++;
  let num = 0n; for (const b of bytes) num = num * 256n + BigInt(b);
  let out = ""; while (num > 0n) { out = B58[Number(num % 58n)] + out; num /= 58n; }
  return "1".repeat(zeros) + out;
}
async function call(path, body) {
  const r = await fetch(path, { method: body ? "POST" : "GET", cache: "no-store",
    headers: { "X-Token": TOKEN, "Content-Type": "application/json" }, body: body ? JSON.stringify(body) : undefined });
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || ("the app answered " + r.status));
  return data;
}

// Wallet Standard: wallets announce themselves with events; the app answers with register().
const standardWallets = new Map();
function registerWallet(w) { if (w && w.name) standardWallets.set(w.name, w); }
window.addEventListener("wallet-standard:register-wallet", ev => {
  if (typeof ev.detail === "function") ev.detail({ register: registerWallet });
});
window.dispatchEvent(new CustomEvent("wallet-standard:app-ready", { detail: { register: registerWallet } }));

// One adapter per kind: {address(), sign(bytes) -> signature bytes}, or null when not installed.
function providerFor(kind) {
  if (kind === "phantom") {
    const p = window.phantom && window.phantom.solana;
    if (!p || !p.isPhantom) return null;
    return {
      async address() { return (await p.connect()).publicKey.toString(); },
      async sign(msg) { return (await p.signMessage(msg, "utf8")).signature; }
    };
  }
  // Jupiter: the Wallet Standard entry named Jupiter first, then an injected window.jupiter.solana.
  for (const w of standardWallets.values()) {
    const f = w.features || {};
    if (/jupiter/i.test(w.name) && f["standard:connect"] && f["solana:signMessage"]) {
      let account = null;
      return {
        async address() {
          const res = await f["standard:connect"].connect();
          account = (res && res.accounts && res.accounts[0]) || (w.accounts && w.accounts[0]);
          if (!account) throw new Error("Jupiter did not share an address.");
          return account.address;
        },
        async sign(msg) {
          const [out] = await f["solana:signMessage"].signMessage({ account, message: msg });
          return out.signature;
        }
      };
    }
  }
  const j = window.jupiter && window.jupiter.solana;
  if (j && typeof j.connect === "function" && typeof j.signMessage === "function") {
    return {
      async address() { return (await j.connect()).publicKey.toString(); },
      async sign(msg) { return (await j.signMessage(msg, "utf8")).signature; }
    };
  }
  return null;
}
function showAvailability() {
  if (busy) return;
  for (const kind of KINDS) {
    const ready = !!providerFor(kind);
    $("go-" + kind).disabled = !ready;
    const hint = $("hint-" + kind);
    if (ready) { hint.textContent = "Installed in this browser."; }
    else { hint.innerHTML = ""; const a = document.createElement("a");
           a.href = INSTALL[kind].href; a.target = "_blank"; a.rel = "noopener"; a.textContent = INSTALL[kind].text;
           hint.append(a); }
  }
}
let busy = false;   // declared before any call: showAvailability() reads it
async function connect(kind) {
  if (busy) return;
  const provider = providerFor(kind);
  if (!provider) { say(INSTALL[kind].text, "bad"); showAvailability(); return; }
  busy = true; KINDS.forEach(k => { $("go-" + k).disabled = true; });
  say("Waiting for " + NAMES[kind] + "...");
  try {
    const address = await provider.address();
    const { nonce, message } = await call("/api/wallet/nonce");
    const signature = b58(await provider.sign(new TextEncoder().encode(message)));
    const res = await call("/api/wallet/link", { address, signature, nonce, kind });
    say("Linked " + NAMES[res.kind] + " " + res.address.slice(0, 6) + "..." + res.address.slice(-4) + ". You can close this page.", "ok");
    KINDS.forEach(k => { $("go-" + k).style.display = "none"; }); $("done").style.display = "block";
  } catch (err) {
    say((err && err.message) || "The link did not finish. Press the button to try again.", "bad");
  } finally { busy = false; showAvailability(); }
}
KINDS.forEach(kind => $("go-" + kind).addEventListener("click", () => connect(kind)));
showAvailability();
setTimeout(showAvailability, 600);   // wallets that announce late
</script>
</body></html>
"""
