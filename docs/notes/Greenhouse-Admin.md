---
title: Greenhouse Admin (desktop app)
tags: [greenhouse, admin, supabase, licensing, security, desktop]
---

# Greenhouse Admin

Related: [[Licensing]] · [[ReMouse-Harvest]]

Owner-only desktop app to create, delete and control licence keys, and to lift
bans. Source: `admin/` (its own Cargo package, not a workspace member of the
main app). User guide: `admin/README.md`.

## Architecture
- **Threads.** The UI thread draws and never blocks. One worker thread
  (`admin/src/worker.rs`) does all network work and owns the sign-in tokens.
  The UI sends `Job`s and receives `Event`s over channels and calls
  `request_repaint` after each one. Tokens never leave the worker.
- **Modules.** `app.rs` (state, event loop, frame layout, dialogs), `screens.rs`
  (sign-in, set-up, code, claim, Keys, Create, Activity, Bans, Settings), `ui.rs`
  (palette and hand-painted widgets), `api.rs` (HTTP and pure parsing),
  `session.rs` (token refresh timing, idle lock), `keys.rs` (status, masking,
  filters), `settings.rs` (paths, atomic settings file), `logging.rs` (rotating
  log, in-app ring), `instance.rs` (single instance), `updater.rs`, `qr.rs`,
  `platform.rs`.
- **Repaint.** Only on events and input. A 1 s fallback runs while signed in
  (idle lock and key refresh). Measured idle CPU on the sign-in screen: 0 ticks in
  10 s. RSS about 110 MB (release, Linux, glow renderer).

## Backend
Base `https://glynhonmifzclobexwis.supabase.co`, publishable key sent as `apikey`
(safe to embed).

- Auth: `POST /auth/v1/token?grant_type=password`, `...grant_type=refresh_token`,
  `GET /auth/v1/user` (factors), `POST /auth/v1/factors` (enrol TOTP),
  `POST /auth/v1/factors/{id}/challenge`, `POST /auth/v1/factors/{id}/verify`
  (returns aal2 tokens), `POST /auth/v1/logout`.
- Admin: `POST /functions/v1/admin`, body `{action, args}`, Bearer aal2 token.
  Actions: `whoami`, `claim`, `list`, `events`, `create`, `revoke`, `restore`,
  `delete`, `extend`, `note`, `reset_device`, `end_session`, and for bans
  `bans` (open bans, newest first) and `unban` (args `{id}`; lifts that ban plus
  any other open ban on the same account or PC).
- Errors: `{ok:false, code?, message}`. Codes handled: `signed_out`, `need_mfa`,
  `not_admin`. The message is shown as-is.

## Decisions
- **Tokens in memory only.** Wiped on drop, on sign-out, on lock and on close
  (the app calls the server logout on close, waiting up to 3 s). Memory is freed,
  not scrubbed.
- **Idle lock.** 15 minutes without input while signed in: sign out, clear the
  views, show a note on the sign-in screen.
- **Refresh.** The worker refreshes the access token when 120 s or less remain,
  checked on each job and every 30 s while idle.
- **Keys.** Full key shown in the list (the owner needs it); masked as
  `GH-XXXX-...-ABCD` in dialogs and in the log. Never logged in full.
- **Bans UI.** Open bans only. Lift ban needs confirmation. The explainer line
  on the tab says bans are silent until the app restarts.
- **Settings file.** Atomic write (temp file, then rename). Holds the last email,
  update and log switches, and the macOS shortcut flag. Nothing secret.
- **Log.** 1 MB per file, five files (live plus four). Info and above.
- **Icon.** `admin/assets/icon-admin.png` and `.ico`: the main icon with an amber
  padlock badge.
- **Releases.** Tag `admin-vX.Y.Z` on main, `admin-vX.Y.Z-<branch>` elsewhere;
  asset names `greenhouse-admin-setup.exe`, `greenhouse-admin.dmg`,
  `greenhouse-admin-linux.tar.gz`. Not marked as latest.
- **macOS shortcut.** The app creates `~/Desktop/Greenhouse Admin.app` (a
  symlink) on first run, only when it runs from `/Applications` or
  `~/Applications`.

## Design tokens
Palette from `src/ui.rs` of the main app, with amber as the admin accent:
BG `#11130F`, PANEL `#191C16`, RAISED `#21251D`, EDGE `#2C3227`, TEXT `#ECEFE6`,
MUTED `#8F9886`, leaf `#7BD389` (active), AMBER `#E8A93B` (accent),
AMBER_HOVER `#F0B651`, AMBER_PRESSED `#C98B2C`, RED `#E5604D` (expired, errors),
INPUT `#0D0F0B`. Monospace for keys and numbers. No purple, no gradients, no
emoji.

## Verified (2026-12-03)
- `cargo test` in `admin/`: 38 unit tests pass (tag rule, key masking, status
  from expiry and flags, filters, settings with missing and unknown fields,
  atomic write, token refresh timing, idle lock, log rotation, QR rendering,
  API parsing including bans).
- `cargo build --release` on Linux: builds, no warnings.
- `cargo check --target x86_64-pc-windows-gnu`: passes.
- Xvfb run on Linux: loading screen and sign-in screen rendered
  (`docs/design/admin-loading.png`, `docs/design/admin-signin.png`); a second
  launch exits and asks the first copy to come to the front.
- Linux installer and uninstaller tested in a scratch HOME.

## Not verified
- `x86_64-apple-darwin` check: the `ring` C build fails on this host (no macOS SDK).
- Signed-in screens: Keys and Bans were drawn from fake data in a scratch copy of
  the source (never the real app, never the live server): `docs/design/admin-main-keys-preview.png`
  and `docs/design/admin-main-bans-preview.png`. Create, Activity and Settings were
  compiled but not looked at. No sign-in was attempted against the live server.
- Windows installer and macOS disk image not built here (CI does this).
- Update check failed in the sandbox with a TLS error (the proxy CA is not in the
  bundled roots). The app handles the failure and continues.
