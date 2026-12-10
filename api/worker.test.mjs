import assert from "node:assert/strict";
import w, { hashPassword, verifyPassword, rateLimit, safeEqual, verifyStripeSig, sha256 } from "./worker.js";
const mem = () => { const m = new Map(); return { get: async (k, t) => { const v = m.get(k); return v && t === "json" ? JSON.parse(v) : v ?? null; }, put: async (k, v) => m.set(k, v), delete: async k => m.delete(k), m }; };
// passwords
const h = await hashPassword("hunter22", undefined, 1000);
assert.ok(!h.includes("hunter22")); assert.ok(await verifyPassword("hunter22", h)); assert.ok(!await verifyPassword("hunter23", h));
assert.ok(safeEqual("abc", "abc") && !safeEqual("abc", "abd") && !safeEqual("a", "ab"));
// rate limit: 5 sign-ins per 15 min
const s = mem(); const r = []; for (let i = 0; i < 6; i++) r.push((await rateLimit(s, "sign-in", "1.2.3.4", 1e12)).ok);
assert.deepEqual(r, [true, true, true, true, true, false]);
assert.ok((await rateLimit(s, "sign-in", "5.6.7.8", 1e12)).ok, "other IPs unaffected");
assert.ok([...s.m.keys()].every(k => !k.includes("1.2.3.4")), "IP stored hashed");
// stripe signature
const { createHmac } = await import("node:crypto"); const t = 1700000000, body = '{"a":1}';
const v1 = createHmac("sha256", "whsec").update(`${t}.${body}`).digest("hex");
assert.ok(await verifyStripeSig(body, `t=${t},v1=${v1}`, "whsec", t * 1000));
assert.ok(!await verifyStripeSig(body + " ", `t=${t},v1=${v1}`, "whsec", t * 1000));
assert.ok(!await verifyStripeSig(body, `t=${t},v1=${v1}`, "whsec", (t + 1000) * 1000), "old replay rejected");
// sign-in: same answer for known/unknown email, no enumeration; only hashed link stored
const env = { DB: mem(), SITE_ORIGIN: "https://x.test", SESSION_PEPPER: "p".repeat(40), MAILER: { sent: [], send(e, l) { this.sent.push(l); } } };
await env.DB.put(`client:${await sha256("a@b.co")}`, JSON.stringify({ business: "Biz", plan: "plus" }));
const post = (p, b, ip = "9.9.9.9", h = {}) => w.fetch(new Request("https://x.test/api/" + p, { method: "POST", body: JSON.stringify(b), headers: { origin: "https://x.test", "cf-connecting-ip": ip, ...h } }), env);
const a1 = await (await post("sign-in", { email: "a@b.co" })).json(), a2 = await (await post("sign-in", { email: "nobody@b.co" })).json();
assert.deepEqual(a1, a2);
const tok = env.MAILER.sent[0].split("#t=")[1];
assert.ok(![...env.DB.m.keys()].some(k => k.includes(tok)), "raw token not stored");
const vr = await post("verify", { token: tok }); assert.equal(vr.status, 200);
const cookie = vr.headers.get("set-cookie"); assert.match(cookie, /HttpOnly; Secure; SameSite=Strict/);
assert.equal((await post("verify", { token: tok })).status, 400, "link single-use");
const me = await w.fetch(new Request("https://x.test/api/me", { headers: { cookie: cookie.split(";")[0] } }), env);
assert.deepEqual(await me.json(), { business: "Biz", plan: "plus", tickets: [], paid: false, status: null, paid_at: null });
assert.equal((await w.fetch(new Request("https://x.test/api/me"), env)).status, 401);
assert.equal((await post("sign-in", {}, "1.1.1.1", { origin: "https://evil.test" })).status, 403, "cross-site blocked");
// contact: honeypot, validation, size cap
assert.equal((await post("contact", { name: "A", phone: "12" }, "2.2.2.2")).status, 400);
assert.equal((await post("contact", { name: "A", phone: "(239) 555-0100", message: "hi" }, "2.2.2.2")).status, 200);
const before = env.DB.m.size; await post("contact", { name: "bot", phone: "2395550100", website: "x" }, "2.2.2.3");
assert.equal(env.DB.m.size - before, 1, "honeypot stores nothing (only the rate-limit counter)");
assert.equal((await post("contact", { message: "x".repeat(20000) }, "2.2.2.4", { "content-length": "20000" })).status, 413);
// contact rate limit: 6th in an hour blocked
let last; for (let i = 0; i < 6; i++) last = await post("contact", { name: "A", phone: "2395550100" }, "3.3.3.3");
assert.equal(last.status, 429);
// sign-out kills the session
await post("sign-out", {}, "4.4.4.4", { cookie: cookie.split(";")[0] });
assert.equal((await w.fetch(new Request("https://x.test/api/me", { headers: { cookie: cookie.split(";")[0] } }), env)).status, 401);
// missing pepper refuses to run
assert.equal((await w.fetch(new Request("https://x.test/api/me"), { ...env, SESSION_PEPPER: "" })).status, 500);

