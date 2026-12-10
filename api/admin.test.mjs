// Admin login, desk and audit log. Run: node api/admin.test.mjs (mail is mocked; nothing leaves this machine).
import assert from "node:assert/strict";
import w, { sha256, totpAt, store } from "./worker.js";
const mem = () => { const m = new Map(); return { m,
  get: async (k, t) => { const v = m.get(k); return v && t === "json" ? JSON.parse(v) : v ?? null; },
  put: async (k, v) => m.set(k, v), delete: async k => m.delete(k),
  list: async ({ prefix }) => ({ keys: [...m.keys()].filter(k => k.startsWith(prefix)).sort().map(name => ({ name })), list_complete: true }) }; };
const OWNER = "owner@studio.test", ADMIN = "z".repeat(40), ORIGIN = "https://x.test";
const mails = [];
const env = { DB: mem(), SITE_ORIGIN: ORIGIN, SESSION_PEPPER: "p".repeat(40), ADMIN_TOKEN: ADMIN, ADMIN_EMAIL: OWNER, MAILER: "https://mail.test/send", MAILER_KEY: "mk_secret_123456" };
const realFetch = globalThis.fetch;
globalThis.fetch = async (u, init) => { mails.push({ u: String(u), init, body: JSON.parse(init.body) }); return new Response("{}", { status: 200 }); };
let ipn = 0; const ip = () => `10.9.${(ipn >> 8) & 255}.${ipn++ & 255}`;
const call = (p, b = {}, h = {}, method = "POST") => w.fetch(new Request(`${ORIGIN}/api/${p}`, { method, body: method === "POST" ? JSON.stringify(b) : undefined, headers: { origin: ORIGIN, "cf-connecting-ip": ip(), ...h } }), env);
const results = []; const secrets = new Set(["mk_secret_123456", ADMIN]);
async function test(name, fn) { try { await fn(); results.push(["PASS", name]); } catch (e) { results.push(["FAIL", name + ": " + (e.stack || e.message)]); } }
const linkToken = () => /#set=([a-f0-9]{64})/.exec(mails.filter(m => m.body.text.includes("#set=")).at(-1).body.text)[1];
const alerts = () => mails.filter(m => m.body.subject.startsWith("Gulfside admin sign-in"));
const emailCode = () => /code is (\d{6})/.exec(mails.filter(m => m.body.subject.includes("sign-in code")).at(-1).body.text)[1];
// Full admin sign-in: password + authenticator, then the emailed code. Returns the gs_a cookie.
async function fullLogin(c) {
  const r = await call("admin/login", { email: OWNER, password: PW, code: c }); assert.equal(r.status, 200);
  const j = await r.json(); assert.equal(j.verify, true); assert.ok(!r.headers.get("set-cookie"), "no session before email code"); secrets.add(j.ticket);
  const code = emailCode(); secrets.add(code);
  const v = await call("admin/login-verify", { ticket: j.ticket, code }); assert.equal(v.status, 200); return v;
}
const code = async (secret, off = 0) => totpAt(secret, Math.floor(Date.now() / 30000) + off);
const PW = "correct horse battery staple";
let SECRET, cookie;

