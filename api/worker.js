// Gulfside Studio API (Cloudflare Worker). Not deployed yet: needs the owner's OK and an API token.
// Rules: every check happens here on the server. The browser only gets an opaque session cookie.
// Nothing about other users, tokens or passwords is ever sent back. Errors are generic.
//
// Bindings (wrangler.toml): KV namespace DB. Secrets: STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, SESSION_PEPPER,
// ADMIN_TOKEN. Vars: SITE_ORIGIN. Optional MAILER binding.

const enc = new TextEncoder();
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
export const sha256 = async s => hex(await crypto.subtle.digest("SHA-256", enc.encode(s)));
export const randomToken = (n = 32) => hex(crypto.getRandomValues(new Uint8Array(n)));

// Constant-time compare so timing can't reveal how much of a secret matched.
export function safeEqual(a, b) {
  if (typeof a !== "string" || typeof b !== "string" || a.length !== b.length) return false;
  let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

// Passwords (only if ever added; sign-in is by emailed link today): PBKDF2-SHA256, 210k rounds, random salt.
// Only "pbkdf2$rounds$salt$hash" is stored. The plain password is never stored, logged or returned.
export async function hashPassword(pw, salt = randomToken(16), rounds = 210000) {
  const key = await crypto.subtle.importKey("raw", enc.encode(pw), "PBKDF2", false, ["deriveBits"]);
  const bits = await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: enc.encode(salt), iterations: rounds }, key, 256);
  return `pbkdf2$${rounds}$${salt}$${hex(bits)}`;
}
export async function verifyPassword(pw, stored) {
  const [alg, rounds, salt] = String(stored).split("$");
  if (alg !== "pbkdf2") return false;
  return safeEqual(await hashPassword(pw, salt, +rounds), stored);
}

// Fixed-window rate limit per key (IP + route). Store is KV-like: get/put with expirationTtl.
export const LIMITS = { "sign-in": [5, 900], verify: [10, 900], contact: [5, 3600], ticket: [20, 3600], checkout: [10, 900], offer: [30, 900], default: [60, 60] };
export async function rateLimit(store, route, ip, now = Date.now()) {
  const [max, win] = LIMITS[route] || LIMITS.default;
  const slot = Math.floor(now / 1000 / win);
  const k = `rl:${route}:${await sha256(ip)}:${slot}`; // IPs stored hashed
  const n = (+(await store.get(k)) || 0) + 1;
  await store.put(k, String(n), { expirationTtl: win + 60 });
  return { ok: n <= max, retryAfter: win - (Math.floor(now / 1000) % win) };
}

const json = (body, status = 200, extra = {}) => new Response(JSON.stringify(body), {
  status, headers: { "content-type": "application/json", "cache-control": "no-store",
    "x-content-type-options": "nosniff", "referrer-policy": "no-referrer", ...extra } });
const EMAIL = /^[^\s@]{1,64}@[^\s@]{1,190}\.[a-z]{2,}$/i;

async function session(req, env) {
  const m = /(?:^|;\s*)gs_s=([a-f0-9]{64})/.exec(req.headers.get("cookie") || "");
  if (!m) return null;
  const rec = await env.DB.get(`sess:${await sha256(m[1] + env.SESSION_PEPPER)}`, "json");
  return rec && rec.exp > Date.now() ? rec : null;
}

