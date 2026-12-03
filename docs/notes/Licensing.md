---
title: Greenhouse licensing (Supabase)
tags: [greenhouse, supabase, licensing, security]
---

# Greenhouse licensing server

Related: [[Greenhouse]]

## Project
- Supabase project **Greenhouse**, id `glynhonmifzclobexwis`, region us-west-1.
- URL: `https://glynhonmifzclobexwis.supabase.co`
- Publishable key (safe to ship in the app): `sb_publishable_ZNcaaCyAPtuVUJWUl5T-6w_c8L4Sz8M`
- The service-role key and the ticket seed are **never** in the app or the repo.

## Layers (in order)
1. Account: email + password through Supabase Auth.
2. Key: `GH-XXXX-XXXX-XXXX-XXXX`, tier day / month / lifetime. Redeemed once with `rpc/redeem_key` (5 bad tries per hour locks it).
3. Device: first PC is linked on first login (HWID + IP).
   - Both match: allowed.
   - Only the IP changed: `status: "vpn"`, "Turn off any VPN or proxy and try again. If your home internet changed, confirm by email."
   - HWID changed: `status: "new_device"`, the app offers "Send confirmation email" (edge function `send-approval`), the email has a **Confirm this PC** button (`approve-device?token=`, valid 30 min, 5 per hour).
4. Session: one live session per account. A new login replaces it, so the old one stops at its next heartbeat. The app keeps the session only in memory: closing the app ends it.
5. Signed ticket: every login/heartbeat returns an Ed25519-signed ticket that the app verifies offline.

## Edge function `access` (verify_jwt on)
`POST /functions/v1/access` with `Authorization: Bearer <user access token>`, JSON body:

| action | body | result |
|---|---|---|
| `login` | `{hwid, nonce}` | `{status:"ok", session, ticket, license}` or a refusal `{status, message}` |
| `heartbeat` (every 15 min) | `{hwid, session, nonce}` | same; `session_ended` when replaced |
| `logout` (on close) | `{session}` | `{status:"signed_out"}` |

`GET` returns the public key. Statuses: `ok`, `no_license`, `vpn`, `new_device`, `bad_device`, `slow_down`, `session_ended`, `signed_out`, `error`.

