---
title: Strecher
tags: [app, stretched-resolution, windows, rust, egui, robrun]
repo: jokingtim2468-max/app-again
branch: vibe-coded/lucid-thompson-7atkva
status: v2.0.0 (Rust rewrite) built, not yet tested on real Windows
created: 2026-11-14
---

# Strecher

Fallback project notes: the Obsidian MCP was not connected in this cloud session. Copy into the vault at [[Apps]] when it is.

## Purpose
Apply stretched resolution (default 4:3 1440x1080) to chosen monitors, filling the screen (no shrink, no bars), optionally only while the game window (ROB RUN on Steam) is focused.

## Rules check: ROB RUN (Steam app 4262460, Kefir Games), checked 2026-11-14
- Community rules: cheats, bug exploits for advantage, RMT, account selling, harassment, spam and doxxing are banned.
- Uses Easy Anti-Cheat; cheat use = permanent ban.
- Stretched resolution is not mentioned. The display-level approach does not touch the game process, so EAC has nothing to flag. Players already do it through the NVIDIA panel.
- Never add injection or memory patching to this app.

## Architecture
- `strecher/display/windows.py`: `ChangeDisplaySettingsExW` with `DM_DISPLAYFIXEDOUTPUT` = `DMDFO_STRETCH` (1); aspect = 0, center = 2. It tests with `CDS_TEST` first, and if that fails it retries without the refresh rate. It does NOT pass `CDS_UPDATEREGISTRY`, so the change is temporary. Revert = `ChangeDisplaySettingsExW(dev, NULL, NULL, 0, NULL)`. It is per-monitor DPI aware.
- `display/linux.py`: `xrandr --output X --mode <native> --scale-from WxH` (stretch). Revert = `--scale 1x1 --mode native`. Xvfb rejects transforms (no GPU), which is expected.
- `display/mac.py`: CoreGraphics `CGDisplaySetDisplayMode`. macOS cannot stretch.
- `focus.py`: foreground window exe. Windows: GetForegroundWindow, then the PID, then QueryFullProcessImageNameW. Linux: xprop `_NET_ACTIVE_WINDOW` / `_NET_WM_PID`. Mac: osascript.
- `engine.py`: polls every 0.4 s. Auto mode applies when the exe matches (case-insensitive substring) and reverts after `revert_delay_ms` (1200) without focus. `applied_state.json` is written before each change for crash recovery.
- `hotkeys.py`: RegisterHotKey thread; Ctrl+Alt+F9 toggles, Ctrl+Alt+F10 reverts.
- `updater.py`: reads `raw.githubusercontent.com/<repo>/<BUILD_BRANCH>/version.json`. Release tag is `vX.Y.Z` on main and `vX.Y.Z-<branch>` on other branches; it must match the workflow. Assets: `Strecher-Setup.exe`, `Strecher-mac.dmg`, `Strecher-linux.tar.gz`. Windows runs setup with `/VERYSILENT`.
- `BUILD_BRANCH`: CI writes `strecher/_build_info.py`; from source it uses `git rev-parse`.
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
- PyInstaller onedir spec: `packaging/strecher.spec`.
- Inno Setup wizard installs to `{localappdata}\Programs\Strecher` (no admin needed, so the updater can overwrite it), always creates a desktop icon, launches after install, and relaunches after a silent update. Keep the AppId GUID fixed.
- Mac: drag-to-Applications DMG built with hdiutil. Linux: tarball plus install.sh (copies to `~/.local/share/strecher/app`, writes .desktop entries and an uninstaller).

## Verified (Linux, Xvfb)
- 6 engine unit tests pass: primary default, both monitors, auto apply/revert, alt-tab grace, crash recovery, manual ignores focus.
- Loading screen and main window render; screenshots checked.
- Linux tarball and install.sh tested in a throwaway HOME (by the packaging subagent).

## Not verified yet
- Real Windows run, the Inno compile, the macOS DMG, and the first CI release.