await test("forgot with wrong email: same answer, nothing sent", async () => {
  const a = await (await call("admin/forgot", { email: "someone@else.test" })).json();
  assert.equal(mails.length, 0);
  const b = await (await call("admin/forgot", { email: OWNER.toUpperCase() })).json();
  assert.deepEqual(a, b); assert.equal(mails.length, 2, "link + reset alert");
  assert.match(alerts()[0].body.text, /Password reset requested/);
  assert.equal(mails[0].u, "https://mail.test/send"); assert.equal(mails[0].body.to, OWNER);
  assert.equal(mails[0].init.headers.authorization, "Bearer mk_secret_123456");
  assert.match(mails[0].body.text, /https:\/\/x\.test\/admin\.html#set=[a-f0-9]{64}/);
});
await test("invite needs the admin bearer token", async () => {
  assert.equal((await call("admin/invite", {}, { origin: "" })).status, 401);
  const r = await call("admin/invite", {}, { origin: "", authorization: "Bearer " + ADMIN }); assert.equal(r.status, 200); assert.equal(mails.length, 3);
});
await test("set-password: weak rejected, token single use, raw token not stored", async () => {
  const t = linkToken(); secrets.add(t);
  assert.ok(![...env.DB.m.keys(), ...env.DB.m.values()].some(x => String(x).includes(t)), "raw token not stored");
  assert.equal((await call("admin/set-password", { token: t, password: "short" })).status, 400);
  const r = await call("admin/set-password", { token: t, password: PW }); assert.equal(r.status, 200);
  const j = await r.json(); SECRET = j.secret; secrets.add(SECRET);
  assert.match(SECRET, /^[A-Z2-7]{32}$/); assert.match(j.uri, /^otpauth:\/\/totp\/.*secret=/);
  assert.equal((await call("admin/set-password", { token: t, password: PW })).status, 400, "second use refused");
});
await test("set-password token expires (24h TTL stored, missing key refused)", async () => {
  const old = env.DB.put; let ttl; env.DB.put = async (k, v, o) => { if (k.startsWith("adminset:")) ttl = o?.expirationTtl; return old(k, v, o); };
  await call("admin/invite", {}, { origin: "", authorization: "Bearer " + ADMIN }); env.DB.put = old;
  assert.equal(ttl, 86400);
  const t = linkToken(); secrets.add(t); env.DB.m.delete(`adminset:${await sha256(t)}`); // what KV does after the TTL
  assert.equal((await call("admin/set-password", { token: t, password: PW })).status, 400);
});
await test("not active until TOTP confirmed", async () => {
  const c = await code(SECRET);
  assert.equal((await call("admin/login", { email: OWNER, password: PW, code: c })).status, 401);
  assert.equal((await call("admin/totp-confirm", { email: OWNER, password: PW, code: "000000" === c ? "111111" : "000000" })).status, 400);
  assert.equal((await call("admin/totp-confirm", { email: OWNER, password: PW, code: await code(SECRET, -1) })).status, 200);
});
await test("login needs password AND valid TOTP", async () => {
  assert.equal((await call("admin/login", { email: OWNER, password: PW })).status, 401, "no code");
  assert.equal((await call("admin/login", { email: OWNER, password: "wrong password!!", code: await code(SECRET) })).status, 401, "bad pw");
  assert.equal((await call("admin/login", { email: "x@y.test", password: PW, code: await code(SECRET) })).status, 401, "bad email");
  const r = await fullLogin(await code(SECRET)); cookie = r.headers.get("set-cookie");
  assert.match(cookie, /^gs_a=[a-f0-9]{64}; Path=\/api\/admin; HttpOnly; Secure; SameSite=Strict; Max-Age=43200$/);
  secrets.add(cookie.split(";")[0].slice(5)); cookie = cookie.split(";")[0];
});
await test("RFC 6238 test vectors (SHA1, 6 digits)", async () => {
  const { base32 } = await import("./worker.js"); const sec = base32(new TextEncoder().encode("12345678901234567890"));
  assert.equal(sec, "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ");
  for (const [t, want] of [[59, "287082"], [1111111109, "081804"], [1111111111, "050471"], [1234567890, "005924"], [2000000000, "279037"]]) assert.equal(await totpAt(sec, Math.floor(t / 30)), want, String(t));
});
await test("QR encoder: otpauth URI gives a valid-shaped symbol (decoded with jsQR during build)", async () => {
  await import("../showcase/qr.js");
  const m = globalThis.GSQR.encode("otpauth://totp/Gulfside%20Studio:admin?secret=GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ&issuer=Gulfside%20Studio&algorithm=SHA1&digits=6&period=30");
  assert.equal(m.length, 49); // version 8
  const finder = (x, y) => [0, 6].every(d => m[y][x + d] && m[y + d][x]) && m[y + 3][x + 3] && !m[y + 1][x + 1];
  assert.ok(finder(0, 0) && finder(42, 0) && finder(0, 42), "three finder patterns");
  for (let i = 8; i < 41; i++) assert.equal(m[6][i], i % 2 === 0, "timing row");
  try { const { default: jsQR } = await import("jsqr"); /* optional: full decode when jsqr is installed */
    const n = m.length, sc = 4, q = 4, W = (n + 2 * q) * sc, px = new Uint8ClampedArray(W * W * 4).fill(255);
    for (let y = 0; y < n; y++) for (let x = 0; x < n; x++) if (m[y][x]) for (let a = 0; a < sc; a++) for (let b = 0; b < sc; b++) { const i = (((y + q) * sc + a) * W + (x + q) * sc + b) * 4; px[i] = px[i + 1] = px[i + 2] = 0; }
    assert.match(jsQR(px, W, W).data, /^otpauth:/); } catch (e) { if (e.code !== "ERR_MODULE_NOT_FOUND") throw e; }
});
await test("email code: wrong code alerts, 5 tries max, single use", async () => {
  const before = alerts().length;
  const r = await call("admin/login", { email: OWNER, password: PW, code: await code(SECRET, 1) }); const { ticket } = await r.json(); secrets.add(ticket);
  const good = emailCode(); secrets.add(good); const bad = good === "000000" ? "111111" : "000000";
  for (let i = 0; i < 5; i++) assert.equal((await call("admin/login-verify", { ticket, code: bad })).status, 400);
  assert.equal((await call("admin/login-verify", { ticket, code: good })).status, 400, "cancelled after 5 tries");
  assert.ok(alerts().slice(before).some(m => /wrong email code/.test(m.body.text)));
});
await test("alerts for every attempt type, with time, place, device and reset link", async () => {
  const txt = alerts().map(m => m.body.text).join("\n---\n");
  for (const re of [/Success: signed in/, /wrong email or password/, /wrong authenticator code/, /wrong email code/, /Password reset requested/]) assert.match(txt, re);
  const one = alerts()[0].body.text; assert.match(one, /UTC/); assert.match(one, /New York time/); assert.match(one, /IP ref [a-f0-9]{8}/); assert.match(one, /admin\.html#forgot/);
  assert.ok(!txt.includes("10.9."), "raw IP not in alert");
});
await test("failure alerts throttled to 1/min per IP; logged", async () => {
  const before = alerts().length, h = { "cf-connecting-ip": "66.6.6.6", "user-agent": "Mozilla/5.0 (iPhone) Safari/605" };
  for (let i = 0; i < 3; i++) await call("admin/login", { email: OWNER, password: "bad bad bad bad", code: "123456" }, h);
  assert.equal(alerts().length - before, 1);
  assert.match(alerts().at(-1).body.text, /Safari on iOS/);
});
await test("reused TOTP code rejected", async () => {
  const r = await call("admin/login", { email: OWNER, password: PW, code: await code(SECRET, 1) }); assert.equal(r.status, 401, "step +1 already used above");
});
await test("admin routes: 401 without session, 403 bad origin, client session refused", async () => {
  for (const p of ["tickets", "ticket", "reply", "close", "reopen", "note", "clients", "payments", "log", "log.csv", "me"])
    assert.equal((await call("admin/" + p, { id: "X" })).status, 401, p);
  assert.equal((await call("admin/tickets", {}, { cookie, origin: "https://evil.test" })).status, 403);
  assert.equal((await call("admin/tickets", {}, { cookie, origin: "" })).status, 403);
  assert.equal((await call("admin/tickets", {}, { cookie: cookie.replace("gs_a", "gs_s") })).status, 401, "client cookie name refused");
  assert.equal((await call("admin/tickets", {}, { cookie })).status, 200);
});
await test("client ticket reaches the admin inbox; reply, note, close, reopen", async () => {
  const email = "pat@baysidelawn.test";
  await env.DB.put(`client:${await sha256(email)}`, JSON.stringify({ business: "Bayside Lawn Co.", plan: "pro", lead_id: "L9", email }));
  const s = "c".repeat(64); secrets.add(s);
  await env.DB.put(`sess:${await sha256(s + env.SESSION_PEPPER)}`, JSON.stringify({ email, exp: Date.now() + 1e6 }));
  assert.equal((await call("tickets", { subject: "x" })).status, 401, "needs client session");
  const r = await call("tickets", { subject: "Something's broken: Booking form", text: "Form shows an error", answers: [["What happens?", "Error"]] }, { cookie: "gs_s=" + s });
  assert.equal(r.status, 200); const { ticket } = await r.json();
  assert.equal((await call("admin/tickets", {}, { cookie: "gs_s=" + s })).status, 401, "client session cannot reach admin");
  const l = await (await call("admin/tickets", { filter: "open" }, { cookie })).json();
  const t = l.tickets.find(x => x.id === ticket.id); assert.ok(t); assert.equal(t.business, "Bayside Lawn Co."); assert.equal(t.email, "p***@baysidelawn.test");
  mails.length = 0;
  const rp = await (await call("admin/reply", { id: ticket.id, text: "Fixed it.", email: true }, { cookie })).json();
  assert.equal(rp.emailed, true); assert.equal(mails[0].body.to, email);
  await call("admin/note", { id: ticket.id, text: "Was a plugin." }, { cookie });
  await call("admin/close", { id: ticket.id }, { cookie });
  const me = await (await w.fetch(new Request(ORIGIN + "/api/me", { headers: { cookie: "gs_s=" + s } }), env)).json();
  assert.equal(me.tickets[0].status, "Closed"); assert.equal(me.tickets[0].replies.length, 1, "internal note not shown to client");
  assert.equal((await (await call("admin/tickets", { filter: "closed" }, { cookie })).json()).tickets.length, 1);
  await call("admin/reopen", { id: ticket.id }, { cookie });
  const full = await (await call("admin/ticket", { id: ticket.id }, { cookie })).json();
  assert.equal(full.ticket.status, "Open"); assert.equal(full.ticket.thread.length, 3);
});
await test("clients and payments lists", async () => {
  await env.DB.put("paid:L9", JSON.stringify({ at: Date.now(), amount: 46900, currency: "usd" }));
  await env.DB.put("reject:evt_bad", JSON.stringify({ reason: "amount", type: "checkout.session.completed", at: Date.now() }));
  const c = await (await call("admin/clients", {}, { cookie })).json(); assert.equal(c.clients[0].paid, true); assert.equal(c.clients[0].email, "p***@baysidelawn.test");
  const p = await (await call("admin/payments", {}, { cookie })).json(); assert.ok(p.payments.some(x => x.kind === "rejected" && x.reason === "amount"));
});
await test("log search and CSV export", async () => {
  const j = await (await call("admin/log", { type: "admin.signin" }, { cookie })).json();
  assert.ok(j.entries.some(e => e.result === "ok") && j.entries.some(e => e.result === "fail"));
  assert.ok((await (await call("admin/log", { q: "ticket.create" }, { cookie })).json()).entries.length >= 1);
  const csv = await (await call("admin/log.csv", {}, { cookie })).text(); assert.match(csv, /^at,actor,type,result,detail\r\n/);
  const types = new Set((await (await call("admin/log", {}, { cookie })).json()).entries.map(e => e.type));
  for (const t of ["admin.setlink.sent", "admin.password.set", "admin.totp.enroll", "admin.signin", "session.create", "ticket.create", "admin.ticket.reply", "admin.ticket.close", "origin.reject", "admin.forgot"]) assert.ok(types.has(t), t);
});
await test("profiles: bio as text, safe links, logo checks, search needs admin", async () => {
  const id = await sha256("pat@baysidelawn.test");
  const xss = '<img src=x onerror=alert(1)><script>alert(2)</script>';
  let r = await call("admin/customer-update", { id, site: "javascript:alert(1)" }, { cookie }); assert.equal(r.status, 400, "javascript: link refused");
  assert.equal((await call("admin/customer-update", { id, demo: "data:text/html,hi" }, { cookie })).status, 400);
  r = await call("admin/customer-update", { id, bio: xss, owner: "Pat", city: "Fort Myers", site: "https://baysidelawn.test/" }, { cookie });
  const p = (await r.json()).customer; assert.equal(p.bio, xss, "bio stored verbatim as text (rendered with textContent)"); assert.equal(p.site, "https://baysidelawn.test/");
  assert.equal((await call("admin/customer-update", { id, bio: "x".repeat(5000) }, { cookie }).then(x => x.json())).customer.bio.length, 600);
  const b64 = s => Buffer.from(s).toString("base64");
  assert.equal((await call("admin/logo-upload", { id, data: b64('<svg xmlns="http://www.w3.org/2000/svg" onload="alert(1)"/>') }, { cookie })).status, 400, "svg refused");
  assert.equal((await call("admin/logo-upload", { id, data: "data:image/png;base64," + b64("<html><script>alert(1)</script></html>") }, { cookie })).status, 400, "html named png refused");
  const png = Buffer.concat([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]), Buffer.alloc(64)]);
  const big = Buffer.concat([png, Buffer.alloc(310 * 1024)]).toString("base64");
  assert.equal((await call("admin/logo-upload", { id, data: big }, { cookie, "content-length": String(big.length + 100) })).status, 400, "oversized refused");
  assert.equal((await call("admin/logo-upload", { id, data: png.toString("base64") }, { cookie })).status, 200);
  const lg = await call("admin/logo/" + id, undefined, { cookie }, "GET");
  assert.equal(lg.status, 200); assert.equal(lg.headers.get("content-type"), "image/png"); assert.equal(lg.headers.get("x-content-type-options"), "nosniff"); assert.equal(lg.headers.get("content-disposition"), "inline");
  assert.equal((await call("admin/logo/" + id, undefined, {}, "GET")).status, 401, "logo needs session");
  assert.equal((await call("admin/search?q=fort", undefined, {}, "GET")).status, 401, "search needs admin");
  assert.equal((await call("admin/search?q=fort", undefined, { cookie: "gs_s=" + "c".repeat(64) }, "GET")).status, 401, "client session refused");
  const sr = await (await call("admin/search?q=fort myers", undefined, { cookie }, "GET")).json(); assert.equal(sr.customers.length, 1);
  const st2 = await (await call("admin/search?q=booking form", undefined, { cookie }, "GET")).json(); assert.equal(st2.tickets.length, 1); assert.equal(st2.tickets[0].customer, id);
  const types = new Set((await (await call("admin/log", {}, { cookie })).json()).entries.map(e => e.type));
  assert.ok(types.has("admin.customer.edit") && types.has("admin.logo.upload"));
});
await test("rate limit 5/15min per IP on admin login, logged", async () => {
  const h = { "cf-connecting-ip": "77.7.7.7" }; let last;
  for (let i = 0; i < 6; i++) last = await call("admin/login", { email: OWNER, password: "nope nope nope", code: "123456" }, h);
  assert.equal(last.status, 429);
  const j = await (await call("admin/log", { type: "rate_limit" }, { cookie })).json(); assert.ok(j.entries.length >= 1);
});
await test("lockout after 10 failed tries in an hour (even with right details)", async () => {
  for (let i = 0; i < 10; i++) await call("admin/login", { email: OWNER, password: "nope nope nope", code: "123456" });
  const before = alerts().length;
  const r = await call("admin/login", { email: OWNER, password: PW, code: await code(SECRET, 1) });
  assert.equal(r.status, 429); assert.match(alerts().at(-1).body.text, /locked/); assert.ok(alerts().length > before);
});
await test("log holds no secrets, passwords, codes or full emails", async () => {
  const logs = [...env.DB.m.entries()].filter(([k]) => k.startsWith("log:")).map(([k, v]) => k + v).join("\n");
  assert.ok(logs.length > 0);
  for (const s of [...secrets, PW, "nope nope nope", "wrong password!!", OWNER, "pat@baysidelawn.test"]) assert.ok(!logs.includes(s), "leaked: " + s.slice(0, 6));
  assert.ok(!/"code"|"password"|"token"/.test(logs));
});
await test("no route can delete or edit log entries", async () => {
  const before = [...env.DB.m.entries()].filter(([k]) => k.startsWith("log:"));
  for (const p of ["admin/log/delete", "admin/log-delete", "admin/delete", "admin/log.edit", "log", "admin/log"]) {
    await call(p, { key: before[0][0], id: before[0][0], delete: true }, { cookie });
    await call(p, {}, { cookie }, "DELETE");
  }
  for (const [k, v] of before) assert.equal(env.DB.m.get(k), v, "entry unchanged");
  assert.throws(() => store(env).del(before[0][0]), /append-only/);
});
await test("logout ends the admin session", async () => {
  assert.equal((await call("admin/logout", {}, { cookie })).status, 200);
  assert.equal((await call("admin/tickets", {}, { cookie })).status, 401);
});
globalThis.fetch = realFetch;
for (const [s, n] of results) console.log(s, n);
const failed = results.filter(r => r[0] === "FAIL").length;
console.log(`${results.length - failed}/${results.length} passed`);
if (failed) process.exit(1);
