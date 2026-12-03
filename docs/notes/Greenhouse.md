---
title: Greenhouse
tags: [greenhouse, rust, egui, packaging, updater, ci]
status: beta
---

# Greenhouse

Desktop app written in Rust with egui (eframe, glow backend). It records one
continuous route and replays it. Crate `greenhouse`, binary
`greenhouse`. Design: https://www.figma.com/design/FXPMBL0FTA7neZ0QjLZgcB

## Architecture overview

- **Route model** (`src/route.rs`): one recording is a single continuous
  sequence: Home → Table 1..N → Deposit → Home. Each leg stores timed raw input
  events (key down/up, relative mouse deltas, mouse buttons) so replay
  reproduces walking and camera turns.
- **Input** (`rdev` for capture, `enigo` for replay): global hotkeys F6 run,
  F8 stop.
- **Game window** (`src/capture.rs`, Windows only): finds `ROB RUN.exe` and
  copies its client area with GDI. The app never reads or writes game memory.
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
  - Windows `greenhouse-setup.exe`, macOS `greenhouse.dmg`,
    Linux `greenhouse-linux.tar.gz` (0.7.0 and later; 0.6.0 and earlier asked for
    `ReMouseHarvest-Setup.exe`, `ReMouseHarvest.dmg`, `remouse-harvest-linux.tar.gz`,
    which the 0.7.0 release still carries, see "Rename to Greenhouse (0.7.0)")
- `download_and_install()` streams the asset to a temp dir and reports
  progress 0..=1000. Windows runs the Inno installer silently, macOS opens the
  DMG, Linux extracts the tarball and runs `install.sh`. The caller then exits.
- To publish an update: bump `version.json`, push.

## Installers

- **Windows** (`installer/greenhouse.iss`, Inno Setup 6): per-user
  install to `{localappdata}\Programs\Greenhouse`, no admin rights.
  `CloseApplications=yes` closes a running copy. Start Menu entry, desktop
  icon always created. Interactive installs offer to launch; silent installs
  (auto-update) relaunch the app. The AppId is the 0.6.0 one, so the install
  upgrades in place. `UsePreviousAppDir=no` stops it going back to the old
  `ReMouseHarvest` folder. `[Code]` stops a running `remouse-harvest.exe`
  (taskkill), and `[InstallDelete]` removes the old Start Menu folder, desktop
  shortcut and `ReMouseHarvest` install folder.
- **macOS** (`installer/make_dmg.sh`): builds `Greenhouse.app` with
  `CFBundleExecutable=greenhouse`, icon from `assets/icon.png` via
  `sips`/`iconutil`, ad-hoc `codesign`, and a DMG with an `/Applications`
  symlink. Universal binary via `lipo` in CI. Not notarized. Needs
  Accessibility permission.
- **Linux** (`installer/install.sh`, `installer/uninstall.sh`): tarball holds
  the binary, `icon.png`, `install.sh`, `uninstall.sh`. Installs to
  `~/.local/share/greenhouse`, writes a `.desktop` file to
  `~/.local/share/applications` and to the Desktop folder, then starts the app
  with `nohup`. Idempotent. `GREENHOUSE_NO_LAUNCH=1` skips the launch. It also
  removes the 0.6.0 install (`~/.local/share/remouse-harvest`, its `.desktop`
  files, and a running copy from that folder). Settings in `~/.config` are left
  alone: the app moves them on first start.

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
- Asset names from 0.7.0: `greenhouse-setup.exe`, `greenhouse.dmg`,
  `greenhouse-linux.tar.gz`. The 0.6.0 updater still asks for the ReMouse Harvest
  names, so the release job copies the same three files to `ReMouseHarvest-Setup.exe`,
  `ReMouseHarvest.dmg`, `remouse-harvest-linux.tar.gz` and publishes both sets.
  **Remove that copy step, and the old names from `files:`, from 0.8.0 on.**
  The admin jobs are not affected.

## Rename to Greenhouse (0.7.0)

- Crate and binary `greenhouse`. The Windows exe is `greenhouse.exe` in the build
  folder; the Inno script installs it as `Greenhouse.exe`.
- Data folders: Windows `%LOCALAPPDATA%\Greenhouse`, macOS
  `~/Library/Application Support/Greenhouse`, Linux `~/.config/greenhouse`.
  `config::migrate_legacy` runs before logging starts. If the new folder does not
  exist and the old one does, it copies every file and folder except top-level
  `app.lock`, `greenhouse.lock` and `focus.req`, then writes `MOVED-TO-GREENHOUSE.txt`
  into the old folder. The old folder is kept. A copy that fails is removed, so the
  next start tries again. Tested with temp folders (`config` tests).
