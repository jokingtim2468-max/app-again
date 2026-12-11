// Gulfside Studio API (Cloudflare Worker). Not deployed yet: needs the owner's OK and an API token.
// Rules: every check happens here on the server. The browser only gets an opaque session cookie.
// Nothing about other users, tokens or passwords is ever sent back. Errors are generic.
//
// Bindings (wrangler.toml): KV namespace DB. Secrets: STRIPE_SECRET_KEY, STRIPE_WEBHOOK_SECRET, SESSION_PEPPER,
// ADMIN_TOKEN, MAILER_KEY. Vars: SITE_ORIGIN, ADMIN_EMAIL (the owner's email; only ever set here, never in the repo).
// MAILER: either a binding with send(to, text, subject) or a URL that sendMail() POSTs to with MAILER_KEY.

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
export const LIMITS = { "sign-in": [5, 900], "admin/login": [5, 900], "admin/forgot": [5, 900], "admin/set-password": [10, 900], "admin/totp-confirm": [5, 900], tickets: [20, 3600], verify: [10, 900], contact: [5, 3600], ticket: [20, 3600], checkout: [10, 900], offer: [30, 900], default: [60, 60] };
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
    if (!new URL(req.url).pathname.startsWith("/api/")) return serveStatic(req, env);
    const ip = req.headers.get("cf-connecting-ip") || "0.0.0.0";
    const ctx = { ip, route: new URL(req.url).pathname.replace(/^\/api\//, ""), logged: false, actor: "anon" };
    let res;
    try { res = await handle(req, env, ctx); }
    catch { res = json({ error: "Something went wrong on our side. Please try again." }, 500); }
    // Record every refused or failed request that wasn't already recorded with a more specific type.
    if (res.status >= 400 && !ctx.logged && env.DB) await audit(env, ctx, res.status >= 500 ? "http.5xx" : "http.4xx", { route: ctx.route.slice(0, 60), status: res.status }, "fail");
    return res;
  },
};

async function handle(req, env, ctx) {
    if (!env.SESSION_PEPPER || env.SESSION_PEPPER.length < 32) return json({ error: "Server not set up." }, 500);
    const isHook = new URL(req.url).pathname === "/api/stripe-webhook";
    const isLogo = new URL(req.url).pathname === "/api/admin/logo-upload";
    if (+(req.headers.get("content-length") || 0) > (isHook ? WEBHOOK_MAX : isLogo ? 450000 : 16384)) return json({ error: "That message is too long." }, 413);
    const url = new URL(req.url), ip = ctx.ip;
    const route = url.pathname.replace(/^\/api\//, "");
    const getOk = route === "me" || route === "admin/search" || /^admin\/logo\/[a-f0-9]{64}$/.test(route);
    if (req.method !== "POST" && !(req.method === "GET" && getOk)) return json({ error: "Not allowed." }, 405);
    if (!NO_ORIGIN_CHECK.has(route) && req.method === "POST" && req.headers.get("origin") !== env.SITE_ORIGIN) {
      await audit(env, ctx, "origin.reject", { route: route.slice(0, 60) }, "fail");
      return json({ error: "Not allowed." }, 403);
    }
    const rl = await rateLimit(env.DB, route, ip);
    if (!rl.ok) {
      await audit(env, ctx, "rate_limit", { route: route.slice(0, 60) }, "fail");
      return json({ error: "Too many tries. Please wait a few minutes and try again." }, 429, { "retry-after": String(rl.retryAfter) });
    }
    if (route.startsWith("admin/")) return adminRoute(route.slice(6), req, env, ctx);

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
      await audit(env, ctx, "client.signin.request", { email: maskEmail(e), known: !!known }, known ? "ok" : "fail");
      // Same answer and similar timing whether or not the email exists, so nobody can test who is a client.
      await new Promise(r => setTimeout(r, Math.max(0, 400 - (Date.now() - t0))));
      return json({ message: "If that email is on file, a sign-in link is on its way. It works for 15 minutes." });
    }
    if (route === "verify") {
      const { token } = await req.json().catch(() => ({}));
      const key = `link:${await sha256(String(token || ""))}`;
      const e = /^[a-f0-9]{64}$/.test(token || "") && await env.DB.get(key);
      if (!e) { await audit(env, ctx, "client.signin", { step: "link" }, "fail"); return json({ error: "That link has expired or was already used. Ask for a new one." }, 400); }
      await env.DB.delete(key); // one use only
      const s = randomToken();
      await env.DB.put(`sess:${await sha256(s + env.SESSION_PEPPER)}`, JSON.stringify({ email: e, exp: Date.now() + 7 * 864e5 }), { expirationTtl: 7 * 86400 });
      ctx.actor = await clientActor(e);
      await audit(env, ctx, "client.signin", { email: maskEmail(e) }, "ok");
      await audit(env, ctx, "session.create", { kind: "client" }, "ok");
      return json({ ok: true }, 200, { "set-cookie": `gs_s=${s}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=604800` });
    }
    if (route === "me") {
      const s = await session(req, env);
      if (!s) return json({ error: "Please sign in." }, 401);
      const c = await env.DB.get(`client:${await sha256(s.email)}`, "json");
      if (!c) return json({ error: "Please sign in." }, 401);
      // Payment state comes only from KV records the signed Stripe webhook wrote. The browser never decides it.
      const lead = typeof c.lead_id === "string" ? c.lead_id : "";
      const paid = lead ? await env.DB.get(`paid:${lead}`, "json") : null;
      const st = lead ? await env.DB.get(`status:${lead}`, "json") : null;
      return json({ business: c.business, plan: c.plan, tickets: c.tickets || [], // only this client's own data
        paid: !!paid, status: typeof st?.status === "string" ? st.status : null, paid_at: paid && +paid.at ? new Date(+paid.at).toISOString() : null });
    }
    if (route === "sign-out") {
      const m = /(?:^|;\s*)gs_s=([a-f0-9]{64})/.exec(req.headers.get("cookie") || "");
      if (m) { await env.DB.delete(`sess:${await sha256(m[1] + env.SESSION_PEPPER)}`); await audit(env, ctx, "session.end", { kind: "client" }, "ok"); }
      return json({ ok: true }, 200, { "set-cookie": "gs_s=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0" });
    }
    if (route === "tickets") return clientTicket(req, env, ctx);
    if (route === "contact") {
      const b = await req.json().catch(() => ({}));
      if (b.website) return json({ message: "Thanks. We'll be in touch." }); // honeypot: bots fill the hidden field
      const name = String(b.name || "").trim().slice(0, 80), phone = String(b.phone || "").replace(/\D/g, "");
      const msg = String(b.message || "").trim().slice(0, 2000);
      if (!name || phone.length < 10 || phone.length > 11) return json({ error: "Please add your name and a 10-digit phone number." }, 400);
      await env.DB.put(`msg:${Date.now()}:${randomToken(6)}`, JSON.stringify({ site: b.site ? String(b.site).slice(0, 60) : "", name, phone, msg, at: Date.now() }), { expirationTtl: 90 * 86400 });
      return json({ message: "Thanks. We'll be in touch." });
    }
    if (route === "checkout") return checkout(req, env, ctx);
    if (route === "offer") return createOffer(req, env, ctx);
    if (route === "stripe-webhook") { ctx.actor = "stripe"; return stripeWebhook(req, env, ctx); }
    return json({ error: "Not found." }, 404);
}
const NO_ORIGIN_CHECK = new Set(["stripe-webhook", "offer", "admin/invite"]); // signed or bearer-guarded server-to-server routes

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

