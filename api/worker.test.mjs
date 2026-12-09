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
assert.deepEqual(await me.json(), { business: "Biz", plan: "plus", tickets: [] });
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
console.log("all security tests pass");
