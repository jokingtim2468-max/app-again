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
  F8 stop. F7 is used during setup: it records an inventory slot, or sets a
  bag grid corner while calibrating. F9 teaches a plant bag template.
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
- Whole app, 2026-12-02: `cargo test` 55/55 pass; `cargo check --target x86_64-pc-windows-gnu` clean.
- Linux debug build under Xvfb, driven with xdotool: loading screen, Run (ready, harvesting,
  regrow countdown), Setup, Settings, Log all render (screenshots in `docs/design/`).
  F6 starts and F8 stops (stop took 18 ms). Recording -, F, tables, Enter, F, F works.
  Memory about 125 MB RSS (debug build with software GL).
- Update check could not reach GitHub from the build sandbox (proxy TLS), failed gracefully.
- Not verified: replay into the real game, any Windows/macOS runtime behaviour,
  the colour check (Windows only), macOS compile.

## Vision (bag scan, v0.2.0)

Replaces clicking every inventory slot with F7. At each deposit the bag grid is
scanned and every plant bag is clicked into the safe. Old configs with slots
and no bag scan keep the slot behaviour.

Files: `src/vision.rs` (pure pixel functions, all tests), `src/capture.rs`
(screen rectangle: GDI on Windows, `None` elsewhere), `src/player.rs`
(`deposit_bag`, `Output::capture`), `src/main.rs` and `src/ui.rs` (calibration,
teaching, Setup card).

Calibration (Setup, Bag scan):
- Columns and rows (default 6 x 9, range 2..=12 and 2..=20).
- F7 on the centre of the top-left cell, then F7 on the centre of the
  bottom-right cell. `Grid::from_corners`: pitch = (br - tl) / (count - 1).
- `Grid` stores the centre of cell (0,0), the pitches, cols and rows. Cell
  (c, r) is centred at `left + c * pitch_x`, `top + r * pitch_y`, rounded.

Teaching: F9 with the cursor over a cell learns that cell's centre patch as a
grayscale `Template` (up to `MAX_TEMPLATES` = 4, one per rarity in practice).

Matching, per cell:
1. Patch = the centre 42% of the cell: a square with half-size
   `round(pitch * 0.21)` either side of the cell centre (32 x 32 px at pitch 76).
   This keeps out the green price text (top-left, ends ~19% down the cell) and the
   white stack count (bottom-right, from ~70% across; "10" is the widest), so a bag
   matches the same with or without a price and with any count 1-10. Proven by
   `match_ignores_price_text_and_stack_count_1_to_10` (score unchanged to 1e-6 for
   every count, with and without price); the old 0.25 patch fails that test.
   Fixture margin after the change: plant bags >= 0.979, other safe cells <= 0.273,
   bag items (ammo, plates, grenades, pills, syringes) <= 0.401, threshold 0.6.
   This leaves out the price text (top-left) and the stack count (bottom-right).
2. Grayscale: `0.299 R + 0.587 G + 0.114 B`, rounded.
3. Resample the patch to the template size (nearest neighbour).
4. Normalise to zero mean and unit spread. Spread below `MIN_SPREAD` = 2.0
   means a flat (empty) cell, which never matches. This removes the brightness
   and most of the rarity tint.
5. Score = normalised cross-correlation with each template, in -1..=1. The cell
   score is the best template score. A cell is a plant bag when it reaches the
   threshold (`Settings::match_threshold`, default `DEFAULT_THRESHOLD` = 0.6).

Scan and click (`Runner::deposit_bag`):
- Capture the grid bounds (cell 0 centre minus half a pitch, to the last cell
  plus half a pitch). Find the plant cells in row-major order.
- Click them last to first. If items move towards the start of the bag when one
  leaves, the cells still to click do not move.
- Per click: move to the centre, wait 120 ms, click the configured button,
  wait 150 ms, and report `Deposited`.
- Scan again, up to `MAX_BAG_PASSES` = 3 scans. Stop early when a scan finds
  nothing. Then tap the close key (default Esc, `Settings::close_key`) and wait
  300 ms.
- No screen capture (not Windows): a warning is logged and nothing is clicked.

