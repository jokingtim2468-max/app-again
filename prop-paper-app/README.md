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

## Results with the real engine (QQQ 5m, 2025-08-08 to 2026-11-12, 319 days)
Costs: whole MNQ contracts, $1.20 per contract round trip, slippage of 1 tick on entries, 2 on stops, 1 on flattens.

**Strategy edge:** 206 trades, win 55%, average **+0.06R per trade** (+$21 per contract against $421 risk), t-stat about 1.1 (not significant).
The edge weakened over time: +0.10R in the first half, +0.02R in the second.

**Challenge odds** (`mc_app.py`, `mc_results.txt`; 20,000 resampled 60-day challenges, default 50K rules):
| Risk/trade | Pass | Stuck (effectively blown) | Not finished | Zero-edge pass rate |
|---|---|---|---|---|
| $500 | 26% | 18% | 56% | 16% |
| **$750** | **36%** | 43% | 21% | 24% |
| $1,000 | 33% | 51% | 16% | 23% |

**Recent data is worse.** In the second half (2026-04-14 onward) the edge is only +0.02R:
| Risk/trade | Resampled recent days: pass | Rolling 60-day starts, full year: pass | Rolling starts, recent half: pass |
|---|---|---|---|
| $500 | 19% | 21% | 1% |
| $750 | 26% | 25% | 9% |
| $1,000 | 23% | 22% | 12% |

**Bottom line: right now the strategy adds little or nothing over a zero-edge coin flip (about 24% pass).**
Do not buy challenge accounts on these odds.

The odds assume one rule set: end-of-day trailing drawdown, a daily limit that only blocks new trades, and checks on realized P&L only.
Firms that trail intraday on unrealized equity would turn some "stuck" outcomes into outright failures, which lowers the odds further.
STUCK at $150 room is lenient (one contract averages $420 of risk): accounts with $150-400 of room count as "not finished" though they rarely trade.
2026-08-13 was dropped from the data because a seam left that day with a one-bar opening range.

"Failed" is always 0%, because the guard sizes every trade so that a full stop cannot cross the floor; accounts get stuck instead.
The earlier 51% estimate came from only 23 trades and was too optimistic.

**Full replay** (one path through the year): A ($750) PASSED at $54,229.56 after 24 trades; B ($500) PASSED at $53,215.22 after 44 trades.
Many other start dates fail, which is what the odds table measures.

## Tests
`python -m unittest test_app.py` runs 11 tests:
- signal parity with the backtest;
- warm-up never trades;
- restart persistence;
- flatten when the 15:55 bar is missing, and the overnight safety flatten;
- slippage costs money;
- prop-guard rules: trailing lock, daily limit, fail, consistency, stuck.

## Engine safeguards
- **Live warm-up:** primes only the strategy; accounts start trading on the live start date (or `start_date`).
- **Restarts:** resume from `state.json` (balances, high-water mark, day history, open positions) and catch up any bars missed while stopped.
- **Close of day:** positions are flattened by wall clock at 15:58 ET and the day is closed at 16:01 ET, even if the 15:55 bar is missing from the feed. A day rollover also flattens anything left open.
- **STUCK:** an account less than `min_room` ($150) above its floor is marked STUCK and stops trading. It can no longer size even 1 MNQ.

The chart library (lightweight-charts 4.1.3, Apache-2.0) is bundled in `web/`, so the dashboard works offline.

## What to avoid (`filters.py`, `filters_results.txt`)
Each trade is tagged with conditions known at entry. A filter counts only if it was bad on the first half of the year **and** still bad on the second half, which it was not chosen on.
- **Holds, with a reason: skip high-volatility regimes** (prior-20-day average daily range > 1.6%; threshold picked once and not tuned).
  - High-vol trades: discovery −0.10R, validation −0.17R.
  - Without them, the validation half improves from +0.02R to **+0.12R**.
  - It removes 60 of 206 trades.
- **Also "held", but probably noise:** skip Tuesdays. There is no market reason for it, so it is not used.
- **Flipped between halves (do not use):** gap with or against the trade, gap size, long vs short, opening-range width.
- **Odds with the volatility filter** at $750, rolling starts on the recent half:
  - pass stays at about 10%, but **stuck falls from 50% to 26%**, so far fewer blown accounts;
  - more challenges run out the 60 days without finishing.
  - Resampled full-year pass rises from 36% to 47% (partly in-sample).

## Lucid Trading 50K setup (`config.json`, `lucid_results.txt`)
Rules (lucidtrading.com and support.lucidtrading.com, checked 2026-11-29):
- **Target and drawdown:** $3,000 target; $2,000 max loss, trailing at end of day (4:45 PM ET) and locking at start + $100 ($50,100).
- **Daily loss limit:** optional $1,200, a soft breach (pause for the day).
- **Size:** max 4 NQ / 40 MNQ.
- **Consistency:** LucidPro evaluation has none; LucidFlex evaluation is 40% (50% add-on).
- **Time limit:** none; accounts are deleted after 30 days without a trade.

`PropRules.lock_offset=100` models the +$100 lock.

**Odds** (rolling starts through the real day sequence, run until passed or stuck):

| Plan / risk | Full year: pass / stuck | Recent half (Apr–Nov 2026): pass / stuck | Fees per funded account (recent, $126 fee) |
|---|---|---|---|
| LucidPro, $500 | 54% / 29% | 2% / 61% | about $4,900 |
| **LucidPro, $750** | 25% / 59% | **10% / 56%** | **about $820** |
| LucidPro, $1,000 | 25% / 63% | 12% / 64% | about $820 |
| LucidFlex 40%, $750 | 22% / 60% | 5% / 58% | about $1,700 |

The full-year $500 figure is inflated by starts that ride the strong first half; the recent half is the realistic guide.
