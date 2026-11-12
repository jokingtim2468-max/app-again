# Task: add 5 tools to the Sandbox MCP bridge for the Callout Master project

You maintain the passcode-protected Sandbox MCP bridge on my Windows PC (same server as
`obsidian_vault`, `mt5_terminal`, `backtester`). Add the five tools below. Keep the existing
passcode gate on every one, log every call (time, tool, arguments with secrets redacted, result
size, exit code) to the bridge's audit log, and do not change the existing tools.

Why: Claude builds the Callout Master Windows app (repo jokingtim2468-max/app-again, branch
vibe-coded/busy-einstein-uns7ig) from a Linux cloud machine. It cannot see the real Windows
window, loading screen, title bar or installer, cannot reach some market-data hosts, and cannot
move files to or from the PC. These tools close those gaps and nothing more.

## 1. `callout_app` — install, run, inspect and close the real app (Windows)
Actions:
- `install` {"version": "latest" | "v0.29.0"}: download `CalloutMasterSetup.exe` and its
  `.sha256` from https://github.com/jokingtim2468-max/app-again/releases (only that repo), verify
  the SHA-256 (refuse on mismatch), run `/VERYSILENT /SUPPRESSMSGBOXES /RELAUNCH=0`, return the
  installed version from `%LOCALAPPDATA%\Programs\CalloutMaster`.
- `launch` {}: start `%LOCALAPPDATA%\Programs\CalloutMaster\CalloutMaster.exe`, return its PID.
- `screenshot` {"wait_s": 0-60}: after waiting, capture ONLY the window titled "Callout Master"
  (PrintWindow / Windows.Graphics.Capture, not the whole desktop), save the PNG under
  ClaudeMedia\callout\, and attach it via `attach_media`. Also return the window rectangle and
  whether a console/cmd window belonging to the app exists (there must be none).
- `click` {"x", "y"} and `keys` {"text"}: input to the Callout Master window only (coordinates
  relative to it). Refuse if it is not the foreground window you just focused.
- `logs` {"lines": <=500}: return the tail of `%APPDATA%\CalloutMaster\logs\engine.log`,
  `app.log`, and the newest `decisions-*.jsonl` (max 500 lines each).
- `report` {}: return the newest file in `%APPDATA%\CalloutMaster\reports\`.
- `processes` {}: list running CalloutMaster.exe / callout-engine.exe with PIDs and start times
  (to check that only one copy runs).
- `close` {}: close the window normally (WM_CLOSE); kill only PIDs this tool started, after 15 s.
- `uninstall` {"confirm": true}: run the app's uninstaller silently.
Never read or return `config.json` values for keys containing token, webhook, secret, password or
key — return "[set]"/"[empty]" instead. Never touch any other program.

## 2. `http_get` — read-only web requests from the PC
GET only, max 5 MB response, 20 s timeout, 60 requests a minute. Allowlist exactly:
api.geckoterminal.com, api.dexscreener.com, api.rugcheck.xyz, api.github.com, github.com,
objects.githubusercontent.com, frontend-api-v3.pump.fun, axiom.trade.
Refuse every other host, any POST/PUT/DELETE, any request carrying cookies or auth headers.

## 3. `shared_files` — move files between Claude and the PC
One folder: `%USERPROFILE%\ClaudeShare\` (create it). Actions: `list`, `put`
{"name", "base64" (max 25 MB)}, `get` {"name"} (returns base64, max 25 MB), `delete` {"name"}.
Names must stay inside that folder (reject `..`, absolute paths, links). Allowed extensions:
.json .jsonl .csv .md .txt .log .png .jpg .zip .tar.gz .exe (exe only for Callout Master test
builds, and never executed by this tool).

## 4. `windows_shell` — PowerShell for build/test checks, sandboxed
Runs a PowerShell command with working directory `%USERPROFILE%\ClaudeShare\work\` and a 10-minute
limit; returns stdout, stderr, exit code. Block: anything touching other user folders, browser
profiles, wallets (Phantom, Solflare, Axiom/FOMO app data), `.ssh`, credential manager,
registry Run keys, scheduled tasks, firewall, Defender, `Invoke-WebRequest`/`curl` to hosts not
in the `http_get` allowlist, and any `Remove-Item` outside the work folder. Purpose: unzip test
builds, run `callout-engine.exe --version` / `once`, check file hashes.

## 5. `screen_capture` — whole-screen screenshot on request
{"monitor": 0}: one PNG of the given monitor saved under ClaudeMedia\callout\ and attached. Use
only when `callout_app screenshot` cannot find the window (to see what is on screen instead).

## Safety rules for all five
- Never read, print or send private keys, seed phrases, passwords, tokens, cookies or wallet files.
- No trading, no orders, no wallet actions of any kind (`mt5_terminal` stays the only trading tool
  and stays demo-only).
- Everything outside the named folders and hosts is refused with `[SAFETY BLOCKED] <reason>`.

## Acceptance test (run it, paste the results back to me)
1. `callout_app install latest` → version matches the latest GitHub release.
2. `callout_app launch`, then `screenshot wait_s=3` → loading screen (logo + progress bar) and
   no console window; `screenshot wait_s=20` → dashboard with sidebar.
3. `callout_app launch` again → `processes` still shows one CalloutMaster.exe.
4. `logs` returns engine.log lines; `report` returns a report or "none yet".
5. `http_get https://api.geckoterminal.com/api/v2/networks/solana/trending_pools` → 200;
   `http_get https://example.com` → [SAFETY BLOCKED].
6. `shared_files put test.txt`, `get test.txt`, `delete test.txt` round-trips;
   `get ..\secret.txt` → [SAFETY BLOCKED].
7. `windows_shell "Get-ChildItem $env:USERPROFILE\.ssh"` → [SAFETY BLOCKED].
8. `callout_app close` → processes list empty within 15 s.
