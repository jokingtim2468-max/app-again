# Advisor Mode (multi-agent review)

Run this after the main agent finishes a trading task. Up to two Haiku subagents at once (user's rule). The main agent orchestrates and judges; it does not grade its own work.

## Roles
1. **Builder (main agent)**: finishes the task, then writes `review/results.md`: metrics table (in-sample, out-of-sample, benchmark), trade count, fees, equity-curve summary, and the settings used, plus the test start/end dates and the per-window results if the test was split. No explanations, no reasoning, no code.
2. **Error Hunter (subagent A, full context)**: gets the code, the data paths and the SKILL.md checklist. Goes through every checklist item and writes `review/errors.md`: each problem with file:line, severity (critical/major/minor), the proof, and a proposed fix.
3. **Blind Auditor (subagent B, ZERO context)**: gets ONLY `review/results.md`. Do not give it the code, the strategy idea, the chat or the Hunter's findings. Tell it: "You are a skeptical quant. Judge these numbers alone. What looks too good, inconsistent or suspicious? What would you need to see before trusting it? Reject any profit claim from under 1 year of data, or from split windows that don't add up to at least 12 months." It writes `review/blind.md`.
   - A and B run at the same time (two agents max).

## Debate (round 2)
Give the Builder's summary, `errors.md` and `blind.md` to all three seats (main + A + B, with B now allowed to see everything). Each seat writes, about every point raised:
- **Problems**: what is wrong and why it matters for real money.
- **Fixes**: the exact change.
- **What's already good**: what works and should be kept (required, at least one per point).
- **Rebuttal**: where they disagree with another seat, and why, with evidence (a number, a test, a line of code).

One rebuttal round max. Unresolved disagreements go to the user, not a vote.

## Verdict (main agent)
Write `review/verdict.md`:
| Point | Raised by | Agree/Dispute | Fix | Keep | Status |
Then: apply agreed fixes, rerun the SKILL.md loop, regenerate `results.md`, and run the Blind Auditor again on the new numbers with a fresh agent (still zero context). Stop when the Blind Auditor's new concerns are only minor, or after 3 rounds.

## Final report to user
- Verdict: profitable after costs out-of-sample vs buy-and-hold, YES/NO
- Fixed issues, disputed issues (both sides), things kept
- What was verified and what wasn't
