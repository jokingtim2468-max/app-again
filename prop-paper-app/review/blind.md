# Blind review: QQQ 5m intraday strategy (MNQ proxy)

**Verdict: do not trust these numbers.** The drawdown column is internally impossible, the target parameter appears not to be wired to outcomes, and the reported profit does not reconcile with the stated $500 fixed risk. The strategy also does not beat buy-and-hold out-of-sample.

Scope note: judged only from the results pasted in the task. No other files were read.

---

## 1. Suspicious or inconsistent points

**A. Drawdowns that cannot all be right (sub-window DD larger than the window that contains it).**
- Full period max DD **7.14%** is smaller than the OOS max DD **7.81%**. OOS is a subset of the full period.
- Full period DD **7.14%** is smaller than the 2026-06-12..2026-09-15 window DD **7.81%**, which also sits inside the full period.
- In-sample DD **2.57%** is smaller than the 2025-12-10..2026-03-13 window DD **2.64%**, and that window sits entirely inside in-sample.
- Filtered version: full period DD **4.72%** is smaller than filtered OOS DD **5.21%**.

On one equity path, a sub-window's drawdown can never exceed the drawdown of the full path. Either the windows were run as separate backtests (so they are not slices of one run, although trade counts and fees sum exactly, which argues against this), or DD is computed on different bases. The DD column cannot be trusted as reported.

**B. The take-profit parameter appears to have no effect on outcomes.**
- Target 1.6R, base, and target 2.4R all show **155 trades and 56% win rate**. Fees are $469, $475 and $478.
- Changing a take-profit distance should move the win rate. Identical win rates across a 1.6R vs 2.4R change suggest the target is not wired to exits, or exits are dominated by something else (time stops, session close). Either way the sensitivity result is not evidence of robustness.

**C. Profit does not reconcile with the $500 fixed risk.**
- Assume the base target is 2.0R (implied by the 1.6R / 2.4R bracket). At 56% wins and $500 risk, expected gross is 0.56 x 2 x 500 - 0.44 x 500 = **+$340 per trade**, or about **+$52,700** over 155 trades.
- Reported full-period net is **+$6,700** (about $43 per trade, roughly 0.09R). Back-solving from the win rate, the implied average win is about **0.95R**, not 2R.
- Moving the target from 2.0R to 1.6R at constant win rate should cost about 87 wins x $200 = **~$17,400**. The reported change is -0.94pp, about **-$470**. That is roughly 37x smaller than the arithmetic implies.
- Either the stop/risk definition, the target definition, or the P&L accounting is not what the description says.

**D. Slippage doubling scales less than linearly.**
- Full period: fees $475 minus commission (155 x $1.20 = $186) leaves $289 of slippage. Doubling slippage should add about $289 (fees about $764). Reported $702 adds only **$227** (about 79%).
- Filtered: fees $392 minus commission (123 x $1.20 = $148) leaves $244. Doubling should add about $244 (fees about $636). Reported $578 adds only **$186** (about 76%).
- Some slippage terms are likely not doubled, or the cost model is not what is described.

**E. Additive, not compounded, returns.**
- In-sample +9.95% and OOS +3.44% sum to +13.39%, which matches the stated +13.40%. Compounded they would give +13.73%.
- The five quarterly returns (+2.87, +3.16, +10.07, -7.31, +4.61) sum to exactly +13.40%. Compounded they give about +13.25%.
- Filtered quarters sum to +17.46% vs +17.47% stated.
- Additive returns are not wrong by themselves, but the basis (fixed starting capital, sum of trade P&L, fees included or not) must be stated.

**F. Filtered Q5 return is identical to unfiltered Q5.**
- Unfiltered 2026-09-15..2026-11-12: +4.61%, 20 trades. Filtered: +4.61%. The filter changes Q1, Q2, Q3 and Q4, yet leaves Q5 to two decimal places. Either the filter never fired in that window (then say so and show the day count) or this is a copy error.

**G. The volatility filter threshold sits on a spike.**
- Filter at 1.3%: **+8.59%** (83 trades). At 1.6%: **+17.47%** (123 trades). At 1.9%: **+15.17%** (151 trades).
- A 0.3pp move in the threshold changes return by 6 to 9pp. Compare the EMA and target sensitivities, which move by 2pp or less. This is the classic signature of a threshold tuned to a local peak.
- The 1.6% value appears to have been chosen with knowledge of full-period results. The filtered OOS improvement (+3.44% to +6.18%) is therefore contaminated.

**H. Severe in-sample to out-of-sample decay.**
- Return over ~7 months: +9.95% to +3.44%. Sharpe: 2.31 to 0.74. Win rate: 60% to 52%. Max DD: 2.57% to 7.81%.
- The only losing quarter (2026-06-12..2026-09-15: -7.31%, 35% win, Sharpe -5.46) produces the full-sample DD. The filtered version still loses -4.57% in that window with 17% win on 12 trades.

**I. "Walk-forward" is mislabelled.**
- The quarterly windows are calendar slices of one fixed-parameter run. Nothing is re-fit per window. Calling them walk-forward overstates the validation.
- The 2026-04-14 split date is not justified anywhere.

