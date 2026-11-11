# Polybot: UI spec and status (2026-11-09)
UI palette: bg #0e1113, panel #161a1d, line #262c31, ink #d9dee2, mute #7c868e, up #2fb36b, down #e0524a, warn #d9a441.
Fonts: IBM Plex Sans (text) and JetBrains Mono (numbers, tabular). Glass is used only on the sticky header. Server binds 127.0.0.1:8000.
Default timeframe is 15m (hypothesis, NOT VERIFIED). It gets chosen on in-sample 2021-2024 only; the holdout runs once.
Data hosts are blocked in the cloud session (Coinbase, Polymarket, Chainlink RPC), so no backtest numbers exist yet.

## 2026-11-09 findings (VERIFIED from Gamma API, market btc-updown-15m-1794256200)
- Settlement: Up iff the Chainlink BTC/USD 60s-TWAP over the window is >= the price at the start. It is not close vs open.
- Taker fees are on: feeSchedule rate 0.07, exponent 1, taker only. At a 50c ask, breakeven win rate is about 51.75% (formula NOT VERIFIED against a fill).
- The live market panel at the bottom shows real Polymarket books plus a Coinbase spot line (a proxy).

## Research results (VERIFIED: params/insample_grid.json, params/holdout_result.json)
- In-sample 2021-2024 on Coinbase 1m with a TWAP proxy, 50c reference ask, 7% fee rate. Picked 5m with RSI 35 / BB 1.5: 49,420 trades, 55.67% WR, PF 1.17.
  15m was weaker in-sample (best PF 1.20 but on far fewer trades and less PnL), so 5m was chosen, contrary to my prior.
- Holdout 2025-01-01 to 2026-11-08, run ONCE: 25,305 trades, 55.09% WR, PF 1.14, +$1,691 (flat $1), max DD $38.32.
- Ask sweep (PF): 50c 1.144, 52c 1.056, 54c 0.974, 56c 0.898, 60c 0.762, 70c 0.490. The edge is gone at an ask of 54c or more.
- NOT VERIFIED: real asks at the turn open, the Coinbase-vs-Chainlink TWAP basis, fill depth, and the fee formula. The paper loop measures these.

## Venue comparison (started 2026-11-09)
- Kalshi KXBTC15M rule (VERIFIED, rules_primary): Yes iff the 60s-avg BRTI before close >= the 60s-avg BRTI before open. Close-vs-open, not a window TWAP. Quadratic fee.
- The recorder logs real asks at every turn open: Polymarket 5m/15m and Kalshi 15m. The report is `python -m polybot.compare`.
- First live signals: two 5m DOWN signals, both skipped because asks were 60c and 57c (above breakeven). A tiny sample, but it suggests the market often prices our side above 50c at the open.

## UI update 2026-11-10
- Live market chart is now 1-second candlesticks built from real Coinbase trades (polybot/ticks.py, /api/candles). Seconds with no trades are left empty.
- Chart overlays: dashed open line, amber running-average line (what settlement tracks), last-price tag, and a "what it takes to flip" readout.
- Anti-vibe pass: stat tiles became one flat strip; market panel is the elevated hero (radius 10, deeper shadow); reference panels radius 4; grain overlay; one staggered load animation; glass only on the header and the stop dialog; browser confirm() replaced by a dialog; dot-joined stat string removed.
- Colors unchanged, plus --low #13171a and --hero #1b2124.

## Desktop app (2026-11-10)
- v0.2.0: native Rust window (shell/, tao + wry on the system WebView2; no Electron) that starts the Python engine (backend\PolybotBackend.exe) and stops it on close.
- Installer: Inno Setup wizard, per-user install. Auto-update checks GitHub Releases on open and on close. A release is built whenever polybot/version.py changes (keep shell/Cargo.toml version equal).

## v2 bots: PPO + evolution on real Polymarket prices (2026-11-11)
- Data: 272 days (2026-02-12 to 2026-11-10) of closed 5m BTC markets, ~78k turns, real ~1/min prices + official outcomes (polybot/dataset.py).
- Round 1 (15 gens, 4 price bands x 4 bots): best validation bot 35-55c PF 1.85, +$94.85. First clean test (2026-09-17 to 11-10): roster PF 0.94, -$10.13 at 2c spread; -$48.27 with fills delayed one point. FAILED. (params/evo/test_result_round1.json)
- Round 2 (worst-of-3-period fitness, min 300 trades): only 35-55c passed. Second look (contaminated): PF 0.98, -$7.98; delayed fill -$90.44. FAILED. (params/evo/test_result_round2.json)
- Conclusion: no edge after fees/spread at 1-minute decisions. Apparent edge disappears when fills are delayed, meaning it is a speed effect. 35-55c bot runs paper-only; live locked.
- Activity log: logs/activity-YYYY-MM-DD.jsonl (JSON Lines), /api/activity.
- Desktop: custom frameless window (own title bar), centred logo + real-milestone progress bar loading screen, installer always creates desktop shortcut and launches on finish.