### Ticket format
`base64url(json) + "." + base64url(signature)`; the signature is Ed25519 over the JSON bytes.
Payload: `sub` (user id), `sid` (session), `hwid`, `ip`, `tier`, `lic_exp`, `nonce` (echo of the app's random nonce), `iat`, `exp` (+20 min).

**Public key to embed in the app** (raw 32 bytes, base64url):
`CnmywiZivNZZ1V2CDvF3z6MfIQbKxU1h3-xUISOcjlM`

The app must check: signature valid, `exp` in the future, `nonce` matches the one it just sent, `hwid` equals its own, `sid` equals its session.

## Database (all tables RLS on, no policies: the app cannot read them directly)
- `license_keys`, `devices`, `device_approvals`, `app_sessions`, `security_events` (audit log).
- service_role only: `new_license_key`, `check_access_for`, `start_session`, `touch_session`, `end_session`, `create_device_approval`, `ticket_seed`.
- Signed-in users: `redeem_key`, `my_license` (intended; the advisor warns about them by design).
- Making a key: `select public.new_license_key('month', 'note');` in the SQL editor.

## Admin backend (for the Greenhouse Admin desktop app)
- Edge function `admin` (verify_jwt on). Every call needs a signed-in session that passed the authenticator-app step (`aal2` claim). Key actions also need the account in `admin_users`.
- Actions: `whoami`, `claim {code}`, `list`, `events {limit}`, `create {tier,count<=100,note}`, `revoke`, `restore`, `delete`, `extend {days}`, `note`, `reset_device`, `end_session` (all take `{key}`).
- Becoming admin: `select public.admin_new_setup_code();` in the SQL editor gives a one-time code (24 h, stored only as a SHA-256 hash). Sign in to Greenhouse Admin, set up the authenticator app, enter the code. Five wrong codes per hour lock the claim.
- Every admin action and every refused attempt (`admin_denied`) is written to `security_events`.
- Refused in testing (2026-12-03): the admin function with no signed-in user (`signed_out`), and `rpc/admin_action` and `rpc/new_license_key` called directly with the public key (`permission denied`).

## Silent bans for key guessing
- Keys have 64 random bits (16 hex characters), so guessing one is not realistic, and guessers are banned long before.
- `redeem_key`: 10 wrong keys in 24 h from one account **or** one IP creates a row in `bans`. The answer never changes: it is always "That key does not exist. Check for typos." The old visible "too many wrong keys" lock is gone.
- While banned (account, or the same IP within 24 h), **every** key "does not exist", real ones included, and the real key is **not** used up. New accounts from that IP are banned too.
- The ban shows only at the next **login** (`ban_check_login`, called by `access` on login, never on heartbeat). The open app keeps running until it is restarted, then gets `status: "banned"` with "This account has been banned for trying to guess licence keys. If you think this is a mistake, contact support." Login also bans the PC (HWID), so a new account on the same PC is banned at its first login.
- Admin: `bans` lists open bans, `unban {id}` lifts that ban plus every open ban on the same account or PC, and clears that account's wrong-key count.
- Tested 2026-12-03 in rolled-back transactions on the live database: the 9th and 10th misses and a real key while banned all got the normal "does not exist" answer, the real key stayed unused, and login returned `banned`. A normal buyer with one typo redeemed fine and was not banned.
- Edge case: people sharing one IP (same house or café) share the wrong-key count.

## Anti-bypass hardening (2026-12-03)
- **IP cannot be faked.** Only `cf-connecting-ip` is trusted (Cloudflare sets it and rejects a client-sent one with error 1000). `X-Forwarded-For` is ignored in the edge functions. Tested: a faked XFF was ignored by both PostgREST (`request_ip`) and `access` (`GET` shows `your_ip`).
- **Confirm-PC link is scanner-safe.** `approve_device(token, ip)` only counts a click from the **same IP** as the PC that asked. Mail scanners (Outlook/Gmail prefetch) and anyone else clicking elsewhere change nothing and do not use the link up (5 such clicks kill it; each is logged as `approval_wrong_network`). Supabase serves function responses as `text/plain`, so the result page is plain text. Tested: scanner IP refused, same IP approved, reuse refused.
- **Detection kit on the server.** `app_kit` (version 1) holds the three bag pictures (base64 PNG) and the grid settings. `access` sends it only with a successful login (`kit`, and `kit_v` inside the signed ticket). The app keeps it in memory only, so a copy that skips the login cannot find bags. New kit = insert version 2.
- **Recovery.** Password reset and email change go through Supabase Auth email. Even with a new password, a new PC still needs the confirm link on the same network. Owner should turn on in Auth settings: Secure email change, Secure password change, minimum password length 10.
- **Honest limit:** no app on a user's PC is uncrackable. What cannot be bypassed is everything on the server: keys, bans, sessions, device links, the kit and configs.

## Online configs (synced across PCs)
- Table `user_configs (user_id, name, data jsonb, updated_at)`; at most 30 per account and 4 MB each.
- Through `access` only, with a live session on the linked PC (`session_ok`: session id, HWID and IP match, seen in the last 20 min):
  - `configs_get {session, hwid}` returns `{configs:[{name,data,updated_at}]}`.
  - `config_put {session, hwid, name, data, base}`: `base` is the `updated_at` the app loaded. If the server copy is newer, the reply is `{ok:false, conflict:true}` and nothing is overwritten.
  - `config_delete {session, hwid, name}`.
- Login also returns `configs`. The app writes them to its local configs folder as files, so they work offline and can be backed up.
- Tested in rolled-back transactions: the wrong PC was refused, put/get/delete worked, and a stale save from another PC was stopped as a conflict.

## Config deletions sync (tombstones)
- `config_delete` keeps the row with `data = null` and `deleted_at`. `configs_get` returns live configs plus `{name, deleted:true, updated_at}` for deletions in the last 90 days, so other PCs remove their copy instead of re-uploading it. Saving the same name again brings it back.
- Tested 2026-12-03 in a rolled-back transaction: a delete shows as a deletion, and saving it again re-creates it.

## Signed requests and database lockdown (2026-12-03)
- **Database API closed.** Every table, sequence and function in `public` is revoked from `anon` and `authenticated`, including default privileges for new ones. Only `service_role` (the edge functions) can call in. Tested: `rpc/redeem_key` and `select` on `license_keys` with the public key both return `permission denied`.
- **Every POST is signed.** Headers `x-gh-ts` (unix s, within ±120 s), `x-gh-nonce` (32 hex, single use, kept 10 min in `request_nonces`), `x-gh-sig` = hex HMAC-SHA256(key, `ts\nnonce\naction\nhex(sha256(body))`).
  - `access` login/redeem and `send-approval` (action `send_approval`): Vault secret `app_hmac_key`, baked into official builds from GitHub secret `GREENHOUSE_APP_KEY` (env `GH_APP_KEY`, XOR-masked in the exe).
  - `access` heartbeat/logout/configs: the per-session secret returned once at login (`session_secret`), memory only.
  - `admin`: Vault secret `admin_hmac_key`, GitHub secret `GREENHOUSE_ADMIN_KEY` (env `GH_ADMIN_KEY`).
- For app actions the signature is checked **before** sign-in, key lookup or anything else. Unsigned, forged, stale or replayed requests get the same 403 "This copy of Greenhouse can't connect…". Each is logged as `bad_signature`; 20 in 10 min from one IP bans that IP for 24 h (silently: the same answer keeps coming).
- Redeem moved to `access` `{action:"redeem", key, hwid}` (`redeem_key_for`). The old `rpc/redeem_key` is unreachable.
- Tested: unsigned redeem, a forged signature and a stale timestamp were all refused, and the direct database calls were denied.
- Honest limit: the build key ships inside the app, so a skilled cracker could dig it out. That only gets them as far as the normal checks: account, key, PC link, session secret, bans.

## Still to set up by the owner
- Edge Functions → Secrets: `RESEND_API_KEY`, optional `EMAIL_FROM`.
- Auth → SMTP: Resend SMTP so sign-up emails are not rate-limited.

## Verified (2026-12-03)
- Migration `sessions_and_server_side_checks` applied; `check_access_for` ran against the real tables.
- `GET /access` returns the key; `POST` without a signed-in user returns `signed_out`.
- Not yet tested: a full login with a real account (needs the app side).

## Admin launcher (2026-12-03)
- `tools/admin_launcher.py`: starts `%LOCALAPPDATA%\Programs\Greenhouse Admin\greenhouse-admin.exe`; `--install` adds it to HKCU Run (value "Greenhouse Admin"), `--uninstall` removes it.
- The licence server runs on Supabase, so it works when the owner's PC is off.
