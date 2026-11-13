"""The local wallet-link page, served at GET /connect on 127.0.0.1 only.

It asks Phantom (the wallet extension in your browser) to connect and to sign ONE harmless
message with a one-time nonce. It never sees or asks for a private key or seed phrase; only the
public address and the signature go back to the app.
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
#status{min-height:1.5em;margin-top:14px;font-weight:600}
#status.ok{color:var(--ok)} #status.bad{color:var(--bad)}
code{font-family:ui-monospace,Consolas,monospace;word-break:break-all;font-size:.85rem}
ol{padding-left:20px;color:var(--muted)} li{margin:4px 0}
</style></head>
<body><main>
<h1>Connect your Phantom wallet</h1>
<p>This page only reads your <b>public address</b>, so the app can match your buys and sells to its calls.</p>
<div class="safe">Phantom will ask you to <b>sign a message</b>. The message is harmless: it proves you own the address.
It never moves money. <b>Never paste a private key or seed phrase anywhere, including this page.</b></div>
<ol>
  <li>Press <b>Connect with Phantom</b>.</li>
  <li>Approve the connection in Phantom.</li>
  <li>Approve the message signature in Phantom.</li>
</ol>
<button id="go">Connect with Phantom</button>
<button id="done" class="ghost" style="display:none" onclick="window.close()">Close this page</button>
<div id="status" role="status"></div>
</main>
<script>
const TOKEN = "__TOKEN__";
const B58 = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";
const $ = id => document.getElementById(id);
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
async function connect() {
  const btn = $("go");
  const phantom = window.phantom && window.phantom.solana;
  if (!phantom || !phantom.isPhantom) {
    say("Phantom is not installed in this browser. Install it from phantom.app, then press the button again.", "bad");
    return;
  }
  btn.disabled = true; say("Waiting for Phantom...");
  try {
    const conn = await phantom.connect();
    const address = conn.publicKey.toString();
    const { nonce, message } = await call("/api/wallet/nonce");
    const signed = await phantom.signMessage(new TextEncoder().encode(message), "utf8");
    const signature = b58(signed.signature);
    const res = await call("/api/wallet/link", { address, signature, nonce });
    say("Linked " + res.address.slice(0, 6) + "..." + res.address.slice(-4) + ". You can close this page.", "ok");
    $("go").style.display = "none"; $("done").style.display = "block";
  } catch (err) {
    say((err && err.message) || "The link did not finish. Press the button to try again.", "bad");
    btn.disabled = false;
  }
}
$("go").addEventListener("click", connect);
</script>
</body></html>
"""
