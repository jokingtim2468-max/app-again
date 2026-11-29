# Results (with volatility filter)
Data: QQQ 5m 2025-09-11 to 2026-11-12 (295 trading days after warm-up). $50,000 account, $500 fixed risk/trade, MNQ via QQQ x41.0, costs {'commission_rt': 1.2, 'slip_entry_ticks': 1, 'slip_stop_ticks': 2, 'slip_exit_ticks': 1}.

## In-sample / out-of-sample / benchmark
| Period | Return | Max DD | Sharpe | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| In-sample 2025-09-11..2026-04-14 | +11.28% | 2.71% | 2.80 | 62 | 61% | $218 |
| Out-of-sample 2026-04-14..2026-11-12 | +6.18% | 5.21% | 1.36 | 61 | 52% | $174 |
| Full period | +17.47% | 4.72% | 2.06 | 123 | 57% | $392 |
| Buy & hold QQQ (unlevered), out-of-sample | +11.49% | 15.15% | 0.81 | 1 | 0% | $0 |
| Buy & hold QQQ, full period | +18.58% | 15.15% | 0.80 | 1 | 0% | $0 |

## Quarterly walk-forward windows
| Period | Return | Max DD | Sharpe | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| 2025-09-11..2025-12-10 (B&H +7.2%) | +3.17% | 1.97% | 1.96 | 27 | 59% | $110 |
| 2025-12-10..2026-03-13 (B&H -4.2%) | +4.98% | 0.82% | 3.24 | 24 | 67% | $74 |
| 2026-03-13..2026-06-12 (B&H +19.5%) | +9.27% | 1.38% | 4.00 | 40 | 60% | $116 |
| 2026-06-12..2026-09-15 (B&H -1.2%) | -4.57% | 4.57% | -4.84 | 12 | 17% | $33 |
| 2026-09-15..2026-11-12 (B&H -2.4%) | +4.61% | 2.53% | 2.60 | 20 | 60% | $60 |
Profitable windows: 4/5

## Parameter sensitivity (full period)
| Period | Return | Max DD | Sharpe | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| base | +17.47% | 4.72% | 2.06 | 123 | 57% | $392 |
| EMA -20% (1248) | +18.39% | 4.22% | 2.17 | 122 | 57% | $390 |
| EMA +20% (1872) | +17.14% | 4.25% | 2.03 | 119 | 57% | $383 |
| target 1.6R | +16.53% | 4.78% | 2.01 | 123 | 57% | $386 |
| target 2.4R | +17.03% | 4.72% | 2.01 | 123 | 57% | $395 |
| slippage x2 | +17.09% | 4.79% | 2.01 | 123 | 57% | $578 |
| vol filter 1.3% | +8.59% | 2.76% | 1.36 | 83 | 58% | $274 |
| vol filter 1.9% | +15.17% | 5.62% | 1.71 | 151 | 57% | $466 |
