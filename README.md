# Roulette Tracker

Watches the part of your screen where an in-game roulette shows the winning number, records every result, detects the pattern the game uses, and predicts the next number in an always-on-top box.

**Note:** predictions only appear once a detector has proved itself on your own results. A truly random game will stay on "Calibrating…".

## Install

| OS | File (GitHub Releases) | What happens |
|---|---|---|
| Windows | `RouletteTracker-Setup.exe` | Wizard installer, per-user (no admin), Start Menu + desktop shortcut, launches when done |
| macOS | `RouletteTracker.dmg` | Drag to Applications; the first launch adds a desktop shortcut |
| Linux (test build) | `RouletteTracker-linux.tar.gz` | Unpack, run `RouletteTracker/install.sh`; adds menu and desktop entries and an uninstaller |

Releases: `main` → tag `vX.Y.Z`; any other branch → `vX.Y.Z-<branch with / replaced by ->`.

## How to use

1. **Pick watch area…**: takes a screenshot; drag a box tightly around the winning-number display, then click **Use this area**. You can also type exact coordinates in Settings.
2. **Start watching screen** (F8). A small background check looks at the area about 7 times a second. It only counts a screen as a result when it shows a **result badge**: a solid red, black or green block with a white number. Camera pans, the wheel spinning or stopped, the winners list and the board clearing are skipped. It waits for the badge's opening animation to finish before reading it.
   After a result is recorded, anything seen in the next 6 seconds (same round) is skipped.
3. The first time each number appears, the app asks **which number is it?** Click it once and it remembers how that number looks. Later appearances are added automatically. If two numbers look too alike, it asks instead of guessing. The question shows a snapshot of what it saw; if it wasn't a result, click **Not a result — ignore screens like this** and it won't ask about that screen again.
4. Keep the watch area clear of other windows, including this app.
5. **Undo last** (F9) removes a wrong entry. You can always add results by hand on the number table.
6. **Stats** shows the chi-square test, p-value, hottest wheel sector, guess hit rate versus luck, and a bar chart in wheel order.

Settings: screen and area, auto-add, "only count result badges" (on by default), start watching on launch, start with your computer, rebindable hotkeys (they work while the window is focused), named configs (save, click to load, ★ pin one to load at start, open the configs folder), updates (check now, version, branch), and buttons to open the log and data folders.

## Predictions and lobbies

The app is for a roulette game inside a video game (no real money). Game code is deterministic, and many games use simple rules that four built-in detectors look for:

| Detector | The game rule it finds |
|---|---|
| Same distance around the wheel | Ball lands a fixed number of pockets on from the last result (a physics launch with fixed strength) |
| Same number step | Each result is the last one plus a fixed amount |
| Repeating list | The game cycles through a fixed list of results |
| Follow-up table | After number X the game always gives the same number Y |

Every detector is tested honestly: it predicts each of the last 20 spins using only the spins before that one. The best detector **calibrates** once it has at least 3 correct predictions at 60% or better. That takes about 5 spins for these rules. Until then the app shows "Calibrating…". If it never calibrates, the game uses a real random number generator, which can't be predicted from results alone.

- **Top pick, backups and this-spin confidence**: after 3 spins the app shows a top pick and 4 backups, each with its chance on the next spin. Each detector adds only how much the lowest hit rate its results support (a 95% lower bound) beats luck, so lucky detectors add nothing even when they agree. The rest is spread evenly, so the chances add up to 100% and a random game stays near 2.7% (the white line on the meter). Below that, "Top pick right X of Y" shows the track record over the last 20 spins. Without a pattern it says the picks are best guesses only.
- **Always-on-top prediction box**: a small window that stays above the game and shows the top pick, the backups and the confidence meter. Turn it on or off on the Tracker tab; closing the box turns it off.
- **Profiles (one lobby, several game algorithms)**: when a pattern locks in, the app saves it as a profile ("Profile A: same distance around the wheel"). It keeps checking the latest spins against every saved profile; once one has predicted 3 spins in a row it shows "Profile A detected" and predicts with it straight away, without recalibrating. A new algorithm is checked on the latest 7 spins first, so it locks in and becomes "Profile B" within about 6 spins of a switch. Profiles are listed on the Stats tab, where you can delete one. They are stored in `profiles.json` in the data folder.
- **Practice betting (no clicking)**: before every spin the app records a practice bet of one chip each on the top pick, its wheel neighbours (2 on each side by default) and the most likely backup that is not already covered. When the result comes in it scores the bet at real payouts (35 to 1). The Tracker tab shows the next practice bet and the running total: bets, hits, chips staked, net and return. A fair wheel averages −2.7% over time, so only a result clearly above 0% shows a real edge. Settings → Practice betting changes the number of neighbours and the backup. The app never clicks or places bets.
- **Outside bets**: the Tracker tab shows the chance of every outside bet on the next spin (red/black, odd/even, 1-18/19-36, the three dozens and the three columns) next to its fair chance; bets more than 2 points above fair are highlighted. Practice mode also places the outside bet with the best expected return each spin (one chip, paid 1 to 1 or 2 to 1) and keeps its own total.
- **Money tracker (this session only)**: practice bets are counted in Rob Run chips. Pick the chip per bet in Settings → Practice betting ($1k, $5k, $25k, $50k or $100k; default $1k) and optionally a starting balance. The Tracker tab and the always-on-top box show this session's practice profit (since the app opened); **New session** starts the count again. The Stats tab charts this session's balance with its best and worst points.
- **Nothing is preset**: the detectors are general rule types; every value they use (which distance, which step, which list) is learned from your own spins. The only built-in numbers are the standard European wheel order and which numbers are red.
- **Lobbies**: each lobby keeps its own spins. Type a name and click **Start new lobby**, or pick one from the list. Once a lobby calibrates, the app says **Same algorithm detected as …** or **New algorithm: different from …**.
- The Stats tab shows every detector's score for the current lobby.
- The app never moves the mouse or presses keys. It only reads the watch area.

