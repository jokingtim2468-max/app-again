# Error hunt: NY-open ORB on QQQ 5m, MNQ prop paper app

Scope: engine.py, app.py, propfirm-nq/prop_engine.py, review_metrics.py, mc_app.py, test_app.py, the QQQ 5m data, and review/results*.md.
Method: read all code, ran the test suite (16 tests pass), then ran probes against the data (causality truncation, configured challenge run, trade-level diagnostics, Monte Carlo vs empirical windows, fee and multiplier sensitivity). No existing file was modified.

## Verdict on the profitability gate

NOT PROFITABLE YET. The strategy does not beat buy-and-hold out-of-sample, and the out-of-sample half is not a clean holdout.

| Period | Strategy return | Strategy Sharpe | B&H return | B&H Sharpe (review basis) | B&H Sharpe (EOD basis) |
|---|---|---|---|---|---|
| Out-of-sample 2026-04-14..2026-11-12 | +3.44% | 0.74 | +11.49% | 0.81 | 0.90 |
| Full 2025-09-11..2026-11-12 | +13.40% | 1.50 | +18.58% | 0.80 | 0.81 |

Source: review/results.md. The EOD-basis column is my recomputation (probe2).

---

## CRITICAL

### C1. Out-of-sample result is not a holdout (data snooping)
- Evidence: the with-swing variant was selected on `mt5-scalper/backtest/idx/qqq_5m.csv`, which covers 2026-08-13 to 2026-11-12 (65 days, 5000 bars). `mt5-scalper/backtest/idx/results.txt:31` shows `Scalp ORB 5m with swing qqq_5m 0.02% 23 trades PF 1.57`, and `results.txt:32-37` shows the alternatives it was chosen over (no filter PF 0.96). `propfirm-nq/prop_engine.py:8` repeats "PF 1.57 - a SMALL sample".
- That window lies entirely inside review_metrics' "out-of-sample" half (starts 2026-04-14). So the OOS line in results.md is evaluated on data the design was picked from.
- Also, in-sample Sharpe 2.31 falls to 0.74 OOS (about 68% decay), which is the usual overfitting pattern.
- Fix: freeze the rule on data through 2026-04-13 and evaluate 2026-04-14 onward once, with no further changes. Fetch new data (the file ends 2026-11-12 12:40; today is 2026-11-29). Report the frozen-rule result as the only OOS number.

---

## MAJOR

### M1. The edge does not replicate on SPY
- `mt5-scalper/backtest/idx/results.txt:33`: `Scalp ORB 5m with swing spy_5m 0.02% 33 trades PF 1.00 ret% +(-0.1)`. The same rule on a closely correlated index is flat after costs.
- Fix: treat as a red flag. Either explain why QQQ differs or count the QQQ result as unconfirmed.

### M2. Volatility filter (vol_max=0.016) chosen on the full sample; results are a cliff, not a plateau
- `review/results_volfilter.md`: filter 1.3% gives +8.59% / Sharpe 1.36; 1.6% gives +17.47% / Sharpe 2.06; 1.9% gives +15.17% / Sharpe 1.71. The 1.6% value was picked after seeing the full-sample results (`review_metrics.py:56`, `vf = 0.016`). The filter's own OOS (+6.18%) still trails B&H (+11.49%).
- Fix: drop the filter, or select it on a pre-holdout window and test it once on the holdout. Add the 1.3-1.9% grid to the sensitivity table, which it currently is not.

### M3. Monte Carlo: bootstrap overstates pass odds at larger risk and reports failure as "STUCK"
- `mc_app.py` bootstrap vs empirical contiguous 60-day windows, same realized outcomes (probe4):

| risk | bootstrap PASS | empirical PASS (238 windows) |
|---|---|---|
| $500 | 26.0% | 24.8% |
| $750 | 36.1% | 26.9% |

  The i.i.d. day bootstrap overstates pass odds by about 9 percentage points at $750, because it destroys the serial clustering of losing stretches (e.g., the 2026-06-12..09-15 window at -7.3%).
- FAILED is 0.0% in every row because `mc_app.py:40` sets STUCK (bal - floor < 150) before the balance can hit the floor. At $750: PASS 36.1%, STUCK 42.9%, TIMEOUT 21.0%, so 64% of challenges do not pass. Headline "pass%" hides this.
- Samples are in-sample: 206 trades, one realized path, no out-of-sample days.
- Fix: use contiguous block resampling; report STUCK + FAILED + TIMEOUT as "not passed"; state that the sample is in-sample.

