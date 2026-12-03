# Greenhouse

Greenhouse is a desktop app (Rust + egui) that records and replays a
harvesting route: mouse and keyboard input are captured once, then played back
to walk a fixed loop through the tables and the deposit safe, and to move
harvested plant bags into the safe.

Design (Figma): https://www.figma.com/design/FXPMBL0FTA7neZ0QjLZgcB

## Install

Download the installer for your system from the
[Releases page](https://github.com/jokingtim2468-max/app-again/releases).

| System  | File                              | How to install                                        |
|---------|-----------------------------------|-------------------------------------------------------|
| Windows | `greenhouse-setup.exe`            | Run it. Installs per user, no admin rights needed. A desktop icon is always created. |
| macOS   | `greenhouse.dmg`                  | Open it and drag Greenhouse into Applications. The app is not notarized, so right-click, Open the first time. |
| Linux   | `greenhouse-linux.tar.gz`         | Extract it and run `sh install.sh`. Installs under `~/.local/share/greenhouse` and starts the app. |

Linux uninstall: run `sh ~/.local/share/greenhouse/uninstall.sh`.

Upgrading from ReMouse Harvest (0.6.0 or earlier): the new installer replaces it.
Your settings, configs and logs are copied to the Greenhouse folder on first start,
and the old folder is kept with a note saying where they went.

Releases from `main` are the stable builds. Builds from other branches are
published as pre-releases named `v<version>-<branch>`.

## Account and licence (0.6.0)

The app needs an account and a licence. Create an account (email and a
password of at least 10 characters), confirm the email link, then sign in. A new
account asks for a key the first time: type the key from your purchase, and it
works once, on that account.

- **One PC per licence link.** The first PC is linked at its first sign-in. A
  new PC gets "Confirm this PC": the app emails a link, and it only works when
  you click it on the same network the PC is on.
- **VPN.** If your internet address changed (a VPN or proxy), turn it off and
  try again.
- **One session at a time.** Signing in somewhere else ends the session here at
  its next check (every 15 minutes), and the macro stops.
- **Signed in on this PC.** Only your email is remembered. Your password is asked
  every time the app opens, and tokens are kept in memory, not on disk.
- **Detection kit.** The bag pictures, the bag values and the bag-scan settings
  come from the server at sign-in and are kept in memory only. Without them the
  macro cannot start. Kit version 2 adds the green (Normal) bag and the bag
  values; version 1 kits still load, with the built-in values and no green bag.
- **Licence.** Settings shows your tier and when it ends. Sign out there.

## Online configs (0.6.0)

Saved configs sync across your PCs while you are signed in. A config saved here
is uploaded at once. If you are offline, it is kept on this PC and uploaded at
your next sign-in. Deleting a config deletes it here and online.

A config deleted on another PC is removed here too at your next sign-in. Its copy
moves to the `configs/.deleted` folder, so nothing is lost. If you changed the
config here after the last sync, this PC's copy is kept and uploaded again instead.

If the same config was changed on two PCs, the online copy keeps its name, and
this PC's version is saved as "<name> (this PC)". Nothing is lost.

Configs still open the same way from the configs folder, and the folder button
stays in Settings.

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

### Bag rarity and value

Each plant bag is one of three rarities, and each rarity has a value per bag:

| Rarity    | Shown by                  | Value  |
|-----------|---------------------------|--------|
| Legendary | gold background           | $8,000 |
| Epic      | purple background         | $6,000 |
| Normal    | green background          | $4,000 |

The rarity comes from the background colour behind the bag, not from the bag
picture: the bag art is the same for all three. The values come from the kit.

The **This session** card on the Run tab counts the bags clicked into the safe
since the app started, by rarity, with the money they were worth and the money
per hour of run time. The line under it gives the lifetime totals, which are
saved in settings and carry on from one start of the app to the next.

The game window has to be open and not minimised. The app checks for it before
a run starts and before each deposit. If it is missing, the run stops with
"ROB RUN.exe isn't open (or is minimised). Start the game, then press Start."
The Run tab shows **Game window: found (W x H)** or **Game window: not found**,
refreshed every 2 seconds.

The app only copies pixels from the game window. It never reads or writes the
game's memory. Deposits need Windows: on macOS and Linux the run still plays
the route, but a deposit clicks nothing and says so.

### Anti-AFK (optional)

Settings, **Anti-AFK**, has an option to move a little during the regrow wait.
Off by default. When it is on, every 5 minutes (set the interval in the same
card, 1 to 30 minutes) the replay takes a short random walk: 2 to 5 random
**W**, **A**, **S** or **D** holds, sometimes with a mouse turn. It then walks
the same steps back in reverse, and returns to **Home**. Stop ends it straight
away.

### Navigation checks (visual correction)

At each mark (Home, each table, the deposit safe) the app saves a small picture
of the compass strip and the scene around the character. On replay, before it
acts at that point, it compares the live view with the saved one. If the
heading is off, it turns the mouse to line it up. If the scene looks too big or
too small, it steps back or forward. If the scene is shifted sideways, it
strafes. If the view no longer matches at all, the run stops with a message
saying where it lost the view. Settings, **Visual checks**, turns this off.

Point dots (Windows only) draw a transparent overlay on the game window while a
point is being checked: a muted dot where the saved view is centred and an
amber dot where the current view puts it. Each marked point also flashes its
name briefly. The overlay ignores the mouse and is turned off in Settings, under
**Visual checks**. Keep the game windowed or borderless for the dots to line up.


### Test tools (Setup tab)

The Test section on the Setup tab checks the game as it is now. It needs a
config loaded and the game window found. Nothing is clicked or moved, except
**Walk to point**.

- **Test safe detection now** reads the bag panel once and opens a window with
  the frame. The BAG title is boxed in amber, plant bag cells are outlined in
  leaf green with the first letter of their rarity and their score, and the other cells show their best
  score in muted text. The line under it says how many plant bags were found, the lowest
  plant score and the highest non-plant score.
- **Test point check** picks a point (Home, T1, T2, and so on, or Safe) and
  compares the view now with the view saved for that point. It shows the
  heading shift in pixels, the sideways shift, the scale, the score against the
  lost threshold, and what a real run would do next: forward, back, left,
  right, turn or none.
- **Walk to point** walks from Home to the chosen point, lines the view up, and
  stops there. It does not harvest, deposit or regrow. It uses the same replay
  and stop path as Start, so **F8** stops it.

### Pausing and safety stops

**Pause** (the pause key, **F7** by default, or the Pause button on the Run tab)
releases every key and button and waits. Press the key again, or **Resume**, to
carry on. The pause key only works while a run is going.

The run also pauses by itself when ROB RUN.exe is not the active window. It
releases every key, shows "Paused: ROB RUN isn't the active window. Click the
game to continue.", and carries on once the game has been in front for one
second. It continues the step it was in from its start.

The run stops, and says so, in these cases:

- The screen looks blank (a loading, death or disconnect screen): the frame is
  nearly one colour.
- Three views in a row are far from the saved view (score below 0.3). The
  message is "The game screen doesn't look normal (loading, death or disconnect
  screen?). Stopped to be safe."