## v2.0.0 changes (2026-11-14)
- Renamed StretchRes to **Strecher** (user's chosen name; keep that spelling).
- Rewritten in **Rust + egui (eframe 0.29, glow renderer, accesskit off)** for lower resource use. Python/tkinter v1 removed. The config JSON format is unchanged.
- Measured on Linux/Xvfb: about 35 MB own memory (28 MB heap + 7 MB binary) and an 8 MB release binary. Software GL (libLLVM + gallium) adds about 66 MB that a real GPU machine doesn't load. CPU is near zero while idle (the UI repaints only when something changes, with a 2 s fallback; the watcher polls focus every 0.4 s).
- HTTPS: native-tls (schannel / Security.framework) on Windows and macOS, rustls + native certs on Linux. ring isn't needed on Windows/mac, so cross-checks work.
- UI (user spec): gray/black/white only. Dropdowns for resolution preset, refresh rate, scaling and when to turn on. The game program field has a Running apps dropdown. **Monitors sit in a bottom panel with checkboxes (one or both)**. The log is collapsible.
- Palette: BG #0A0A0A, panel #141414, field #1C1C1C, hover #2A2A2A, edge #2E2E2E, muted #8C8C8C, text #E8E8E8, white #FFFFFF. The primary button is a white fill with black text; the "On" badge is white on black.
- Logo (user-approved after one revision): black square, **thin** white outline of a wide monitor (stroke 32/1024), **no stand**, centered, **one arrow left and one arrow right**. Rejected: a thick border, a stand, and 1 left plus 2 right arrows.
- Loading screen: borderless 440x300, logo centered with the progress bar under it, status text and version. Kept up at least 1.2 s.
- xrandr parsing gotcha: rates print as "%6.2f" then '*' and '+' marks, which can be separate tokens ("59.95 +").
- This cloud sandbox blocks raw.githubusercontent.com (404 even on main). It is not an app bug.

## v2.1.0 Brightness section (2026-11-16)
- Figma design (both sections, gray/black/white, local components Dropdown, Button/Primary|Default|Disabled, Checkbox/On|Off, Tab/Active|Inactive): https://www.figma.com/design/WQaNItKJpJ5sUaiUU0EatD
  - Built with use_figma (the cloud sandbox blocks mcp.figma.com, so html_to_figma POSTs fail with 403). Fonts: Ubuntu (egui default) and JetBrains Mono.
- Two tabs: **Resolution** and **Brightness**. The Monitors bottom panel is shared, and brightness uses the same monitor selection.
- Calibration (user spec): baseline.json holds the current gamma per monitor (Windows: 3x256 ramp from GetDeviceGammaRamp; Linux: xrandr --verbose gamma + brightness, where verbose prints INVERSE gamma). darkest.json and brightest.json are recorded min/max scene luma over 60 s, counting only game-focused frames with luma > 0.02.
- Runtime: samples the focused window 4x/s (Windows: StretchBlt HALFTONE to 64x36 + GetDIBits; Linux: x11rb GetImage). level = smoothstep((brightest - L) / (brightest - darkest)), eased 30% per tick. Look = gamma 1 + 1.2*s*level, black lift 0.10*s*level, applied ON TOP of the baseline table so the user's own calibration is kept. Level 0 restores the baseline exactly.
- Safety: boost_active.flag is written while the boost is on. Restore happens on exit, from the panic hook, and on next launch if the flag exists (tested with kill -9). Implausible baselines (brightness < 0.1, or a flat or broken ramp) fall back to normal: Xvfb really reported Brightness 0.0, which would have blacked out the screen.
- Slider knob is square (HandleShape::Rect) per the no-curves rule.
- Not supported on macOS (stubbed).

## v2.2.0 Profiles, Settings tab, game picker (2026-11-16)
- User asked for "only the game stretched, desktop normal". That's impossible without hooking the game, which is an anti-cheat risk, so it was refused. Offered instead: focus mode (existing; reverts 1.2 s after alt-tab) and a new **ApplyMode::Running** mode (on while the process exists). Processes are scanned every 5th watcher tick (about 2 s): Windows Toolhelp32, Linux /proc, macOS ps.
- **Known games** (src/games.rs; patterns are lowercase substrings of the exe): ROB RUN robrun; R6 rainbowsix; Rust rustclient; Apex r5apex; Roblox robloxplayerbeta; Fortnite fortniteclient; Valorant valorant-win64-shipping; CS2 cs2.exe; OW2 overwatch.exe; CoD cod.exe / cod24-cod.exe / modernwarfare.exe; PUBG tslgame; Tarkov escapefromtarkov; DbD deadbydaylight; The Finals discovery.exe; Marvel Rivals marvel-win64-shipping; GTA V gta5; Minecraft Bedrock minecraft.windows; LoL "league of legends"; Dota 2 dota2; BF2042 bf2042. These exe names come from memory and are not verified on real installs; if one doesn't match, use Custom.
- **Profiles**: Config.profiles plus active_profile. The live fields are always the active profile; save() syncs them back. Old configs get a "ROB RUN" profile. The engine switches profile on focus and bumps cfg_version, and the UI reloads when it changes.
- **Settings tab**: autostart (Windows HKCU Run via reg.exe with CREATE_NO_WINDOW; Linux ~/.config/autostart; macOS LaunchAgents plist), start minimized, close to tray (Windows only: tray-icon 0.19; the window is hidden and shown with Win32 ShowWindow because eframe stops running frames for hidden windows), hotkey capture (F1-F24, A-Z, 0-9 with modifiers; re-registers by posting WM_QUIT to the old thread), updates, logs.
- The Monitors panel is hidden on the Settings tab.
- Figma: Settings screen (4:61) added; profile row and Settings tab added to both screens.

## v2.3.0 Sensitivity tab (2026-11-16)
- User spec: they type their DPI themselves; the test finds the exact equivalent. Implemented as a real-DPI ruler test (raw counts over N cm: dpi = counts / (cm / 2.54)), an aim test for the best cm/360, and per-game sensitivity.
- Formula: sens = 360 * 2.54 / (cm360 * dpi * yaw). Unit-tested against the published worked example (Valorant 0.4 @ 800 = 40.8 cm = CS2 1.2727).
- Yaw values (verified 2026-11-16 across senslab.pro, frameratetest.com, kristools.com, yawsens.com): CS2 / Apex 0.022, Valorant 0.07, OW2 / CoD 0.0066, R6 0.00572958 (default multiplier 0.02), Fortnite 0.005555 (% slider), Rust 0.11247, Marvel Rivals 0.0175, The Finals 0.001, Roblox 0.39783 (default camera only). No published yaw for ROB RUN, PUBG, Tarkov, DbD, GTA, Minecraft, LoL, Dota or BF2042: these use the measure-in-game helper sens * cm_now / cm_target.
- Aim test: rounds at 20/30/40/55 cm, then best ± 5. 8 targets per round, 15-70° yaw and ±18° pitch away. Projection uses 103° hfov. Square targets (no curves). Score = avg time * (1 + 0.25*misses + 0.15*overshoots per target). Raw input comes from egui Event::MouseMoved (WM_INPUT on Windows), falling back to cursor delta with a log warning. The test runs fullscreen with the cursor confined and hidden.
- Bug found live: targets between the view edge and 80° were neither drawn nor indicated. Fixed by filtering on the screen rect and adding edge triangles for both axes.
- Xvfb has no WM, so Fullscreen is ignored there (expected).

## v2.4.0 Color tab (2026-11-19)
- The user's real goal is "everything more vibrant / more colorful", so saturation (vibrance) is the core of every preset. Vivid is marked recommended. The default preset stays Off so nothing changes without a click.
- Saturation can't be done with gamma ramps (they're per-channel). It uses NVIDIA NVAPI Digital Vibrance via nvapi64.dll nvapi_QueryInterface. IDs: Initialize 0x0150E828, EnumNvidiaDisplayHandle 0x9ABDD40D, GetAssociatedNvidiaDisplayName 0x22A78B05 (confirmed in NVIDIA's own nvapi_interface.h), GetDVCInfo 0x4085DE45 (struct {version=16|0x10000, current, min, max}), SetDVCLevel 0x172409B4 (handle, outputId 0, level). The first four besides the name ID come from the jNizM AHK_NVIDIA_NvAPI wrapper (as used by vibranceGUI). NOT tested on a real NVIDIA card yet. NVIDIA laptop GPUs may lack DVC (per the vibranceGUI README).
- Vibrance level = original + (max - original) * preset.vibrance * intensity. Originals are saved to brightness/vibrance_original.json for crash recovery.
- Gamma side: Look got contrast (smoothstep S-curve blend) and per-channel gain (warm/cool). Combined with the brightness boost as one Look (Look::with_grade), so the two never fight. The color baseline is auto-saved (no calibration needed).
- Presets at 100% (vibrance / contrast / gamma / lift / gain rgb): Natural .30/.06; Vivid .65/.18/1.05; Competitive .80/.10/1.30/.035; Cinematic .25/.28/.95 with gain 1,.96,.88; Warm .15 with gain 1,.94,.80; Cool .15/.06 with gain .88,.95,1. Intensity lerps from identity; tested so that 0% changes nothing.
- Color follows ApplyMode (Auto = focus, Running = process, Manual = always). Profiles store color_preset and color_intensity.
- Xvfb's `xrandr --verbose` readback is unreliable: it showed "2.1:inf:inf" and brightness 0.0 after correct writes. The actual commands are now logged at debug level; verified Warm wrote 1:0.94:0.80 and recovery wrote 1:1:1 brightness 1.
- SIGTERM/kill skips on_exit; next-launch recovery covers it.

## v2.5.0 Performance tab, Config tab, single instance (2026-11-20)
- **Single instance:** std File::try_lock (Rust 1.89+) on data_dir/strecher.lock. The second copy calls FindWindowW("Strecher"), then ShowWindow and SetForegroundWindow, and exits (the newest closes, as the user asked). Verified: second launch exit 0, one process left.
- **While gaming:** perf::Boost thread, 1 s tick, same Turn on rule (Manual uses focus). Power: powercfg /getactivescheme, then /setactive 8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c (High performance); the original GUID goes to power_plan_backup.json for crash recovery. Priority: OpenProcess(PROCESS_SET_INFORMATION) on the foreground pid with SetPriorityClass(HIGH 0x80), restored to NORMAL 0x20. EAC games may refuse; the UI says "Not allowed by this game".
- **PC tweaks** (all via reg.exe with CREATE_NO_WINDOW; first-time originals backed up to pc_tweaks_backup.json; Undo restores or deletes):
  - HKCU GameBar AutoGameModeEnabled=1
  - GameConfigStore GameDVR_Enabled=0 and GameDVR AppCaptureEnabled=0
  - DirectX UserGpuPreferences DirectXUserGlobalSettings: merge SwapEffectUpgradeEnable=1 (other pairs kept)
  - Mouse MouseSpeed / Threshold1 / Threshold2 = "0", applied live via SPI_SETMOUSE
  - StickyKeys Flags="506"
  - HKLM GraphicsDrivers HwSchMode=2 (admin via one elevated cmd from PowerShell Start-Process -Verb RunAs; needs a restart)
- Restart: shutdown /r /t 15, which can be cancelled (shutdown /a).
- **Background apps:** sysinfo 0.32 with two refreshes 500 ms apart for CPU; Linux threads skipped via thread_kind(); system / anti-cheat / game / Strecher excluded; grouped by name; top 8. Close = taskkill /IM (graceful, no /F).
- **Temp cleanup:** files older than 24 h in temp_dir; symlinks are never followed; emptied dirs removed. Not clicked in the cloud test (it would wipe the sandbox's working files); covered by a unit test.
- **Config tab** (user spec): name + Save; a clickable list loads and shows a config; no autosave into named configs (verified md5 unchanged); "Auto-load this config" pins it via configs/autoload.txt, applied at startup before ensure_profiles (verified in the log). Files are in data_dir/configs/<name>.json for sharing.
- Window widened to 640 for 7 tabs (tab padding 22).
- NOT tested on real Windows: registry tweaks, elevation prompt, powercfg, SetPriorityClass, FindWindow focus.

## v2.6.0 CPU boost, first-run setup, uninstall restore; Sensitivity tab removed (2026-11-20)
- **User decisions:** real CPU overclocking was declined (needs a kernel driver like WinRing0 that anti-cheat flags, plus stability risk); the safe "full CPU boost" was accepted instead. The refresh-rate switch was skipped (their monitor is 60 Hz max at full resolution). Sensitivity tab removed: "I wouldn't change my DPI from what I have memorized". src/sens.rs and the yaw column in games.rs are deleted; the yaw table is still recorded in the v2.3.0 notes above if it's ever needed again.
- **Full CPU boost** (perf_cpu, default on, while gaming): powercfg /setacvalueindex <active plan> SUB_PROCESSOR PROCTHROTTLEMIN 100 and PERFBOOSTMODE 2 (Aggressive), then /setactive to apply. The originals are read with /query, parsing the second-to-last 0x number because the output is localized. Saved in power_plan_backup.json (cpu field) and restored on exit, crash and uninstall, CPU values before the plan.
- **First-run setup** (setup_done): 3 steps (game tiles with running games first; resolution presets + monitors + "Try it now"; Vivid on/off). Skip on every step; any stretch preview is reverted on finish. Old configs get setup_done=false and see it once.
- **Uninstall restore:** `Strecher --restore-all` (no window, runs before the single-instance check) does engine.recover (resolution), bright.recover + bright.restore (vibrance, gamma), Boost::recover (power plan and CPU), perf::undo_all (registry, admin for HAGS) and turns off autostart. Inno [UninstallRun]: taskkill /F /IM Strecher.exe (the tray would otherwise swallow a normal close), then --restore-all with waituntilterminated. The Linux uninstall.sh does pkill and then --restore-all. Verified on Linux: gamma back to 1:1:1, autostart entry removed. Settings and configs are kept for reinstalls.

## v2.6.1 Reshade tab (2026-11-20)
- The Color tab was renamed to **Reshade** (user's name, corrected from an autocorrected "Reshape"). It's only a label, not the ReShade injector.
- It now has only a **Vivid colors** switch (the 2nd-row-left tile the user liked) plus Intensity. The other presets are hidden. Old configs and profiles with any non-Off preset are coerced to Vivid in Config::ensure_profiles (verified: "cinematic" loads as Vivid on).

## v2.7.0 Game-start config + ROB RUN auto mode (2026-11-20)
- User request: when ROB RUN.exe starts, load the config, apply stretched res and 100% vibrance; Strecher waits as a process watcher. The watcher is Strecher itself in the tray from startup (process scan every 2 s, about 35 MB).
- Config.launch_config: on the not-running to running transition (proc scan), engine.load_launch_config replaces the live cfg with the saved config, keeping app-level fields (launch_config, start_minimized, close_to_tray, hotkeys, setup_done). It saves, bumps cfg_version (the UI reloads) and returns; the next tick applies. Unit-tested.
- Settings card "When the game starts": Load config dropdown plus a one-click "Set up ROB RUN auto mode" (game = ROB RUN patterns, mode Running, Vivid 1.0, tray and start minimized, saves config "ROB RUN launch", sets launch_config, autostart on). Verified on Linux with a fake "ROB RUN.exe" process: config loaded, Vivid 100% on, boost on; off on close.
- **BUG FOUND by the test:** the default game_exes was ["robrun"], but the exe is "ROB RUN.exe" (space), so ROB RUN would never have been detected. The default is now ["robrun","rob run"], and ensure_profiles upgrades old ["robrun"] lists.
- **BUG FOUND live:** a failed auto-apply retried every 0.4 s forever (log flood). Added a 30 s back-off (failed_at), cleared when the game loses focus or stops. Unit-tested.

## v2.7.1 PUBG helper (2026-12-15)
- User report: PUBG "scrunched, wide enough but not tall enough" on the stretched desktop. Cause: PUBG's Fullscreen (Windowed) keeps 16:9 inside the 4:3 desktop. Fix: PUBG Display Mode = Fullscreen and in-game Resolution = Strecher's. PUBG ini files are encrypted in current versions (Steam forum: "decrypt the ini files"), so Strecher does NOT edit them and shows in-app steps instead.
- Resolution tab: a PUBG help card appears when the game is PUBG (tslgame); a new preset 1728x1080 "16:10 (PUBG)"; and "Make PUBG profile" (shown when no profile name starts with PUBG and PUBG is selected or running). It snapshots the live settings into a new profile (game tslgame, mode Running, Stretch) WITHOUT sync_active, so the previous profile keeps its original game (verified: ROB RUN kept robrun/rob run).
- New container this session: Xvfb present; xdotool, x11 libs and Pillow had to be reinstalled.