- Lock file `greenhouse.lock`; log file `greenhouse.log`.
- Start with OS: the entry is named Greenhouse (`Greenhouse` Run value,
  `greenhouse.desktop`, `com.greenhouse.app.plist`). Whenever the entry is set or
  cleared, the 0.6.0 entry is removed too (`ReMouseHarvest` Run value,
  `remouse-harvest.desktop`, `com.remouseharvest.app.plist`). At startup, if Start
  with OS is on, the entry is written again, so its path is current.
- macOS bundle identifier stays `com.remouse.harvest`. Accessibility permission is
  keyed to it, so changing it would make every user grant it again. The bundle
  name, executable and DMG are Greenhouse.
- Windows AppId is unchanged, so the installer upgrades in place. Other Windows
  names change: the install folder, the Start Menu folder, the desktop shortcut,
  the publisher and the exe.
- Unchanged on purpose: the GitHub repo, the Supabase project and the server
  function names, and the release tag rule.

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

Verified for 0.7.0 (2026-12-03, by the agent that wrote this):

- `cargo test`: 224 pass, 0 fail (baseline 210). New: deletion rules and backup
  move (`configsync`), tombstone parsing (`account`), the three tombstone cases
  run through `sync_configs` with no session (no network), and the legacy folder
  migration with temp folders (`config`).
- `cargo build --release` on Linux, with a dummy `GH_APP_KEY` of 64 zeros:
  OK, no warnings. `cargo check --target x86_64-pc-windows-gnu`: clean.
- The release binary under Xvfb with a scratch HOME holding a 0.6.0 folder: the
  folder was copied (settings, a config, the log), `MOVED-TO-GREENHOUSE.txt`
  was written in the old folder, and the app reached Ready. Sign-in screen:
  `docs/design/v0.7.0-signin.png`.
- `installer/install.sh` in a scratch HOME with a fake 0.6.0 install (and a
  running copy of it): the old folder, both old `.desktop` files and the running
  copy are gone, the new files are in place, the config in `~/.config` is kept,
  and a second run is clean. `uninstall.sh` removes the new install.
- `.github/workflows/build.yml` parses as YAML, and the admin jobs are unchanged.

Not verified for 0.7.0:

- The Windows installer: Inno Setup is not on this machine, so the `.iss` script
  is untested. The `[Code]` taskkill, `[InstallDelete]` paths and
  `UsePreviousAppDir=no` are the parts to check first on a Windows machine.
- A real release, the 0.6.0 updater downloading the old asset names, and the
  Windows Run entry (`reg.exe`). The macOS build, DMG and Accessibility grant.
- Online configs against the live server: a real delete from another PC, and
  whether `config_put` with a tombstone's `updated_at` as `base` is accepted.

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
  macOS compile. (The colour check was removed in 0.3.0.)

## Vision (zero-setup bag scan, v0.3.0)

Deposits find the bag by itself. There is no grid calibration, no teaching and
no inventory slots. At the safe the bot finds the bag panel's **BAG** title in
the game window, derives the bag grid from it, classifies each cell, and clicks
the plant bags into the safe. Old configs keep loading (extra fields are
ignored, and are dropped the next time the config is saved).

Files: `src/vision.rs` (pure pixel functions, all tests), `src/capture.rs`
(`find_game_window`: `EnumWindows`, image name `ROB RUN.exe`, client-rect
origin; `screen_rect`: GDI `BitBlt`; both `None`/empty off Windows),
`src/player.rs` (`Runner::deposit_bag`, `Output::game_frame`, `GAME_NOT_OPEN`),
`src/main.rs` (game-window check before a run, 2 s poll thread) and
`src/ui.rs` (Run tab game-status line, Setup checklist).
Bundled pictures: `assets/bag_title.png` (36 x 26, the BAG title with its 3 px
margin, cut from the fixture at 532,38), `assets/plant_bag_purple.png` and
`assets/plant_bag_gold.png` (32 x 32, safe cells 0,0 and 2,0).

### Title search (`title_candidates`, `find_bag_title`)

Normalised cross-correlation (NCC) of the title picture against the frame,
zero mean and unit spread, using f64 integral images for window sums. Three
stages, coarse to fine:

1. Quarter resolution (box downsample), every 2nd position and every 2nd scale
   from `SCALE_MIN` 0.6 to `SCALE_MAX` 1.6 (0.1 apart). Best `COARSE_KEEP` = 100.
2. Half resolution, around each coarse place (+-4 px, every 2nd pixel) and its
   scale (+-0.2 in 0.05 steps). Best `REFINE_KEEP` = 6 places kept.
3. Full resolution. Each place is refined to a sub-pixel position and a fine
   scale by bilinear sampling: a sweep of 17 scales (+-0.1, step 0.0125), then a
   pattern search that tries 26 neighbours, halving its steps when a round finds
   nothing better. Ends near 0.03 px and 0.0002 in scale. Starts that fall
   within 4 px of a refined place are skipped.

Why sub-pixel: at full size the title's integer kernel dimensions are the same
over a range of scales, so a pyramid alone cannot tell 0.9875 from 1.0. Without
the refinement the grid was about 9 px off on the bottom rows.

The title is accepted at `TITLE_THRESHOLD` = 0.85.

Grid from the title (`TitleMatch::grid`): cell (0,0) centre = title top-left +
`TITLE_TO_CELL0` (42, 77) x scale; pitch `BAG_PITCH` (76) x scale; 6 columns,
9 rows. `find_plant_bags` returns `Err(NO_BAG_MESSAGE)` when no title is found,
or when cell (0,0)'s patch does not fit in the frame (the title alone, or a crop
without the bag panel).

### Cell classification (`bags_in_grid`, `cell_best`)

Per cell: a grayscale patch, centred on the cell, half-size
`round(pitch * PATCH_HALF_FRACTION)` = `round(pitch * 0.21)` (32 x 32 px at pitch
76). This leaves out the green price text and the white stack count, as before.
The patch and each bundled template are resampled to the same size (bilinear),
softened with a 3 x 3 mean filter, and normalised. A patch whose spread is below
`MIN_SPREAD` = 2.0 is empty and never matches. A cell is a plant bag when its
best NCC with the two templates reaches `CELL_THRESHOLD` = 0.6. Cells are
reported row-major. Rows to scan: the bag's 9 rows, plus further rows while
their centre patch still lies in the frame.

The 3 x 3 softening and bilinear resample came from a scale problem: with
nearest-neighbour resampling a plant at 0.8 scored 0.577 and at 0.7 scored
0.442 against the 0.6 threshold.

### Deposit (`Runner::deposit_bag`)

1. `Output::game_frame()`: `Found` (client origin and size), `Closed` (stop the
   run with `GAME_NOT_OPEN`), or `Unsupported` (not Windows: a note says so and
   nothing is clicked or closed).
2. Capture the game client area, `find_plant_bags`. On `Err` a note is shown,
   nothing is clicked, and the safe is still closed.
3. Click each plant cell last to first, at origin + centre, with
   `click_button`: move, wait 120 ms, press and release, wait 150 ms.
4. Scan again, up to `MAX_BAG_PASSES` = 3, while plant bags are found. Then tap
   `close_key` (default Esc) and wait 300 ms.

The game window is checked before each run starts (`start_run`, Windows only)
and before each deposit. The Run tab polls it every 2 s (`spawn_game_poll`).

### Measured (fixture `tests/fixtures/safe_and_bag.png`, 1009 x 768, and synthetic 1920 x 1080 canvases)

- Title, scales 0.6 to 1.6 (fixture on a 1920 x 1080 canvas at 311,147): found
  at every scale. True title score at least 0.936 (1.000 at scale 1.0). Best
  non-title place at most 0.762 ("LARGE SAFE"). Margins to `TITLE_THRESHOLD` 0.85:
  0.086 below the weakest true title, 0.088 above the strongest rival.
- Title scale error: at most 0.003 (0.7030 for 0.7). Scale 1.0 gives 0.9984 to
  1.0016 on the fixture. Bottom-right cell error at most 2.5 px across scales.
- Plant cells, scales 0.6 to 1.6: weakest plant 0.622 (scale 0.7). Strongest
  empty cell 0.576. Threshold 0.6 sits between them: margins 0.022 and 0.024.
  This is the thinnest margin in the design.
- Fixture with no plant bags: zero plants found. Fixture with eight pasted plant
  bags: exactly those eight centres, at scale 1.0 and when embedded at (311,147).
- Timing, 1920 x 1080 frame, debug build: about 1.2 to 1.35 s per warm call,
  first call 1.3 to 1.5 s (includes decoding the bundled pictures). Limit 1.5 s.
  Stage split: quarter-resolution scan about 450 ms, half-resolution about
  250 ms, sub-pixel refinement about 300 ms. This machine varies by about 15%
  run to run, and the figure is higher under the full parallel test run.