- The game window goes away, even while the run is paused.
- The view no longer matches the saved one ("Lost at T2: ...").

Each of these stops also saves a debug capture (see below).

### Limits

Settings, **Limits**, can stop a run by itself. **Stop after** sets a number of
hours, and **or after** sets a number of cycles. 0 means no limit. The run
finishes the current cycle at Home, then stops with "Stopped after N cycles as
set in Settings." (or hours). Pauses count towards the hours.

### Debug captures

When a run stops on an error or a safety check, the app saves a folder:

    <data folder>/debug/2026-12-03_14-05-09_lost/

Each folder holds `info.txt` (why it stopped, the point, the scores, the
settings it ran with, the app version and branch), `frame.png` (the game window
at the stop, when it could be copied) and `reference.png` (the saved view for
the point, when there is one). The folder name is the local time and a short
reason: `lost`, `safety`, `window-missing`, `error`, or `no-bag-title` (the
BAG title was not found at a deposit; nothing was clicked). Only the newest 20
folders are kept.

Open the folder from the error message on the Run tab, or with **Open debug
folder** under Settings, Startup and files.


## Settings

Settings and logs are kept in:

| System  | Location                                  |
|---------|-------------------------------------------|
| Windows | `%LOCALAPPDATA%\Greenhouse`              |
| macOS   | `~/Library/Application Support/Greenhouse` |
| Linux   | `~/.config/greenhouse`                    |



## macOS: Accessibility permission

Input capture and replay need Accessibility access. Open
System Settings → Privacy & Security → Accessibility and allow
Greenhouse. Without it the hotkeys and replay do nothing.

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

Signing in needs the app key of the build. Set `GH_APP_KEY` to its 64 hex
characters when you build (`build.rs` masks it into the executable). Without it
the app opens, but the sign-in screen says this build can't connect.

Windows installer: install Inno Setup 6, then run
`ISCC /DMyAppVersion=<version> installer\greenhouse.iss` after a release build.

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
