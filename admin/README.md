# Greenhouse Admin

A desktop app for the owner of the Greenhouse macro. It creates, deletes and
controls licence keys, and bans people who guess keys. It talks only to the
Greenhouse backend (Supabase). It is a separate program from the main
ReMouse Harvest app and uses an amber accent and a padlock badge on the icon so
the two are not confused.

## Install

| OS      | Download                       | How to install |
|---------|--------------------------------|----------------|
| Windows | `greenhouse-admin-setup.exe`   | Run it. Per-user install to `%LOCALAPPDATA%\Programs\Greenhouse Admin`, no admin rights. Adds a Start Menu entry and a desktop icon. |
| macOS   | `greenhouse-admin.dmg`         | Open it and drag Greenhouse Admin to Applications. On first run the app adds a desktop shortcut. The app is not notarized: right-click, Open the first time. |
| Linux   | `greenhouse-admin-linux.tar.gz`| Extract it and run `./install.sh`. Adds a menu entry and a desktop icon, and writes `uninstall.sh` to `~/.local/share/greenhouse-admin`. |

Downloads come from the GitHub release tagged `admin-vX.Y.Z` (main) or
`admin-vX.Y.Z-<branch>` (other branches).

## First-time setup

1. Open Greenhouse Admin and sign in with the owner email and password.
2. If the account has no authenticator yet, the app shows a QR code. Scan it
   with an authenticator app (Google Authenticator, Microsoft Authenticator,
   1Password and similar), or type the key shown below it. Then enter the
   6-digit code the app shows.
3. Otherwise the app asks for the 6-digit code from the authenticator.
4. If the account is not an admin yet, enter the one-time setup code the owner
   was given. You only need it once.

## Using it

- **Keys**: every key with its status (Unused, Active, Expires in Xd, Expired,
  Turned off), account, linked PC and IP, online state and note. Search and
  filter by status. Per key: Copy, Turn off or Turn on, Add days, Edit note,
  Reset PC link, Kick (end the live session), Delete. Turn off, Reset PC link
  and Delete ask for confirmation. The list refreshes every 30 seconds while
  this tab is open.
- **Create keys**: choose a kind (1 day, 1 month, lifetime), how many (1 to 100)
  and an optional note. The new keys are shown with Copy and Copy all.
- **Activity**: the newest events first, with a Refresh button.
- **Bans**: open bans, newest first, with the account (or "unknown account"),
  reason, IP, "PC banned" when the PC is banned, and when. Lift ban asks for
  confirmation and also lifts any other open ban on the same account or PC.
  People who guess keys are banned silently: their app keeps working until they
  restart it, then it shows the ban.
- **Settings**: version, branch, check for updates now, install an available
  update, open the log folder, lock now, and whether to check for updates when
  the app starts.

Security: the password and the tokens are kept in memory only and are never
written to disk or to the log. Every admin request is signed with the build's
key (HMAC-SHA256 over timestamp, nonce, action and the body), so a copy without
the key cannot act on the server. The app signs out after 15 minutes without input,
and signs out when closed. Keys are masked in the log.

## Where things live

| What     | Windows                              | macOS                                          | Linux                           |
|----------|--------------------------------------|------------------------------------------------|---------------------------------|
| Data and settings | `%LOCALAPPDATA%\Greenhouse Admin` | `~/Library/Application Support/Greenhouse Admin` | `~/.config/greenhouse-admin`   |
| Logs     | `...\Greenhouse Admin\logs\greenhouse-admin.log` (plus `.1` to `.4`) | same under Application Support | same under `~/.config` |

The log rotates at 1 MB and keeps five files in total. The in-app log panel
(Show log at the bottom) shows the last 500 lines.

Settings (`settings.json`) hold only the last email address and a few switches.
No passwords, tokens or keys.

## Build

Requires a stable Rust toolchain. Linux needs the system libraries listed in
`.github/workflows/build.yml` (the `admin-linux` job).

**A build from source needs the server key.** Every request to the admin API is
signed, and the server answers 403 to any build without a valid signature
("This copy of Greenhouse Admin can't connect"). Set `GH_ADMIN_KEY` to the
64-character hex key (32 bytes) when you build:

```sh
cd admin
export GH_ADMIN_KEY=<64 hex characters>   # never commit this
cargo test
cargo build --release
```

Without `GH_ADMIN_KEY` the build still compiles, but the sign-in screen says
"This build has no server key, so it can't connect. Install the official build."
and Sign in is disabled. The key is masked at build time (a random mask is
stored next to it) so the plain key is not in the binary. A malformed key fails
the build. Do not put the key in source, logs or issue reports.

The official builds get the key from the repository secret `GREENHOUSE_ADMIN_KEY`
(admin build steps in `.github/workflows/build.yml`). The main ReMouse Harvest
app also reads `GREENHOUSE_APP_KEY` from its build steps (`GH_APP_KEY`).

The branch used for update checks is baked in at build time from `APP_BRANCH`,
or else from `git rev-parse --abbrev-ref HEAD`. The version lives in
`version.json` and `Cargo.toml`; bump both together.

Installers: `installer/greenhouse-admin.iss` (Inno Setup, Windows),
`installer/install.sh` and `installer/uninstall.sh` (Linux),
`installer/make_dmg.sh` (macOS). CI builds them in the `admin-*` jobs of
`.github/workflows/build.yml`.
