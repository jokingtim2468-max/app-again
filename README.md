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

### Color tab

Pick a look and set **Intensity**; everything else is automatic.

- **Looks:** Off, Natural, **Vivid (recommended)**, Competitive (bright shadows, strong color), Cinematic, Warm, Cool.
- **Saturation:** on NVIDIA cards this is NVIDIA Digital Vibrance, the same setting as NVIDIA Control Panel. Other cards get contrast and tone only (on AMD, use Saturation in AMD Software).
- **When it's on:** it follows the same **Turn on** rule as the stretch, and goes back to normal when you leave the game.
- **Profiles:** each profile remembers its own look and intensity.
- **Combines with Brightness:** they share one color pipeline, so they don't fight.
- **Safety:** your original vibrance and screen settings are restored when you close Strecher, and on the next launch if it ever crashes.

### Performance tab

- **While gaming (automatic):** the High performance power plan and high CPU priority for the game, following the same Turn on rule as the stretch. Your plan and priority come back when you leave the game. If the game's anti-cheat refuses the priority change, Strecher says so and leaves it alone.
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

### Only one copy

Starting Strecher while it's already running brings the open window to the front, and the new copy closes.

### Sensitivity tab

1. **Your mouse**: type the DPI set in your mouse software. **Measure real DPI** gives you the exact figure: hold the left button, slide the mouse exactly 10 cm along a ruler, and Strecher counts the raw mouse movement. Mice are often a few percent off.
2. **Aim test** (about 3 minutes, full screen): flick to 8 targets per round at 20, 30, 40 and 55 cm per 360, then 2 more rounds around your best. It scores time, missed clicks and overshooting and saves your best cm/360. Esc stops.
3. **In-game sensitivity**: your exact sensitivity for each game with a published formula (CS2, Apex, Valorant, Overwatch 2, Call of Duty, Rainbow Six Siege, Fortnite, Rust, Marvel Rivals, The Finals, Roblox), at your real DPI. Change your DPI any time and the numbers update.
4. **Other games** (ROB RUN, PUBG, Tarkov and more): these games publish no formula. Measure how many cm a full in-game turn takes at your current sensitivity, and Strecher tells you what to set.

Everything happens inside Strecher's own window; it never reads or changes a game.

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
