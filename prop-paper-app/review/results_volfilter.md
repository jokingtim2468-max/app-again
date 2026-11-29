# Results (with volatility filter)
Data: QQQ 5m 2025-09-11 to 2026-11-12 (295 trading days after warm-up). $50,000 account, $500 fixed risk/trade, MNQ via QQQ x41.0, costs {'commission_rt': 1.2, 'slip_entry_ticks': 1, 'slip_stop_ticks': 2, 'slip_exit_ticks': 1}.

## In-sample / out-of-sample / benchmark
| Period | Return | Max DD (EOD) | Sharpe (daily, x sqrt 252) | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| In-sample 2025-09-11..2026-04-14 | +11.28% | 2.71% ($1,425) | 2.80 | 62 | 61% | $218 |
| Out-of-sample 2026-04-14..2026-11-12 | +6.18% | 5.21% ($2,781) | 1.36 | 61 | 52% | $174 |
| Full period | +17.47% | 4.72% ($2,781) | 2.06 | 123 | 57% | $392 |
| Buy & hold QQQ (unlevered), out-of-sample | +11.49% | 14.72% ($7,360) | 0.90 | 1 | 0% | $0 |
| Buy & hold QQQ, full period | +18.58% | 14.72% ($7,360) | 0.81 | 1 | 0% | $0 |

## Quarterly calendar windows (one fixed-parameter run sliced by date; NOT a re-fitted walk-forward). Each window restarts at $50,000, so % drawdowns are per window; $ drawdowns compare directly.
| Period | Return | Max DD (EOD) | Sharpe (daily, x sqrt 252) | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| 2025-09-11..2025-12-10 (B&H +7.2%) | +3.17% | 1.97% ($1,038) | 1.96 | 27 | 59% | $110 |
| 2025-12-10..2026-03-13 (B&H -4.2%) | +4.98% | 0.82% ($420) | 3.24 | 24 | 67% | $74 |
| 2026-03-13..2026-06-12 (B&H +19.5%) | +9.27% | 1.38% ($749) | 4.00 | 40 | 60% | $116 |
| 2026-06-12..2026-09-15 (B&H -1.2%) | -4.57% | 4.57% ($2,285) | -4.84 | 12 | 17% | $33 |
| 2026-09-15..2026-11-12 (B&H -2.4%) | +4.61% | 2.53% ($1,294) | 2.60 | 20 | 60% | $60 |
Profitable windows: 4/5

## Parameter sensitivity (full period)
| Period | Return | Max DD (EOD) | Sharpe (daily, x sqrt 252) | Trades | Win | Fees |
|---|---|---|---|---|---|---|
| base | +17.47% | 4.72% ($2,781) | 2.06 | 123 | 57% | $392 |
| EMA -20% (1248) | +18.39% | 4.22% ($2,497) | 2.17 | 122 | 57% | $390 |
| EMA +20% (1872) | +17.14% | 4.25% ($2,485) | 2.03 | 119 | 57% | $383 |
| target 1.6R | +16.53% | 4.78% ($2,791) | 2.01 | 123 | 57% | $386 |
| target 2.4R | +17.03% | 4.72% ($2,781) | 2.01 | 123 | 57% | $395 |
| slippage x2 | +17.09% | 4.79% ($2,819) | 2.01 | 123 | 57% | $578 |
| NQ/QQQ ratio 37 | +18.24% | 4.28% ($2,531) | 2.15 | 129 | 57% | $444 |
| NQ/QQQ ratio 45 | +9.69% | 5.79% ($3,279) | 1.26 | 112 | 54% | $330 |
| commission +$2/contract | +16.78% | 4.84% ($2,843) | 1.98 | 123 | 57% | $736 |
| vol filter 1.3% | +8.59% | 2.76% ($1,495) | 1.36 | 83 | 58% | $274 |
| vol filter 1.9% | +15.17% | 5.62% ($3,275) | 1.71 | 151 | 57% | $466 |
