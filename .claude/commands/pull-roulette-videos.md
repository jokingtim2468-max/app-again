---
description: Find Rob Run roulette videos, extract every spin with vidIQ, and save the results into data/spins/
argument-hint: [search phrase, or YouTube links/IDs] [max videos, default 3]
---

Collect roulette spin results from YouTube videos into this repo so the pattern detectors can test them.

Input: $ARGUMENTS
- If it contains YouTube links or 11-character video IDs, use exactly those videos.
- Otherwise treat it as a search phrase (default "rob run roulette") and pick the videos most likely to contain long, uncut roulette sessions.

Steps:

1. **Find videos** (search only): call `vidiq_youtube_search` with the phrase, `type: ["video"]`, `limit: 15`. Prefer full streams and videos whose title or description says they sat at the roulette table; skip videos that are mostly driving, looting or PvP. Skip any video ID that already has a file in `data/spins/`. Take at most the requested number (default 3). Tell the user which videos you picked and that `vidiq_video_watch` costs 25 vidIQ credits each, before starting.

2. **Extract spins**: for each video call `vidiq_video_watch` with this prompt:
   > This video shows the roulette table in the PC game Rob Run. List EVERY single roulette spin result in order, from the first to the last, without skipping any. The result is shown in a diamond-shaped banner and by the ball on the wheel. For each spin give: the video timestamp when the result appears, the winning number (0-36), its colour, and confidence. If the video cuts, skips time, or the players leave the table between two spins, insert a row that says CUT. If you are unsure of a number write '?' rather than guessing. Markdown table with columns: #, timestamp, number, colour, confidence. After the table, state the typical number of seconds between consecutive results.

   Poll `vidiq_job_poll` until each job completes. While waiting, schedule a check with `send_later` instead of sleeping.

3. **Save into the repo**: write each job's `analysisText` to a scratch file, then run:
   ```
   ./target/debug/roulette-tracker --import-table <scratch file> <video_id> data/spins/<video_id>.json "<title>" "<channel>"
   ```
   (`cargo build` first if the binary is missing.) The importer splits the spins into unbroken runs at CUT rows, unreadable numbers and colour mismatches, and keeps the raw table in the file.

4. **Test**: run `./target/debug/roulette-tracker --detect-dir data/spins` and report, per video, the spin count, the unbroken runs, and whether any detector calibrated.

5. **Commit and push** the new `data/spins/*.json` files to the working branch with a message naming the videos.

Rules:
- Store only the extracted results, never the video files themselves (they belong to their creators and are large).
- The numbers are read by an AI from the video, so state that they can contain misreads; a pattern is only trusted once it holds on a second, separate video.