async function checkout(req, env, ctx) {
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
  await audit(env, ctx, "checkout.create", { lead: offer.lead_id, plan: offer.plan }, "ok");
  const out = { url: s.url };
  if (env.STRIPE_SECRET_KEY.startsWith("sk_test_")) out.test = true;
  return json(out);
}

// Admin only: create a checkout offer for a lead and get back the raw token (only its hash is stored).
async function createOffer(req, env, ctx) {
  const auth = req.headers.get("authorization") || "";
  if (!env.ADMIN_TOKEN || env.ADMIN_TOKEN.length < 32 || !safeEqual(auth, `Bearer ${env.ADMIN_TOKEN}`))
    return json({ error: "Not allowed." }, 401);
  const b = await req.json().catch(() => ({}));
  const email = String(b.email || "").trim().toLowerCase(), lead_id = String(b.lead_id || "").trim().slice(0, 64);
  const days = Math.min(Math.max(+b.days || 7, 1), 30);
  if (!PRICES[b.plan] || !EMAIL.test(email) || !/^[A-Za-z0-9_.:-]{1,64}$/.test(lead_id))
    return json({ error: "Need lead_id, email and plan (starter, plus or pro)." }, 400);
  const token = randomToken(24), expires = Date.now() + days * 864e5;
  const founding = b.founding === true, amt = expectedAmounts({ plan: b.plan, founding });
  await env.DB.put(`offer:${await sha256(token)}`, JSON.stringify({ lead_id, plan: b.plan, founding, email, expires, ...amt }),
    { expirationTtl: days * 86400 + 3600 });
  ctx.actor = "admin"; await audit(env, ctx, "offer.create", { lead: lead_id, plan: b.plan, founding, days }, "ok");
  return json({ token, url: `${env.SITE_ORIGIN}/pay.html?t=${token}&plan=${b.plan}`, expires });
}

// Expected charge for an offer, always from the server price table (never from the offer's stored numbers alone).
export function expectedAmounts(offer) {
  const p = PRICES[offer?.plan]; if (!p) return null;
  return { setup_cents: offer.founding ? p.founding : p.setup, monthly_cents: p.monthly, currency: "usd" };
}