### M4. Two Monte Carlos in the repo give contradictory answers
- `propfirm-nq/prop_engine.py` `__main__` (run directly, probe output): at $500 risk PASS 45.5%, FAIL 12.6%; at $750 PASS 51.3%. It uses only 23 trades over 65 days (0.35 trades/day, from `qqq_5m.csv`), a 0.02%-of-price cost model, and no contract rounding.
- `mc_app.py` at $500 gives 26.0% PASS (1-year data, app's own costs and rounding).
- Null baselines disagree too: `prop_engine.py` coin-flip baseline gives 17.8% PASS at $500 with zero edge (its null subtracts the mean from every R, so it is not "same win/loss sizes" as its docstring says). `mc_app.py` sign-flip null gives 1.3%.
- Fix: keep one MC, built on the app engine and the full 1-year data. Do not quote 45-51% pass odds; it rests on 23 trades. Use the zero-edge null to judge whether pass odds say anything.

### M5. Benchmark comparison in review_metrics.py is not apples to apples
- `review_metrics.py:46`: `cl = list(closes.values()); rets = [cl[i]/cl[i-1]-1 for i in range(1, len(cl))]`. The first day's open-to-close return is dropped from B&H Sharpe, but the strategy's first day is included. Recomputed with the first day included, B&H OOS Sharpe is 0.90, not 0.81 (probe2). The bias flatters the strategy.
- `review_metrics.py:35` computes strategy MDD from end-of-day equity; `review_metrics.py:45` computes B&H MDD from intraday highs and lows. B&H OOS MDD is 15.15% on the review basis and 14.72% on the EOD basis. Small here, but the bases differ.
- Not risk-matched: the strategy has trades on 155 of 295 days (53%) at about 1.3 MNQ per trade, so its return and B&H's return are not comparable in dollars. Compare Sharpe or return-per-unit-risk on a single basis.
- B&H is price-only (dividends excluded). Minor on its own, but state it.
- Fix: compute both series from EOD equity including the first day; report Sharpe, MDD, and return on that basis; add a risk-matched B&H line.

### M6. Results depend on the QQQ-to-NQ multiplier through the one-contract skip rule; the sensitivity table omits it
- Net P&L at $500 risk (probe7, one-contract minimum, skip if 1 MNQ > risk):
  - k = 37: 165 trades, +$7,405
  - k = 41: 155 trades, +$6,698 (base)
  - k = 45: 142 trades, +$2,638
- A 10% change in the constant moves P&L by 60%. Only the skip rule changes the trade set (price moves cancel in $-risk sizing). `review_metrics.py:75-80` varies EMA, RR, slippage, and vol filter, but never k.
- Skipped trades: 51 signals skipped because 1 MNQ risks >$500 (average $720 per MNQ). They net +$575 at one contract, so the skip is not the bias. The k sensitivity is the problem.
- The ratio is a constant 41 over a year in which QQQ moved from 556 to 763 (file range). NQ/QQQ drifts, and QQQ dividends and NQ basis are not modeled.
- Fix: add k in {37, 41, 45} and a time-varying ratio (or actual NQ bars) to the sensitivity table. Report the number of skipped signals. Stop skipping by size silently: either size fractional-equivalent in the stats or print the skip count with P&L.

### M7. Restart catch-up can open positions at stale prices, silently
- `app.py:131`: `if resume: eng.on_bar(b)` replays missed bars. `engine.py:178-195` (`_enter`) has no staleness check, so a signal from hours ago fills at that bar's open and the trade is booked as normal.
- Fix: on resume, process bars for state and exits only; ignore new signals for bars older than one bar period (or log "stale signal skipped").

### M8. Trailing drawdown is end-of-day only (realism gap for firms with intraday trailing)
- `propfirm-nq/prop_engine.py:42` `floor` uses `hwm`; `:64` updates `hwm` only in `on_close_day`. Unrealized intraday drawdown is never checked.
- Probe6 (configured run): tightest intraday cushion to the trailing floor is $796 (Account-A, 2025-09-30 11:00) and $806 (Account-B, 2025-11-28 11:10). No intraday breach in this sample, so the outcome here does not change. The rule difference still matters for a firm that trails intraday.
- Fix: add an `intraday_trailing` flag to PropRules and implement it; confirm the firm's rule before quoting pass odds.

### M9. Live data feed and missing bars are unverified against the backtest data
- `config.json`: `"feed": "iex"`. IEX-only bars are not the consolidated tape, and missing minutes are not detected. `app.py:145-147` silently skips gaps. The backtest CSV's source is undocumented; all 313 full days have 78 bars, which does not look like raw IEX.
- The opening-range and stop levels depend on exact highs and lows, so the feed changes the signal.
- Fix: document the CSV source; run live and replay on the same feed for one week and diff bars; detect and log bar gaps.

### M10. Fees are understated for futures
- `engine.py:42`: `commission_rt = 1.20` per MNQ round trip, and nothing else. There is no exchange, NFA, clearing, or market-data fee in the model. Run had 207 contract round trips; each extra $2 per contract round trip costs about $414 on +$6,698 net (about 6%).
- Fix: model all-in per-contract fees from the broker's schedule and report net of them. Show the sensitivity.

---

## MINOR

### m1. Half-day sessions: positions are not flattened at the 13:00 close in replay
- Probe: 2 trades entered on half days (2025-11-28, 2025-12-24) exit at `2025-12-01 09:30` and `2025-12-26 09:30` via `engine.py:152-153` ("overnight safety flatten"), at the prior close. P&L is correct, but exit timestamps and review_metrics window attribution (`review_metrics.py:29`, which uses `exit_t`) are wrong. Live uses the real close (`app.py:84-96`), so replay and live differ.
- Fix: derive the close time from the calendar in replay too; book exits on the exit day.

### m2. Wall-clock flatten uses a stale price; replay uses a different one
- `app.py:149`: `px = eng.bars[-1].c`. At 15:58, the last closed bar is the 15:50 bar, which closed at 15:55, so the exit price is about 3 minutes old. Replay exits at the 15:55 bar close, which is the 16:00 price (`engine.py:170`). Two different exit prices for the same rule.
- Fix: use a live quote for the flatten in live mode; in replay, flatten at the 15:55-bar close only with a comment that this is the 16:00 price.

### m3. Stop is offset from the range boundary by (signal close - entry open)
- Spec: stop = other side of the range. `engine.py:191`: `stop = b.o - sd`, where `sd = close - range_low`, so the stop sits at `range_low + (open - close)`.
- Probe2: median deviation 0.010 QQQ, mean 0.024 (0.6% of the stop distance); 2 of 155 trades differ by more than 0.10. Immaterial, but it departs from the spec. `mt5-scalper/backtest/idx/bt.py` has the same construction, so the backtest matches the engine.
- Fix: set the stop to `orl`/`orh` and recompute sizing and R from it; add a test.

### m4. Target fills are at the exact limit price on touch
- `engine.py:166,169`: a target is filled at `max(b.o, tgt)` with no queue or touch-through requirement. Seven target exits. Immaterial here, but conservative would be to require the bar to trade through the level by one tick.

### m5. Test coverage gaps
- `test_app.py:10` reads `qqq_5m.csv` (65 days), not the 1-year file, so the suite never covers the 1-year data.
- `Parity` (`test_app.py:21-34`) compares signals only, not fills or exits.
- No test for stop/target fill prices, the gap-through rule, same-bar stop/target ordering, fee arithmetic, restart catch-up pricing, or the half-day close.

### m6. Operations
- `app.py:53` writes `state.json` with `write_text` (non-atomic); a crash mid-write corrupts restart state.
- `app.py:155-157`: network errors are logged and retried every 30 s with no backoff.
- `app.py:64-81`: no retry on HTTP errors; `timeout=30` only.
- `app.py:59-60`: trade CSVs are rewritten every 30 s (overwritten, not appended). Only the in-memory events list (200 entries) and `app.log` keep history.

### m7. Data-file hygiene
- `mt5-scalper/backtest/idx/qqq_5m_1y.csv`: 318 days, 24621 bars, sorted, unique, all OHLC valid. Partial first day (2025-08-08 starts 15:25). Partial final day (2026-11-12 ends 12:40, 39 bars). One missing bar on 2026-04-15 (14:55 to 15:05 gap). Two half days (2025-11-28 and 2025-12-24, 42 and 39 bars). Dividends not adjusted.
- `qqq_5m.csv` has timestamps with seconds (`12:05:00`), a different format from the 1-year file.

### m8. Regime coverage
- B&H is +18.6% over the full window; the period is mostly one bull regime (skill checklist asks for a flag). Quarterly B&H ranged -4.2% to +19.5%, so it is not one-directional, but the window is short.

---

## Checked and fine

- **Look-ahead (strategy):** causal test passes. Truncating the data at four points (bars 1700, 5000, 12000, 20000) leaves every earlier signal identical, with and without the vol filter (probe3). Signals use the closed bar; entries fill at the next bar's open (`engine.py:156-158`, `engine.py:172-174`). The opening range is built only from 09:30-09:55 bars and is complete before the first signal at 10:00. The vol filter uses only prior-day ranges (`engine.py:60,63`).
- **Live closed-bar gating:** `app.py:123-125` requires bar end + 20 s before a bar is used; dedupe by `done` and `last_t` (`app.py:129-147`).
- **Same-bar ambiguity:** stop is checked before target on every bar (`engine.py:165-169`), which is the conservative order.
- **Gap-through stops:** stop fills use `min(open, stop)` for longs and `max(open, stop)` for shorts, plus 2 ticks (`engine.py:165,168`). Zero of 40 stop exits gapped through the stop at the open (probe2).
- **Costs:** commission, entry slippage, stop slippage, and 15:55 exit slippage are all applied; fees are reported net (`engine.py:197-209`). `test_slippage_costs_money` and `test_fees_reported` pass.
- **Sizing:** whole MNQ contracts, floor division, 95% of room, cap at 50 MNQ (`prop_engine.py:51-56`). Stop sizing includes slippage (`engine.py:186`).
- **Bad bars:** `valid()` rejects zero, negative, and inconsistent OHLC (`engine.py:141-142`); `test_bad_bars_ignored` passes.
- **Overnight:** safety flatten on day rollover (`engine.py:152-153`); flat 15:55 (`engine.py:170`); wall-clock 15:58 flatten and 16:01 day close (`app.py:148-153`). `test_flatten_when_1555_bar_missing` and `test_overnight_safety_flatten` pass.
- **Kill switch:** blocks entries and flattens live (`engine.py:180-181`, `app.py:142-143`). `test_kill_switch_blocks_entries` passes. Paper-only: no broker code.
- **Persistence:** restart test passes (`test_restart_persistence`).
- **PropGuard trailing lock:** floor locks at start once the high-water mark is 2000 above start; `test_trailing_locks_at_start` passes.
- **Consistency rule:** best day must be at most 50% of profit; `test_consistency_blocks_pass` passes.
- **Config run:** `config.json` accounts (750 and 500 risk, 50k start) pass the challenge on day 57 and day 102 with max trailing drawdown $1,264 and $1,279, both under the $2,000 limit (probe3). Probe run: `propfirm-nq/prop_engine.py` rules and `config.json` agree.
- **Time zones and market hours:** live converts to America/New_York (`app.py:68-69,77`); half-day close from the Alpaca clock with a 16:00 fallback (`app.py:84-96`); `test_half_day_close_helpers` passes.
- **Data integrity:** 24621 unique timestamps, sorted, all OHLC valid, no intraday gaps other than the 2026-04-15 one (m7).
- **Parameter sensitivity:** EMA +/-20%, RR 1.6 and 2.4, and 2x slippage keep full-period return within 12.5-15.3% (results.md). Stable.
- **Secrets:** no hard-coded keys found (grep for key-like strings in prop-paper-app and propfirm-nq). Alpaca keys come from environment or `.env`, and are not logged.
- **Benchmark data:** single listed ETF; survivorship bias not applicable. Splits adjusted in live (`app.py:71`).
- **Monte Carlo sizing logic:** `mc_app.py:37` (`size(risk, o[0]/2, 2.0)`) reproduces the app's whole-contract sizing exactly (risk per contract = pts x $2).
- **Event log:** every entry, exit, skip, and failure writes an event (`engine.py:175,194,209-211`).

---

## Proposed next steps (priority order)

1. Declare: NOT PROFITABLE YET. Remove or qualify the OOS claim (C1).
2. Freeze the rule; pull data for 2026-11-13 onward and evaluate once on post-2026-04-13 data (C1, M2).
3. Fix review_metrics benchmark basis (M5) and add k sensitivity (M6).
4. Replace the Monte Carlo with one block-bootstrap version on the app engine, report all non-pass outcomes, and retire the 45-51% number (M3, M4).
5. Fix restart catch-up (M7), half-day flatten (m1), live flatten price (m2), and add the intraday trailing option (M8).
6. Confirm the data feed and fee schedule (M9, M10). Add the missing tests (m5).

## Not verified (no network, no broker, no live feed)

- Whether the QQQ 5m CSV is consolidated or IEX (M9).
- The NQ/QQQ ratio over the year and the actual MNQ fee schedule (M6, M10).
- The prop firm's trailing-drawdown basis (M8).
- Live behavior: feed gaps, restart timing, and flatten fills.
