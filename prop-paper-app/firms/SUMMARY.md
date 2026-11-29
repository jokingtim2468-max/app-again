# Firm comparison and strategy result (2026-11-29)

## Protocol
1. A holdout (QQQ 5m, 2024-04 to 2025-08, 294 trading days) was sealed before any variant was tried.
2. Firm rules came from official sites only (`firm_rules.md` / `.json`, 8 firms, 21 plans; fees unknown for Apex, Tradeify, TPT and some MFFU plans).
3. Six candidates were pre-registered (`variants.py`); the winner was picked on discovery data only. Winner: F, the volatility filter.
4. The firm ranking was run in-sample (`ranking.md`) and then **once** on the holdout (`ranking_holdout.md`). Nothing was tuned after the holdout.

## Holdout result (the honest number)
- Strategy F: 148 trades, **+0.018R per trade, t = 0.24**, win 49%. The same at NQ/QQQ ratios 37, 41 and 45.
  The unfiltered base: +0.043R, t = 0.69.
- Best firm outcomes: LucidPro / Topstep / MFFU Builder at $750 risk pass about 12.8%, against **10.9% for a zero-edge coin flip** (+1.8 pp).
  Fees per funded account are about $990 (Lucid) to $1,150 (Topstep).
- In-sample the same setups showed 49-54% pass and +14-22 pp edge: **that gap is overfitting / regime luck.**

## Verdict
- No firm fixes a strategy without an edge. On untouched data this strategy is a coin flip at every firm.
- **Profitable after costs out-of-sample: NO.** Do not buy evaluations with it.
- Firm choice still matters for cost, given a real edge. The cheapest structures were LucidPro (one-time $126, end-of-day drawdown, no evaluation consistency rule, soft daily limit)
  and Topstep's Standard path ($49/month, end-of-day drawdown). Avoid intraday-trailing plans for this hold-to-close style.
