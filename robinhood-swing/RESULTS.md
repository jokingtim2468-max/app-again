# Robinhood swing study (2026-11-30)
- **Setup:** 16 fixed liquid names (today's survivors, chosen before any results), daily bars 2007 to 2026-06.
  Train ends 2021, validation runs 2022 to 2026-06, and Jul-Nov 2026 is sealed.
- **Account model:** long-only, fractional shares, $0 commission, 0.05% round trip; fills at the next open. Prices are split-adjusted, not dividend-adjusted, for both the strategy and buy-and-hold.
- **"Training" Haiku:** the API offers no fine-tuning, so Haiku learned in context. It wrote rule playbooks on the anonymized training period (`playbook_lab.py`) and the rules were frozen as code.
- **Bug found and fixed (2026-11-30):** the evaluator dropped the exit-night overnight return. Regression check: zero-cost daily holds now equal buy-and-hold (12.7% = 12.7%).
  All numbers below are from the fixed version.

## One-day swing (buy at an open, sell at the next open) - TRAINING period averages over 16 names
| Rule | CAGR | Max DD | Sharpe | Trades/asset | Beats B&H Sharpe |
|---|---|---|---|---|---|
| Hold every day | 3.9% | 68.9% | 0.19 | 3,429 | 0/16 |
| Haiku 1d-v1: down day in an uptrend | 3.3% | 37.7% | 0.19 | 1,081 | 1/16 |
| Haiku 1d-v2: below SMA5 in an uptrend | 2.7% | 36.2% | 0.22 | 987 | 0/16 |
| Haiku 1d-v3: up day in an uptrend | -0.2% | 45.5% | -0.01 | 1,365 | 0/16 |
| RSI2 one day (baseline) | 2.6% | 19.8% | 0.33 | 206 | 3/16 |
| **Buy and hold** | **18.5%** | 62.0% | **0.66** | - | - |

One-day holds lose to buy-and-hold even on training data. The cost of trading almost daily (about 12% a year at 0.05% round trip) outweighs any next-day edge.
They were not run on validation or sealed data: they fail the gate before that.

## Multi-day (for comparison) - Haiku's trend playbooks, TRAINING
| Haiku v2: hold above the 200-day average, exit below 0.97 x SMA200 | 13.8% | 36.2% | 0.65 | 19 | 7/16 |
This matches buy-and-hold Sharpe with about half the drawdown, but it has fewer than 30 trades per asset (it fails the trade floor), and the exit band was tuned on these results.
