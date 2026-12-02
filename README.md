# NY Breakout Swing Bot (prop-firm, paper trading)

A basic bot that swing trades with **New York breakout rules** and follows the **daily projected swing**.
It runs any number of prop-firm accounts at the same time, and **each account starts at $10,000**.

## Rules
1. **Daily bias:** go long only if yesterday closed above its midpoint *and* above the 14-day average close. Go short only if it closed below both. If neither, no trade that day.
2. **Projected swing:** today's open ± the 14-day ATR (the expected daily range). This is the take-profit level.
3. **NY range:** the high and low from 08:00 to 09:30 New York time.
4. **Entry:** between 09:30 and 11:30, the first 5-minute candle that closes outside the range *in the bias direction*.
5. **Stop:** the other side of the NY range. Trades with less than 1.5R of room to the target are skipped.
6. **Swing management:** the position is held overnight until it hits the stop or target, or for up to 5 days. The stop moves to breakeven at +1R.

## Prop-firm rules (per account)
| Rule | Default |
|---|---|
| Starting balance | $10,000 |
| Risk per trade | 0.5% (position size is also capped so a stop can't breach a limit) |
| Daily loss limit | 5% of the balance at the start of the day |
| Max drawdown | 10% static ($9,000 floor) |
| Profit target | 10%, after which the account is marked `passed` and stops trading |

## Use
```bash
python -m nybot                                    # demo on synthetic data, 3 accounts
python -m nybot --data bars.csv --accounts accounts.json
python -m unittest                                 # tests
```
`bars.csv`: `time,open,high,low,close` with 5-minute bars in New York time (ISO format).
`accounts.json`: `[{"name":"FTMO-1"},{"name":"Apex-2","risk_pct":1.0,"daily_loss_pct":3}]`.
Logs go to `logs/nybot.log` (rotates at 1 MB, keeps 5 files).

This is paper trading and backtesting only. It does **not** connect to a broker yet.
