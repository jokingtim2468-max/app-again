# Callout Master — read this first

Windows desktop app that watches meme coins, sends BUY / TRIM / SELL signals, paper-trades every
signal and tracks wallet profit. It never trades real money on its own.

## Full project notes
The complete history (decisions, features, results, open items, versions) lives in the user's
Obsidian vault, folder `Projects/Callout Master/`, starting at `00 Callout Master - Index.md`.
If the Sandbox MCP is connected, read it with `obsidian_vault` (action `read`) before starting,
and update those notes when the project changes. If it isn't connected, `README.md` and
`docs/` in this repo cover the features and the latest backtest.

## Rules that must not be broken
- No auto-trading of real money. Alerts only; the user trades on Axiom.
- FOMO's terms ban trading bots: never automate a FOMO account.
- Never ask for or store private keys or seed phrases; wallets are public addresses only.
- Backtests: one set of rules for live and test, no peeking at future candles, fees and price
  impact included, no tuning on coins whose ending is known. Report bad results plainly.
- Self-improvement = suggestions the user applies, never silent self-tuning.

## Working on the code
- Engine: `callout_master/` (Python, standard library only). Window: `shell/` (Rust). Extension:
  `extension/`. Installer: `installer/`. Tests: `python -m unittest discover -s tests`,
  `node --test extension/tests/devwatch.test.js`.
- Release: bump `__version__` (`callout_master/__init__.py`) and `version` (`shell/Cargo.toml` +
  `Cargo.lock`), push; CI publishes `v<version>` and installed apps auto-update.
- Main work branch: `vibe-coded/friendly-mayer-erkrk8`.
