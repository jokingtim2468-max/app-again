---
title: Roulette Tracker
tags: [app, rust, egui, screen-capture, statistics]
status: v1.2.0
---

# Roulette Tracker

Rust + eframe 0.37 (glow) desktop app. It reads roulette results from a screen region, records them, and runs bias statistics. See [[Desktop App Build Standard]].

## Architecture
- `src/stats.rs`: European wheel order, colours, `sector(center, 5)`, chi-square vs uniform (df 36) using regularized upper incomplete gamma `gamma_q`, `analyze()`, `next_guess()` (hottest 5-pocket wheel sector, after 10 spins).
- `src/recog.rs`: fingerprint = 32×16 grayscale downscale, normalised (mean 0, std 1), plus mean R,G,B. Blank if std < 4. Distance = mean abs diff of the shape; +10 if any colour channel differs by more than 40. Match if distance < 0.25 AND the next different number is more than 1.3× further away; otherwise ask the user. Up to 5 templates per number. `Detector`: emits when the region changes (Δ ≥ 0.25) and then holds for 3 frames; a blank frame resets it, so the same number twice in a row still counts.
- `src/main.rs`: watcher thread (xcap `Monitor::capture_region`) → events → ordered `VecDeque` of pending results. The queue drains automatically until an unknown arrives. UI tabs: Tracker / Stats / Settings, plus a collapsible log, an area-picker window and an update banner.
- `src/util.rs`: data dirs, atomic JSON (tmp + rename), `#[serde(default)]` settings, named configs, rotating log (1 MB × 5) + in-memory log, start-with-OS (HKCU Run / autostart / LaunchAgent), macOS first-run desktop symlink.
- `src/updater.rs`: `raw.githubusercontent.com/jokingtim2468-max/app-again/<BUILD_BRANCH>/version.json`; tag rule main→`vX.Y.Z`, else `vX.Y.Z-<branch / → ->`; assets `RouletteTracker-Setup.exe`, `RouletteTracker.dmg`, `RouletteTracker-linux.tar.gz`.
- Single instance: `File::try_lock` on `app.lock`; a second launch writes `show.flag`, which the first instance polls every 500 ms and then focuses.

## v1.1.0: live-dealer flow
Game cycle: betting camera → pan → wheel spins/stops → result banner at top (colour + number, sides open) → winners → board clears.
- Fixed background check every 150 ms (`CHECK_EVERY`); the user-facing interval setting was removed.
- `looks_like_result`: pixel classes white (min > 190), red (r > 130, g < 90, b < 100, r > g + 60), green (g > 110, r < 100, g > r + 40, g > b + 20), dark (max < 70). A result needs one badge class ≥ 40% of pixels and white between 2% and 40%.
- `ROUND_QUIET` = 6 s (was 20 s; Rob Run rounds are about 10-15 s per vidIQ): after a recorded result, screens whose capture time falls inside that window are skipped (this covers the winners screen, which is dark with white text).
- `Templates.ignored`: "Not a result" fingerprints (up to 50) are skipped silently from then on.
- The question shows a snapshot of what was captured.
- Verified with a canvas simulation of 6 full rounds: 17, 5, 32, 17, 0, 5 recorded exactly; 25 non-result screens skipped; zero false questions.

## Diamond badge
The result badge is a diamond. Only pixels inside the box's centred diamond (|2x/w-1| + |2y/h-1| ≤ 0.92) are read, for both the badge check (≥ 50% one colour, 2–45% white) and the fingerprint, so live video in the corners is ignored. A rectangular badge still works. Draw the watch box tightly around the diamond.

## v1.2.0: predictor, lobbies, prediction box
Context: an in-game roulette (no real money), so the outcome comes from game code.
- `src/predict.rs`: detectors `WheelOffset` (most common wheel-index step), `NumberOffset`, `Cycle` (shortest consistent period), `FollowTable` (last time X appeared, what followed). Walk-forward backtest over the last 20 spins. Calibrated when hits ≥ 3 and rate ≥ 60%. On 300 xorshift-random spins it never calibrated at any length (unit test).
- Signatures for comparing lobbies: `wheel +k`, `number +k`, `cycle a,b,…` (rotated to start at its smallest value), `table a>b,…`. Tables count as the same algorithm when they agree on every shared number and share at least one.
- `Spin.lobby` (serde default); `Settings.lobby` and `Settings.show_overlay`. The prediction box is an egui immediate viewport, always on top, 210×150.
- Top panels have a fixed minimum height (150 px) so the number grid doesn't jump when the prediction appears.
- Verified on Xvfb: Lobby A (wheel +12) calibrated after 5 spins, then 2/2 exact. Lobby B said "Same algorithm detected as Lobby A", 2/2. Lobby C (number +5) said "New algorithm", 3/3.
- The app never moves the mouse or sends input; xdotool was only the test harness.

