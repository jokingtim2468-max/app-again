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

## Round 6: Nasdaq-100 and S&P 500 (run 2026-11-12)
The sandbox MCP was offline, so I pulled the data from Twelve Data (via Firecrawl) and tested with a local engine (`idx/bt.py`).
It fills at the next bar's open, checks stops and targets within each bar (stop first), and compounds 1% risk per trade.
QQQ stands in for NQ and SPY for ES; no futures intraday data was available.
Data: daily 2022-11 to 2026-11, 1h 2024-01 to 2026-11, 5m 2026-08 to 2026-11 (regular trading hours only).
Full table: `idx/results.txt`. All figures below include a 0.02% round-trip cost.

| Strategy | Data | Trades | Win% | PF | Return @1% | Max DD |
|---|---|---|---|---|---|---|
| **Swing turtle long-only** | QQQ 1h | 67 | 41.8 | **1.46** | +11.6% | 4.2% |
| Swing turtle long-only | SPY 1h | 75 | 41.3 | 1.26 | +7.6% | 6.7% |
| Swing turtle long-only | QQQ / SPY daily | 15 / 16 | 47 / 56 | 1.84 / 2.32 | +4.4 / +4.9% | 3.3 / 2.0% |
| Swing RSI2 pullback long-only | SPY daily | 37 | 86.5 | 4.02 | +6.1% | 1.0% |
| Swing turtle long+short | QQQ / SPY 1h | 116 / 116 | 35 / 32 | 0.98 / 0.90 | loses | 12-18% |
| Scalp RSI2 5m | QQQ / SPY | 81 / 84 | 65 / 60 | 0.83 / 0.53 | loses | |
| Scalp ORB 5m with swing filter | QQQ | 23 | 56.5 | 1.57 | +4.9% | 3.0% |
| Scalp ORB 5m with swing filter | SPY | 33 | 45.5 | 1.00 | 0% | 5.4% |

Findings:
- Short trades lose on indices; only **long-only** swing works. These indices rose strongly over the period, so part of the edge is market drift: buy-and-hold made more, with far larger drawdowns.
- Scalping: RSI2 dip-buying loses after costs. The swing-filtered ORB is positive on QQQ but has only 23 trades, which is too few to trust.
- Most robust: **long-only turtle swing, QQQ 1h**, with a low 4.2% drawdown.
- Small-account fit: one MNQ contract ($2/pt) with a 3×ATR 1h stop risks about $400-500, so futures are not possible at $100.
  QQQ via **fractional shares** at a US stock broker (cash account, no PDT issue for swing trades) can trade this at 1% risk with $100.

## Round 7: TJR liquidity-sweep model, mechanical (run 2026-11-29)
Rules (`idx/tjr.py`):
- Sweep of the prior-day high/low (and optionally the 30-min opening range) that closes back inside the level.
- BOS within 12 bars, breaking the 6-bar swing point.
- Limit entry at the FVG midpoint; stop beyond the sweep wick; 2R target; flat by 15:55; one trade a day; 1% risk; 0.02% cost.

Full table: `idx/tjr_results.txt`. 5m QQQ/SPY: 3-23 trades per variant, PF 0.26-0.85, every variant loses.
1h SPY: 9-10 trades, PF 2.0-2.4, t-stat under 1, so the result is not significant. 1h QQQ: 1-3 trades.
Verdict: no evidence of an edge. Mechanical setups are rare (about one every 3-4 sessions on 5m), the 5m results are negative, and the positive 1h sample is too small to mean anything.

## Round 8: NY open 15-min range breakout + 5m momentum confirmation (run 2026-11-29)
Rules (`idx/nyorb.py`):
- Range: the 09:30-09:45 high/low.
- Break: a 5m close beyond the range by at least 0 / 0.10 / 0.25 / 0.45% (0.45% is about 100 NQ points).
- Confirmation: the next 5m candle closes further in the break direction. Enter at the next open; no entries after 12:00; one trade a day.
- Stop at the range midpoint or the opposite side; exit at 2R or the 15:55 close. 1% risk, 0.02% cost.
Data: QQQ/SPY 5m, 65 trading days (2026-08-13 to 2026-11-12). Full grid: `idx/nyorb_results.txt`.
Result: 30 of 32 variants lose (PF 0.43-0.96). The two positive ones are QQQ with no threshold, mid stop and 2R (PF 1.06, 54 trades, t=0.17) and SPY at 0.45% (6 trades), both noise.
The 100-point (0.45%) filter fires about once every 3-10 days.
Verdict: no edge over this period. A longer sample (a year or more of NQ 1m/5m) would be needed to rule it out fully.

## Round 9: gold check (run 2026-11-29, Twelve Data XAU/USD, NY time)
- GoldSwingTrend logic (turtle, long+short), 1h, 2026-05-04 to 11-29: 96 trades, win 35.4%, **PF 1.38**, +17.2% at 1% risk, max DD 11.4%.
  This matches the MT5-data result (PF 1.40) on a second, independent data feed.
- The same rules long-only: PF 0.59, -10%. Gold's swings in this period needed shorts.
- NY open ORB on gold 5m: only 13 trading days of data (3-6 trades), so it cannot be judged.

## Round 10: Nasdaq swing improvements (run 2026-11-29)
Script: `idx/nq_improve.py`. Output: `idx/nq_improve_results.txt`. QQQ and SPY 1h, 2024-01 to 2026-11, each split into halves at 2025-06-11.

| Variant | QQQ PF (1st / 2nd half) | SPY PF (1st / 2nd half) |
|---|---|---|
| Base turtle long-only | 1.46 (1.42 / 1.64) | 1.26 (1.62 / 1.00) |
| V1 + daily regime filter | 1.41 | 1.10 |
| **V2 chandelier exit (3xATR trailing)** | **1.52 (1.77 / 1.30)** | **1.30 (1.41 / 1.16)** |
| V3 RSI2 1h pullback | 1.12 (0.81 / 1.35) | 1.00 (0.56 / 1.30) |
| V4 regime + chandelier | 1.35 | 1.23 |

- Only V2 improves both markets and stays profitable in all four half-samples. It also cuts the SPY max drawdown from 6.7% to 4.2%.
- The regime filter removes good trades (and needs about 200 days of warm-up). RSI2 does not work on 1h.
- Still not statistically significant (QQQ t=1.22); the fix for that is a longer history, not more rules.
