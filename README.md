# QOL Overlay

An in-game overlay written in Rust with egui (an immediate-mode GUI). It draws its own transparent, always-on-top layer, so the Discord overlay doesn't need to be on.

## Features
- **Loading screen**: logo with a progress bar. The auto-update check runs during it, against branch `vibe-coded/funny-bardeen-d37kek`.
- **Menu before the overlay**: Home, Widgets, Media Player, Discord, Themes, Settings and Logs tabs.
- **Widgets**: Media Player, Discord DMs and Clock. In edit mode you can drag and resize each one, set its scale and opacity, or reset the layout.
- **Media Player**: shows only music apps: Spotify, Apple Music, SoundCloud (desktop app or browser tab), and optionally Tidal, Deezer, YT Music and others. Videos are ignored. Includes play/pause, next and previous controls.
  - Windows: GSMTC · Linux: MPRIS (D-Bus) · macOS: AppleScript
- **Discord DMs**: your most recent direct messages, read from Windows notifications. Server pings are filtered out, and no token or login is needed.
- **Themes**: Neverlose (purple/blue), Dark, White, Black (AMOLED), White & Black, plus a custom accent color.
- **Liquid glass**: transparency, plus real blur behind the menu window (acrylic on Windows, vibrancy on macOS). Strength, corner radius and UI scale are adjustable.
- **Logs**: written to `<local data>/qol-overlay/logs`. You can also read them in the Logs tab.

## Using the overlay
Run your game in **Borderless / Windowed fullscreen**. Exclusive fullscreen hides every external overlay. Press **Insert** in-game to switch between click-through and edit mode.

## Install
- Windows: `QOL-Overlay-Setup.exe` installer wizard. It creates desktop and Start menu shortcuts and launches the app.
- macOS: `QOL-Overlay.dmg`. Drag the app to Applications.
- Linux (test build): extract `qol-overlay-linux-x86_64.tar.gz` and run `./install.sh`.

Releases are built by `.github/workflows/release.yml` on every push to the release branch. To ship an update, bump `version` in `Cargo.toml`.

## Dev
```bash
cargo run            # QOL_DEMO=1 cargo run  -> fake media + DMs for testing on Linux
```
