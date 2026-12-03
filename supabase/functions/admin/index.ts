import { createClient } from "jsr:@supabase/supabase-js@2";
import { MAX_BODY, sigHeaders, sigValid } from "./sig.ts";

// Greenhouse Admin API. Every POST must be signed with the admin build key
// (see sig.ts). Two ways in after that:
//  - Owner mode (header x-gh-mode: owner): the owner's own admin app, no sign-in.
//    Acts as admin_owner_id(). Allowed only while admin_settings.owner_mode = 'on'.
//  - Signed-in: a user whose session passed the authenticator step (aal2), and
//    for key actions an account in admin_users.
// verify_jwt is off for this function because owner mode sends no user token;
// the signature check above is the gate.

const admin = createClient(Deno.env.get("SUPABASE_URL")!, Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!, {
  auth: { persistSession: false },
});

const REFUSED = { ok: false, message: "This copy of Greenhouse Admin can't connect. Install the official build." };
let adminKey: string | null = null;

function json(body: unknown, status = 200) {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", "Cache-Control": "no-store" },
  });
}

function claims(jwt: string): Record<string, unknown> {
  try {
    const p = jwt.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return JSON.parse(atob(p + "===".slice((p.length + 3) % 4)));
  } catch {
    return {};
  }
}

const clientIp = (req: Request) => (req.headers.get("cf-connecting-ip") ?? "").trim() || "unknown";
const ACTIONS = new Set(["create", "revoke", "restore", "delete", "extend", "note", "reset_device", "end_session"]);

async function refuse(ip: string, why: string) {
  await admin.rpc("signature_failed", { p_ip: ip, p_detail: "admin: " + why });
  return json(REFUSED, 403);
}

Deno.serve(async (req) => {
  try {
    const ip = clientIp(req);
    if (req.method !== "POST") return json({ ok: false, message: "Use POST." }, 405);
    const parts = sigHeaders(req);
    if (!parts) return await refuse(ip, "missing or stale signature");
    const { data: ipBanned } = await admin.rpc("ip_banned", { p_ip: ip });
    if (ipBanned) return json(REFUSED, 403);
    const raw = new Uint8Array(await req.arrayBuffer());
    if (raw.length > MAX_BODY) return await refuse(ip, "body too large");
    let body: { action?: string; args?: Record<string, unknown> };
    try { body = JSON.parse(new TextDecoder().decode(raw)); } catch { return await refuse(ip, "bad json"); }
    const action = typeof body.action === "string" ? body.action : "";
    if (!adminKey) {
      const { data } = await admin.rpc("signing_key", { p_name: "admin_hmac_key" });
      adminKey = typeof data === "string" ? data : null;
    }
    if (!(await sigValid(adminKey, parts, action, raw))) return await refuse(ip, "bad signature");
    const { data: fresh } = await admin.rpc("use_nonce", { p_nonce: parts.nonce });
    if (!fresh) return await refuse(ip, "replayed request");

    const args = body.args ?? {};
    let uid: string;
    let email: string | undefined;
    let aal: unknown;

    if (req.headers.get("x-gh-mode") === "owner") {
      const { data: on } = await admin.rpc("admin_owner_mode");
      if (!on) return json({ ok: false, code: "owner_off", message: "Owner mode is turned off on the server." }, 403);
      const { data: oid } = await admin.rpc("admin_owner_id");
      uid = String(oid);
      email = "Owner";
      aal = "aal2";
    } else {
      const jwt = (req.headers.get("Authorization") ?? "").replace(/^Bearer\s+/i, "");
      const { data: u, error: uErr } = await admin.auth.getUser(jwt);
      if (uErr || !u?.user) return json({ ok: false, code: "signed_out", message: "Sign in again." }, 401);
      uid = u.user.id;
      email = u.user.email;
      aal = claims(jwt).aal;
    }

    const { data: isAdmin } = await admin.rpc("admin_is", { p_uid: uid });

    if (action === "whoami") {
      return json({ ok: true, email, admin: !!isAdmin, aal });
    }
    if (aal !== "aal2") {
      return json({ ok: false, code: "need_mfa", message: "Enter the code from your authenticator app first." }, 403);
    }
    if (action === "claim") {
      const code = typeof args.code === "string" ? args.code.slice(0, 64) : "";
      const { data: ok, error } = await admin.rpc("admin_claim", { p_uid: uid, p_code: code });
      if (error) throw error;
      return json(ok ? { ok: true, message: "This account is now an admin." } : { ok: false, message: "That setup code is wrong, used or expired." });
    }
    if (!isAdmin) {
      await admin.from("security_events").insert({ user_id: uid, ip, kind: "admin_denied", detail: action.slice(0, 40) });
      return json({ ok: false, code: "not_admin", message: "This account is not an admin." }, 403);
    }
    if (action === "list") {
      const { data, error } = await admin.rpc("admin_list_keys");
      if (error) throw error;
      return json({ ok: true, keys: data });
    }
    if (action === "events") {
      const { data, error } = await admin.rpc("admin_events", { p_limit: Number(args.limit ?? 100) });
      if (error) throw error;
      return json({ ok: true, events: data });
    }
    if (action === "bans") {
      const { data, error } = await admin.rpc("admin_list_bans");
      if (error) throw error;
      return json({ ok: true, bans: data });
    }
    if (action === "unban") {
      const id = Number(args.id);
      if (!Number.isInteger(id) || id <= 0) return json({ ok: false, message: "Pick a ban to lift." }, 400);
      const { data, error } = await admin.rpc("admin_unban", { p_admin: uid, p_ban: id });
      if (error) throw error;
      return json(data);
    }
    if (ACTIONS.has(action)) {
      const { data, error } = await admin.rpc("admin_action", { p_admin: uid, p_action: action, p_args: args });
      if (error) throw error;
      return json(data);
    }
    return json({ ok: false, message: "Unknown action." }, 400);
  } catch (e) {
    console.error("admin error", e instanceof Error ? e.message : e);
    return json({ ok: false, message: "The server had a problem. Try again in a minute." }, 500);
  }
});