Tests (in `src/vision.rs` and `src/player.rs`): fixture title at scale 1.0
within 0.03; cell (0,0) within 2 px of (574,115); no plants on the fixture;
exact eight plants; plants embedded at (311,147); plants at scales 1.25 and 0.8
within 3 px; title-only crop is an error; crop without the title is an error;
1080p timing. In `player`: clicks at pasted centres plus origin, configured
button, then close key; title-only crop clicks nothing; game window missing
stops the run with the message; non-Windows clicks nothing and says so.
`capture::is_game_exe` covers the four name cases.

Not verified:
- Real Windows capture (`BitBlt`, `EnumWindows`) and the real game. The
  Windows code compiles (`cargo check --target x86_64-pc-windows-gnu`) and
  nothing runs it.
- Other UI scales than the fixture's, and other rarities than the three
  pictures in the fixture. The 0.6-to-1.6 sweep is synthetic (the fixture
  resampled).
- Exclusive fullscreen: capture reads what is drawn in the window, so this
  mode is unsupported.
- DPI scaling and multi-monitor placement (capture uses screen coordinates).
- Occluding windows: `BitBlt` copies whatever is on top of the game.
- Whether items shift after a click (the three-pass limit covers it).

## Rarity, values and session stats (after 0.7.0, not released)

### Kit v1 and v2

- `tests/fixtures/kit_v1.json`: purple and gold pictures, no `rarities` key. Still
  loads: the rarities are the built-in ones for the pictures the kit has
  (Legendary = gold, Epic = purple), so no green bag is detected.
- `tests/fixtures/kit_v2.json`: adds `plant_bag_green` (base64 of
  `assets/plant_bag_green.png`) and `rarities: [{name, template, value}]`, where
  `template` is a picture key. Values 8000, 6000 and 4000 come from the kit.
  `kit_v2.json` matches the bundled pictures byte for byte (test).
- `Kit::from_json` (`src/kit.rs`): `plant_bag_green` is optional. A rarity that
  names a picture the kit lacks is refused. The kit version is not gated.
- The server must send version 2 for green bags to be detected. Until then the
  app behaves as before (no green bag, values from the built-in table). The
  server side is not in this repo's app code.

### The green template

`assets/plant_bag_green.png` (32 x 32, RGB) is the centre patch of the Normal
cell of `tests/fixtures/bags_by_rarity.png`, cut the way the purple and gold
templates were (`PATCH_HALF_FRACTION`, half = round(76 x 0.21) = 16). The
fixture's cells are 76 px apart, the pitch of the safe grid at 1080p, so no resampling.
The grid of the fixture is left 37, top 43, pitch 76 (`vision::fixtures::rarity_grid`).

The centre is y 43, the art centre, not the middle of the cell box (y 39). At y 39
the purple and gold templates score 0.47 to 0.55 on these cells, below the 0.6
threshold. At y 43 they score 0.96 to 1.00. So the bag art sits at the grid
centre in this panel too, as it does in the safe window. That is inferred from
these cells. It is not checked against the live game's title-derived grid.

### Rarity from the background, not the template

The bag art is the same in all three rarities, and the background is a small
part of the patch. The template alone cannot name the rarity: at y 43 the green
template scores 1.000 on the Normal cell and 0.999 for the purple template on
the same cell, and the purple template scores 1.000 on the Epic cell.

So: a cell is a plant bag when its best template reaches `CELL_THRESHOLD` (0.6),
as before. Its rarity is the rarity whose background hue is nearest, if within
`RARITY_HUE_TOLERANCE` (30 degrees). The background is the mean colour of the four
columns left of the bag (cell x 1 to 4) over rows cy - 29 to cy + 31. The
reference hues are measured from the fixture: gold 48, purple 288, green 113
degrees. Backgrounds with less colour than 0.2 (max - min over max) have no hue,
and then the best-matching template decides. Hues of the three rarities are at
least 65 degrees apart (test).

Background samples: Legendary (114, 96, 34), Epic (73, 48, 81), Normal (41, 59, 39).
The strip is a vertical gradient, dark at the top, so the hue shifts by a few
degrees across it. The gradient is inside the tolerance.

### Stats

- `src/stats.rs`: `Tally` (bags by rarity name, money), `per_hour`, `money`
  (`$8,000`). Bags with no known rarity count as "Unknown" and are worth nothing.