// Payment is confirmed only here, by Stripe's signed webhook; never by the browser.
const WEBHOOK_MAX = 65536;
export function parseSigHeader(header) {
  if (typeof header !== "string" || !header || header.length > 2048) return null;
  let t = null; const v1 = [];
  for (const part of header.split(",")) {
    const i = part.indexOf("="); if (i < 1) return null;
    const k = part.slice(0, i).trim(), v = part.slice(i + 1).trim();
    if (k === "t") { if (t !== null || !/^\d{1,12}$/.test(v)) return null; t = +v; }
    else if (k === "v1") { if (/^[a-f0-9]{64}$/.test(v)) v1.push(v); }
  }
  return t && v1.length ? { t, v1 } : null;
}
export async function verifyStripeSig(body, header, secret, now = Date.now(), tolerance = 300) {
  if (!secret || typeof body !== "string") return false;
  const h = parseSigHeader(header); if (!h || Math.abs(now / 1000 - h.t) > tolerance) return false;
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const sig = hex(await crypto.subtle.sign("HMAC", key, enc.encode(`${h.t}.${body}`)));
  let ok = false; for (const v of h.v1) ok = safeEqual(sig, v) || ok; // check every v1 (secret rotation); any match is enough
  return ok;
}
const OFFER_RE = /^[a-f0-9]{64}$/, LEAD_RE = /^[A-Za-z0-9_.:-]{1,64}$/;
async function findOffer(env, hash, lead) {
  if (!OFFER_RE.test(hash || "")) return null;
  const live = await env.DB.get(`offer:${hash}`, "json") || await env.DB.get(`paidoffer:${hash}`, "json");
  if (live) return live;
  const p = LEAD_RE.test(lead || "") && await env.DB.get(`pending:${lead}`, "json");
  return p && p.offer_hash === hash ? p.offer : null;
}
// Returns a reason string if the session must NOT count as paid, or null if every check passes.
async function checkSession(o, ev, env, needPaid) {
  if (o.object !== undefined && o.object !== "checkout.session") return "not_a_checkout_session";
  if (o.mode !== "subscription") return "mode";
  if (o.currency !== "usd") return "currency";
  const meta = o.metadata || {}, lead = meta.lead_id;
  if (!LEAD_RE.test(lead || "") || lead !== o.client_reference_id) return "lead_mismatch";
  const offer = await findOffer(env, meta.offer, lead);
  if (!offer) return "unknown_offer";
  if (offer.lead_id !== lead) return "offer_lead_mismatch";
  const exp = expectedAmounts(offer); if (!exp) return "offer_plan";
  if (offer.setup_cents !== undefined && (offer.setup_cents !== exp.setup_cents || offer.monthly_cents !== exp.monthly_cents)) return "offer_amount_tampered";
  if (o.amount_total !== exp.setup_cents + exp.monthly_cents) return "amount";
  if (needPaid && o.payment_status !== "paid") return "payment_status";
  return null;
}
async function markPaid(o, ev, env) {
  const id = o.metadata.lead_id, hash = o.metadata.offer, now = Date.now();
  const offer = await findOffer(env, hash, id);
  await env.DB.put(`paid:${id}`, JSON.stringify({ at: now, session: o.id, customer: o.customer, subscription: o.subscription,
    amount: o.amount_total, currency: o.currency, event: ev.id, live: ev.livemode === true }));
  if (typeof o.subscription === "string" && o.subscription) await env.DB.put(`sub:${o.subscription}`, id);
  await env.DB.put(`status:${id}`, JSON.stringify({ status: "active", at: now, event: ev.id }));
  // Pay once: the spendable offer goes away, a record stays so later events for this session can still be verified.
  await env.DB.put(`paidoffer:${hash}`, JSON.stringify({ ...offer, paid_at: now, session: o.id }));
  await env.DB.delete(`offer:${hash}`);
  await env.DB.delete(`pending:${id}`);
}
async function stripeWebhook(req, env, ctx) {
  const body = await req.text();
  if (enc.encode(body).length > WEBHOOK_MAX) return json({ error: "Too large." }, 413);
  if (!await verifyStripeSig(body, req.headers.get("stripe-signature"), env.STRIPE_WEBHOOK_SECRET))
    { await audit(env, ctx, "webhook", { reason: "bad_signature" }, "rejected"); return json({ error: "Bad signature." }, 400); }
  let ev; try { ev = JSON.parse(body); } catch { return json({ error: "Bad body." }, 400); }
  if (!ev || typeof ev.id !== "string" || !/^evt_[A-Za-z0-9_]{1,200}$/.test(ev.id) || typeof ev.type !== "string")
    return json({ error: "Bad body." }, 400);
  const evtKey = `evt:${ev.id}`;
  if (await env.DB.get(evtKey)) { await audit(env, ctx, "webhook", { event: ev.id.slice(0, 80), type: ev.type.slice(0, 60), reason: "duplicate" }, "ignored"); return json({ received: true, duplicate: true }); } // replay of an event already handled
  await env.DB.put(evtKey, "1", { expirationTtl: 30 * 86400 });
  const reject = async reason => {
    await env.DB.put(`reject:${ev.id}`, JSON.stringify({ reason, type: ev.type, at: Date.now() }), { expirationTtl: 90 * 86400 });
    await audit(env, ctx, "webhook", { event: ev.id.slice(0, 80), type: ev.type.slice(0, 60), reason }, "rejected");
    return json({ received: true }); // 200 so Stripe doesn't retry a payment we refuse to trust
  };
  const liveKey = String(env.STRIPE_SECRET_KEY || "").startsWith("sk_live_");
  if ((ev.livemode === true) !== liveKey) return reject("livemode_mismatch");
  const o = ev.data?.object || {};
  if (ev.type === "checkout.session.completed") {
    if (o.payment_status === "unpaid") { // delayed payment method: wait for async_payment_succeeded
      const why = await checkSession(o, ev, env, false); if (why) return reject(why);
      const offer = await findOffer(env, o.metadata.offer, o.metadata.lead_id);
      await env.DB.put(`pending:${o.metadata.lead_id}`, JSON.stringify({ at: Date.now(), session: o.id, offer_hash: o.metadata.offer, offer }), { expirationTtl: 30 * 86400 });
      await env.DB.put(`status:${o.metadata.lead_id}`, JSON.stringify({ status: "pending", at: Date.now(), event: ev.id }));
      await audit(env, ctx, "webhook", { event: ev.id.slice(0, 80), type: ev.type.slice(0, 60), status: "pending" }, "accepted");
      return json({ received: true });
    }
    const why = await checkSession(o, ev, env, true); if (why) return reject(why);
    await markPaid(o, ev, env);
  } else if (ev.type === "checkout.session.async_payment_succeeded") {
    const why = await checkSession(o, ev, env, true); if (why) return reject(why);
    await markPaid(o, ev, env);
  } else if (ev.type === "checkout.session.async_payment_failed") {
    const why = await checkSession(o, ev, env, false); if (why) return reject(why);
    await env.DB.put(`status:${o.metadata.lead_id}`, JSON.stringify({ status: "payment_failed", at: Date.now(), event: ev.id }));
  } else if (ev.type === "customer.subscription.deleted" || ev.type === "invoice.payment_failed") {
    const subId = ev.type === "invoice.payment_failed" ? (o.subscription || o.parent?.subscription_details?.subscription) : o.id;
    const id = typeof subId === "string" && /^sub_[A-Za-z0-9_]{1,200}$/.test(subId) ? await env.DB.get(`sub:${subId}`) : null;
    if (!id) return reject("unknown_subscription"); // metadata alone is never trusted to pick the lead
    await env.DB.put(`status:${id}`, JSON.stringify({
      status: ev.type === "customer.subscription.deleted" ? "canceled" : "payment_failed", at: Date.now(), event: ev.id }));
  }
  await audit(env, ctx, "webhook", { event: ev.id.slice(0, 80), type: ev.type.slice(0, 60) }, "accepted");
  return json({ received: true });
}

// ======================================================================================================
// Storage seam. All new code reads and writes through store(env), so KV can be swapped for Supabase (or
// anything with get/put/list/delete) by rewriting only this object. The audit log is append-only: store.del
// refuses log keys and no route edits or deletes them.
// ======================================================================================================
export const LOG_TTL = 400 * 86400; // keep audit entries ~13 months (docs/notes/security.md)
export function store(env) {
  const db = env.DB;
  return {
    get: (k, asJson) => db.get(k, asJson ? "json" : undefined),
    put: (k, v, ttl) => db.put(k, typeof v === "string" ? v : JSON.stringify(v), ttl ? { expirationTtl: ttl } : undefined),
    del: k => { if (String(k).startsWith("log:")) throw new Error("audit log is append-only"); return db.delete(k); },
    async list(prefix, max = 5000) {
      const out = []; let cursor;
      do { const r = await db.list({ prefix, cursor }); for (const k of r.keys) out.push(k.name); cursor = r.list_complete ? null : r.cursor; }
      while (cursor && out.length < max);
      return out;
    },
    async log(entry) {
      const at = new Date().toISOString();
      await db.put(`log:${at}:${randomToken(4)}`, JSON.stringify({ at, ...entry }), { expirationTtl: LOG_TTL });
    },
  };
}

// j***@gmail.com. Full emails never go into the log.
export function maskEmail(e) {
  const s = String(e || ""), i = s.lastIndexOf("@");
  return i < 1 ? (s ? "***" : "") : `${s[0]}***@${s.slice(i + 1).slice(0, 80)}`;
}
const clientActor = async email => `client:${(await sha256(String(email).toLowerCase())).slice(0, 12)}`;
// detail holds only fields chosen in code (never request bodies), so passwords, tokens and codes can't slip in.
async function audit(env, ctx, type, detail = {}, result = "ok") {
  try {
    ctx.logged = true;
    await store(env).log({ actor: `${ctx.actor}@${(await sha256(ctx.ip)).slice(0, 12)}`, type, detail, result });
  } catch { /* logging must never break the request */ }
}