export default {
  async fetch(req, env) {
    if (!env.SESSION_PEPPER || env.SESSION_PEPPER.length < 32) return json({ error: "Server not set up." }, 500);
    if (+(req.headers.get("content-length") || 0) > 16384) return json({ error: "That message is too long." }, 413);
    const url = new URL(req.url), ip = req.headers.get("cf-connecting-ip") || "0.0.0.0";
    const route = url.pathname.replace(/^\/api\//, "");
    if (req.method !== "POST" && route !== "me") return json({ error: "Not allowed." }, 405);
    if (route !== "stripe-webhook" && route !== "offer" && req.method === "POST" &&
        req.headers.get("origin") !== env.SITE_ORIGIN) return json({ error: "Not allowed." }, 403);
    const rl = await rateLimit(env.DB, route, ip);
    if (!rl.ok) return json({ error: "Too many tries. Please wait a few minutes and try again." }, 429, { "retry-after": String(rl.retryAfter) });

    if (route === "sign-in") {
      const { email } = await req.json().catch(() => ({}));
      const e = String(email || "").trim().toLowerCase();
      const known = EMAIL.test(e) && await env.DB.get(`client:${await sha256(e)}`);
      const t0 = Date.now();
      if (known) {
        const t = randomToken();
        await env.DB.put(`link:${await sha256(t)}`, e, { expirationTtl: 900 }); // only the hash is stored
        await env.MAILER?.send?.(e, `${env.SITE_ORIGIN}/account.html#t=${t}`);
      }
      // Same answer and similar timing whether or not the email exists, so nobody can test who is a client.
      await new Promise(r => setTimeout(r, Math.max(0, 400 - (Date.now() - t0))));
      return json({ message: "If that email is on file, a sign-in link is on its way. It works for 15 minutes." });
    }
    if (route === "verify") {
      const { token } = await req.json().catch(() => ({}));
      const key = `link:${await sha256(String(token || ""))}`;
      const e = /^[a-f0-9]{64}$/.test(token || "") && await env.DB.get(key);
      if (!e) return json({ error: "That link has expired or was already used. Ask for a new one." }, 400);
      await env.DB.delete(key); // one use only
      const s = randomToken();
      await env.DB.put(`sess:${await sha256(s + env.SESSION_PEPPER)}`, JSON.stringify({ email: e, exp: Date.now() + 7 * 864e5 }), { expirationTtl: 7 * 86400 });
      return json({ ok: true }, 200, { "set-cookie": `gs_s=${s}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=604800` });
    }
    if (route === "me") {
      const s = await session(req, env);
      if (!s) return json({ error: "Please sign in." }, 401);
      const c = await env.DB.get(`client:${await sha256(s.email)}`, "json");
      if (!c) return json({ error: "Please sign in." }, 401);
      return json({ business: c.business, plan: c.plan, tickets: c.tickets || [] }); // only this client's own data
    }
    if (route === "sign-out") {
      const m = /(?:^|;\s*)gs_s=([a-f0-9]{64})/.exec(req.headers.get("cookie") || "");
      if (m) await env.DB.delete(`sess:${await sha256(m[1] + env.SESSION_PEPPER)}`);
      return json({ ok: true }, 200, { "set-cookie": "gs_s=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0" });
    }
    if (route === "contact") {
      const b = await req.json().catch(() => ({}));
      if (b.website) return json({ message: "Thanks. We'll be in touch." }); // honeypot: bots fill the hidden field
      const name = String(b.name || "").trim().slice(0, 80), phone = String(b.phone || "").replace(/\D/g, "");
      const msg = String(b.message || "").trim().slice(0, 2000);
      if (!name || phone.length < 10 || phone.length > 11) return json({ error: "Please add your name and a 10-digit phone number." }, 400);
      await env.DB.put(`msg:${Date.now()}:${randomToken(6)}`, JSON.stringify({ site: b.site ? String(b.site).slice(0, 60) : "", name, phone, msg, at: Date.now() }), { expirationTtl: 90 * 86400 });
      return json({ message: "Thanks. We'll be in touch." });
    }
    if (route === "checkout") return checkout(req, env);
    if (route === "offer") return createOffer(req, env);
    if (route === "stripe-webhook") return stripeWebhook(req, env);
    return json({ error: "Not found." }, 404);
  },
};

// Prices live only here, in cents (docs/notes/pricing.md). The browser never sends a price.
export const PRICES = {
  starter: { name: "Starter", setup: 45000, founding: 22500, monthly: 3500 },
  plus: { name: "Plus", setup: 65000, founding: 32500, monthly: 5500 },
  pro: { name: "Pro", setup: 80000, founding: 40000, monthly: 6900 },
};
const TOKEN_RE = /^[A-Za-z0-9_-]{20,128}$/;

// Builds the Stripe Checkout form body: monthly plan + one-time setup fee, mixed in subscription mode.
export function checkoutForm(offer, token, origin, nowSec = Math.floor(Date.now() / 1000)) {
  const p = PRICES[offer.plan];
  const setup = offer.founding ? p.founding : p.setup;
  const expires = Math.min(Math.floor(offer.expires / 1000), nowSec + 24 * 3600);
  const f = new URLSearchParams({
    mode: "subscription",
    "line_items[0][quantity]": "1",
    "line_items[0][price_data][currency]": "usd",
    "line_items[0][price_data][unit_amount]": String(p.monthly),
    "line_items[0][price_data][recurring][interval]": "month",
    "line_items[0][price_data][product_data][name]": `Gulfside Studio ${p.name} (monthly)`,
    "line_items[1][quantity]": "1",
    "line_items[1][price_data][currency]": "usd",
    "line_items[1][price_data][unit_amount]": String(setup),
    "line_items[1][price_data][product_data][name]": `${p.name} setup${offer.founding ? " (founding, 50% off)" : ""}`,
    customer_email: offer.email,
    client_reference_id: offer.lead_id,
    "metadata[lead_id]": offer.lead_id,
    "metadata[plan]": offer.plan,
    "subscription_data[metadata][lead_id]": offer.lead_id,
    expires_at: String(expires),
    success_url: `${origin}/account.html?paid=1`,
    cancel_url: `${origin}/pay.html?t=${encodeURIComponent(token)}`,
  });
  return { form: f, expires };
}

async function checkout(req, env) {
  if (!env.STRIPE_SECRET_KEY) return json({ error: "Payments are not switched on yet." }, 503);
  const { token } = await req.json().catch(() => ({}));
  const t = String(token || "");
  const hash = await sha256(t);
  const offer = TOKEN_RE.test(t) && await env.DB.get(`offer:${hash}`, "json");
  // Stripe needs expires_at at least 30 minutes ahead, so offers about to run out count as expired.
  if (!offer || !PRICES[offer.plan] || !(offer.expires > Date.now() + 31 * 60e3))
    return json({ error: "This payment link has expired or was already used. Reply to our email for a new one." }, 404);
  const { form } = checkoutForm(offer, t, env.SITE_ORIGIN);
  form.set("metadata[offer]", hash); // lets the webhook retire the offer once paid
  const r = await fetch("https://api.stripe.com/v1/checkout/sessions", {
    method: "POST", body: form.toString(),
    headers: { authorization: `Bearer ${env.STRIPE_SECRET_KEY}`, "content-type": "application/x-www-form-urlencoded",
      "idempotency-key": await sha256(`${t}:${Math.floor(Date.now() / 600000)}`) },
  });
  const s = await r.json().catch(() => ({}));
  if (!r.ok || typeof s.url !== "string") return json({ error: "Payments are having trouble. Nothing was charged. Please try again soon." }, 502);
  const out = { url: s.url };
  if (env.STRIPE_SECRET_KEY.startsWith("sk_test_")) out.test = true;
  return json(out);
}

// Admin only: create a checkout offer for a lead and get back the raw token (only its hash is stored).
async function createOffer(req, env) {
  const auth = req.headers.get("authorization") || "";
  if (!env.ADMIN_TOKEN || env.ADMIN_TOKEN.length < 32 || !safeEqual(auth, `Bearer ${env.ADMIN_TOKEN}`))
    return json({ error: "Not allowed." }, 401);
  const b = await req.json().catch(() => ({}));
  const email = String(b.email || "").trim().toLowerCase(), lead_id = String(b.lead_id || "").trim().slice(0, 64);
  const days = Math.min(Math.max(+b.days || 7, 1), 30);
  if (!PRICES[b.plan] || !EMAIL.test(email) || !/^[A-Za-z0-9_.:-]{1,64}$/.test(lead_id))
    return json({ error: "Need lead_id, email and plan (starter, plus or pro)." }, 400);
  const token = randomToken(24), expires = Date.now() + days * 864e5;
  await env.DB.put(`offer:${await sha256(token)}`, JSON.stringify({ lead_id, plan: b.plan, founding: b.founding === true, email, expires }),
    { expirationTtl: days * 86400 + 3600 });
  return json({ token, url: `${env.SITE_ORIGIN}/pay.html?t=${token}&plan=${b.plan}`, expires });
}

// Payment is confirmed only here, by Stripe's signed webhook; never by the browser.
export async function verifyStripeSig(body, header, secret, now = Date.now(), tolerance = 300) {
  const parts = Object.fromEntries(String(header || "").split(",").map(p => p.split("=")));
  const t = +parts.t; if (!t || Math.abs(now / 1000 - t) > tolerance) return false;
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = hex(await crypto.subtle.sign("HMAC", key, enc.encode(`${t}.${body}`)));
  return safeEqual(sig, parts.v1 || "");
}
async function stripeWebhook(req, env) {
  const body = await req.text();
  if (!await verifyStripeSig(body, req.headers.get("stripe-signature"), env.STRIPE_WEBHOOK_SECRET))
    return json({ error: "Bad signature." }, 400);
  let ev; try { ev = JSON.parse(body); } catch { return json({ error: "Bad body." }, 400); }
  const o = ev.data?.object || {};
  if (ev.type === "checkout.session.completed") {
    const id = o.metadata?.lead_id;
    if (id) {
      await env.DB.put(`paid:${id}`, JSON.stringify({ at: Date.now(), session: o.id, customer: o.customer, subscription: o.subscription, live: ev.livemode === true }));
      if (o.subscription) await env.DB.put(`sub:${o.subscription}`, id);
      await env.DB.put(`status:${id}`, JSON.stringify({ status: "active", at: Date.now() }));
      if (/^[a-f0-9]{64}$/.test(o.metadata?.offer || "")) await env.DB.delete(`offer:${o.metadata.offer}`); // pay once
    }
  } else if (ev.type === "customer.subscription.deleted" || ev.type === "invoice.payment_failed") {
    const subId = ev.type === "invoice.payment_failed" ? (o.subscription || o.parent?.subscription_details?.subscription) : o.id;
    const id = o.metadata?.lead_id || (subId && await env.DB.get(`sub:${subId}`));
    if (id) await env.DB.put(`status:${id}`, JSON.stringify({
      status: ev.type === "customer.subscription.deleted" ? "canceled" : "payment_failed", at: Date.now(), event: ev.id }));
  }
  return json({ received: true });
}