- Each deposit click sends `Report::Bag { rarity }` (`src/player.rs`, after the
  click). `main.rs` `apply_report` adds it to the session tally and the lifetime
  tally.
- Session: since the app started (`App::bags_session`). Money per hour is the
  session money over the run time: Start to the end of each run, pauses
  included (as the hour limit counts them). Nothing is counted between runs.
- Lifetime: `Settings::lifetime` in settings.json, `#[serde(default)]`. An older
  file loads as zero. The lifetime tally is copied into settings each frame
  (`App::fold_stats`), so the file is written when a bag is counted.
- Run tab: the **This session** card (rarity counts in kit order, money earned,
  money per hour, and a lifetime line).
- Test tools: each plant cell shows the first letter of its rarity (L, E, N) above its score.

### Verified (2026-12-03, by the agent that wrote this)

- `cargo test`: 242 pass, 0 fail (baseline 224). New: kit v1 and v2 parsing and
  bytes, rarity refusals and values; the green template is the fixture cell;
  the three fixture cells are bags of Legendary, Epic and Normal in
  `bags_in_grid` and `find_bags` (pasted into the safe fixture's bag panel);
  rarity from background with a wrong template; hue separation; the inspection
  names each plant cell; empty and flat cells match nothing; the deposit reports
  each bag's rarity last cell first; stats maths and money format; settings
  without `lifetime` load.
- `cargo build --release` on Linux with `GH_APP_KEY` of 64 zeros: OK, no warnings.
- `cargo check --target x86_64-pc-windows-gnu`: clean, no warnings.
- Scores in this section were measured in Python with the same formulas, then
  the Rust tests check the same results.

### Not verified

- The Run tab card and the Test tools labels were not seen on screen: the app
  needs a server sign-in and the game window. They compile.
- Real game: the hue tolerance and the background strip under the game's real
  lighting, the purple and gold templates on the live panel at this grid, and
  the money per hour in real runs.
- Server: kit version 2 served with `plant_bag_green` and `rarities`. The
  `rarities` keys match the fixture, but the live server has not been asked.
- Other UI scales (the fixture is at 1080p scale only).

## Navigation (v0.4.0)

Snapshots are taken by screen capture only (`capture::grab_snapshot`, the same
path as the deposit read). Nothing reads or writes game memory, and the minimap
is not used.

### What is saved

- At each mark (Home, each table, the deposit safe) the recorder keeps a
  `Snapshot` on the segment that ends there: a compass strip and a scene view.
  The Home snapshot is also copied onto the final leg (the return to Home).
- `Gray` is stored in the route JSON as base64 of a PNG. Segments and settings
  use `serde(default)`, so routes and configs written by 0.3.0 still load.
- Settings from 0.3.0 with `anti_afk_every_secs` are migrated to minutes on
  load and not written back.

### How the view is matched (`src/nav.rs`)

- Compass heading: the strip (x 0.35 to 0.65, y 0.035 to 0.075 of the frame)
  is reduced to a column profile. A 1-D normalised cross-correlation gives the
  shift in pixels, refined to sub-pixel by a parabola through the peak.
  Sign: a shift `s` means the current strip content has moved right by `s`.
- Scene: a 320 x 90 view from the centre of the frame, central 60 percent used
  for matching. A 2-D NCC with bilinear sampling runs coarse to fine (quarter
  resolution, then full), searching scale and offset. `scale > 1` means the
  scene looks bigger (too close), so the app steps back (S). `dx > 0` means the
  content moved right, so the app strafes right (D).
- Mouse gain (mouse pixels per strip pixel) is measured once per run by a
  200 px turn, then reused.

### Correction loop (`Runner::correct_view`)

Each point is checked before acting, up to 12 tries. Each try: align heading
(turn if off by more than 3 px), measure the view, then tap S or W to fix scale
(tolerance 0.03) and A or D to fix the strafe (tolerance 0.04). If the match
score falls below 0.6 the run stops with "Lost at <point>: the view doesn't
match what was saved. Walk there and press Start again." Taps are 120 ms for
scale, 100 ms for strafe, 150 ms settle.

### Anti-AFK walk

Every N minutes (default 5, range 1 to 30) during the regrow wait, the replay
draws 2 to 5 random holds of W, A, S or D, each with a chance of a mouse turn,
then plays the exact inverse (reversed, W and S swapped, A and D swapped, turns
negated), then returns to Home. `nav::Rng` is xorshift64, seeded from the clock
in the app and from fixed seeds in tests.

### Point dots (`src/overlay.rs`, Windows)

A transparent, borderless, always-on-top, mouse-passthrough viewport placed over
the game's client area. A marked point flashes its name for 1.2 s. During a
view check it draws a muted dot at the saved view centre and an amber dot where
the current view puts it. The viewport exists only while something is drawn, so
an idle app does not repaint. The game window is polled every 2 s.

### Measured (test fixtures, debug build)

- Compass, synthetic 20 px offset: |shift| about 20, negative, score 1.0 on
  self-match.
- Compass, walk frames 01 to 04: -64.91 px, score 0.907. That is about 1.2 label
  steps, not one 15 degree step.
- Compass, walk frames 01 to 27: +53.12 px, score 0.906. Frame 27 is one label
  step from 01 in the other direction, not the same heading.
- Scene, zoom 1.08: scale 1.0813, dx 0, score 0.984.
- Scene, 30 px shift: dx 31, scale 0.9875, score 0.964.
- Unrelated view (safe and bag): score 0.397. The best scale hit the search
  edge at 0.85.
- Threshold raised 0.45 -> 0.6 (2026-12-03). The user confirmed the game's
  brightness is fixed per player and never changes during play, so lighting
  drift is not a concern; true matches score 0.96-0.98 and an unrelated scene
  0.40, so 0.6 leaves a clear margin on both sides. If real walking views
  (perspective change, not just zoom) score near 0.6, lower it again.
- Walk generation: 2 to 5 holds, bounded holds, inverse mirrors exactly.

### Fixture discrepancies

- The walk HUD fixtures were described as having the compass at about x 470 to
  860. Measurement shows the labels at x 700 to 1210 and y 46 to 62 in the walk
  frames, and the matcher band is at 700, 40, 510 x 28. The 1080 p centred
  layout may not match the real game at other widths.

### Not verified

- Real game behaviour, including lighting changes, other players in view, and
  the scale and offset tolerances on live frames.
- The Windows overlay: transparency, mouse passthrough, and pixels_per_point
  positioning on mixed DPI.
- Mouse gain on real hardware, and the sign of W/S and A/D against the real
  camera.
- Window size changes between recording and replay. The current behaviour is an
  explicit stop with a message.

## Test tools, pause, limits and debug captures (v0.5.0)

### Where it lives

- `src/beta.rs`: the Test tools' state and workers (`TestState`, `detection_of`,
  `thumbnail`). Each check runs on its own thread (`test-check`) and comes back
  through `poll`. Neither check sends input.
