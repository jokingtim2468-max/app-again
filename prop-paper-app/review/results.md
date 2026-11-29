# Results (without volatility filter)
Data: QQQ 5m 2025-09-11 to 2026-11-12 (295 trading days after warm-up). $50,000 account, $500 fixed risk/trade, MNQ via QQQ x41.0, costs {'commission_rt': 1.2, 'slip_entry_ticks': 1, 'slip_stop_ticks': 2, 'slip_exit_ticks': 1}.

## In-sample / out-of-sample / benchmark
| Period | Return | Max DD | Sharpe | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| In-sample 2025-09-11..2026-04-14 | +9.95% | 2.57% | 2.31 | 80 | 60% | $267 |
| Out-of-sample 2026-04-14..2026-11-12 | +3.44% | 7.81% | 0.74 | 75 | 52% | $208 |
| Full period | +13.40% | 7.14% | 1.50 | 155 | 56% | $475 |
| Buy & hold QQQ (unlevered), out-of-sample | +11.49% | 15.15% | 0.81 | 1 | 0% | $0 |
| Buy & hold QQQ, full period | +18.58% | 15.15% | 0.80 | 1 | 0% | $0 |

## Quarterly walk-forward windows
| Period | Return | Max DD | Sharpe | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| 2025-09-11..2025-12-10 (B&H +7.2%) | +2.87% | 2.43% | 1.71 | 34 | 59% | $131 |
| 2025-12-10..2026-03-13 (B&H -4.2%) | +3.16% | 2.64% | 1.84 | 34 | 62% | $100 |
| 2026-03-13..2026-06-12 (B&H +19.5%) | +10.07% | 1.37% | 4.31 | 41 | 61% | $118 |
| 2026-06-12..2026-09-15 (B&H -1.2%) | -7.31% | 7.81% | -5.46 | 26 | 35% | $66 |
| 2026-09-15..2026-11-12 (B&H -2.4%) | +4.61% | 2.53% | 2.60 | 20 | 60% | $60 |
Profitable windows: 4/5

## Parameter sensitivity (full period)
| Period | Return | Max DD | Sharpe | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| base | +13.40% | 7.14% | 1.50 | 155 | 56% | $475 |
| EMA -20% (1248) | +15.33% | 6.98% | 1.71 | 156 | 57% | $478 |
| EMA +20% (1872) | +13.33% | 6.67% | 1.50 | 152 | 57% | $468 |
| target 1.6R | +12.46% | 7.23% | 1.43 | 155 | 56% | $469 |
| target 2.4R | +12.96% | 7.15% | 1.45 | 155 | 56% | $478 |
| slippage x2 | +12.94% | 7.25% | 1.45 | 155 | 56% | $702 |
