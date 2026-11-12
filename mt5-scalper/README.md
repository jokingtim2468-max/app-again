---
tags: [mt5, trading, scalper, ea]
---
# AdaptiveScalper (MT5 EA)

M1 EMA-cross scalper with a 1000-EMA (M1) trend filter and RSI confirmation. Built for a **$100 start**; its settings change automatically as account equity grows or shrinks.

## Equity tiers
| Equity | Risk/trade | Max open | SL (×ATR) | TP (×SL) | Trail (×ATR) |
|---|---|---|---|---|---|
| < $250 | 1.0% | 1 | 2.5 | 2.0 | off |
| $250–1k | 1.0% | 2 | 2.5 | 2.0 | off |
| $1k–5k | 0.8% | 3 | 2.5 | 2.0 | off |
| $5k–25k | 0.6% | 4 | 2.5 | 2.0 | off |
| $25k+ | 0.5% | 5 | 2.5 | 2.0 | off |

v1.1: stop/target fixed at the backtested values; trades 07:00–16:00 UTC only (set `InpUTCOffset` to your broker's server offset). See [[backtest/RESULTS]].

Lot size = (equity × risk%) ÷ (loss per lot at SL), rounded down to the broker's lot step. If that comes out below the minimum lot (common at $100), the minimum lot is used only when its real risk is at most 2× the target; otherwise the trade is skipped.

## Safety
- Spread cap, trading-hours window, 5% daily loss stop, 30% drawdown stop from peak equity
- Only trades on a new bar, using a magic number to track its own positions
- Log file: `MQL5/Files/AdaptiveScalper_<SYMBOL>.log`

## Install
1. Copy `AdaptiveScalper.mq5` to `MQL5/Experts/` (in MT5: File → Open Data Folder).
2. Compile in MetaEditor (F7), then attach to an **EURUSD M1** chart and enable Algo Trading.
3. Choose a low-spread pair. On a $100 account use a broker with **0.01 minimum lots** and leverage of 1:100 or more.

## Sandbox test (2026-11-12, MetaQuotes-Demo)
- `calculate_lot_size` EURUSD, $1 risk, 10-pip SL → 0.01 lot (matches EA math)
- BUY 0.01 @ 1.10976, SL 1.1088 / TP 1.111 → retcode 10009 executed; closed @ 1.10978 → 10009
