---
title: Callout Master - v0.35 to v0.37
date: 2026-11-12
tags: [callout-master, release-notes, ml, design]
related: "[[00 Callout Master - Index]]"
---

# Callout Master - v0.35 to v0.37

Fallback copy of the project notes for the Obsidian vault (not connected in this session). Facts come from the repo at commits `1280a02` (0.35.0), `3bd1c15` (0.36.0) and `f1a8ad1` (0.37.0), and from `callout_master/learn.py`, `modeltrain.py`, `simday.py`, `config.py`, `monitor.py` and the design layers at the end of the `<style>` block in `callout_master/ui.py`. Test suite at this point: 161 tests, all passing.

## Summary per version

### 0.35.0 - auto training every 6h, whole-bot backtest after each run (`1280a02`)

- The call learners run every `learn_hours` (6h, `config.py`). The first run starts 10 minutes after launch (`monitor.py`).
- Every training run ends with `learn.verify()`: the whole bot is backtested with the settings before and after the run, on the newest closed calls.
- If the new settings together do worse, they are rolled back automatically. Each check writes `reports/check-*.md` and appends a line to `reports/scores.jsonl`.
- Swing-rule chart tuning stays on its own daily cadence (`autotune_hours`, 24h).

### 0.36.0 - in-app daily coin model, simulated days, redesign (`3bd1c15`)

- **Coin model** (`modeltrain.py`, scored by `coinmodel.py`): retrains in plain Python (standard library only) on the bot's own 4h chart data. Gradient-boosted shallow trees with logistic loss.
- **Judged only on real data.** The newest 21 days (`TEST_DAYS`) are never seen in training. The new model is adopted only if its average return per trade beats both "buy every chance" and the current model by at least 3.0 points (`MIN_EDGE_PTS`), with at least 10 test trades. It can only skip swing buys.
- Adoption replaces `models/coinmodel.json` and keeps the old one as `models/coinmodel.prev.json`. The one-click Undo restores it. Every run writes `reports/model-YYYY-MM-DD.md`.
- **Simulated market days** (`simday.py`) add training examples only. They are never used to judge a model. The training run builds 5 simulated days, seeded by the date, and only when at least 20 real charts exist.
- `/api/scores` and an "Is the bot getting better?" chart on the Backtests page.
- Redesign: monochrome theme, Bahnschrift / Cascadia Mono, elevation tiers, glass chrome. Details in the design section below.

### 0.37.0 - missed-call fixes, skip reasons, trader-count learning, harder simulation (`f1a8ad1`, with WIP `0c43fdd`)

- **Fix: brand-new coins could never reach the call line.** Figures that could not be measured yet were counted as 0. They are now left out.
- **Fix: open swing or celebrity trades silenced fast BUY alerts for days.** Those no longer take focus.
- **Skip-reason logging.** Every dropped coin now logs a reason.
- **Trader-count logging.** Buy and sell transaction counts are recorded per 5 minutes in the price path and the decision log.
- **Learnable buy filters** (`learn.py`, applied by `passes()`). The learner may pick from these grids; the default is `None` (no filter):
  - `min_buy_ratio_1h`: [None, 1.2, 1.5] - buy transactions at least this many times the sells over 1h.
  - `min_buyers_1h`: [None, 50, 150] - at least this many buy transactions in the last hour.
  - Filters can only remove calls, never add them.
- **Learnable exit** (`EXIT_GRID`): `exit_on_sellers_ratio` [None, 2.0, 3.0] - sell when 5m sellers outnumber buyers by this factor, only while in profit.
- Both learners may add these only if they win on newer trades (same held-out rule as before).
- **Harder simulated days.** Market regimes (risk_on / normal / risk_off), decoy rugs and runners, fat-tailed wicks and spikes, and a trader population model. See the parameters section.

## Architecture and parameters

### Learning loop (`config.py`, `monitor.py`, `learn.py`)

| Item | Value | Where |
|---|---|---|
| Call learners (fast-trade SELL settings, buy filters, shadow book) | every `learn_hours` = 6 h | `config.py`, `monitor.py` |
| Swing-rule chart backtest (auto-improve) | every `autotune_hours` = 24 h | `config.py` |
| First training after launch | 10 min after start | `monitor.py` |
| `VERIFY_SHARE` - newest share of closed calls used for the whole-bot check | 0.4 | `learn.py` |
| `VERIFY_MIN` - newest calls needed before a check can overrule the learners | 8 | `learn.py` |
| Whole-bot pass rule | new total >= old total, and new average >= old average - 1.0 pt | `learn.verify()` |
| Floors that learners cannot go below | `migration_min_score` 35, `callout_score` 55 | `learn.py` FLOORS |

Note: the `verify()` pass rule is looser than the 0.35 wording "if worse". It allows an average up to 1.0 point below the old one, provided the total is not lower.

### Coin model training (`modeltrain.py`)

