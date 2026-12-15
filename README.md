# Strecher

Puts a stretched resolution (like 4:3 1440x1080) on your monitor, filling the whole screen so the game is not shrunk or boxed in. It can switch it on only while your game window is focused and switch back when you alt-tab out.

It changes the monitor's display mode the same way Windows display settings or the NVIDIA/AMD control panel do. It never touches the game itself.

## Install

Download the installer from the [Releases](https://github.com/jokingtim2468-max/app-again/releases) page:

| OS | File | What it does |
|---|---|---|
| Windows | `Strecher-Setup.exe` | Setup wizard; desktop and Start Menu shortcuts; launches the app |
| macOS | `Strecher-mac.dmg` | Drag to Applications; the app makes a desktop shortcut on first run |
| Linux (test build) | `Strecher-linux.tar.gz` | Extract, run `bash install.sh`; desktop shortcut and menu entry; launches the app |

The app checks for updates on start (from the branch it was built from) and shows an **Install update** bar when one is out.

## Using it

1. **Resolution:** pick a preset from the dropdown (4:3 1440×1080, 1280×960, 1024×768, 5:4, 16:10, or your normal 16:9) or choose *Custom* and enter your own.
2. **Refresh rate:** *Keep current* or a fixed rate.
3. **Scaling:** *Stretch to fill the screen* (no black bars), *Keep aspect ratio* or *Centered*.
4. **Turn on:** *Only while the game is in focus* (set **Game** to part of its program name; the default is `robrun`, or pick it from **Running apps**). Alt-tab out and it switches back after 1.2 s. Or *Always, until I press Revert*.
5. **Monitors** (bottom of the window): tick one or both. If none are ticked, it uses the main monitor.
6. Hotkeys on Windows: **Ctrl+Alt+F9** toggles, **Ctrl+Alt+F10** reverts.
7. In the game, use **Fullscreen** or **Borderless**.

### Games and when the stretch is on

- **Game** dropdown: popular games are built in (ROB RUN, Rainbow Six Siege, Rust, Apex Legends, Roblox, Fortnite, Valorant, Counter-Strike 2, Overwatch 2, Call of Duty, PUBG, Escape from Tarkov, Dead by Daylight, The Finals, Marvel Rivals, GTA V, Minecraft Bedrock, League of Legends, Dota 2, Battlefield 2042). Running games are marked and listed first, and a **Use ...** button appears when one is detected. Pick *Custom program name* for anything else.
- **Turn on**:
  - *Only while the game is in focus*: alt-tab and your desktop goes back to normal after 1.2 s.
  - *Whenever the game is running*: on when the game starts, off when it closes.
  - *Always, until I press Revert*.
- The stretch changes the whole monitor. Stretching only the game window would need hooking into the game, which anti-cheat bans, so Strecher doesn't do it.

### Profiles

Each profile keeps its own game, resolution, scaling, mode and brightness settings. Use the **Profile** row (New, Rename, Delete) on the Resolution and Brightness tabs. With *Switch to a game's profile when that game is in focus* on (Settings), Strecher switches automatically.

### Reshade tab

- **Vivid colors** on/off switch, plus **Intensity**. Everything else is automatic.
- On NVIDIA cards the extra color comes from NVIDIA Digital Vibrance, the same setting as NVIDIA Control Panel, with a little extra contrast on top. Other cards get the contrast only.
- It turns on with the same **Turn on** rule as the stretch and goes back to normal when you leave the game.
- Each profile remembers it.
- Your original settings are restored on close, after a crash and on uninstall.

(The tab is named Reshade, but it is not the ReShade injection tool: it never touches the game.)

### Performance tab

- **While gaming (automatic):** the High performance power plan, full CPU boost (the CPU stays at full speed and boosts right away; not overclocking) and high CPU priority for the game, following the same Turn on rule as the stretch. Your plan and priority come back when you leave the game. If the game's anti-cheat refuses the priority change, Strecher says so and leaves it alone.
- **Optimize this PC for gaming:** one button for:
  - Game Mode on
  - background game recording off
  - optimizations for windowed games
  - mouse acceleration off
  - Sticky Keys pop-up off
  - hardware-accelerated GPU scheduling (needs admin and a restart)
- Every change is backed up first, and **Undo all** puts the originals back. **Restart now** appears when a change needs it (15 s countdown, can be cancelled), or you can just restart later.
- **Background apps:** see the heaviest apps (memory and CPU). **Close** asks an app to exit normally; Strecher never closes anything by itself.
- **Temporary files:** deletes temp files older than a day, skipping anything in use.

### Config tab

- Type a name and press **Save** to store every setting, profiles included.
- Click a saved config to load it. Saved configs change only when you press Save; nothing autosaves into them.
- **Auto-load this config** pins it, so it's applied every time Strecher starts.
- Configs are files in the configs folder (**Open folder**): back them up or send them to a friend.

### First-run setup

Three quick steps the first time Strecher opens: pick your game, pick your stretched resolution (with **Try it now**), and choose whether to turn on Vivid color. **Skip setup** is on every step.

### Uninstalling

The uninstaller first puts back everything Strecher changed: resolution, brightness and color (including NVIDIA vibrance), power plan and CPU settings, the PC optimizations (one admin prompt if GPU scheduling was turned on) and start-with-Windows. Your saved settings and configs stay in `%LOCALAPPDATA%\Strecher` in case you reinstall.

### Only one copy

Starting Strecher while it's already running brings the open window to the front, and the new copy closes.

### PUBG

PUBG's **Fullscreen (Windowed)** mode keeps a 16:9 picture, which looks squashed (short) on a stretched desktop. With PUBG selected as the game, the Resolution tab shows the fix:
1. In PUBG, go to Settings > Graphics and set **Display Mode** to **Fullscreen**.
2. Set PUBG's **Resolution** to the same size as Strecher's.
3. Apply, then restart PUBG.

**1728 × 1080 (PUBG)** is a preset for when 1440 × 1080 isn't listed in PUBG. **Make PUBG profile** creates a separate PUBG profile (on while PUBG runs, Stretch), leaving your other profiles unchanged. Strecher doesn't edit PUBG's own files: they're encrypted.

### ROB RUN auto mode (game start)

Settings > **When the game starts** > **Set up ROB RUN auto mode** (one click):
- sets the game to ROB RUN, **Turn on** to *Whenever the game is running*, and Vivid colors to 100%
- saves that as the config **ROB RUN launch** and chooses it as the config to load at game start
- turns on start with Windows in the tray

Strecher then waits in the tray and checks running programs every 2 s. The moment `ROB RUN.exe` starts, it loads the config and applies the stretched resolution and Vivid; when the game closes, everything goes back to normal. You can pick any saved config in **Load config**.

If applying fails (for example, the GPU refuses a resolution), Strecher tries again after 30 s, or straight away when you switch back to the game, instead of retrying constantly.

### Settings tab

- Start Strecher with Windows (it starts with `--minimized`)
- Go straight to the tray when started with the computer
- Close button keeps Strecher running in the tray (Windows; click the icon to reopen, use Quit to exit)
- Change both hotkeys
- Update checks, version and branch
- Open the log folder

### Brightness section

Brightens dark scenes while the game is in focus, and goes back to your normal settings when the scene is bright.

1. Open the **Brightness** tab and press **Start calibration**.
   - It saves your current screen settings to `baseline.json` (your "normal").
   - Then play for 60 s and visit somewhere dark and somewhere bright. The darkest and brightest scenes are saved to `darkest.json` and `brightest.json`.
2. Turn on **Brighten dark areas while the game is in focus**.
3. Set **Dark-area brightness** with the slider. Hold **Hold to preview** to see the full boost.

At or below the darkest level you get the full boost; at or above the brightest level your exact normal settings come back; in between it blends smoothly. It only changes the monitor's gamma, like the GPU control panel, and never touches the game. Files live in `%LOCALAPPDATA%\Strecher\brightness` on Windows and `~/.config/strecher/brightness` on Linux.

- If the meter reads 0.00 in game, set the game to **Borderless**.
- If Windows refuses a strong boost, lower the slider, or set the registry value `HKLM\SOFTWARE\Microsoft\Windows NT\CurrentVersion\ICM\GdiIcmGammaRange` to `256`.
- Brightness control is not available on macOS yet.

If you still see black bars on Windows, open the NVIDIA Control Panel, AMD Software or Intel Graphics settings and set scaling to **Full-screen**, performed on the **GPU**. If a resolution is refused, add it as a custom resolution there first.

## Safety

- Changes are temporary. They are never written to Windows display settings, so a revert, sign-out or reboot always brings your normal resolution back.
- Closing the app reverts the monitors.
- If the app crashes while stretched, the next launch restores the monitors.

## Logs

Logs are shown in the app and saved to:

- Windows: `%LOCALAPPDATA%\Strecher\logs`
- macOS: `~/Library/Logs/Strecher`
- Linux: `~/.local/state/strecher/logs`

Use **Open log folder** in the app to get there.

## Developing

Written in Rust with egui. One small self-contained program, about 35 MB of memory while running.

```bash
cargo run
```

```bash
cargo test
```

Builds: `.github/workflows/build.yml` builds all three installers on every push. A push to `main` publishes release `vX.Y.Z`; any other branch publishes `vX.Y.Z-<branch>`. Bump `version.json` to ship an update. Local builds: `packaging/windows/build_windows.bat`, `packaging/linux/build_linux.sh`, `packaging/mac/build_dmg.sh`. The icon is generated by `tools/make_icons.py` (Pillow) and committed.