// Mail: a binding with send(to, text, subject), or a URL (env.MAILER) that gets a JSON POST with env.MAILER_KEY.
export async function sendMail(env, to, subject, text) {
  if (typeof env.MAILER?.send === "function") return env.MAILER.send(to, text, subject);
  if (typeof env.MAILER === "string" && env.MAILER.startsWith("https://")) {
    const r = await fetch(env.MAILER, { method: "POST", headers: { "content-type": "application/json", authorization: `Bearer ${env.MAILER_KEY || ""}` },
      body: JSON.stringify({ to, subject, text }) });
    return r.ok;
  }
  return false;
}

// ---------- TOTP (RFC 6238: SHA-1, 6 digits, 30 s steps) ----------
const B32 = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
export function base32(bytes) { let bits = 0, v = 0, out = ""; for (const b of bytes) { v = (v << 8) | b; bits += 8; while (bits >= 5) { out += B32[(v >>> (bits - 5)) & 31]; bits -= 5; } } if (bits) out += B32[(v << (5 - bits)) & 31]; return out; }
function unbase32(s) { let bits = 0, v = 0; const out = []; for (const c of String(s).replace(/=+$/, "").toUpperCase()) { const i = B32.indexOf(c); if (i < 0) return null; v = (v << 5) | i; bits += 5; if (bits >= 8) { out.push((v >>> (bits - 8)) & 255); bits -= 8; } } return new Uint8Array(out); }
export async function totpAt(secret, step) {
  const key = await crypto.subtle.importKey("raw", unbase32(secret), { name: "HMAC", hash: "SHA-1" }, false, ["sign"]);
  const msg = new Uint8Array(8); let c = step; for (let i = 7; i >= 0; i--) { msg[i] = c & 255; c = Math.floor(c / 256); }
  const h = new Uint8Array(await crypto.subtle.sign("HMAC", key, msg)), o = h[19] & 15;
  return String((((h[o] & 127) << 24) | (h[o + 1] << 16) | (h[o + 2] << 8) | h[o + 3]) % 1e6).padStart(6, "0");
}
// Returns the matched time step (±1 step of clock drift), or -1. Steps at or before lastStep are refused (no reuse).
export async function checkTotp(secret, code, lastStep = -1, now = Date.now()) {
  if (!secret || !/^\d{6}$/.test(String(code || ""))) return -1;
  const cur = Math.floor(now / 30000); let hit = -1;
  for (const s of [cur - 1, cur, cur + 1]) if (safeEqual(await totpAt(secret, s), String(code)) && s > lastStep) hit = s;
  return hit;
}

// ---------- admin account ----------
const ADMIN_KEY = "admin:account", ADMIN_ROUNDS = 100000; // Workers caps PBKDF2 at 100k iterations
const GENERIC_LOGIN = "That didn't work. Check your email, password and the 6-digit code, then try again.";
const sameEmail = async (a, b) => !!b && safeEqual(await sha256(String(a || "").trim().toLowerCase()), await sha256(String(b).trim().toLowerCase()));
let dummyHash; // so a wrong email takes as long as a wrong password
async function issueSetLink(env, ctx, why) {
  const st = store(env), t = randomToken(32);
  await st.put(`adminset:${await sha256(t)}`, "1", 86400); // only the hash is stored; 24 h; single use
  await sendMail(env, env.ADMIN_EMAIL, "Set your Gulfside Studio admin password",
    `Set your admin password here (works once, for 24 hours):\n${env.SITE_ORIGIN}/admin.html#set=${t}\n\nIf you didn't ask for this, ignore this email.`);
  await audit(env, ctx, "admin.setlink.sent", { why, to: maskEmail(env.ADMIN_EMAIL) }, "ok");
}
async function adminSession(req, env) {
  const m = /(?:^|;\s*)gs_a=([a-f0-9]{64})/.exec(req.headers.get("cookie") || "");
  if (!m) return null;
  const k = `asess:${await sha256(m[1] + env.SESSION_PEPPER)}`, rec = await store(env).get(k, true);
  return rec && rec.exp > Date.now() ? { key: k, ...rec } : null;
}
const COOKIE_A = "Path=/api/admin; HttpOnly; Secure; SameSite=Strict";