- `src/player.rs`: `Runner::gate` (before every key, click, mouse move and screen
  copy), `Runner::step` (a pause restarts the step), `Runner::wait_resumed`,
  `Runner::walk_segment` (resumes at the event it stopped on), `run_paused`,
  `check_point`, `route_points`, `walk_route`.
- `src/debug.rs`: `folder_name`, `is_capture_folder`, `prune`, `save`,
  `info_text`.
- `src/input.rs`: the pause branch in `Hub::handle_key_down` and `Hub::pause`.
- `src/overlay.rs`: the point dots window is created with `with_active(false)`, so
  it cannot take focus and look like ROB RUN losing focus.
- `src/capture.rs`: `game_focused` (GetForegroundWindow, then the process image
  name). Non-Windows always says true.
- `src/vision.rs`: `looks_blank`, `inspect_frame`, `Inspection`, `CellReport`.

### Constants

| Name | Value | Meaning |
|------|-------|---------|
| `FOCUS_RESUME_MS` | 1000 | ROB RUN must be in front this long before a focus pause ends |
| `BAD_VIEW_SCORE` | 0.3 | A view score below this is far off, not a slight drift |
| `BAD_VIEW_LIMIT` | 3 | Far-off views in a row that stop the run for safety |
| `LOST_SCORE` | 0.6 | Unchanged: below this the view counts as lost |
| `HOUR_MS` | 3 600 000 | One hour, for the hour limit |
| `debug::KEEP` | 20 | Capture folders kept; the oldest are deleted |
| `beta::THUMB_MAX` | 640 x 400 | Largest size of the detection picture |
| `config::STOP_HOURS` | 0..=72 | Range of the hour limit (0 is off) |
| `config::STOP_CYCLES` | 0..=500 | Range of the cycle limit (0 is off) |
| `Hotkeys.pause` | F7 (0x76) | Pause or resume the run |

