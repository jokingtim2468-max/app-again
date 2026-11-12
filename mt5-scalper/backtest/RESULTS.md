---
tags: [mt5, backtest, eurusd]
---
# Backtest results: EURUSD M1, 50,000 bars (2026-09-24 to 2026-11-12)
Sandbox backtester (no look-ahead, SHA-verified), data exported from MetaQuotes-Demo, 0.8-pip spread.
Dollar figures are not meaningful (the tester's UNIT contract doesn't map to FX lots); compare profit factor (PF) and win rate.

| Strategy | Trades | Win % | PF zero-cost | PF with spread |
|---|---|---|---|---|
| v1.0 EMA cross, 1.5 ATR SL, 1.2R, 07-20 UTC | 476 | 42.0 | 1.00 | 0.65 |
| Mean reversion fade, Asian session | 377 | 40.1 | 0.96 | 0.61 |
| **v1.1 EMA cross, 2.5 ATR SL, 2R, 07-16 UTC** | **194** | **39.7** | **1.42** | **1.14** |

v1.1 is the one used in the EA. Its edge is thin and comes from a single in-sample period of about 7 weeks: forward-test on demo before using real money.
Strategy sources: `eurusd_trend_scalper_wide.py` (the one used), `eurusd_adaptive_scalper.py`, `eurusd_meanrev_scalper.py`.