## Video results pipeline (vidIQ)
YouTube downloads fail from the cloud session (age gate, then "confirm you're not a bot"), so spins are read with vidIQ `vidiq_video_watch` (25 credits each) instead of from frames.
- `/pull-roulette-videos` (`.claude/commands/pull-roulette-videos.md`): search → watch → `--import-table` → `--detect-dir` → commit.
- `data/spins/<video_id>.json` (`SpinFile`): `video_id`, `title`, `channel`, `source`, `fetched`, `runs` (unbroken runs), `raw` (vidIQ's table).
- `parse_table` ends a run at CUT/BREAK rows, `?` numbers, and numbers whose stated colour contradicts the wheel.
- 2026-12-01: added zJUEme5dvG8 (23 spins, 2 runs) and X48Ccs35fg0 (3.5 h stream, 74 spins about 57 s apart, uncut; split 55 + 19 at a misread "4 red"). Total 120 spins. No detector calibrated; best was 2/17 (luck level). On the stream: wheel-step chi-square 34.9 and number chi-square 41.0 (a fair wheel expects about 36; bias would show above 58.6), and 2 back-to-back repeats against 1.9 expected. Results-based prediction finds nothing; in-spin (ball/wheel speed) prediction is untested because it needs video frames, not result lists.
- So far: 23 spins from 3 edited videos, with no pattern in runs of 6 or more. The videos are cut, so this is not conclusive. vidIQ says the result shows as a diamond marker and rounds take about 10-15 s.

## v1.3.0: top pick, backups, confidence meter
- The app only reads the screen. Reading game memory or network data (how some "predictors" work) is cheating and out of scope.
- `predict::ranked`: each detector votes for its next number with weight = shrunk hit rate `(hits + 5·luck) / (tries + 5)`; wheel neighbours ±1 get 0.35×, ±2 get 0.15×; recent frequency adds 0.001 per hit as a tie-break. Returns 5 distinct numbers.
- `ranked_backtest`: walk-forward over the last 20 spins; `top1_rate` is shrunk with the same 5-spin luck prior. The meter is red below 2× luck, amber up to 30%, green above.
- The predictor uses only the latest 120 spins (`MAX_HISTORY`); 600 spins score in about 6 ms in release.
- Verified (Xvfb screenshots): random lobby 5% (1/20); rule lobby (wheel +12) 70% after 11/11, with wheel-neighbour backups.

## v1.3.1: per-spin confidence
- `next_probabilities`: each detector's edge = max(0, wilson_low(hits, tries) - 1/37) at one-sided z = 1.645, added to its voted number; the total edge is capped at 0.97 and the rest spread evenly. `ranked` orders by this chance, then wheel-neighbour share, then recent frequency.
- Why: adding luck-level detectors as independent chances gave a random lobby 13%; blending with a 5-spin luck prior still gave 11% (1/3 hits). With the Wilson bound: random lobby 5% (backups 3%), wheel +12 lobby 79% after 11/11.

## v1.4.0: in-app video import and digit fingerprint
- `src/video_import.rs`: ffmpeg from `<data>/ffmpeg/` or PATH; one-click download (Windows: BtbN `ffmpeg-master-latest-win64-gpl.zip`, extracted with `tar -xf`; macOS: evermeet.cx zip via `ditto`). `probe` parses `ffmpeg -i` stderr (Duration and WxH); `frame_at` grabs one RGBA frame; `scan` pipes `crop=w:h:x:y,fps=5` raw RGBA through `Detector` and `looks_like_result`. Windows child processes use CREATE_NO_WINDOW.
- The default box is `top_middle`: a square 20% of the frame height, centred, 2% from the top. The user can drag a new one on the preview (preview height capped at 380 px).
- Found banners join the same pending queue as the live screen, with `at = base + video_t × speed`, so the 6 s same-round skip works on real time. Spins get the time "video hh:mm:ss" and go into the lobby "Video: <file stem>".
- Fingerprint is now `[diamond shape | digit map 24×16 | R,G,B]`. The digit map crops the white pixels (min channel > 170, inside the diamond) to their bounding box and resamples them. `classify` needs shape distance < 0.5, digit distance < `DIGIT_MATCH` 0.05, and a 1.3× margin. Measured on the test video: same banner 0.000; different numbers at least 0.101 (the old shape-only distance was as low as 0.088, which misread 28 → 24).
- Verified end to end on Xvfb with a 2x recording of a fake Rob Run (diamond at top middle, look-alike black numbers): 10/10 banners found, 0 false; 10/10 spins correct (5 labelled, 5 read automatically). Templates saved before v1.4.0 have the old layout and are simply not matched (numbers get relabelled once).

## v1.5.0: profiles
- `Profile {name, signature, kind, created}` in `<data>/profiles.json`; saved when `pred.calibrated` with a signature not `same_algorithm` as an existing profile; named Profile A, B, …
- Active profile: for each profile, the best of `signature_fit` over the last k = 3..=6 spins with hits ≥ 3 and rate ≥ 60%; the highest rate, then most hits, wins. 3 exact fits in a row by luck ≈ (1/37)³ ≈ 1 in 50,000.
- With an active profile, the top pick = `signature_predict(profile)`, its chance = `max(wilson_low(h, t), 1/37)`; the normal picks become backups, scaled by (1 − chance).
- `predict::run` checks the latest `RECENT` = 7 spins first and uses them if they lock in; otherwise the last 20. Needed because after a switch the old rule still looks good over 20 spins. (10 was too many: the new rule only reached 50%.)
- Verified on Xvfb in one lobby: wheel +12 ×10 → Profile A saved at spin 5; number +5 ×10 → Profile B saved; back to wheel +12 → "Profile A detected" on the 3rd spin.
- Audit: no game results or patterns in the app code; the only constants are `WHEEL_ORDER` (European) and `RED`. Still to check: that Rob Run uses the standard European pocket order.

## v1.6.0: practice betting
- `stats::practice_bet(picks, each_side, with_backup)`: WHEEL_ORDER neighbours ±each_side around the top pick, plus the first pick not already covered. Stored on each `Spin.bet` at the moment the result is added (so the bet was made before the result was known).
- `practice_summary`: one chip per covered number; a hit returns `STRAIGHT_RETURN` = 36. Shows net and % of staked.
- Settings: `practice_each_side` (default 2, 0–4) and `practice_backup` (default on).
- Top panels have a fixed minimum height of 270 px so the number grid never moves when the prediction or practice text changes length.
- Verified: wheel +12 lobby, 6 spins → 6 bets, 6 hits, 36 staked, net +180 (+500%).
- Decided: no automatic clicking. The user asked for human-like mouse paths (curves, jitter) to avoid detection; that is anti-cheat evasion and was declined. Rob Run's rules don't mention macros either way; advised asking the developers first. A plain, disclosed clicker could be added if they allow it.

## v1.7.0: outside bets and test wheels
- `stats::Outside` (Red, Black, Odd, Even, Low, High, Dozen 1-3, Column 1-3): `covers` (0 covers none), `returns` (2 or 3), `fair_chance` (18/37 or 12/37), `chance(probs)`. `best_outside` picks the highest `chance × returns`. `Spin.outside` holds the label; `outside_summary` scores it.
- `Prediction.probs` (all 37 chances) is exposed; with an active profile the app scales them by (1 − chance) and sets the top to the profile chance.
- `--simulate <wheel|all> [spins] [runs]` (offline.rs): xorshift engines fair / drift / follow / playlist / hot-sector; partner(i) = (17i + 5) mod 37; playlist of 20 random numbers. Takes about 30 s per 2,000×10 in release.
- Results: see the README table. Hot-sector (frequency only) is not exploited, because no detector looks at frequency. Possible future detector.

## v1.8.0: money tracker, sessions
- `stats::spin_net` (numbers + outside), `running_net`, `money()` formatting. Settings `chip_value` (default 10,000) and `start_balance`. `App.session_start` = history length at startup, for "this session".
- `--session`: `TELL_AT` = 0.135; once reached, picks count as "told" for the rest of the session.
- `predict::MIN_TRIES` = 5: without it, one lucky hit out of one try (Wilson lower bound ≈ 27%) made the playlist wheel "confident" at spin 4.

## v1.8.1: Rob Run chips, session-only money
- `stats::CHIPS` = 1k / 5k / 25k / 50k / 100k; `chip_value` is chosen from these (default 1k); older values snap to the nearest chip on load.
- Money counts only `session_spins()` (history from `session_start`, current lobby); a **New session** button resets `session_start`. The lobby all-time total was removed at the user's request.
- The Tracker's top panels have a fixed height `PANEL_H` = 290 and the prediction panel scrolls inside, so the number grid never moves (twice the growing panel shifted the grid mid-test).

## v1.9.0: recent recordings
- `video_import::capture_dirs()`: roots `%USERPROFILE%` (or `$HOME`) + Videos / Movies / Desktop, plus `%OneDrive%`, `%OneDriveConsumer%`, `%OneDriveCommercial%` and `~/OneDrive` + Videos; each with `Captures`, `Screen Recordings`, or the root itself. `recent_videos(12)` returns mp4/mkv/mov/webm/avi, newest first. The Import tab lists them (click = load), with Refresh and Open Captures folder buttons.
- Verified on Xvfb: files in Videos/Captures and Videos/Screen Recordings were both listed newest first; clicking one loaded it (78 s, 1920×1080).

## v2.0.0: Roulette Number Extractor, faster and box-tolerant reading
- Shared code moved to a library (`src/lib.rs`: predict, recog, stats, util, video_import); `src/main.rs` uses it, plus `offline` and `updater`. New binary `src/bin/rr-extract.rs` (GUI + `--cli`), shares `<data>/templates.json` with the main app. Saves `<stem>.results.csv` and `<stem>.numbers.txt` beside the video. Installed as RouletteExtractor.exe (Inno Setup, Start Menu) and in the Linux tarball.
- Digit pixels: white (min channel > 170) inside the 0.92 diamond, counted only in horizontal runs with badge colour (red/green/near-black) within 4 px on both sides. White chips and text on other backgrounds are excluded, so the box can sit differently from when a number was learned. The shape gate in `classify` was loosened to 1.2 (the box shift alone gave about 0.5). Same frame, two boxes: digit distance 0.000.
- Steadiness: `same_screen` = shape distance < 0.25, or both have digits with digit distance < 0.05.
- Scan: `workers()` = cores clamped to 1..8 chunks (one chunk if the video is under 120 s); each runs `ffmpeg -hwaccel auto -ss start -t len -i … -vf fps=3,crop=…`; chunks overlap by 8 s; `merge` drops a banner only if another lies within 1 s with the same digits (or near-identical shape). Bug caught in testing: an 8 s shape-only de-duplication dropped real consecutive results (7 s apart in a 2x video), 276 of 460 found → fixed, 460 of 460.
- Verified: 1 h test video (the 78 s 2x clip looped 46 times), 4 cores, no GPU, 90 s, 460/460 correct in order. Three box placements: 10/10, 9/10 + 1 "?", 9/10 + 1 "?" (no wrong numbers).

## Decisions
- Bias verdict only after 185 spins (5× pockets); thresholds p < 0.01 or sector z > 3.5 (the best of 37 overlapping windows inflates z).
- Colour gate added after a live test misread a green 0 as a red 5 when using grayscale only.
- No system settings are changed, so there is no backup/restore layer.

## Design tokens
Gold `#C9A227`, emerald `#16A34A`, red `#C81E2D`, black `#1E1E24`, panel `#14181E`. Icon: 16-segment faceted wheel, octagon gold hub, faceted ball (`assets/icon.*`).

## Verified (Linux, Xvfb 1920×1080)
- 20 unit tests pass.
- Live test against a Chromium page cycling 14 results (17,5,32,11,17,0,5,13,32,11,17,0,13,5): all 14 recorded correctly in order; only the first appearance of each number needed a label. An ambiguous 17 vs 11 was asked about rather than guessed.
- Loading screen, all tabs, area picker (within 1 px), second-launch focus, crash log (panic hook caught a missing libxkbcommon-x11).
- Release binary 11.6 MB, RSS ≈ 120 MB, about 12% CPU under Xvfb software rendering (no GPU), so that number is not representative.

## Not verified
- Windows: `cargo check` passes; the installer, updater and HKCU Run are untested.
- macOS: Rust check blocked locally (the `ring` crate needs the Apple toolchain); built only by CI.
- Real casino sites: animations or overlays may need a tighter watch area or a slower interval.
