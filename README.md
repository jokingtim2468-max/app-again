# ReMouse Harvest

ReMouse Harvest is a desktop app (Rust + egui) that records and replays a
harvesting route: mouse and keyboard input are captured once, then played back
to walk a fixed loop through the tables and the deposit safe, and to move
harvested plant bags into the safe.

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

Deposits need no calibration: the app finds your bag by itself.

1. Start **ROB RUN.exe** in windowed or borderless mode. Exclusive fullscreen is
   not supported, because the app reads the game window as it is drawn.
2. Start the app and press `-` to start recording.
3. Stand at **Home** and press `F`.
4. Walk to **Table 1**, press `F`. Repeat for each table, **Table 2** through
   **Table 6**, pressing `F` at each one.
5. Press `Enter` to finish the table route.
6. Walk to the **deposit safe** and press `F`.
7. Walk back **Home** and press `F` to close the loop.
8. Save the configuration (Setup tab, **Save as config**).

Run and stop with the hotkeys: **F6** to run the route, **F8** to stop.

## How deposits work

At the safe, the app finds the **BAG** title of your bag panel in the game
window, works out where each bag cell is from that title, and clicks every
harvested plant bag into the safe with the click button from Settings. It
checks the bag at each deposit, and again if a click leaves a plant bag behind
(up to three passes). Then it closes the safe with **Esc** (change the key under
Settings, Safe).

If the BAG title cannot be seen, nothing is clicked, the safe is closed, and the
Run tab says why. Keep the bag panel on screen at the deposit.

The game window has to be open and not minimised. The app checks for it before
a run starts and before each deposit. If it is missing, the run stops with
"ROB RUN.exe isn't open (or is minimised). Start the game, then press Start."
The Run tab shows **Game window: found (W x H)** or **Game window: not found**,
refreshed every 2 seconds.

The app only copies pixels from the game window. It never reads or writes the
game's memory. Deposits need Windows: on macOS and Linux the run still plays
the route, but a deposit clicks nothing and says so.

### Anti-AFK (optional)

Settings, **While waiting for regrow**, has an anti-AFK option. Off by default.
When it is on, the replay taps **A** then **D** (120 ms each) every 90 seconds
during the regrow wait, so the character ends where it started. Stop ends it
straight away. The interval can be set in the same section.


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
