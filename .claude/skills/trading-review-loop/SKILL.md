---
name: trading-review-loop
description: Repeated error-hunt and improvement loop for stock-trading work (strategies, backtests, bots, signals, risk code). Use whenever building or changing anything that trades or analyzes stocks, and before calling such work done.
---

# Trading Review Loop

Trading code fails silently: a backtest that looks great is usually a bug. Run this loop on the current task until a full pass finds nothing new.

## The loop (repeat until a pass finds 0 issues, max 5 passes)
1. **Hunt errors** with the checklist below. Write each finding down.
2. **Fix** every finding. Add a test for each bug fixed.
3. **Improve** one thing: risk control, fees realism, robustness, or clarity.
4. **Re-run** tests + backtest. Compare to the previous pass (table: return, max drawdown, Sharpe, trades, win rate, fees paid).
5. If anything changed, go back to step 1. Report pass count and what each pass found.

## Error checklist
**Data**
- Look-ahead bias: no signal uses the bar's close/high/low to trade that same bar; indicators shifted correctly.
- Survivorship bias: delisted tickers included or limitation stated.
- Splits/dividends adjusted; timezones and market hours (pre/after-hours, holidays, half days) correct.
- Missing bars, NaNs, zero/negative prices, duplicate timestamps handled.

**Execution realism**
- Commissions, spread, slippage, and SEC/FINRA fees modeled. Results reported **net** of all costs.
- Fill assumptions sane (no fills at exact high/low; limit orders may not fill; liquidity/volume caps).
- Short borrow availability/cost, PDT rule (<$25k margin accounts), settlement (T+1) respected.

**Logic & risk**
- Position sizing can't exceed buying power; no divide-by-zero; rounding to whole/fractional shares correct.
- Stop-loss and max-drawdown/daily-loss limits exist and are tested.
- Order state machine: partial fills, rejects, cancels, duplicate orders, restart recovery.
- Kill switch; paper-trading mode is the default; live mode requires explicit opt-in.

**Overfitting**
- Out-of-sample / walk-forward test; parameter sensitivity (results don't collapse when params nudge ±10–20%).
- Enough trades to matter (flag < 30). Compare to buy-and-hold benchmark (e.g. SPY).

**Code & ops**
- API keys never hard-coded or logged; rate limits and network errors retried with backoff.
- Every order, fill, and error logged.

## Profitability gate
**Minimum test length: at least 1 full year of data.** A result from less than a year never counts as proof of profit, no matter how good it looks. The one exception: shorter windows are allowed only as pieces of one combined test, where the year (or more) is split into several back-to-back windows (e.g. 4 quarters or 12 months walk-forward) that together cover at least 12 months. Report every window's result separately AND the combined total; the strategy must hold up across most windows, not win because of one lucky stretch. Flag it if the period has only one market regime (e.g. only a bull run).
Only call a strategy "profitable" if, after all costs, it beats buy-and-hold out-of-sample. Otherwise say plainly it is not profitable yet and what to try next. Never present a backtest as a guarantee; past results don't predict future returns.

## Advisor mode
When the task is finished (or the user asks for a review/advisor mode), run the multi-agent review in [ADVISOR.md](ADVISOR.md): an Error Hunter with full context, a Blind Auditor with zero context who sees only the stats, then a debate over problems, fixes and what's already good.

## Report format
- Passes run, issues found per pass, fixes made
- Final metrics table (in-sample vs out-of-sample vs benchmark)
- What was verified vs. not verified (e.g. live broker behavior untested)