async function adminRoute(r, req, env, ctx) {
  const st = store(env), body = await req.json().catch(() => ({})) || {};
  if (!env.ADMIN_EMAIL || !EMAIL.test(env.ADMIN_EMAIL)) return json({ error: "Admin sign-in is not set up yet." }, 503);

  if (r === "invite") {
    ctx.actor = "system";
    const auth = req.headers.get("authorization") || "";
    if (!env.ADMIN_TOKEN || env.ADMIN_TOKEN.length < 32 || !safeEqual(auth, `Bearer ${env.ADMIN_TOKEN}`)) return json({ error: "Not allowed." }, 401);
    await issueSetLink(env, ctx, "invite");
    return json({ message: "Set-password link sent to the admin email." });
  }
  if (r === "forgot") {
    const t0 = Date.now();
    if (await sameEmail(body.email, env.ADMIN_EMAIL)) { await issueSetLink(env, ctx, "forgot"); await loginAlert(env, ctx, req, "Password reset requested", true); }
    else await audit(env, ctx, "admin.forgot", { email: maskEmail(String(body.email || "").slice(0, 200)) }, "fail");
    await new Promise(res => setTimeout(res, Math.max(0, 300 - (Date.now() - t0))));
    return json({ message: "If that's the admin email, a link to set a new password is on its way. It works for 24 hours." });
  }
  if (r === "set-password") {
    const token = String(body.token || ""), pw = typeof body.password === "string" ? body.password : "";
    const k = `adminset:${await sha256(token)}`;
    if (!/^[a-f0-9]{64}$/.test(token) || !await st.get(k)) { await audit(env, ctx, "admin.password.set", { reason: "bad_or_used_link" }, "fail"); return json({ error: "That link has expired or was already used. Ask for a new one from the sign-in page." }, 400); }
    if (pw.length < 12 || pw.length > 200) { await audit(env, ctx, "admin.password.set", { reason: "too_short" }, "fail"); return json({ error: "Use at least 12 characters. A short sentence works well." }, 400); }
    await st.del(k); // single use
    const secret = base32(crypto.getRandomValues(new Uint8Array(20)));
    await st.put(ADMIN_KEY, { pw: await hashPassword(pw, undefined, ADMIN_ROUNDS), totp_pending: secret, active: false, last_step: -1, set_at: Date.now() });
    for (const s of await st.list("asess:")) await st.del(s); // a reset signs out every admin session
    ctx.actor = "admin"; await audit(env, ctx, "admin.password.set", {}, "ok");
    const uri = `otpauth://totp/Gulfside%20Studio:admin?secret=${secret}&issuer=Gulfside%20Studio&algorithm=SHA1&digits=6&period=30`;
    return json({ secret, uri, next: "Add this to your authenticator app, then confirm with a code." });
  }
  if (r === "totp-confirm") {
    const acct = await st.get(ADMIN_KEY, true);
    const okEmail = await sameEmail(body.email, env.ADMIN_EMAIL);
    const okPw = acct ? await verifyPassword(String(body.password || ""), acct.pw) : false;
    const step = acct?.totp_pending ? await checkTotp(acct.totp_pending, body.code) : -1;
    if (!okEmail || !okPw || step < 0) { await audit(env, ctx, "admin.totp.enroll", {}, "fail"); return json({ error: "That code didn't match. Check the time on your phone and use the newest code." }, 400); }
    await st.put(ADMIN_KEY, { pw: acct.pw, totp: acct.totp_pending, active: true, last_step: step, set_at: acct.set_at });
    ctx.actor = "admin"; await audit(env, ctx, "admin.totp.enroll", {}, "ok");
    return json({ ok: true, message: "Authenticator added. You can sign in now." });
  }
  if (r === "login") {
    const hour = Math.floor(Date.now() / 3600e3), lockKey = `alock:${hour}`;
    const fails = +(await st.get(lockKey)) || 0;
    if (fails >= 10) {
      await audit(env, ctx, "admin.signin", { reason: "locked" }, "fail"); await loginAlert(env, ctx, req, "Blocked: sign-in is locked after too many wrong tries", true);
      return json({ error: "Sign-in is paused for up to an hour after too many wrong tries. Use \"Forgot password\" if you're stuck." }, 429);
    }
    const acct = await st.get(ADMIN_KEY, true);
    dummyHash ||= await hashPassword("not-a-real-password", undefined, ADMIN_ROUNDS);
    const okEmail = await sameEmail(body.email, env.ADMIN_EMAIL);
    const okPw = await verifyPassword(String(body.password || "").slice(0, 200), acct?.pw || dummyHash) && !!acct;
    const step = acct?.active ? await checkTotp(acct.totp, body.code, acct.last_step) : -1;
    if (!(okEmail & okPw & step >= 0)) {
      await st.put(lockKey, String(fails + 1), 3700);
      const why = !okEmail || !okPw ? "wrong_password" : "wrong_totp";
      await audit(env, ctx, "admin.signin", { email: maskEmail(String(body.email || "").slice(0, 200)), reason: why }, "fail");
      await loginAlert(env, ctx, req, why === "wrong_totp" ? "Failed: right password, wrong authenticator code" : "Failed: wrong email or password", fails + 1 >= 10);
      return json({ error: GENERIC_LOGIN }, 401);
    }
    await st.put(ADMIN_KEY, { ...acct, last_step: step }); // the same authenticator code can't be used twice
    // Step 3: a one-time code by email. The session is issued only after it's entered (login-verify).
    const ticket = randomToken(), code = String(crypto.getRandomValues(new Uint32Array(1))[0] % 1e6).padStart(6, "0");
    await st.put(`alogin:${await sha256(ticket)}`, { code: await sha256(code + env.SESSION_PEPPER), tries: 0 }, 600);
    await sendMail(env, env.ADMIN_EMAIL, "Your Gulfside Studio sign-in code", `Your sign-in code is ${code}\n\nIt works once, for 10 minutes. If you didn't just sign in, reset your password: ${env.SITE_ORIGIN}/admin.html#forgot`);
    ctx.actor = "admin"; await audit(env, ctx, "admin.signin.emailcode.sent", {}, "ok");
    return json({ verify: true, ticket, message: "We emailed you a 6-digit code. It works for 10 minutes." });
  }
  if (r === "login-verify") {
    const ticket = String(body.ticket || ""), k = `alogin:${await sha256(ticket)}`;
    const p = /^[a-f0-9]{64}$/.test(ticket) ? await st.get(k, true) : null;
    if (!p) { await audit(env, ctx, "admin.signin.emailcode", { reason: "expired" }, "fail"); return json({ error: "That code has expired. Sign in again to get a new one." }, 400); }
    const ok = /^\d{6}$/.test(String(body.code || "")) && safeEqual(await sha256(String(body.code) + env.SESSION_PEPPER), p.code);
    if (!ok) {
      const tries = p.tries + 1;
      if (tries >= 5) await st.del(k); else await st.put(k, { ...p, tries }, 600);
      await audit(env, ctx, "admin.signin.emailcode", { tries }, "fail");
      await loginAlert(env, ctx, req, "Failed: wrong email code" + (tries >= 5 ? " (5 tries used, code cancelled)" : ""), tries >= 5);
      return json({ error: tries >= 5 ? "Too many wrong codes. Sign in again to get a new one." : "That code didn't match. Check the newest email from us." }, 400);
    }
    await st.del(k); // single use
    const s = randomToken();
    await st.put(`asess:${await sha256(s + env.SESSION_PEPPER)}`, { exp: Date.now() + 12 * 3600e3 }, 12 * 3600);
    ctx.actor = "admin"; await audit(env, ctx, "admin.signin", {}, "ok"); await audit(env, ctx, "session.create", { kind: "admin" }, "ok");
    await loginAlert(env, ctx, req, "Success: signed in", true);
    return json({ ok: true }, 200, { "set-cookie": `gs_a=${s}; ${COOKIE_A}; Max-Age=43200` });
  }

  // ---------- everything below needs an admin session ----------
  const sess = await adminSession(req, env);
  if (!sess) return json({ error: "Please sign in." }, 401);
  ctx.actor = "admin";
  if (r === "logout") {
    await st.del(sess.key); await audit(env, ctx, "session.end", { kind: "admin" }, "ok");
    return json({ ok: true }, 200, { "set-cookie": `gs_a=; ${COOKIE_A}; Max-Age=0` });
  }
  if (r === "me") return json({ ok: true, email: maskEmail(env.ADMIN_EMAIL) });
  const prof = await profileRoute(r, req, env, ctx, st, body);
  if (prof) return prof;
  if (r === "tickets") {
    const f = ["open", "overdue", "closed", "all"].includes(body.filter) ? body.filter : "all";
    const all = [];
    for (const k of await st.list("ticket:")) { const t = await st.get(k, true); if (t) all.push(ticketOut(t, false)); }
    const pick = all.filter(t => f === "all" || (f === "open" && t.status === "Open") || (f === "closed" && t.status === "Closed") || (f === "overdue" && t.overdue));
    await audit(env, ctx, "admin.tickets.list", { filter: f, count: pick.length }, "ok");
    return json({ tickets: pick.sort((a, b) => b.overdue - a.overdue || b.at - a.at) });
  }
  if (["ticket", "reply", "close", "reopen", "note"].includes(r)) {
    const id = String(body.id || "");
    const t = /^[A-Z0-9-]{6,40}$/.test(id) ? await st.get(`ticket:${id}`, true) : null;
    if (!t) return json({ error: "That ticket wasn't found." }, 404);
    if (r === "ticket") { await audit(env, ctx, "admin.ticket.view", { id }, "ok"); return json({ ticket: ticketOut(t, true) }); }
    const text = String(body.text || "").trim().slice(0, 4000);
    if ((r === "reply" || r === "note") && !text) return json({ error: "Write something first." }, 400);
    let emailed = false;
    if (r === "reply") {
      t.thread.push({ who: "studio", text, at: Date.now() }); t.last_client_at = null;
      if (body.email === true && t.email) emailed = !!await sendMail(env, t.email, `Re: ${t.subject} (${t.id})`, `${text}\n\nSee the whole ticket in your account: ${env.SITE_ORIGIN}/account.html`).catch(() => false);
    }
    if (r === "note") t.thread.push({ who: "studio", text, at: Date.now(), internal: true });
    if (r === "close") t.status = "Closed";
    if (r === "reopen") t.status = "Open";
    await saveTicket(st, t);
    await audit(env, ctx, `admin.ticket.${r}`, { id, emailed }, "ok");
    return json({ ticket: ticketOut(t, true), emailed });
  }
  if (r === "clients") {
    const out = [];
    for (const k of await st.list("client:")) {
      const c = await st.get(k, true); if (!c) continue;
      const lead = typeof c.lead_id === "string" ? c.lead_id : "";
      const paid = lead ? await st.get(`paid:${lead}`, true) : null, s = lead ? await st.get(`status:${lead}`, true) : null;
      out.push({ id: k.slice(7), business: String(c.business || ""), owner: String(c.owner || ""), city: String(c.city || ""), has_logo: !!c.logo, plan: c.plan, lead, email: maskEmail(c.email || ""), paid: !!paid,
        paid_at: paid?.at ? new Date(+paid.at).toISOString() : null, status: s?.status || null, open_tickets: (c.tickets || []).filter(x => x.status === "Open").length });
    }
    await audit(env, ctx, "admin.clients.list", { count: out.length }, "ok");
    return json({ clients: out.sort((a, b) => a.business.localeCompare(b.business)) });
  }
  if (r === "payments") {
    const out = [];
    for (const [pre, kind] of [["paid:", "paid"], ["pending:", "pending"], ["status:", "status"], ["reject:", "rejected"]])
      for (const k of await st.list(pre)) {
        const v = await st.get(k, true); if (!v) continue;
        out.push({ kind, ref: k.slice(pre.length).slice(0, 80), at: v.at ? new Date(+v.at).toISOString() : null,
          amount: typeof v.amount === "number" ? v.amount : null, status: v.status || null, reason: v.reason || null, type: v.type || null, live: v.live === true });
      }
    await audit(env, ctx, "admin.payments.list", { count: out.length }, "ok");
    return json({ payments: out.sort((a, b) => String(b.at).localeCompare(String(a.at))) });
  }
  if (r === "log" || r === "log.csv") {
    const q = String(body.q || "").toLowerCase().slice(0, 100), type = String(body.type || "").slice(0, 60);
    const from = /^\d{4}-\d{2}-\d{2}/.test(body.from || "") ? body.from : "", to = /^\d{4}-\d{2}-\d{2}/.test(body.to || "") ? body.to : "";
    const keys = (await st.list("log:", 20000)).filter(k => { const at = k.slice(4, 28); return (!from || at >= from) && (!to || at.slice(0, 10) <= to.slice(0, 10)); }).reverse();
    const rows = [];
    for (const k of keys) {
      if (rows.length >= (r === "log" ? 500 : 10000)) break;
      const e = await st.get(k, true); if (!e) continue;
      if (type && !String(e.type).startsWith(type)) continue;
      if (q && !JSON.stringify(e).toLowerCase().includes(q)) continue;
      rows.push(e);
    }
    await audit(env, ctx, r === "log" ? "admin.log.search" : "admin.log.export", { q: q.slice(0, 40), type, count: rows.length }, "ok");
    if (r === "log") return json({ entries: rows });
    const cell = v => { let s = typeof v === "string" ? v : JSON.stringify(v ?? ""); if (/^[=+\-@\t\r]/.test(s)) s = "'" + s; return `"${s.replace(/"/g, '""')}"`; };
    const csv = ["at,actor,type,result,detail", ...rows.map(e => [e.at, e.actor, e.type, e.result, e.detail].map(cell).join(","))].join("\r\n");
    return new Response(csv, { headers: { "content-type": "text/csv; charset=utf-8", "content-disposition": `attachment; filename="gulfside-activity-${new Date().toISOString().slice(0, 10)}.csv"`, "cache-control": "no-store", "x-content-type-options": "nosniff" } });
  }
  return json({ error: "Not found." }, 404);
}

