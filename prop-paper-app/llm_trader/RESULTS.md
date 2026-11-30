# AI discretionary trader vs rules (QQQ 5m to MNQ, 2026-07-01 to 2026-11-11, 93 days)
The trader (Opus) saw only the past bars and made one decision at 10:00 ET each day. Costs matched the rules engine. Its full log is in `opus_run_2026-07_to_11.json`.

| Trader | Trades | Total R | Avg R | Win % | t |
|---|---|---|---|---|---|
| **Opus discretionary** | 39 (54 days skipped) | **+1.77R** | +0.045 | 38% | 0.19 |
| Rules F (vol filter) | 35 | -1.67R | -0.048 | | -0.27 |
| Rules A (base) | 60 | -6.29R | -0.105 | | -0.90 |

- Opus beat both rule sets over the same days, but **t = 0.19: not distinguishable from luck**.
- All the profit came from 4 trend days held to the close: +3.6, +3.1, +4.0 and +1.4R. Without them the total is negative.
- Integrity: the agent reports it used only the harness and no data files, did not recognize any prices, and adapted its approach during the run (so its rules were not fixed in advance).
- The idea worth testing next as a fixed rule: a "trend day" filter (stair-step opening drive plus a gap in the same direction plus a break of the multi-day range, held to the close), tested on fresh forward data.
