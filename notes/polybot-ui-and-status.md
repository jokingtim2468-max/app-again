# Polybot: UI spec and status (2026-11-09)
UI palette: bg #0e1113, panel #161a1d, line #262c31, ink #d9dee2, mute #7c868e, up #2fb36b, down #e0524a, warn #d9a441.
Fonts: IBM Plex Sans (text) and JetBrains Mono (numbers, tabular). Glass is used only on the sticky header. Server binds 127.0.0.1:8000.
Default timeframe is 15m (hypothesis, NOT VERIFIED). It gets chosen on in-sample 2021-2024 only; the holdout runs once.
Data hosts are blocked in the cloud session (Coinbase, Polymarket, Chainlink RPC), so no backtest numbers exist yet.

## 2026-11-09 findings (VERIFIED from Gamma API, market btc-updown-15m-1794256200)
- Settlement: Up iff the Chainlink BTC/USD 60s-TWAP over the window is >= the price at the start. It is not close vs open.
- Taker fees are on: feeSchedule rate 0.07, exponent 1, taker only. At a 50c ask, breakeven win rate is about 51.75% (formula NOT VERIFIED against a fill).
- The live market panel at the bottom shows real Polymarket books plus a Coinbase spot line (a proxy).
