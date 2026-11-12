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

## 2026 full-year retest (run 2026-11-12)
| Strategy | Data | Trades | Win % | PF zero-cost | PF with spread |
|---|---|---|---|---|---|
| v1.1 scalper (EA as shipped) | M1, 2026-08-06 to 11-12 (100k bar export cap) | 331 | 35.1 | 1.20 | **0.94** |
| Swing structure (fractal HH/HL breakout, 2R) | M15, 2026-01-02 to 11-12 | 313 | 30.7 | 0.84 | **0.83** |
| Swing structure | H1, 2026-01-02 to 11-12 | 71 | 33.8 | 1.05 | **1.02** |

Result: none has an edge over 2026. v1.1's earlier PF 1.14 was from fitting to the 7-week sample and did not hold up on more data.
The M1 export is capped at 100,000 bars, so 1-minute data only reaches back to August 2026.
Swing source: `eurusd_swing.py`.