## Import a recorded video (in the app)

Open the **Import video** tab:
1. Click your recording in **Recent recordings**. The app lists the newest videos in Videos\Captures (Xbox Game Bar, Win + Alt + R), Videos\Screen Recordings (Snipping Tool), Videos, and the same folders in OneDrive. **Open Captures folder** opens that folder. You can also drag the video file onto the window, or paste its path and click **Load**.
2. A frame from the video appears with a gold box at the **top middle**, where Rob Run shows the result. If the result is elsewhere, drag a new box around it.
3. Pick the video's speed (1x, 1.5x or 2x) so the round timings are real, then click **Extract & train**.
4. The app scans the whole video (5 frames per second), finds every result banner, asks you once for each number it has not seen before (with a snapshot), reads the rest itself, and records every spin in a lobby called "Video: <file name>". The predictor and confidence meter train on them straight away.

Reading video needs **ffmpeg**. If it is not installed, the tab offers a one-time download into the app's data folder (Windows and macOS; on Linux, install it with your package manager).

## Roulette Number Extractor (separate program)

A small standalone program, `rr-extract` (installed as **Roulette Number Extractor**), that only pulls the winning numbers out of a recording:
1. Click the video in **Pick a video** (Captures, Screen Recordings and Videos are listed), drag it onto the window, or paste its path.
2. Check the gold box (top middle by default; drag a new one if needed) and the playback speed.
3. **Extract winning numbers.** It reads numbers it already knows and asks once for each new one (with a snapshot); learned numbers are shared with Roulette Tracker.
4. **Save numbers next to the video** writes `<video>.results.csv` (spin, video time, real time, number, colour) and `<video>.numbers.txt` (comma list). **Copy numbers** puts the list on the clipboard.

Long recordings are fast: the video is split into chunks scanned at the same time (one per CPU core, up to 8), decoded by the graphics card where possible, checking 3 frames a second. On a 4-core machine with no graphics card, one hour of video took 90 seconds (460 of 460 results correct), so 10 hours takes about 15 minutes; more cores or a graphics card make it faster. Command line: `rr-extract --cli <video> [speed] [x y w h]`.

## Collecting results from videos

`data/spins/` holds roulette results pulled from Rob Run videos, one JSON file per video, split into unbroken runs of consecutive spins.

- In Claude Code, run `/pull-roulette-videos <search phrase or YouTube links> [max videos]`. Claude searches YouTube with vidIQ, has vidIQ watch each video and list every spin (25 vidIQ credits per video), saves the results into `data/spins/`, tests them and commits. Only the results are stored, never the videos.
- `roulette-tracker --import-table <table.md> <video_id> <out.json> [title] [channel]` turns a spin table into a data file. Cuts, unreadable numbers and colour mismatches start a new run.
- `roulette-tracker --detect-dir data/spins` runs the pattern detectors on every run of 6 or more spins.
- `roulette-tracker --detect 24,22,11,30` tests one list of numbers.

The numbers are read by an AI from the video and can contain misreads. Trust a pattern only once it holds on a second, separate video.

## Test wheels (does the bot find a hidden edge?)

`roulette-tracker --simulate all 2000 2` plays 2,000 spins on each test wheel (2 runs each) through the real predictor and practice bets. The wheels: `fair` (control), `drift` (25% of spins land 12 pockets on from the last), `follow` (30%: each number has a secret partner), `playlist` (70% of spins follow a secret list of 20), `hot-sector` (5 pockets twice as likely). Results from v1.7.0:

| Wheel | Top pick right | Number bets | Outside bets |
|---|---|---|---|
| fair | 2.4–2.7% | −7.1%, −0.1% | +3.8%, +2.5% (luck) |
| drift | 25% | +122%, +124% | +42%, +46% |
| playlist | 15% | +92%, +76% | +15%, +17% |
| follow | 7.5% | +25%, +29% | +6%, +11% |
| hot-sector | 3% | +13%, +6% | −11% |

The bot finds and uses every habit that links one spin to the next, even when most spins are random. A pure frequency bias (hot-sector) is too faint for it; the Stats tab's bias test is the tool for that.

## Session replay (when does it start telling me?)

`roulette-tracker --session <wheel|all> [spins] [seed]` plays one short session spin by spin: 3 warm-up spins, then each spin's top pick, its chance, the outside bet, chips won or lost and the running total. A line marks the spin where the top pick first reaches 13.5% (5× luck); from there the bot "tells you" for the rest of the session. Example (60 spins, two seeds): the fair wheel never starts telling you; drift started at spin 40 / 8 and hit 6 of 21 / 14 of 53 exactly (luck: 0.6 / 1.4); playlist started at spin 28 / 24 (6 of 33 / 11 of 37).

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
