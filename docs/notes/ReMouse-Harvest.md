---
title: ReMouse Harvest
tags: [remouse, rust, egui, packaging, updater, ci]
status: beta
---

# ReMouse Harvest

Desktop app written in Rust with egui (eframe, glow backend). It records one
continuous route and replays it. Crate `remouse-harvest`, binary
`remouse-harvest`. Design: https://www.figma.com/design/FXPMBL0FTA7neZ0QjLZgcB

## Architecture overview

- **Route model** (`src/route.rs`): one recording is a single continuous
  sequence: Home → Table 1..N → Deposit → Home. Each leg stores timed raw input
  events (key down/up, relative mouse deltas, mouse buttons) so replay
  reproduces walking and camera turns.
- **Input** (`rdev` for capture, `enigo` for replay): global hotkeys F6 run,
  F8 stop, F7 is used during setup on inventory slots.
- **GUI** (`eframe`/`egui` 0.29): the main window for recording, settings and
  status.
- **Config and logs**: stored per OS (see README). `log` macros throughout.
- **Updater** (`src/updater.rs`): see below.

## Updater

- `build.rs` sets `APP_BRANCH` from the env var (CI), else from
  `git rev-parse --abbrev-ref HEAD`, else `main`. `current_branch()` returns it.
- `check()` GETs
  `https://raw.githubusercontent.com/jokingtim2468-max/app-again/<branch>/version.json`
  (10 s timeout) and compares its semver with `CARGO_PKG_VERSION`.
- Release tag rule (`release_tag`, mirrored in the CI `release` job):
  - `main` → `v<version>`
  - other branches → `v<version>-<branch with / replaced by ->`
  - Example: `vibe-coded/awesome-pasteur-jkw6z3` at 0.1.0 → `v0.1.0-vibe-coded-awesome-pasteur-jkw6z3`
- Asset URL: `https://github.com/jokingtim2468-max/app-again/releases/download/<tag>/<asset>`
  - Windows `ReMouseHarvest-Setup.exe`, macOS `ReMouseHarvest.dmg`,
    Linux `remouse-harvest-linux.tar.gz`
- `download_and_install()` streams the asset to a temp dir and reports
  progress 0..=1000. Windows runs the Inno installer silently, macOS opens the
  DMG, Linux extracts the tarball and runs `install.sh`. The caller then exits.
- To publish an update: bump `version.json`, push.

## Installers

- **Windows** (`installer/remouse-harvest.iss`, Inno Setup 6): per-user
  install to `{localappdata}\Programs\ReMouseHarvest`, no admin rights.
  `CloseApplications=yes` closes a running copy. Start Menu entry, desktop
  icon always created. Interactive installs offer to launch; silent installs
  (auto-update) relaunch the app.
- **macOS** (`installer/make_dmg.sh`): builds `ReMouseHarvest.app` with
  `CFBundleExecutable=remouse-harvest`, icon from `assets/icon.png` via
  `sips`/`iconutil`, ad-hoc `codesign`, and a DMG with an `/Applications`
  symlink. Universal binary via `lipo` in CI. Not notarized. Needs
  Accessibility permission.
- **Linux** (`installer/install.sh`, `installer/uninstall.sh`): tarball holds
  the binary, `icon.png`, `install.sh`, `uninstall.sh`. Installs to
  `~/.local/share/remouse-harvest`, writes a `.desktop` file to
  `~/.local/share/applications` and to the Desktop folder, then starts the app
  with `nohup`. Idempotent. `REMOUSE_NO_LAUNCH=1` skips the launch.

## CI (`.github/workflows/build.yml`)

- Triggers: every push (all branches), manual dispatch. Permissions
  `contents: write`. One run per ref at a time.
- Jobs: `windows` (MSVC build, Inno via choco), `macos` (lipo universal, DMG),
  `linux` (ubuntu-22.04, X11/GL deps, `cargo test`, build, tarball). Each
  uploads an artifact. `release` needs all three, computes the tag, and runs
  `softprops/action-gh-release@v2` with fixed asset names and
  `overwrite_files: true`. Non-main branches are pre-releases and not
  "latest".
- Repo settings required: Actions enabled, workflow permissions read and write.

## Design tokens

| Token   | Hex     |
|---------|---------|
| bg      | #12161B |
| panel   | #1B2128 |
| edge    | #2A323C |
| text    | #E6EDF3 |
| muted   | #8B98A5 |
| emerald | #3DDC97 |
| amber   | #F2B544 |
| red     | #F25F5C |

App icon: emerald hexagon and a leaf mark on the bg colour, rounded square.

## Decisions

- **Record order Home → Tables → Deposit → Home** matches the run order, so a
  recording can be replayed without re-ordering.
- **Fixed asset names** on every release so the updater URL never changes.
- **Branch releases as pre-releases** so only `main` becomes "latest".
- **Windows installer is per user** to avoid UAC prompts during self-update.
- **Updater downloads only, the OS installer does the install**, so the app
  never overwrites its own running binary.

## Verified / Not verified

Verified (by the agent that wrote this):

- `release_tag` and `is_newer` and asset names: unit tests pass in a scratch crate (6/6).
- `installer/install.sh` and `uninstall.sh`: run in a temp HOME with a fake binary;
  files land, re-run is idempotent, app launch was reached, uninstall removes all files.
- `make_dmg.sh`: staging layout checked with a stub `hdiutil`.
- `build.yml` parses as YAML; `release` depends on all three build jobs.

Not verified:

- TODO: Windows installer built with ISCC and run on a Windows machine (silent update path).
- TODO: macOS DMG built on a Mac; app launches; Accessibility prompt works; universal binary runs on both architectures.
- TODO: Linux tarball from CI installs and launches on a desktop session.
- TODO: CI run end to end on GitHub: artifacts, release creation, tag name, pre-release flag.
- TODO: `check()` against the live raw.githubusercontent.com URL and `download_and_install` with a real release.
- TODO: `build.rs` branch detection on a detached HEAD and with `APP_BRANCH` set.
- TODO: icon rendering in Windows Explorer and the macOS Dock.
