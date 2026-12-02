# ReMouse Harvest

ReMouse Harvest is a desktop app (Rust + egui) that records and replays a
harvesting route: mouse and keyboard input are captured once, then played back
to walk a fixed loop through the tables and the deposit safe, and to fill
inventory slots.

Design (Figma): https://www.figma.com/design/FXPMBL0FTA7neZ0QjLZgcB

## Install

Download the installer for your system from the
[Releases page](https://github.com/jokingtim2468-max/app-again/releases).

| System  | File                              | How to install                                        |
|---------|-----------------------------------|-------------------------------------------------------|
| Windows | `ReMouseHarvest-Setup.exe`        | Run it. Installs per user, no admin rights needed. A desktop icon is always created. |
| macOS   | `ReMouseHarvest.dmg`              | Open it and drag ReMouse Harvest into Applications. The app is not notarized, so right-click, Open the first time. |
| Linux   | `remouse-harvest-linux.tar.gz`    | Extract it and run `sh install.sh`. Installs under `~/.local/share/remouse-harvest` and starts the app. |

Linux uninstall: run `sh ~/.local/share/remouse-harvest/uninstall.sh`.

Releases from `main` are the stable builds. Builds from other branches are
published as pre-releases named `v<version>-<branch>`.

## First-time setup

1. Start the app and press `-` to start recording.
2. Stand at **Home** and press `F`.
3. Walk to **Table 1**, press `F`. Repeat for each table, **Table 2** through
   **Table 6**, pressing `F` at each one.
4. Press `Enter` to finish the table route.
5. Walk to the **deposit safe** and press `F`.
6. Walk back **Home** and press `F` to close the loop.
7. Press `F7` on each inventory slot you want the route to fill.
8. Save the configuration.

Run and stop with the hotkeys: **F6** to run the route, **F8** to stop.

## Settings

Settings and logs are kept in:

| System  | Location                                  |
|---------|-------------------------------------------|
| Windows | `%LOCALAPPDATA%\ReMouseHarvest`           |
| macOS   | `~/Library/Application Support/ReMouseHarvest` |
| Linux   | `~/.config/remouse-harvest`               |



## macOS: Accessibility permission

Input capture and replay need Accessibility access. Open
System Settings → Privacy & Security → Accessibility and allow
ReMouse Harvest. Without it the hotkeys and replay do nothing.

## Updates

The app checks `version.json` on the branch it was built from. If the version
there is newer than the running app, it downloads the installer for your
system and starts it, then the app closes.

To ship an update, bump `version` in `version.json` and push. The CI workflow
builds all three platforms and publishes the release.

## Build locally

Requirements: Rust (stable), plus on Linux the X11 and GL development packages
listed in `.github/workflows/build.yml`.

```sh
cargo build --release
cargo test
```

Windows installer: install Inno Setup 6, then run
`ISCC /DMyAppVersion=<version> installer\remouse-harvest.iss` after a release build.

macOS disk image (on a Mac): `sh installer/make_dmg.sh <binary> <version> dist`.

The binary records the git branch it was built from (`build.rs`, or the
`APP_BRANCH` environment variable). The updater uses that branch to pick
releases.

## CI

`.github/workflows/build.yml` runs on every push and on manual dispatch. It
builds Windows, macOS and Linux, then publishes a GitHub release for the
branch with fixed asset names.

Actions must be enabled: Settings → Actions → Allow all actions. Under
Settings → Actions → General → Workflow permissions, choose
**Read and write permissions**, so the release job can create releases.
