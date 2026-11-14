---
title: StretchRes
tags: [app, stretched-resolution, windows, python, tkinter, robrun]
repo: jokingtim2468-max/app-again
branch: vibe-coded/lucid-thompson-7atkva
status: v1.0.0 built, not yet tested on real Windows
created: 2026-11-14
---

# StretchRes

Fallback project notes: the Obsidian MCP was not connected in this cloud session. Copy into the vault at [[Apps]] when it is.

## Purpose
Apply stretched resolution (default 4:3 1440x1080) to chosen monitors, filling the screen (no shrink, no bars), optionally only while the game window (ROB RUN on Steam) is focused.

## Rules check: ROB RUN (Steam app 4262460, Kefir Games), checked 2026-11-14
- Community rules: cheats, bug exploits for advantage, RMT, account selling, harassment, spam and doxxing are banned.
- Uses Easy Anti-Cheat; cheat use = permanent ban.
- Stretched resolution is not mentioned. The display-level approach does not touch the game process, so EAC has nothing to flag. Players already do it through the NVIDIA panel.
- Never add injection or memory patching to this app.

## Architecture
- `stretchres/display/windows.py`: `ChangeDisplaySettingsExW` with `DM_DISPLAYFIXEDOUTPUT` = `DMDFO_STRETCH` (1); aspect = 0, center = 2. It tests with `CDS_TEST` first, and if that fails it retries without the refresh rate. It does NOT pass `CDS_UPDATEREGISTRY`, so the change is temporary. Revert = `ChangeDisplaySettingsExW(dev, NULL, NULL, 0, NULL)`. It is per-monitor DPI aware.
- `display/linux.py`: `xrandr --output X --mode <native> --scale-from WxH` (stretch). Revert = `--scale 1x1 --mode native`. Xvfb rejects transforms (no GPU), which is expected.
- `display/mac.py`: CoreGraphics `CGDisplaySetDisplayMode`. macOS cannot stretch.
- `focus.py`: foreground window exe. Windows: GetForegroundWindow, then the PID, then QueryFullProcessImageNameW. Linux: xprop `_NET_ACTIVE_WINDOW` / `_NET_WM_PID`. Mac: osascript.
- `engine.py`: polls every 0.4 s. Auto mode applies when the exe matches (case-insensitive substring) and reverts after `revert_delay_ms` (1200) without focus. `applied_state.json` is written before each change for crash recovery.
- `hotkeys.py`: RegisterHotKey thread; Ctrl+Alt+F9 toggles, Ctrl+Alt+F10 reverts.
- `updater.py`: reads `raw.githubusercontent.com/<repo>/<BUILD_BRANCH>/version.json`. Release tag is `vX.Y.Z` on main and `vX.Y.Z-<branch>` on other branches; it must match the workflow. Assets: `StretchRes-Setup.exe`, `StretchRes-mac.dmg`, `StretchRes-linux.tar.gz`. Windows runs setup with `/VERYSILENT`.
- `BUILD_BRANCH`: CI writes `stretchres/_build_info.py`; from source it uses `git rev-parse`.
- Logging (`logsys.py`): rotating 1 MB x 5 file plus an in-app panel; uncaught exceptions from the main thread, threads and Tk are logged.

## Design tokens (reusable across apps)
| Token | Hex |
|---|---|
| BG | #0E1116 |
| Panel | #161B22 / #1C232D |
| Edge | #2A313C |
| Text / Muted | #E6EDF3 / #8B949E |
| Accent cyan / dark facet | #22D3EE / #0891B2 |
| Emerald (frame, success) | #34D399 |
| Amber (warning, update bar) | #F59E0B |
| Red (danger) | #F87171 |

- Logo: chamfered octagon tile, emerald inset frame, faceted cyan double arrow (light top facet, dark bottom facet). Polygons only, no curves (user style rule).
- Loading screen: 460x300 borderless; logo centered, title, chamfered progress bar under it, status text, version bottom-right.
- Buttons have 4 states: default, hover, pressed, disabled.
- Fonts: Segoe UI + Consolas (Windows), Helvetica Neue + Menlo (macOS), DejaVu Sans + DejaVu Sans Mono (Linux).

## Packaging
- PyInstaller onedir spec: `packaging/stretchres.spec`.
- Inno Setup wizard installs to `{localappdata}\Programs\StretchRes` (no admin needed, so the updater can overwrite it), always creates a desktop icon, launches after install, and relaunches after a silent update. Keep the AppId GUID fixed.
- Mac: drag-to-Applications DMG built with hdiutil. Linux: tarball plus install.sh (copies to `~/.local/share/stretchres/app`, writes .desktop entries and an uninstaller).

## Verified (Linux, Xvfb)
- 6 engine unit tests pass: primary default, both monitors, auto apply/revert, alt-tab grace, crash recovery, manual ignores focus.
- Loading screen and main window render; screenshots checked.
- Linux tarball and install.sh tested in a throwaway HOME (by the packaging subagent).

## Not verified yet
- Real Windows run, the Inno compile, the macOS DMG, and the first CI release.