// ---------- checkout + offers (Stripe mocked; nothing leaves this machine) ----------
const calls = []; const realFetch = globalThis.fetch;
globalThis.fetch = async (u, init) => { calls.push({ u: String(u), init }); return new Response(JSON.stringify({ id: "cs_test_1", url: "https://checkout.stripe.com/c/pay/cs_test_1" }), { status: 200 }); };
const ADMIN = "a".repeat(40);
const env2 = { DB: mem(), SITE_ORIGIN: "https://x.test", SESSION_PEPPER: "p".repeat(40), ADMIN_TOKEN: ADMIN, STRIPE_SECRET_KEY: "sk_test_123", STRIPE_WEBHOOK_SECRET: "whsec_t" };
const post2 = (p, b, ip = "8.8.8.8", h = {}, e = env2) => w.fetch(new Request("https://x.test/api/" + p, { method: "POST", body: JSON.stringify(b), headers: { origin: "https://x.test", "cf-connecting-ip": ip, ...h } }), e);
// admin guard
assert.equal((await post2("offer", { lead_id: "L1", email: "c@d.co", plan: "pro" })).status, 401, "no admin token");
assert.equal((await post2("offer", { lead_id: "L1", email: "c@d.co", plan: "pro" }, "8.8.8.8", { authorization: "Bearer " + "b".repeat(40) })).status, 401, "wrong admin token");
assert.equal((await post2("offer", { lead_id: "L1", email: "c@d.co", plan: "pro" }, "8.8.8.8", { authorization: "Bearer " + ADMIN }, { ...env2, ADMIN_TOKEN: "" })).status, 401, "unset admin token refuses");
assert.equal((await post2("offer", { lead_id: "L1", email: "c@d.co", plan: "gold" }, "8.8.8.8", { authorization: "Bearer " + ADMIN })).status, 400, "bad plan");
const or = await post2("offer", { lead_id: "L1", email: "c@d.co", plan: "pro", founding: true }, "8.8.8.8", { authorization: "Bearer " + ADMIN });
assert.equal(or.status, 200); const { token: otok } = await or.json();
assert.ok(![...env2.DB.m.keys()].some(k => k.includes(otok)), "raw offer token not stored");
// price comes from the server table, never from the client
const cr = await post2("checkout", { token: otok, price: 1, amount: 1, unit_amount: 1, plan: "starter" }, "7.7.7.7");
assert.equal(cr.status, 200); const cj = await cr.json();
assert.equal(cj.url, "https://checkout.stripe.com/c/pay/cs_test_1"); assert.equal(cj.test, true, "test mode flagged");
assert.equal(calls.length, 1); assert.equal(calls[0].u, "https://api.stripe.com/v1/checkout/sessions");
assert.equal(calls[0].init.headers.authorization, "Bearer sk_test_123");
const f = new URLSearchParams(calls[0].init.body);
assert.equal(f.get("mode"), "subscription");
assert.equal(f.get("line_items[0][price_data][unit_amount]"), "6900"); assert.equal(f.get("line_items[0][price_data][recurring][interval]"), "month");
assert.equal(f.get("line_items[1][price_data][unit_amount]"), "40000"); assert.equal(f.get("line_items[1][price_data][recurring][interval]"), null);
assert.equal(f.get("customer_email"), "c@d.co"); assert.equal(f.get("metadata[lead_id]"), "L1"); assert.equal(f.get("client_reference_id"), "L1");
assert.equal(f.get("success_url"), "https://x.test/account.html?paid=1"); assert.equal(f.get("cancel_url"), "https://x.test/pay.html?t=" + otok);
assert.ok(+f.get("expires_at") <= Date.now() / 1000 + 86400 + 1, "session expires within 24h");
// live key: no test flag
calls.length = 0;
const lj = await (await post2("checkout", { token: otok }, "7.7.7.8", {}, { ...env2, STRIPE_SECRET_KEY: "sk_live_x" })).json();
assert.equal(lj.test, undefined);
// regular (non-founding) price
await env2.DB.put(`offer:${await sha256("s".repeat(40))}`, JSON.stringify({ lead_id: "L2", plan: "starter", founding: false, email: "e@f.co", expires: Date.now() + 864e5 }));
calls.length = 0; await post2("checkout", { token: "s".repeat(40) }, "7.7.7.9");
const f2 = new URLSearchParams(calls[0].init.body);
assert.equal(f2.get("line_items[1][price_data][unit_amount]"), "45000"); assert.equal(f2.get("line_items[0][price_data][unit_amount]"), "3500");
// expired / missing offer -> 404, Stripe not called
await env2.DB.put(`offer:${await sha256("e".repeat(40))}`, JSON.stringify({ lead_id: "L3", plan: "plus", founding: true, email: "g@h.co", expires: Date.now() - 1000 }));
calls.length = 0;
assert.equal((await post2("checkout", { token: "e".repeat(40) }, "6.6.6.1")).status, 404, "expired offer");
assert.equal((await post2("checkout", { token: "n".repeat(40) }, "6.6.6.1")).status, 404, "unknown offer");
assert.equal((await post2("checkout", {}, "6.6.6.1")).status, 404, "no token");
assert.equal(calls.length, 0, "Stripe never called for a bad offer");
// missing key -> 503
const m5 = await post2("checkout", { token: otok }, "6.6.6.2", {}, { ...env2, STRIPE_SECRET_KEY: "" });
assert.equal(m5.status, 503); assert.equal((await m5.json()).error, "Payments are not switched on yet.");
// cross-site checkout blocked
assert.equal((await post2("checkout", { token: otok }, "6.6.6.3", { origin: "https://evil.test" })).status, 403);
// rate limit: 11th checkout in 15 min blocked
let lc; for (let i = 0; i < 11; i++) lc = await post2("checkout", { token: "n".repeat(40) }, "5.5.5.5");
assert.equal(lc.status, 429);
// webhook: completed, payment failed, subscription deleted; bad signature still refused
const hook = async ev => { const b = JSON.stringify(ev), ts = Math.floor(Date.now() / 1000);
  const sig = createHmac("sha256", "whsec_t").update(`${ts}.${b}`).digest("hex");
  return w.fetch(new Request("https://x.test/api/stripe-webhook", { method: "POST", body: b, headers: { "stripe-signature": `t=${ts},v1=${sig}` } }), env2); };