Anti-AFK (`Runner::wait_regrow`, `Runner::nudge`): only during the regrow wait,
only when `anti_afk` is on. Every `anti_afk_every_secs` (default 90) the replay
holds A for 120 ms, then D for 120 ms. The schedule is fixed from the start of
the wait, so 300 s with 90 s gives nudges at 90 s, 180 s and 270 s. Keys held by
a nudge are released by the replay's usual release on stop. This is plain
enigo key input. Nothing is randomised and nothing tries to look human.

Measured on `tests/fixtures/safe_and_bag.png` (1009 x 768, 2026-12-02):
- Safe grid: cell 0 spans x 30..104, y 78..152, pitch 76 px (edges every 76 px
  on both axes), 6 x 9 cells. Centre of cell (0,0) = (67, 115).
- Bag grid: cell 0 spans x 537..611, y 78..152, pitch 76, 6 x 9. Centre (0,0) =
  (574, 115).
- Template from safe cell (0,0). Lowest score on the 8 plant bags: 0.955.
  Highest score on any other safe cell: 0.306. Highest score on any bag grid
  cell (ammo, grenades, armour plates, pills, syringes): 0.476. The threshold
  of 0.6 sits between them. The bag grid margin (0.12) is the one to watch on
  real screens.
- A template from the yellow (legendary) bag matches all 8 purple and yellow
  bags in the safe (test).

Not verified:
- Real Windows screen capture (GDI `BitBlt`/`GetDIBits`) and the real game.
- Multi-monitor layouts: capture uses `GetDC(0)` with the rectangle in screen
  coordinates. Negative coordinates are not tested.
- DPI scaling: the grid is calibrated in screen pixels, so calibrate at the
  resolution the game runs at.
- The effect of the rarity tint and the purple glow on other rarities than the
  three in the fixture.
- Whether items shift after a click (the three-scan limit covers it, but a real
  bag has not been checked).

## Design (anti-vibe polish pass, v0.1.0)

Figma first draft: https://www.figma.com/design/FXPMBL0FTA7neZ0QjLZgcB (agent sketch).
The polished design lives in code (`src/ui.rs`); screenshots in `docs/design/menu-v0.1.0.png`.

- Palette from the grow room: soil `#11130F` bg, panel `#191C16`, raised `#21251D`,
  edge `#2C3227`, top-edge highlight `#3A4233`, text `#ECEFE6`, muted `#8F9886`,
  leaf green `#7BD389` (ready/visited), grow-lamp amber `#E8A93B` (current/waiting),
  clay red `#E5604D` (stop/errors).
- Removed tells: ALL-CAPS eyebrow labels, middle-dot meta strings, identical bordered cards.
- Elevation: level 1 flat panels (radius 6, no border); level 2 hero card (radius 12,
  shadow 0/6/20, 1px highlight top edge); header is translucent "glass" chrome with a
  light bottom edge (egui has no backdrop blur); modal windows radius 14, shadow 0/12/40.
- Type: proportional font for words, monospace for every number, timer and hotkey.
- One motion moment: a faceted sprout grows from the head of the loading bar.
- App-specific features: live route strip (Home, T1..T6, Safe, Home; hex nodes go green
  when passed, amber on the current one) and a faceted regrow countdown ring.
- Copy: empty states tell you exactly what to do in game ("stand on your Home spot and press -").

Test results, v0.2.0 (bag scan, anti-AFK): `cargo test` 79/79 (55 earlier, 24
new: 15 in `vision`, 8 replay in `player`, 1 settings). `cargo check
--target x86_64-pc-windows-gnu` clean, no warnings. `cargo build` (debug) clean.

Not verified:

- TODO: Windows installer built with ISCC and run on a Windows machine (silent update path).
- TODO: macOS DMG built on a Mac; app launches; Accessibility prompt works; universal binary runs on both architectures.
- TODO: Linux tarball from CI installs and launches on a desktop session.
- TODO: CI run end to end on GitHub: artifacts, release creation, tag name, pre-release flag.
- TODO: `check()` against the live raw.githubusercontent.com URL and `download_and_install` with a real release.
- TODO: `build.rs` branch detection on a detached HEAD and with `APP_BRANCH` set.
- TODO: icon rendering in Windows Explorer and the macOS Dock.