// ---------- tickets ----------
const ANSWER_MIN = { pro: 60, plus: 1440, starter: 1440 };
function ticketOut(t, full) {
  const open = t.status === "Open", since = t.last_client_at || null;
  const due_at = open && since ? since + (ANSWER_MIN[t.plan] || 1440) * 60e3 : null;
  const o = { id: t.id, customer: String(t.client_key || "").slice(7), business: t.business, plan: t.plan, at: t.at, status: t.status, subject: t.subject, email: maskEmail(t.email),
    due_at, overdue: !!(due_at && due_at < Date.now()), messages: t.thread.length };
  if (full) { o.answers = t.ans; o.thread = t.thread; }
  return o;
}
async function saveTicket(st, t) {
  await st.put(`ticket:${t.id}`, t);
  const c = await st.get(t.client_key, true); // keep the client's own summary in step (what /api/me shows)
  if (c) {
    const list = (c.tickets || []).filter(x => x.id !== t.id);
    list.push({ id: t.id, subject: t.subject, status: t.status, at: t.at, replies: t.thread.filter(m => m.who === "studio" && !m.internal).map(m => ({ text: m.text, at: m.at })) });
    await st.put(t.client_key, { ...c, tickets: list.slice(-200) });
  }
}
const TID = "ABCDEFGHJKMNPQRSTUVWXYZ23456789";
const tcode = n => [...crypto.getRandomValues(new Uint32Array(n))].map(x => TID[x % TID.length]).join("");
async function clientTicket(req, env, ctx) {
  const s = await session(req, env);
  if (!s) return json({ error: "Please sign in." }, 401);
  const st = store(env), client_key = `client:${await sha256(s.email)}`, c = await st.get(client_key, true);
  if (!c) return json({ error: "Please sign in." }, 401);
  ctx.actor = await clientActor(s.email);
  const b = await req.json().catch(() => ({})) || {};
  const subject = String(b.subject || "").trim().slice(0, 140), text = String(b.text || "").trim().slice(0, 2000);
  const ans = Array.isArray(b.answers) ? b.answers.slice(0, 8).filter(a => Array.isArray(a) && a.length === 2).map(([q, a]) => [String(q).slice(0, 140), String(a).slice(0, 1000)]) : [];
  if (!subject) return json({ error: "Tell us briefly what you need." }, 400);
  const pre = String(c.business || "CLIENT").replace(/[^A-Za-z ]/g, "").trim().split(/\s+/)[0].toUpperCase().slice(0, 8) || "CLIENT";
  const now = Date.now();
  const t = { id: `${pre}-${tcode(4)}-${tcode(4)}`, client_key, email: s.email, business: String(c.business || ""), plan: PRICES[c.plan] ? c.plan : "starter",
    at: now, last_client_at: now, status: "Open", subject, ans, thread: text ? [{ who: "client", text, at: now }] : [] };
  await saveTicket(st, t);
  await audit(env, ctx, "ticket.create", { id: t.id }, "ok");
  return json({ ticket: { id: t.id, subject, status: "Open", at: now } });
}