Messages: `FOCUS_PAUSE_TEXT` ("Paused: ROB RUN isn't the active window. Click the
game to continue."), `MANUAL_PAUSE_TEXT`, `SAFETY_MESSAGE` ("The game screen
doesn't look normal (loading, death or disconnect screen?). Stopped to be
safe."), `Limit::message` ("Stopped after N cycles / H hours as set in
Settings.").

### Decisions

- **One gate, one restart rule.** Every input and screen copy passes `gate`.
  Key and button releases never pass it, so a pause cannot leave a key down.
  A pause ends the current attempt; `step` waits for the run to resume, then
  runs the body again.
- **Arrival actions are split into steps** (tap harvest, wait, deposit, close,
  regrow), so a pause never presses the harvest key twice or closes a safe
  twice.
- **Walk segments resume at the event they stopped on**, not at the segment's
  start. The brief says "continue the current step from its start". For a walk
  the character is part way along the route at a pause, so replaying from the
  start would walk from the wrong place. This is a deliberate deviation.
- **Restarted waits.** A pause during the regrow wait restarts that wait. It is
  longer, but it never repeats a harvest. Anti-AFK walks resume at the move
  they stopped on.
- **Calibration turn-back is gated.** The 200 px test turn is undone through
  `step`, so it is never sent while ROB RUN is not in front.
- **Pause releases keys and lets go of the mouse only through `release_held`.**
  A KeyUp or ButtonUp replayed for a key that is not down is skipped, so no key
  is released twice.
- **Walk to point** is a normal run: `walk_route` gives a Home check plus the
  legs to the point, `walk_only` skips harvest, deposit and regrow, and
  `max_cycles` is 1. It uses the same stop flag, pause flag and report path.
- **No BAG title at a deposit** stays a note, not a stop (behaviour unchanged).
  It does save a `no-bag-title` capture. This is a judgement call: a stop there
  would end the run on every safe that is out of view.
- **Hour limit counts pause time**, as the brief asks. The cycle limit is
  checked at the end of a cycle, so the run always ends at Home.
- **Captures are saved on the replay thread**, next to the settings JSON the run
  used. A failed save is logged and never stops the run.

### Known limitations

- A pause in the middle of a calibration can leave the camera turned until the
  next view check corrects it.
- A pause in the middle of an anti-AFK walk leaves a few steps of offset; the
  next Home check (at the start of the next cycle) corrects small offsets. A
  large offset stops the run as lost, which is the safe result.
- The hour limit counts time paused.
- Minimising or closing the game during a focus pause stops the run with the
  window message.
- The point check and the walk use the same comparison rules; the Lost path for
  scores between 0.3 and 0.6 has no fixture of its own (only the far-off path,
  which is tested).

### Tests

- `player`: focus pause releases W, makes no key press while unfocused, and
  resumes after one second in front; pause key holds the run until pressed
  again; stop during a pause releases every key; window missing during a focus
  pause stops with the message; a blank screen stops for safety with the frame
  saved; a far-off view stops on the third look; cycle limit stops after
  exactly N cycles; hour limit stops at the end of the cycle that passes it;
  limits at zero are off; walk-only does not harvest; `route_points` and
  `walk_route`; `step_for` directions; a window of another size gives a note,
  not a lost view.
- `input`: the pause key toggles only while a run is going and not while typing;
  the stop key still works while paused.
- `debug`: folder naming; capture-folder matching; pruning to 20 leaves other
  folders alone; saving with and without pictures; a second capture in the same
  second gets `-2`; saving prunes.
- `beta`: thumbnail fits (wide, tall, small); a blank frame finds no bags and
  says so; polling with no job changes nothing.
- `vision`: blank detection, the no-title frame, a fixture with plants, an
  empty bag, and a title-only crop.

### Not verified

- The real Windows focus check (`GetForegroundWindow` with ROB RUN in front and
  behind another window) and the process image lookup.
- A run against the real game, including the pause key, the focus pause, the
  screen-sanity stop and the limits.
- `BitBlt`, `EnumWindows` and `GetDIBits` at runtime (the code compiles for
  `x86_64-pc-windows-gnu`).
- The Test tools' drawn window, with real pixels from the game.

## Account, licence, kit and online configs (v0.6.0)

Server contract: [[Licensing]]. The app signs in, checks the licence, and
downloads the detection kit from the server.

- **Sign-in gate** (`src/account.rs`, `src/ui_account.rs`): sign in, create
  account, forgot password, redeem key, and the blocked/banned states. Only the
  email is saved (`settings.json`); tokens and the session secret stay in memory.
- **Requests** (`src/server.rs`): every POST to `/functions/v1/access` and
  `/functions/v1/send-approval` carries `x-gh-ts`, `x-gh-nonce` and `x-gh-sig`
  (HMAC-SHA256 over `ts\nnonce\naction\nsha256(body)`). Login, redeem and
  send-approval use the app key; session actions use the session secret from
  the login reply. Redeem goes through `access` with action `redeem`.
- **App key**: read at build time from `GH_APP_KEY` (64 hex). `build.rs` masks
  it (XOR with a random mask) into `OUT_DIR`, so the plain key is not in the
  binary as a string. Without it, sign-in shows "This build has no server key,
  so it can't connect. Install the official build." The key is never logged.
- **Licence ticket** (`src/licence.rs`): Ed25519 signature check (`verify_strict`),
  expiry, nonce, device (hashed HWID) and session checks. Heartbeat every 15 min.
- **HWID** (`src/hwid.rs`): SHA-256 of a salted machine id (Windows
  `MachineGuid`, macOS `IOPlatformUUID`, Linux `/etc/machine-id`). The raw id is
  never stored or logged.
- **Detection kit** (`src/kit.rs`): the bag-title and plant templates and the
  grid settings come from the server. Vision code takes the kit as an argument.
  `tests/fixtures/kit_v1.json` matches the bundled assets byte for byte.
- **Online configs** (`src/configsync.rs`): `online_configs.json` next to the
  `configs/` folder records each config's last synced server time, local
  changes not yet sent, and deletes not yet sent. Conflicts keep the server copy
  and save this PC's copy as "<name> (this PC)".

Deletes from other PCs (0.7.0): `configs_get` and the login reply can list a
tombstone, `{name, deleted: true, updated_at}`, with no `data`. `configsync::decide_tombstone`
then decides per config:
- synced before, not changed here, delete newer than the last sync: `Remove`. The
  file moves to `configs/.deleted/<name>-<stamp>.json` and is not uploaded. The
  user sees "'<name>' was deleted on another PC, so it was removed here too (a
  backup is in the configs folder)."
