# StretchRes

Puts a stretched resolution (like 4:3 1440x1080) on your monitor, filling the whole screen so the game is not shrunk or boxed in. It can switch it on only while your game window is focused and switch back when you alt-tab out.

It changes the monitor's display mode the same way Windows display settings or the NVIDIA/AMD control panel do. It never touches the game itself.

## Install

Download the installer from the [Releases](https://github.com/jokingtim2468-max/app-again/releases) page:

| OS | File | What it does |
|---|---|---|
| Windows | `StretchRes-Setup.exe` | Setup wizard; desktop and Start Menu shortcuts; launches the app |
| macOS | `StretchRes-mac.dmg` | Drag to Applications; the app makes a desktop shortcut on first run |
| Linux (test build) | `StretchRes-linux.tar.gz` | Extract, run `bash install.sh`; desktop shortcut and menu entry; launches the app |

The app checks for updates on start (from the branch it was built from) and shows an **Install update** bar when one is out.

## Using it

1. **Stretched resolution:** pick a preset or type a custom width and height. Leave Hz at 0 to keep your refresh rate.
2. **Scaling:** *Stretch* fills the screen (no black bars). *Keep aspect* and *Center* add bars.
3. **Monitors:** tick one monitor, the other, or both. If none are ticked, it uses the primary monitor.
4. **When to apply:**
   - *Only while the game is focused* (Auto): set **Game program** to part of the game's .exe name (default `robrun`), or start the game and use **Pick running...**. Alt-tab out and it switches back after 1.2 s.
   - *Always (manual)*: use **Apply now** / **Revert**.
5. Hotkeys on Windows: **Ctrl+Alt+F9** toggles, **Ctrl+Alt+F10** reverts.
6. In the game, use **Fullscreen** or **Borderless** at the same resolution.

If you still see black bars on Windows, open the NVIDIA Control Panel, AMD Software or Intel Graphics settings and set scaling to **Full-screen**, performed on the **GPU**. If a resolution is refused, add it as a custom resolution there first.

## Safety

- Changes are temporary. They are never written to Windows display settings, so a revert, sign-out or reboot always brings your normal resolution back.
- Closing the app reverts the monitors.
- If the app crashes while stretched, the next launch restores the monitors.

## Logs

Logs are shown in the app and saved to:

- Windows: `%LOCALAPPDATA%\StretchRes\logs`
- macOS: `~/Library/Logs/StretchRes`
- Linux: `~/.local/state/stretchres/logs`

Use **Open log folder** in the app to get there.

## Developing

```bash
python3 run.py
```

```bash
python3 -m unittest discover tests
```

Builds: `.github/workflows/build.yml` builds all three installers on every push. A push to `main` publishes release `vX.Y.Z`; any other branch publishes `vX.Y.Z-<branch>`. Bump `version.json` to ship an update. Local builds: `packaging/windows/build_windows.bat`, `packaging/linux/build_linux.sh`, `packaging/mac/build_dmg.sh`.
