# Results (without volatility filter)
Data: QQQ 5m 2025-09-11 to 2026-11-12 (295 trading days after warm-up). $50,000 account, $500 fixed risk/trade, MNQ via QQQ x41.0, costs {'commission_rt': 1.2, 'slip_entry_ticks': 1, 'slip_stop_ticks': 2, 'slip_exit_ticks': 1}.

## In-sample / out-of-sample / benchmark
| Period | Return | Max DD (EOD) | Sharpe (daily, x sqrt 252) | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| In-sample 2025-09-11..2026-04-14 | +9.95% | 2.57% ($1,393) | 2.31 | 80 | 60% | $267 |
| Out-of-sample 2026-04-14..2026-11-12 | +3.44% | 7.81% ($4,164) | 0.74 | 75 | 52% | $208 |
| Full period | +13.40% | 7.14% ($4,164) | 1.50 | 155 | 56% | $475 |
| Buy & hold QQQ (unlevered), out-of-sample | +11.49% | 14.72% ($7,360) | 0.90 | 1 | 0% | $0 |
| Buy & hold QQQ, full period | +18.58% | 14.72% ($7,360) | 0.81 | 1 | 0% | $0 |

## Quarterly calendar windows (one fixed-parameter run sliced by date; NOT a re-fitted walk-forward). Each window restarts at $50,000, so % drawdowns are per window; $ drawdowns compare directly.
| Period | Return | Max DD (EOD) | Sharpe (daily, x sqrt 252) | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| 2025-09-11..2025-12-10 (B&H +7.2%) | +2.87% | 2.43% ($1,279) | 1.71 | 34 | 59% | $131 |
| 2025-12-10..2026-03-13 (B&H -4.2%) | +3.16% | 2.64% ($1,393) | 1.84 | 34 | 62% | $100 |
| 2026-03-13..2026-06-12 (B&H +19.5%) | +10.07% | 1.37% ($749) | 4.31 | 41 | 61% | $118 |
| 2026-06-12..2026-09-15 (B&H -1.2%) | -7.31% | 7.81% ($3,927) | -5.46 | 26 | 35% | $66 |
| 2026-09-15..2026-11-12 (B&H -2.4%) | +4.61% | 2.53% ($1,294) | 2.60 | 20 | 60% | $60 |
Profitable windows: 4/5

## Parameter sensitivity (full period)
| Period | Return | Max DD (EOD) | Sharpe (daily, x sqrt 252) | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| base | +13.40% | 7.14% ($4,164) | 1.50 | 155 | 56% | $475 |
| EMA -20% (1248) | +15.33% | 6.98% ($4,139) | 1.71 | 156 | 57% | $478 |
| EMA +20% (1872) | +13.33% | 6.67% ($3,868) | 1.50 | 152 | 57% | $468 |
| target 1.6R | +12.46% | 7.23% ($4,174) | 1.43 | 155 | 56% | $469 |
| target 2.4R | +12.96% | 7.15% ($4,164) | 1.45 | 155 | 56% | $478 |
| slippage x2 | +12.94% | 7.25% ($4,216) | 1.45 | 155 | 56% | $702 |
| NQ/QQQ ratio 37 | +14.81% | 6.44% ($3,772) | 1.67 | 165 | 57% | $538 |
| NQ/QQQ ratio 45 | +5.28% | 8.44% ($4,714) | 0.65 | 142 | 54% | $406 |
| commission +$2/contract | +12.57% | 7.32% ($4,248) | 1.41 | 155 | 56% | $889 |
