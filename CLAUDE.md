# Callout Master — read this first

Windows desktop app that watches meme coins, sends BUY / TRIM / SELL signals, paper-trades every
signal and tracks wallet profit. It never trades real money on its own.

## Full project notes
The complete history (decisions, features, results, open items, versions) lives in the user's
Obsidian vault, folder `Projects/Callout Master/`, starting at `00 Callout Master - Index.md`.
If the Sandbox MCP is connected, read it with `obsidian_vault` (action `read`) before starting,
and update those notes when the project changes. If it isn't connected, `README.md` and
`docs/` in this repo cover the features and the latest backtest.

## Other projects in this repo
This repo holds many projects, one per branch (Apollo Trading, Tickbench backtester, polybot,
gold bots, game-dev model, 3D models, Sandbox MCP prompts). Check them before building something
new — list with `git branch -r`, read with `git show origin/<branch>:README.md`. The vault note
`Projects/app-again Repo - Project Map.md` describes each one.

## Rules that must not be broken
- No auto-trading of real money. Alerts only; the user trades on Axiom.
- FOMO's terms ban trading bots: never automate a FOMO account.
- Never ask for or store private keys or seed phrases; wallets are public addresses only.
- Backtests: one set of rules for live and test, no peeking at future candles, fees and price
  impact included, no tuning on coins whose ending is known. Report bad results plainly.
- Self-improvement: suggestions the user applies, PLUS (since 2026-11-12, at the user's request) the
  daily auto-improve of the swing rules (autotune.py). It may only adopt rules that beat the current
  ones on held-out charts they were not chosen on, must announce every change with its numbers, and
  must keep one-click Undo. Since 2026-11-12 the same daily run also LEARNS buy filters from the
  bot's own closed calls (learn.py) under the same guard (picked on older calls, adopted only if it
  wins on newer ones, announce, Undo); filters may only remove calls. Since 2026-11-12 (user asked
  for a bot that learns from its mistakes, misses and wins while left running) the daily run also
  learns the fast-trade SELL settings by replaying closed calls along their recorded 10s price paths
  with the live Tracker code (picked on older trades, adopted only if better on newer), and keeps a
  SHADOW book of near-miss / filtered coins traded silently; only forward shadow results that beat
  the real calls may loosen a threshold, one step at a time, never below its floor. Since v0.35 (user asked
  for auto training + auto backtest after every training) the call learners run every 6h (swing chart
  tune stays daily) and EVERY training run ends with learn.verify(): the whole bot, old vs new
  settings together, on the newest closed calls; if worse, the changes are rolled back automatically
  (reports/check-*.md, scores.jsonl). Never let anything else tune itself.

## Working on the code
- Engine: `callout_master/` (Python, standard library only). Window: `shell/` (Rust). Extension:
  `extension/`. Installer: `installer/`. Tests: `python -m unittest discover -s tests`,
  `node --test extension/tests/devwatch.test.js`.
- Release: bump `__version__` (`callout_master/__init__.py`) and `version` (`shell/Cargo.toml` +
  `Cargo.lock`), push; CI publishes `v<version>` and installed apps auto-update.
- Main work branch: `vibe-coded/busy-einstein-uns7ig` (continued from `vibe-coded/friendly-mayer-erkrk8`).
- **Release every update without asking**: after any change, bump the version and push so CI
  publishes it (standing permission from the user).
- **Direction (2026-11-11): swing trading is becoming the main income**: hold for weeks to months,
  buy lows and sell highs over and over, and catch coins before they run. Fast callouts stay as a
  side strategy. Prioritise swing features, but test any swing rule change on data first.
- Goal (2026-11-12): the bot should only call the best coins and buy/sell on time; the app will
  end up with just the Bot Calls page and the Journal. Keep improving selection and exits with data.
- Callouts cover short- and long-term coins: never rule out a coin just for being new; age-based
  filters belong only where they are needed (e.g. the fake-token filter judges coins 24h+ old).
- Obsidian notes: don't read/update them often. Update only after changes were made and then
  ~1 hour passed with no chat. Only reread this project's own notes; never search the whole vault.