| Constant | Value | Meaning |
|---|---|---|
| `TREES`, `DEPTH`, `RATE`, `BINS` | 80, 3, 0.1, 32 | boosted trees, depth, learning rate, histogram buckets |
| `MIN_LEAF` | 40 | fewest examples in a leaf |
| `L2` | 1.0 | regularisation on leaf values |
| `SUBSAMPLE` | 0.5 | share of fit rows each tree uses |
| `MAX_ROWS` | 30,000 | fit rows (seeded sample) per fit |
| `TEST_DAYS` | 21 | newest days held out, never trained on |
| `CANDLE_S` | 4 h | chart candle size |
| `MIN_COINS` / `MIN_CANDLES` | 40 / 60 | coins and 4h candles needed to train |
| `MIN_TRAIN_EXAMPLES` | 2000 | examples needed to train at all |
| `MIN_TRAIN_TRADES` / `MIN_TEST_TRADES` | 30 / 10 | trades needed for threshold choice / for adoption |
| `MIN_EDGE_PTS` | 3.0 | average return per trade must beat each rival by this |
| `QUANTILES` | 0.90, 0.95, 0.97, 0.98, 0.99 | threshold candidates, chosen on training trades only |
| `FALLBACK_QUANTILE` | 0.97 | used if no candidate qualifies |
| `MAX_CHART_AGE_S` | 20 h | older cached charts are re-downloaded |
| `MAX_CHARTS` | 250 | GeckoTerminal downloads per run |

Label and features (`coinmodel.py`): a candle is positive if the price reaches +100% (`WIN_X` 2.0) before -40% (`LOSE_X` 0.6) within 42 candles (7 days). Scoring needs 12 candles of history (`MIN_HISTORY`).

Trade simulation used for the test: $25 per buy at the next candle's open, 1% fee each side, price impact from pool depth, exits at +100% / -40% / 7 days, compared against buying every chance.

### Simulated days (`simday.py`)

| Item | Value |
|---|---|
| Window | 14 days after launch; 84 four-hour candles; 10-second path for the first 6 h (2161 points) |
| Kind mix (default) | instant_rug 6%, rug 39%, fade 25%, flat 20%, runner 8%, moonshot 2% |
| Regime weights | risk_on 30%, normal 40%, risk_off 30% |
| Regime drift (log, over 14 days) | risk_on +0.25 (runner x1.4, moonshot x1.3); normal 0; risk_off -0.30 (rug x1.15, instant_rug x1.2, runner x0.7) |
| Decoy rugs | 25% of rugs show healthy signals and population until the dump |
| Decoy runners | 25% of runners show rug-like signals (high dev share, thin liquidity) and run anyway |
| Sellers leaving holder count | 8% (`EXIT_P`) |
| Rug sellers start early | 0-25 min before the dump on most rugs, none on decoys |
| Training use | 5 days per training run, only with at least 20 real charts; never used for judging |

Measured rank AUCs (0.5 = coin flip), as given for this release:

- Static signals (dev share, liquidity, top-10 share): 0.63-0.67.
- Sellers / buyers population signals: 0.67-0.72.

These figures are not stored in the repo. `simday.py` only says static signals stay "well below 0.72 for rugs", and the tests assert the bounds (equal signals at or below 0.72; fitted model between 0.55 and 0.85). Treat the exact ranges as unverified until a report or test log records them.

## Design

Source: the last block of the `<style>` in `callout_master/ui.py`, which overrides the earlier dark theme.

### Tokens (`:root`, monochrome theme)

| Token | Value |
|---|---|
| `--bg` | `#090c10` |
| `--surface` | `#10151c` |
| `--surface2` | `#151c25` |
| `--raised` | `#1b2430` |
| `--border` / `--border-strong` | `#1f2833` / `#2a3644` |
| `--violet` (migration badge) | `#7fa6c9` (steel blue) |
| `--glass` | `rgba(16,21,28,.72)` |
| `--glass-edge` | `rgba(255,255,255,.07)` |
| profit (`--buy`) | `#5fd39a` |
| loss (`--sell`) | `#ef6b7b` |

Black-and-white theme in the same file (the later `:root` block): `--bg #000`, `--surface #0b0b0b`, `--text #f2f2f2`, `--muted #8f8f8f`. Green and red remain only on profit and loss numbers.

Fonts: Bahnschrift (`--display`) for headings and figures; Segoe UI Variable / Segoe UI (`--sans`) for text; Cascadia Mono (`--mono`) for prices. No network fonts.

### Elevation tiers

Four tiers: `--e0` none, `--e1` a 1px top highlight, `--e2` a soft drop shadow, `--e3` a deep shadow for dialogs. Glass with backdrop blur only on the header, the sidebar and dialogs. Every text surface stays solid.

Motion: one moment only, the new call card arriving (`arrive`, 420 ms), off under `prefers-reduced-motion`.

### Why

- Monochrome, so the only colour a trader reads is up or down on a number.
- Glass only on chrome that floats over content, so reading surfaces stay solid and legible.
- Local fonts only, so the app renders the same offline and inside the installer.
- Steel blue replaces purple for migration calls, to avoid the generic AI-app look.

## Open decisions

- **pump.fun bonding-curve coins** are invisible until they reach about 85% of the curve. Decide whether to track them earlier.
- **BSC and Base bonding curves** are untracked.
- **First model run** downloads about 250 charts (`MAX_CHARTS`) and takes about 15 minutes. Later runs reuse the cache.
- **The coin model is not yet validated on real data.** It has only been tested on the held-out real days in code. No live adoption result is recorded yet.
- **Stale docstring:** `modeltrain.py` says the training runs "inside the daily auto-improve". The code runs it with the 6-hour learner job (`learn_hours`). The code is the source of truth.

## Tests

- 161 tests, all passing (`python -m unittest discover -s tests`), run at this commit.
- Extension tests: `node --test extension/tests/devwatch.test.js` (not re-run for this note).
