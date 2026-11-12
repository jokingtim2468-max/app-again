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

## Experiments round 3: swing trend following (run 2026-11-12)
Turtle-style rules (`turtle_trend.py`): enter on a close beyond the prior 20-bar high/low, only in the EMA200 direction; exit on a close beyond the prior 10-bar low/high, or at a 3×ATR hard stop. Standard parameters, **not tuned**. Gold spread 0.30.

| Market | Period | Trades | Win % | PF after spread | Return @1% risk | Max DD |
|---|---|---|---|---|---|---|
| EURUSD H4 | 2023-08 to 2026-11 | 129 | 33.3 | 0.79 | -3.6% | 5.3% |
| Swing fractal, XAUUSD H1 | 2024-10 to 2026-11 | 181 | 37.6 | 1.20 | +19.2% | 8.6% |
| **Turtle, XAUUSD H1** | 2024-10 to 2026-11 | 255 | 40.4 | **1.40** | +31.1% | 12.3% |
| Turtle, XAUUSD H1 | 2025 only | 158 | 41.1 | 1.39 | +20.0% | 12.3% |
| Turtle, XAUUSD H1 | 2026 only (gold fell 6.6%) | 92 | 38.0 | 1.42 | +10.4% | 4.6% |
| Turtle, XAUUSD H4 | 2023-08 to 2026-11 | 80 | 37.5 | 1.61 | +15.6% | 6.5% |

**Winner: Turtle on XAUUSD H1**, which became `GoldSwingTrend.mq5`. It is consistent across 2025 and 2026, and profitable in 2026 even though gold fell that year.

### $100 account limits
On XAUUSD, 0.01 lot = 1 oz, so each $1 move in gold = $1 of profit or loss.
With H1 ATR around $12, the 3×ATR stop is about $36, so 0.01 lot risks about $36 (36% of $100).
Using "the smallest trade's % at $100" for every balance would mean about 36% risk per trade, and a normal 9-loss streak would wipe out the account.
The EA uses a fixed % (default 1%) at every balance and **skips** a trade when the minimum lot would risk more than 3%.
- Standard account: needs about $1,200 (at the 3% cap) to $3,600 (at 1%) to trade.
- **Cent account** (USC; 0.01 lot = 0.01 oz): $100 can trade at 1% risk with the same EA unchanged.

## Experiment round 4: micro-scalping with the H1 swing (run 2026-11-12)
The request was 1-second trades in the H1 swing direction at 1% risk. MT5 exports nothing shorter than M1, so I tested the closest version possible:
H1 turtle bias (20-bar break plus EMA200), entering on an M1 pullback candle and exiting after **one M1 bar**, with a 1×ATR stop and 1% risk.
XAUUSD M1, 2026-07-29 to 2026-11-12, spread 0.20.

| Trades | Win % | PF zero-cost | PF with spread | Return @1% risk | Max DD |
|---|---|---|---|---|---|
| 2,674 | 40.0 | 0.76 | **0.52** | **-98%** | 98% |

It loses even with zero costs, and the spread cuts the profit factor further. A 1-second hold would be worse: gold's typical 1-second move ($0.05–0.20) is about the same as the spread ($0.17), so every trade starts nearly a full average move behind.
Conclusion: don't build this. The swing edge only shows up when a trade is held for the whole swing (GoldSwingTrend).

## Round 5: US forex broker check (run 2026-11-12)
US retail accounts (CFTC/NFA rules) can't trade spot gold CFDs; US gold is futures only. So I tested the turtle swing on US forex majors at US-typical spreads (1.5 pips; 1.5 pips on JPY too).

| Pair | TF | Period | Trades | PF after spread |
|---|---|---|---|---|
| EURUSD | H4 | 2023-08 to 2026-11 | 129 | 0.79 |
| GBPUSD | H4 | 2023-08 to 2026-11 | 121 | 0.78 |
| AUDUSD | H4 | 2023-08 to 2026-11 | 120 | 0.79 |
| USDJPY | H4 | 2023-08 to 2026-11 | 118 | 0.86 |
| USDJPY | H1 | 2024-12 to 2026-11 | 300 | 0.89 |

No forex major has an edge with this method. The gold edge doesn't carry over to forex.
US constraints: 50:1 leverage on majors, FIFO, no hedging. MT5 brokers for US clients: tastyfx, FOREX.com ($100 minimum), OANDA.