const oh = f.get("metadata[offer]");
assert.equal((await hook({ id: "evt_1", livemode: false, type: "checkout.session.completed", data: { object: { id: "cs_1", object: "checkout.session", mode: "subscription", payment_status: "paid", currency: "usd", amount_total: 46900, client_reference_id: "L1", subscription: "sub_1", metadata: { lead_id: "L1", offer: oh } } } })).status, 200);
assert.ok(await env2.DB.get("paid:L1"), "paid recorded");
assert.equal((await env2.DB.get("status:L1", "json")).status, "active");
assert.equal(await env2.DB.get(`offer:${oh}`), null, "offer retired after payment");
assert.ok(await env2.DB.get(`paidoffer:${oh}`), "paid offer kept for verification");
await hook({ id: "evt_2", type: "invoice.payment_failed", data: { object: { subscription: "sub_1" } } });
assert.equal((await env2.DB.get("status:L1", "json")).status, "payment_failed");
await hook({ id: "evt_3", type: "customer.subscription.deleted", data: { object: { id: "sub_1", metadata: {} } } });
assert.equal((await env2.DB.get("status:L1", "json")).status, "canceled");
assert.equal((await w.fetch(new Request("https://x.test/api/stripe-webhook", { method: "POST", body: "{}", headers: { "stripe-signature": "t=1,v1=00" } }), env2)).status, 400);
globalThis.fetch = realFetch;
console.log("all security tests pass");
