# Roulette Tracker

Watches the part of your screen where a roulette game shows the winning number, records every result, and tests whether the wheel is biased. It shows a 5-number guess (the hottest wheel sector) and scores every guess against what actually landed.

**Read this first:** a fair roulette wheel or RNG cannot be predicted. On a fair game the guesses hit about 13.5% of the time, which is pure luck, and you still lose the house edge. The app only reports "Possible bias" when the data is statistically unusual (chi-square p < 0.01 or a wheel sector 3.5σ above normal, after at least 185 spins). Many casinos forbid tracking software in their terms.

## Install

| OS | File (GitHub Releases) | What happens |
|---|---|---|
| Windows | `RouletteTracker-Setup.exe` | Wizard installer, per-user (no admin), Start Menu + desktop shortcut, launches when done |
| macOS | `RouletteTracker.dmg` | Drag to Applications; the first launch adds a desktop shortcut |
| Linux (test build) | `RouletteTracker-linux.tar.gz` | Unpack, run `RouletteTracker/install.sh`; adds menu and desktop entries and an uninstaller |

Releases: `main` → tag `vX.Y.Z`; any other branch → `vX.Y.Z-<branch with / replaced by ->`.

## How to use

1. **Pick watch area…**: takes a screenshot; drag a box tightly around the winning-number display, then click **Use this area**. You can also type exact coordinates in Settings.
2. **Start watching screen** (F8). Each time the area changes and then holds still, the app reads it.
3. The first time each number appears, the app asks **which number is it?** Click it once and it remembers how that number looks. Later appearances are added automatically. If two numbers look too alike, it asks instead of guessing.
4. Keep the watch area clear of other windows, including this app.
5. **Undo last** (F9) removes a wrong entry. You can always add results by hand on the number table.
6. **Stats** shows the chi-square test, p-value, hottest wheel sector, guess hit rate versus luck, and a bar chart in wheel order.

Settings: screen and area, check interval, auto-add, start watching on launch, start with your computer, rebindable hotkeys (they work while the window is focused), named configs (save, click to load, ★ pin one to load at start, open the configs folder), updates (check now, version, branch), and buttons to open the log and data folders.

## Files

| | Windows | macOS | Linux |
|---|---|---|---|
| Data | `%LOCALAPPDATA%\RouletteTracker` | `~/Library/Application Support/RouletteTracker` | `~/.config/roulette-tracker` |

Inside: `settings.json`, `history.json` (spins), `templates.json` (learned number images), `configs/`, and `logs/app.log` (1 MB × 5 rotation). The app changes no system settings.

## Updates

On start the app reads `version.json` from this repository on the branch it was built from. If that version is newer, a banner offers **Install update**: it downloads the release asset with a progress bar, runs it (a silent installer on Windows, opens the DMG on macOS, `install.sh` on Linux) and exits. To ship an update, bump `version.json` and the version in `Cargo.toml`, then push.

## Build locally

```bash
cargo test
```

```bash
cargo build --release
```

Linux needs: `libpipewire-0.3-dev libclang-dev libxcb1-dev libdbus-1-dev libegl1-mesa-dev libgbm-dev libxkbcommon-dev`. CI (`.github/workflows/build.yml`) builds all three installers on every push. It needs Actions enabled (Settings → Actions → Allow all actions; Workflow permissions → Read and write).
