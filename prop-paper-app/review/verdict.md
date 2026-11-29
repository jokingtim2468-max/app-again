# Verdict: trading-review-loop advisor round 1 (2026-11-29)

| Point | Raised by | Agree/Dispute | Fix | Keep | Status |
|---|---|---|---|---|---|
| C1: OOS is not a holdout (ORB+swing variant chosen on Aug-Nov 2026, inside the OOS half) | Hunter | Agree | Freeze rules now; judge only on data after 2026-11-12 (paper/live forward test) | Causal signals, verified at four cut points | Open: needs new data |
| Does not beat buy-and-hold OOS | Hunter + Blind | Agree | None possible in code | Lower drawdown than B&H ($4.2k vs $7.4k) | **NOT PROFITABLE** |
| M5: benchmark not apples-to-apples (first day dropped, intraday vs EOD drawdown) | Hunter | Agree | B&H now daily from first open, EOD drawdown; B&H OOS Sharpe 0.81 to 0.90 | Report both | Fixed |
| M6: results depend on the NQ/QQQ multiplier | Hunter | Agree | Added to sensitivity: ratio 37 gives +14.8%, 45 gives +5.3% | | Fixed (reported); real NQ data still needed |
| M7: restart catch-up opens trades at stale prices | Hunter | Agree | Catch-up manages exits only; test added | Restart persistence | Fixed |
| Target "unwired" | Blind | Dispute | Targets work but are rarely hit (7 of 155 at 2R; 106 exits at 15:55, 40 stops). The strategy is effectively break-and-hold-to-close | | Resolved (explained) |
| Drawdowns "impossible" | Blind | Dispute (partly) | Each window restarts at $50k, so % values differ. Now also reported in $ | | Fixed (clarity) |
| "Walk-forward" mislabelled | Blind | Agree | Renamed to calendar windows of one fixed run | 4 of 5 windows profitable | Fixed |
| M2: vol filter picked on the full sample, cliff at 1.3% | Hunter + Blind | Agree | Treat filter results as in-sample only | | Open |
| M3/M4: day-bootstrap Monte Carlo overstates odds; old 23-trade MC invalid | Hunter | Agree | Quote contiguous rolling-window odds only (~25% at $750, ~9-10% recent) | | Documented |
| M1: no edge on SPY (PF 1.00) | Hunter | Agree | | | Noted: edge may be QQQ-specific noise |
| M8-M10: intraday trailing firms, IEX feed, fee schedule | Hunter | Agree | Need the user's firm and broker | | Open (user input) |
| Minor m1-m8 | Hunter | Agree | Half-day exit timestamps, stale flatten price, partial last day, tests on the 65-day file | | Logged, not fixed |

The second Blind Auditor run was skipped: the remaining concerns (C1, single regime, real NQ data) cannot be fixed with the current data, so a fresh auditor would raise the same majors.

**Final: profitable after costs out-of-sample vs buy-and-hold: NO.**