**J. Sharpe ratios are not comparable across rows.**
- Quarterly Sharpe ranges from -5.46 to +4.31. The annualisation convention, risk-free rate and return frequency are not stated. Q3 with +10.07% and 1.37% DD producing 4.31 is high enough to need checking.

**K. Parameter base choices are unexplained.**
- EMA -20% (15.33%) beats the base (13.40%) by about 2pp. The base is not the best neighbour, and the reason for choosing it is not given.

**L. Trading-day count looks high (low confidence, check the calendar).**
- "295 trading days after warm-up" for 2025-09-11 to 2026-11-12. My rough count of US sessions across that span is about 290 to 295 before any warm-up, so 295 after warm-up looks too high.

**M. Exposure and proxy are undefined.**
- "MNQ via QQQ x41.0" is not explained. The number of contracts, notional, margin and return on capital at risk are never reported. Basis, roll, session hours and point-value differences between QQQ x41 and real MNQ are not addressed.
- "Buy & hold QQQ (unlevered)" is therefore not a like-for-like comparison with an unknown exposure.

**N. "Profitable windows 4/5" is not evidence.** Five windows with one loss is a count, not a statistic, and the windows overlap the split.

---

## 2. What I would need before trusting this

1. **Trade log**: entry and exit timestamps, side, entry price, stop, target, R-multiple, exit reason, gross P&L, fees, net P&L. The target-invariance and R-arithmetic problems can only be resolved from this.
2. **Definitions**: max DD basis (closed-trade or mark-to-market, dollars or percent, peak reset rules), Sharpe annualisation, whether returns include fees, additive vs compounded.
3. **One equity curve**, with DD recomputed and sub-window metrics taken as true slices of it.
4. **Proof the stop, target and time-exit logic is wired**, with a breakdown of exit reasons.
5. **Sizing and capital**: contracts, notional, margin, and return on capital at risk. Buy-and-hold run at the same notional for a fair comparison.
6. **Split and parameter history**: why 2026-04-14, when each parameter (EMA, target, 1.6% filter) was chosen, and whether any choice was made after seeing OOS results. A genuine holdout that was never inspected.
7. **Real walk-forward**: re-optimise on each trailing window and trade the next one, reporting the stitched OOS result.
8. **Full parameter grid with plateau analysis**, not single-knob tweaks. The 1.6% filter needs a visible plateau, not a spike.
9. **Longer data**: the OOS is ~7 months, under the 12-month bar. Multi-year data and at least one other regime (the Q4 2026 loss suggests a regime shift).
10. **MNQ data or a basis analysis**, session and timezone definitions, confirmation that signals use closed bars only (no look-ahead), and fill-model validation against real executions.
11. **Data checks**: gaps, holidays, session count, dividend and split adjustment for QQQ, and the end date (data stops 2026-11-12; today is 2026-11-29).

---

## 3. Does it beat buy-and-hold after costs, out-of-sample?

**NO.**

- OOS return: strategy **+3.44%** vs buy-and-hold **+11.49%**.
- OOS Sharpe: **0.74** vs **0.81**.
- Return per unit of max DD: 3.44 / 7.81 = **0.44** vs 11.49 / 15.15 = **0.76**. The strategy is worse on this measure too.
- Filtered OOS, +6.18% vs +11.49%, is still worse, and the filter threshold was likely chosen with OOS data present.
- Full period also underperforms: **+13.40%** vs **+18.58%**. The strategy only looks better on DD and Sharpe, and the DD figure is itself inconsistent (point A).
- Buy-and-hold wins in three of five quarters on return (Q1, Q3, Q4 by the reported figures) and the strategy's only losing quarter is the worst one.
- Under the stated rule, the OOS window is 7 months, so even a YES would be rejected. In-sample, OOS, the individual quarters and the filter sub-windows are all under 12 months as standalone profit claims. Only the full ~14-month span is admissible as a profit claim, and it fails on DD and reconciliation grounds.

---

## 4. What looks genuinely solid

- **Reconciliations hold for counts and P&L components.** Trades: 80 + 75 = 155, and 34 + 34 + 41 + 26 + 20 = 155. Fees: 267 + 208 = 475, and the quarters sum to 475. Filtered: 62 + 61 = 123 trades and 218 + 174 = 392 fees.
- **Win rates reconcile.** In-sample wins (~48) plus OOS wins (~39) give 87 of 155, which is 56%.
- **Sub-period returns are internally consistent.** The in-sample, OOS and quarterly figures agree when the 2026-03-13 to 2026-06-12 quarter is split at 2026-04-14. Buy-and-hold also compounds correctly: 1.0636 x 1.1149 ≈ 1.1858.
- **Costs are stated explicitly** and are modest (about 1% of capital in fees). Doubling slippage costs only about 0.5pp, so the strategy is not cost-fragile at this scale.
- **Full span is ~14 months**, so the full-period figure passes the length rule.
- **Losing quarter and weak OOS are reported**, not hidden. That is the right behaviour, even though the results are poor.
- **Modest, fixed $500 risk per trade** is a sensible sizing discipline if the mechanics are correct.

---

**Bottom line:** the internal reconciliations of counts and fees are clean, but the drawdown column is impossible as reported, the target parameter looks unwired, the profit is roughly an order of magnitude below what the stated risk model implies, and the strategy loses to buy-and-hold out-of-sample. Do not act on it until the trade log and the points in section 2 are resolved.
