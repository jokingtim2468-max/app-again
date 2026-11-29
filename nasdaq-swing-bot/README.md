---
tags: [trading, bot, nasdaq, paper-trading, alpaca]
---
# Nasdaq Swing Bot (paper trading)

A trading bot for QQQ (an ETF that tracks the Nasdaq-100). It trades 1-hour bars, buys breakouts and exits with a trailing ("chandelier") stop.
It risks **1% of equity per trade at every balance**, using fractional shares so it works from $100. It connects to **Alpaca paper trading only**; the live endpoint is not in the code.

## Rules (same as backtest variant V2 in `mt5-scalper/backtest/idx/nq_improve.py`)
- **Bars:** regular-hours 1h bars anchored at 09:30 ET (09:30, 10:30 ... 15:30), built from 30-minute bars.
- **Buy:** a bar closes above the prior 20 bars' high **and** above its EMA200. Long only.
- **Hard stop:** entry − 3×ATR(14), checked every minute while the market is open.
- **Exit:** at a bar close, sell if the close is below the highest close since entry − 3×ATR(14).
- **Size:** shares = equity × 1% ÷ stop distance. Never more than available cash (no margin).

## Backtest and replay (2024-01 to 2026-11, 0.02% cost)
| | Trades | PF | $100 becomes |
|---|---|---|---|
| QQQ | 57 | 1.54 | $112.62 |
| SPY (cross-check) | 65 | 1.35 | $109.50 |

These results are **not statistically significant yet** (t ≈ 1.2). Paper-trade the bot before using real money.
At 1% risk and $100 equity, a typical position is about $40 of QQQ.

## Setup
1. Create a free account at alpaca.markets, switch to **Paper Trading**, and generate API keys.
2. `cp .env.example .env` and paste the paper keys in.
3. Python 3.10+, standard library only (no packages to install).

## Commands
```bash
python bot.py replay --csv ../mt5-scalper/backtest/idx/qqq_1h.csv   # offline check, no keys needed
python bot.py status                                                # account, position and current signal
python bot.py run                                                   # paper trading loop (leave running)
python -m unittest test_bot.py                                      # tests
```

## Logs and state
- `logs/bot.log`: every bar evaluation, order and error (rotating, 5 × 2 MB).
- `logs/trades.csv`: one row per buy or sell.
- `state.json`: the open trade's entry, stop and highest close, so the bot can be restarted safely.

## Notes
- Signals fire at bar closes. Orders placed after the 16:00 close fill at the next open, which matches the backtest.
- The default data feed is IEX (free). Its prices track the consolidated tape closely, but not exactly.
- Run it on an always-on machine or a VPS. If it is stopped, the hard stop is not watched.
