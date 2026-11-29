---
tags: [trading, propfirm, nq, futures]
---
# Prop-firm NQ NY-open swing

Aggressive sizing, made to pass a prop-firm evaluation. `prop_engine.py` has three parts:
- **Strategy:** opening range is 09:30-10:00 ET. After 10:00, it enters on the first 5m close beyond the range in the direction of the bigger trend.
  The stop is the other side of the range, the target is 2R, it closes everything at 15:55 (no overnight positions), and it takes at most one trade a day.
- **PropGuard:** enforces the profit target, the trailing drawdown (end-of-day high-water mark, locks at the start balance), the daily loss limit,
  the consistency rule and a contract cap. It sizes MNQ/NQ so that a full stop can never break a rule.
- **Monte Carlo:** 20,000 simulated 60-day challenges per risk level, using the strategy's backtested trades.

## Results (`results.txt`; default 50K rules: target $3k, trailing DD $2k, daily $1k, 50% consistency)
| Risk/trade | Pass | Fail | Not finished in 60 days | Median days to pass |
|---|---|---|---|---|
| $250 | 9% | 1% | 90% | 49 |
| $500 | 46% | 13% | 42% | 34 |
| **$750** | **51%** | 23% | 26% | 22 |
| $1,000+ | 45% | 30% | 25% | 18 |

With zero edge (coin flip), the pass rate is 18% at $500 and 25% at $1,000.
Risk above about $950 is capped by the daily loss limit.

**Caveat:** the strategy sample is only 23 trades (QQQ 5m, Aug-Nov 2026), so the edge is unproven.
Edit `PropRules` to your firm's exact rules before trusting these numbers.

Run: `python3 prop_engine.py`