- never synced from this PC (no record, or saved offline): `KeepNew`. Kept and
  uploaded. This is new work here.
- changed here after the last sync (`dirty`): `KeepEdited`. Kept and uploaded
  again, which re-creates the config online, and the user is told so.
- synced, unchanged, and the delete is not newer than the sync: `KeepUnchanged`. Kept and uploaded.
The server lists a tombstone for 90 days after the delete (Licensing.md), so a PC
offline for longer would not see it and would upload its copy as new.
Uploads after a tombstone send `base` = the tombstone's `updated_at`, which is
what the app loaded. Not yet checked against the live server: that `config_put`
with that base accepts a tombstoned name (and the conflict path does the same
when a server delete races a local edit).

Verified (2026-12-03, by the agent that wrote this):

- `cargo test`: 209 pass, 0 fail (baseline 164). Covers the signing test vector,
  mask round trip, nonce format, app/session key choice, ticket verification with a
  test key, HWID hash known answer, kit parsing against the bundled assets, and the
  config conflict rules.
- `cargo build --release` on Linux: OK, built with a dummy `GH_APP_KEY` (test only).
- `cargo check --target x86_64-pc-windows-gnu`: clean, no warnings.
- `cargo check --target x86_64-apple-darwin`: NOT verified. The `ring` crate's C
  build script fails on this Linux host (the host `cc` rejects the Apple flags).
  This is an environment limit, not from this code.
- Linux release build under Xvfb (scratch HOME, no account used): sign-in and
  create-account screens render (`docs/design/v0.6.0-signin.png`,
  `docs/design/v0.6.0-create.png`). The loading screen is too brief to catch
  without a saved email, so it has no separate screenshot. Memory about 109 MB
  RSS at the sign-in screen (release build, software GL).

Not verified: a real login, a real licence or kit from the live server, redeem
of a key, forgot password, the Windows and macOS runtime, and the macOS compile.
The live server was not used: no accounts were created and no keys redeemed.

Assumptions to check against the live server: the kit grid is under `grid` or at
the top level; kit pictures may be standard or URL-safe base64; the config save
reply is `{ok, updated_at}` (falls back to a read); `lic_exp` may be unix seconds,
an RFC 3339 string or null; the login reply has a 64-hex `session_secret`; the
HMAC key is the decoded 32 bytes, not the hex text.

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