// ---------- customer profiles, logos and search (admin only; reached after the session check) ----------
export const LOGO_MAX = 300 * 1024;
// Sniffs the real file type from its first bytes. Only PNG, JPEG and WebP pass; SVG/HTML never do.
export function logoType(b) {
  if (b.length >= 8 && [0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a].every((x, i) => b[i] === x)) return "image/png";
  if (b.length >= 3 && b[0] === 0xff && b[1] === 0xd8 && b[2] === 0xff) return "image/jpeg";
  if (b.length >= 12 && String.fromCharCode(...b.slice(0, 4)) === "RIFF" && String.fromCharCode(...b.slice(8, 12)) === "WEBP") return "image/webp";
  return null;
}
export function safeUrl(u) {
  const s = String(u || "").trim().slice(0, 300); if (!s) return "";
  try { const x = new URL(s); return x.protocol === "https:" || x.protocol === "http:" ? x.href : null; } catch { return null; }
}
const CID = /^[a-f0-9]{64}$/;
async function profile(st, id, withTickets) {
  const c = CID.test(id || "") ? await st.get(`client:${id}`, true) : null; if (!c) return null;
  const lead = typeof c.lead_id === "string" ? c.lead_id : "";
  const paid = lead ? await st.get(`paid:${lead}`, true) : null, s = lead ? await st.get(`status:${lead}`, true) : null;
  const p = { id, business: String(c.business || ""), owner: String(c.owner || ""), city: String(c.city || ""), plan: c.plan, bio: String(c.bio || ""),
    site: safeUrl(c.site) || "", demo: safeUrl(c.demo) || "", has_logo: !!c.logo, email: maskEmail(c.email || ""), lead,
    paid: !!paid, paid_at: paid?.at ? new Date(+paid.at).toISOString() : null, status: s?.status || null };
  if (withTickets) { p.tickets = []; for (const t of c.tickets || []) { const full = await st.get(`ticket:${t.id}`, true); if (full) p.tickets.push(ticketOut(full, false)); } }
  return p;
}
async function profileRoute(r, req, env, ctx, st, body) {
  if (r === "customer") {
    const p = await profile(st, String(body.id || ""), true); if (!p) return json({ error: "That customer wasn't found." }, 404);
    await audit(env, ctx, "admin.customer.view", { id: p.id.slice(0, 12) }, "ok"); return json({ customer: p });
  }
  if (r === "customer-update") {
    const id = String(body.id || ""), c = CID.test(id) ? await st.get(`client:${id}`, true) : null;
    if (!c) return json({ error: "That customer wasn't found." }, 404);
    const site = safeUrl(body.site), demo = safeUrl(body.demo);
    if (site === null || demo === null) { await audit(env, ctx, "admin.customer.edit", { id: id.slice(0, 12), reason: "bad_url" }, "fail"); return json({ error: "Links must start with https:// or http://." }, 400); }
    const next = { ...c, bio: String(body.bio ?? c.bio ?? "").slice(0, 600), owner: String(body.owner ?? c.owner ?? "").trim().slice(0, 40),
      city: String(body.city ?? c.city ?? "").trim().slice(0, 60), site, demo };
    await st.put(`client:${id}`, next);
    const changed = ["bio", "owner", "city", "site", "demo"].filter(k => (c[k] || "") !== (next[k] || ""));
    await audit(env, ctx, "admin.customer.edit", { id: id.slice(0, 12), fields: changed }, "ok");
    return json({ customer: await profile(st, id, true) });
  }
  if (r === "logo-upload") {
    const id = String(body.id || ""), c = CID.test(id) ? await st.get(`client:${id}`, true) : null;
    if (!c) return json({ error: "That customer wasn't found." }, 404);
    let bytes = null; try { bytes = Uint8Array.from(atob(String(body.data || "").replace(/^data:[^,]*,/, "")), ch => ch.charCodeAt(0)); } catch { /* bad base64 */ }
    const type = bytes && bytes.length <= LOGO_MAX ? logoType(bytes) : null;
    if (!type) { await audit(env, ctx, "admin.logo.upload", { id: id.slice(0, 12), size: bytes?.length || 0, reason: bytes && bytes.length > LOGO_MAX ? "too_big" : "bad_type" }, "fail");
      return json({ error: "Use a PNG, JPEG or WebP image under 300 KB." }, 400); }
    await st.put(`logo:${id}`, { type, data: String(body.data).replace(/^data:[^,]*,/, "") });
    await st.put(`client:${id}`, { ...c, logo: true });
    await audit(env, ctx, "admin.logo.upload", { id: id.slice(0, 12), size: bytes.length, type }, "ok");
    return json({ ok: true });
  }
  if (r.startsWith("logo/")) {
    const l = await st.get(`logo:${r.slice(5)}`, true);
    if (!l || !["image/png", "image/jpeg", "image/webp"].includes(l.type)) return json({ error: "No logo." }, 404);
    return new Response(Uint8Array.from(atob(l.data), ch => ch.charCodeAt(0)), { headers: { "content-type": l.type, "x-content-type-options": "nosniff",
      "content-disposition": "inline", "cache-control": "private, max-age=300", "content-security-policy": "default-src 'none'; sandbox" } });
  }
  if (r === "search") {
    const q = (new URL(req.url).searchParams.get("q") || "").trim().toLowerCase().slice(0, 100);
    if (q.length < 2) return json({ tickets: [], customers: [] });
    const customers = [], tickets = [], profs = {};
    for (const k of await st.list("client:")) {
      const p = await profile(st, k.slice(7), false); if (!p) continue; profs[p.id] = p;
      if ([p.business, p.owner, p.city, p.plan, p.status, p.bio].join(" ").toLowerCase().includes(q)) customers.push(p);
    }
    for (const k of await st.list("ticket:")) {
      const t = await st.get(k, true); if (!t) continue; const p = profs[String(t.client_key).slice(7)] || {};
      const hay = [t.id, t.subject, t.status, t.plan, t.business, p.owner, p.city, ...(t.ans || []).flat(), ...t.thread.map(m => m.text)].join(" ").toLowerCase();
      if (hay.includes(q)) tickets.push(ticketOut(t, false));
    }
    await audit(env, ctx, "admin.search", { q: q.slice(0, 40), tickets: tickets.length, customers: customers.length }, "ok");
    return json({ tickets: tickets.slice(0, 50), customers: customers.slice(0, 50) });
  }
  return null;
}

