---
title: Alpaca Desk - trading rules
tags: [alpaca, stocks, swing, ict, rules]
created: 2026-12-01
status: paper (not started - waiting for Alpaca paper account)
---

# Alpaca Desk - trading rules

Claude trades US stocks/ETFs on Alpaca itself (no separate bot). Paper first. Real money only after
paper beats buy-and-hold SPY (after costs, with smaller drawdown) AND the user explicitly says go.
API keys go through the secure credential form only; never in chat, never in files.

## Schedule
- Swing check-in: every hour on the hour, 9:30-16:00 ET, market days only (holidays skipped).
- News/ICT: wake 5 min before scheduled high-impact events (CPI, NFP, FOMC, big-cap earnings),
  stage orders, stay up to 60 min or until those trades close. Still-open trades keep their stops
  and become swing trades.
- Usage guard: if a check-in finds nothing to do (no positions, no setups), it ends in under a
  minute. If the user reports usage pressure, drop to 3 check-ins (open, midday, 15:30).

## Risk (applies to every account size)
- Max 10% of equity at risk per trade (entry minus stop, times shares).
- Max 30% of equity at risk across all open trades at once.
- Daily stop: equity down 5% on the day -> no new trades until next session.
- Weekly stop: down 10% on the week -> paper review before trading again.
- No profit cap. Winners run under a trailing stop.

## Every trade
- Placed as a bracket/OTO order: entry + hard stop at Alpaca from the first second. Trailing stop
  added once in profit. Nothing ever depends on Claude being awake.
- Stop distance from volatility: 1.5x the 14-day ATR (not a fixed %), so normal wiggle does not
  knock trades out. Size = (equity x risk%) / stop distance.
- Max hold 3 trading days. Day 3: still trending -> tighten trail to 1x ATR to lock most of the
  gain; stalling or falling -> close.

## Gap protection
- No holding a stock through its own earnings unless it is the planned news trade.
- Overnight risk counted at 1.5x (gaps), so overnight positions are sized smaller.
- Liquid names only: average daily volume > 1M shares, price > $5; ETFs preferred overnight.

## Honest results
- Paper fills get a cost charged on top: 0.05% per side normally, 0.15% on news trades.
- Journal every trade: setup type (ICT / breakout / trend / news), reasoning, entry, stop, exit,
  result. After 3-4 weeks report each setup type separately; drop any that loses money.
- Benchmark: SPY buy-and-hold over the same days.

## Live-account rules (only if user approves going live)
- Check the current FINRA pattern-day-trader rule before going live. If still in force and
  equity < $25k: max 3 same-day round trips per 5 days; news trades held overnight or skipped.
- Tax: user keeps Alpaca's yearly 1099. Claude is not a licensed advisor.

## Forbidden
- Margin and short selling until paper shows an edge and the user approves.
- Leveraged ETFs, options, penny stocks.
- Raising any limit above without the user saying so.
