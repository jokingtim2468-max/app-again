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
7. Set up the bag scan (Setup tab, **Bag scan**). It clicks every harvested
   plant bag in your bag into the safe at each deposit:
   - Open the **Large Safe** and your **Bag** side by side. Set **Columns** and
     **Rows** for the bag (6 and 9 for the usual layout).
   - Click **Calibrate grid**. Hover the **centre** of the top-left bag cell and
     press `F7`. Then hover the **centre** of the bottom-right bag cell and press
     `F7` again.
   - Hover a harvested plant bag in your bag and press `F9` to teach it. Teach
     one for each rarity (up to four), so purple, gold and green bags all match.
   - Click **Save bag scan** to keep it in the loaded config. A new route is
     saved with it by **Save as config**.
8. Or, the older way: press `F7` on each inventory slot in the safe. Configs
   with slots and no bag scan keep working this way.
9. Save the configuration.

Run and stop with the hotkeys: **F6** to run the route, **F8** to stop.

After a bag scan the replay closes the safe with **Esc** (change it under
Settings, Bag scan).

### Anti-AFK (optional)

Settings, **While waiting for regrow**, has an anti-AFK option. Off by default.
When it is on, the replay taps **A** then **D** (120 ms each) every 90 seconds
during the regrow wait, so the character ends where it started. Stop ends it
straight away. The interval can be set in the same section.

### Match threshold

Settings, **Bag scan**, sets how closely a cell must look to a taught plant bag
(default 0.6). Raise it if empty cells get clicked; lower it if plant bags are
skipped.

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