// Email alert to the owner for every admin sign-in attempt. Failures from one IP: at most one alert a minute.
function uaSummary(ua) {
  const s = String(ua || ""); if (!s) return "unknown device";
  const b = /Edg\//.test(s) ? "Edge" : /Firefox\//.test(s) ? "Firefox" : /Chrome\//.test(s) ? "Chrome" : /Safari\//.test(s) ? "Safari" : /curl|python|node|Go-http/i.test(s) ? "script" : "browser";
  const o = /iPhone|iPad/.test(s) ? "iOS" : /Android/.test(s) ? "Android" : /Mac OS X/.test(s) ? "macOS" : /Windows/.test(s) ? "Windows" : /Linux/.test(s) ? "Linux" : "unknown OS";
  return `${b} on ${o}`;
}
async function loginAlert(env, ctx, req, result, always) {
  try {
    const iph = (await sha256(ctx.ip)).slice(0, 8);
    if (!always) {
      const k = `alertrl:${iph}:${Math.floor(Date.now() / 60000)}`, st = store(env);
      if (await st.get(k)) { await audit(env, ctx, "admin.alert", { result: result.slice(0, 60), throttled: true }, "skipped"); return; }
      await st.put(k, "1", 120);
    }
    const now = new Date(), cf = req.cf || {};
    const where = [cf.city, cf.region, cf.country].filter(x => typeof x === "string" && x).join(", ").slice(0, 80) || "unknown";
    const text = [`Admin sign-in attempt: ${result}`, "",
      `Time: ${now.toISOString().replace("T", " ").slice(0, 19)} UTC (${now.toLocaleString("en-US", { timeZone: "America/New_York" })} New York time)`,
      `From: IP ref ${iph} (hashed), near ${where}`, `Device: ${uaSummary(req.headers.get("user-agent"))}`, "",
      `If this wasn't you, reset your password: ${env.SITE_ORIGIN}/admin.html#forgot`].join("\n");
    const sent = await sendMail(env, env.ADMIN_EMAIL, `Gulfside admin sign-in: ${result.split(":")[0]}`, text);
    await audit(env, ctx, "admin.alert", { result: result.slice(0, 60), where, sent: !!sent }, "ok");
  } catch { /* an alert failure must not block sign-in */ }
}

// Static site served from KV (keys "site:/path"), uploaded by tools/upload-site.sh. Same origin as /api.
const TYPES = { html: "text/html; charset=utf-8", css: "text/css", js: "text/javascript", json: "application/json", txt: "text/plain; charset=utf-8", xml: "application/xml", svg: "image/svg+xml", png: "image/png", jpg: "image/jpeg", jpeg: "image/jpeg", webp: "image/webp", woff2: "font/woff2", ico: "image/x-icon", md: "text/plain; charset=utf-8" };
const SITE_HEADERS = {
  "Content-Security-Policy": "default-src 'self'; script-src 'self' 'sha256-Du+OJKJSbdUgz5nrHeWWINvez6XKDDU/tyj/5c2uvwo='; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; base-uri 'self'; object-src 'none'; upgrade-insecure-requests",
  "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=(), payment=()",
  "Cross-Origin-Opener-Policy": "same-origin",
};
export async function serveStatic(req, env) {
  if (req.method !== "GET" && req.method !== "HEAD") return new Response("Method not allowed", { status: 405 });
  let path = decodeURIComponent(new URL(req.url).pathname);
  if (path.includes("..")) return new Response("Not found", { status: 404 });
  if (path.endsWith("/")) path += "index.html";
  const last = path.split("/").pop(); let ext = last.includes(".") ? last.split(".").pop().toLowerCase() : "";
  if (!ext) { path += "/index.html"; ext = "html"; }
  const body = env.DB && await env.DB.get("site:" + path, "arrayBuffer");
  const headers = { ...SITE_HEADERS };
  if (!body) {
    const nf = env.DB && await env.DB.get("site:/404.html", "arrayBuffer");
    return new Response(nf || "Page not found.", { status: 404, headers: { ...headers, "Content-Type": nf ? TYPES.html : TYPES.txt } });
  }
  headers["Content-Type"] = TYPES[ext] || "application/octet-stream";
  headers["Cache-Control"] = ext === "html" ? "no-cache" : "public, max-age=3600";
  return new Response(req.method === "HEAD" ? null : body, { headers });
}
