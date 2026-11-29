---
tags: [trading, propfirm, nq, paper-trading, app]
---
# Prop Paper Trader

Paper-trades the NY-open NQ swing strategy on **simulated prop-firm accounts**, using real market prices, with a local dashboard.
No broker is involved: fills are simulated against real 5-minute bars.

![dashboard](dashboard.png)

## Modes
```bash
python app.py replay            # real historical QQQ 5m bars (Aug-Nov 2026), dashboard at http://localhost:8765
python app.py replay --fast     # same run without the dashboard; prints the results
python app.py live              # real-time 5m bars from Alpaca; needs free market-data keys in .env
```
Replay is the current mode. To switch to live, copy `.env.example` to `.env`, add your Alpaca keys (a free account is enough; data only), and run `live`.

## What it does
- **Strategy:** the 09:30-10:00 ET opening range. After 10:00, the first 5m close beyond the range in the direction of the swing EMA enters at the next open.
  The stop is the other side of the range, the target is 2R, it goes flat at 15:55, and it takes one trade a day (`engine.py`).
- **Accounts:** set in `config.json`. Each has its own risk per trade and optional `start_date` (to stagger starts), all under the same prop rules
  (target, trailing drawdown, daily loss limit, consistency, contract cap). `PropGuard` is shared with `propfirm-nq/prop_engine.py`.
- **Instrument:** prices are QQQ; P&L is converted to MNQ ($2/pt) using `nq_per_qqq` (default 41 NQ points per QQQ dollar), with $1.20 commission per contract round trip.
- **Logs:** `logs/app.log` (every signal, order, exit and rule event), `logs/trades_<account>.csv`, and `state.json` (snapshot).

## Replay result (2026-08-13 to 2026-11-12, default 50K rules)
| Account | Risk/trade | Trades | End balance | Status |
|---|---|---|---|---|
| A | $750 | 13 | $49,412.78 | Active but only $82 above the floor (effectively blown) |
| B | $500 | 20 | $52,331.22 | Active, +$2,331 (78% of the way to the $3,000 target) |

This is one 65-day path, so it is a single sample of the 51% / 46% Monte Carlo pass odds.
With wide opening ranges, 1 MNQ can risk more than $500; account B then skips the trade.

The chart library (lightweight-charts 4.1.3, Apache-2.0) is bundled in `web/`, so the dashboard works offline.
