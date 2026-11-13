# Callout Master: feature inventory

Every tab, card, setting group and background system, one line each. Read from the code
(`callout_master/ui.py` nav and settings form, `monitor.py` methods, `config.py` fields).

The end goal (from CLAUDE.md): the app should only call the best coins and buy and sell on time,
and end up as just **Bot Calls** and the **Journal**. Each line says whether it is:

- **core**: needed to produce, time and record the Bot Calls and the Journal
- **useful**: improves those calls or their results, but they work without it
- **optional**: a side strategy, an alert channel, or evidence only

Paper only: nothing in the app trades real money. Real mode only sends alerts to the user, who trades.

## Views and navigation

| View | Where | What it does | Need |
|---|---|---|---|
| Bot calls | sidebar "Bot calls" (`data-view="dash"`) | Top section: overnight bar, VIP alarm, 7-day strip (bot paper profit and your wallet profit), setup checklist, every call with its status, exit plan and paper result, morning summary (with the Monday keep-or-cut line), "Your coin now" card. Bottom section "Whales & tweets": one time-ordered feed of celebrity posts, VIP tweets and caller posts, with All / Whales / VIP tweets / Callers chips | core |
| Overnight bar | top of Bot Calls (`#nightBox`) | Run overnight / Stop, wake time, mute toggle, learner log | useful |
| P&L / Journal | sidebar (`journal`) | Wallet P&L charts, profit by day, trading journal with notes and CSV export. Wallet buys and sells are logged by themselves: source "bot call" when one of our calls on the same coin is within 2 h of the buy, "own trade" otherwise | core (Journal) |
| Paper & Backtests | sidebar (`paper`) | Paper section on top: balance, unlimited book, sims leaderboard, each specialist alone, open positions, every fill. Backtests section below: every backtest, learner and replay report, the scorecard chart, Undo | useful |
| Extension | sidebar, bottom (`ext`) | Download the extension (zip or the folder), the pairing code (show, reset), your own alert sounds for buy / sell / VIP (upload, play), step-by-step install | useful |
| Swing | sidebar (`swing`) | Swing coins and their chart checks | core (swing calls appear on Bot calls) |
| Multi-day traction (Swing tab) | sidebar (`swing`), second table | Coins that spike in the same 2-4 h UTC window on 3+ of the last 5 days, with score, days hit and next window; `active` when the window is open | optional |
| Callers & alerts (in Settings) | Settings, section "Callers & alerts" | Caller leaderboard, every alert the bot sent (caller posts are in the Whales & tweets feed) | useful |
| Health (dialog) | small Health icon in the sidebar, or Tools in Settings | Errors, warnings, suggestions, auto-improve with Undo, problems, report for Claude | useful |
| Settings (dialog) | sidebar Settings, or header button | Sections: Wallet (with Connect a wallet and Disconnect; shows Phantom or Jupiter), Stake, Alerts, Keys, Overnight, Watcher, Callers & alerts, and a collapsed Advanced section for everything the learners tune | core |
| Wallet link page | `GET /connect` (opened by Connect a wallet in your browser) | Phantom or Jupiter Wallet (browser extensions) signs one harmless message; only the public address and the wallet kind are stored. One wallet at a time: linking the other replaces it. Local computer only | useful |
| Setup checklist | top of Bot calls (dismissable; back from Settings or Tools) | Connect the wallet, X key (optional), Helius watcher URL (optional), install the extension (ticks when it first talks to the app) | useful |
| Trade dialog | Journal "Add trade" / take a call | Enter a trade by hand with plan rating, mistakes, notes | core (Journal) |
| Mode switch | header Paper / Real | Paper trades every signal; Real sends signals to the user. Real is disabled during overnight | core |
| Header status and mood chip | header | Last update, watching count, market mood | useful |
| Update banner | header (`updBtn`) | Shows when a newer release is downloaded and can be installed | useful |

Hotkeys: Ctrl+Shift+B opens the Axiom buy page for the focus coin, Ctrl+Shift+S the sell page.

## Card types on Bot Calls

| Card | Meaning | Need |
|---|---|---|
| NEW PAIR | Pair under 24 h old, called on its first strength | core |
| LAUNCH | pump.fun coin watched from launch; its own sell rules | core |
| MIGRATED | Just graduated to a DEX; migration bonus added to score | core |
| ESTABLISHED | 24 h or older; fake-token filter applies | core |
| NEWS | Coin named after a news keyword; tracked separately | optional |
| BONDING | Still on a bonding curve; shown for watching | useful |
| SWING | Held for hours to days by swing rules and the coin model | core |
| SESSION | A coin in its multi-day session window (watched from 30 min before it opens); judged separately by the learners and sims | optional |
| INU | Any coin with INU in its symbol or name; watched while it keeps trading; judged separately (no score bonus) | optional |
| CELEB | Launched right after a famous post (Whale watch) | optional |
| MY BAG | Coin in one of your wallets; gets sell signals only | useful |
| HIGH RISK tag | RugCheck or holder check flagged it | core |
| STRONG / CALLOUT level | Score at or above the strong line / the call line | core |
| TRACKED QUIETLY | Another trade is open (one coin at a time); no alerts | useful |

## Settings (grouped as in the window)

Wallet (`wallets`, `wallet_kind`): read-only public address of one linked wallet, Phantom or Jupiter (a stored kind that is missing reads as Phantom); Connect a wallet links one and replaces the other, Disconnect removes it. Never a private key or seed phrase. core.
Stake (`trade_usd`, `bankroll_usd`, `risk_per_trade_pct`, `one_coin_at_a_time`): size of each trade and whether one coin is taken at a time. core.
Alerts (`discord_webhook_url`, `telegram_chat_id`, `speak_alerts`, `celeb_alerts_always`, `vip_alarm`, `summary_hour`, `terminal_url`): where alerts go and how loud. useful.
Keys (`telegram_bot_token`, `x_bearer_token`, `solana_rpc`): API keys and the RPC URL. Local config only. core.
Overnight (`overnight_wake`, `overnight_mute`, and the "Overnight mode now" toggle): optional.
Watcher (`watcher_rpc_ws`): the optional chain watcher websocket, shown as a password field with Show. Status comes from the health view. optional.
Callers & alerts (`tg_channels`, `celeb_channels`, `vip_accounts`, `x_accounts`, `traders`): which feeds to follow, plus leaderboards and the alert log. useful.
Advanced (collapsed; the learners tune these themselves): call line (`callout_score`, `migration_min_score`, `near_migration_pct`, `min_liquidity_usd`, `rug_mode`, `x_min_mentions`), exits (`take_profit_pct`, `stop_loss_pct`, `trail_arm_pct`, `trail_drop_pct`, `trims`, `track_hours`), filters (`max_top10_pct`, `trader_min_trades`, `trader_min_win_rate`, `autotune_on`), loss guard (`guard_*`), paper account (`paper_unlimited`, `paper_start_usd`, `paper_buy_delay_s`, `paper_sell_delay_s`, `paper_fee_pct`, `paper_tx_fee_usd`), RPC and trade link (`solana_rpc`, `terminal_url`).

Config-only (in `config.json`, not in the window): `chains`, poll and scan intervals, `paper_sims`
(the ten sim overrides), `specialists_on`, `specialist_weights`, `watcher_*` (chain watcher),
`exit_by_category`, `mood_offsets`, `entry_filters`, `coinmodel_threshold`, `autotune_prev`,
`learn_hours`, `autotune_hours`. Learned values are written here by the learners.

## Background systems

| System | Module | What it does | Need |
|---|---|---|---|
| Polling loop | `monitor.py` `poll()`, `run_forever()` | Discover, fetch, score, alert, track outcomes, about every 30 s | core |
| Discovery | `sources.py`, `monitor._discover` | DexScreener new pairs, boosted and trending coins, pump.fun curves | core |
| Scoring | `signals.py`, `specialists.py` | Momentum score 0-100 from one snapshot; specialists vote (order flow, chart, crowd, coin model, smart wallets); weighted average | core |
| Safety | `sources.py` (RugCheck), `monitor._safety_exit` | RugCheck risk, holder share, dev-sell exit | core |
| Calls and tracker | `tracker.py` | SQLite record of every call and its outcome | core |
| Paper account | `paper.py` | The pretend account: reaction delay, fees, price impact, unlimited or $ limited | core |
| Exits | `tracker.py` exit logic, `replaylab._exits` | Trims, stop, trailing stop, profit lock, sellers ratio, per-type rules | core |
| Journal | `journal.py` | Your own trades, notes, plan rating, CSV export | core |
| Learners: which calls | `learn.py` `run` | Buy filters learned from closed calls; kept only if they win on newer calls | core |
| Learners: when to sell | `learn.py` `run_exits` (and per-type `exit_by_category`) | Sell rules learned from 10 s price paths, per call type | core |
| Learners: misses | `learn.py` `run_shadow`, `monitor` shadow book | Silent shadow book of coins not called; loosens a threshold only with proof | useful |
| Learners: weights, mood | `learn.py` `run_weights`, `run_mood`, `mood.py` | Specialist weights; market-mood call-line offsets | useful |
| Backtest after training | `learn.py` `verify` | Old vs new settings together on newest calls; rolls back if worse | core (guard) |
| Undo | `monitor.undo_autotune` | Restores the settings the last run changed | core (guard) |
| Coin model | `coinmodel.py`, `modeltrain.py` | Learned odds a coin doubles before it falls 40%; swing buy threshold | useful |
| Simulated days | `simday.py` | Seeded normal-market days used for training only, never for judging | useful |
| Auto-improve (swing rules) | `autotune.py`, `backtest.py` | Daily backtest of swing rules; adopted only if it wins on unseen charts | useful |
| Swing | `swing.py`, `basebreak.py`, `monitor.swing_tick` | Swing rules on 4 h charts; base-break setup for weeks-long holds | core |
| Sims | `sims.py` | Unlimited paper books, each with one setting changed (and the `INU only` book, which trades only INU calls); never change live settings | useful |
| Multi-day traction | `traction.py`, `monitor._traction_step` | 14-day hourly history per coin; recurring 2-4 h session spikes (3+ of last 5 days, 2x median); ⏰ SESSION heads-up 30 min before a window; top patterns watched ahead of their window | optional |
| INU coins | `traction.is_inu`, `traction.TractionBook.inu_keep` | Symbol ends in INU or name has the word Inu; watched while trading (`inu_watch_minutes`, `inu_idle_hours`); category INU | optional |
| Solo books | `solo.py` | Each specialist's earnings if it traded alone | useful |
| Smart wallets | `smart.py` | Wallets whose early buys went on to double; a vote, refreshed daily | useful |
| Traders | `traders.py` | Public wallets of followed traders; alert once proven | optional |
| Wallet P&L | `pnl.py` | Value of your wallets over time, profit by day, week, month | useful |
| Whale watch | `celebs.py` | Celebrity posts from public Telegram mirrors, hunts the coins they launch | optional |
| VIP alarm | `vip.py`, `monitor._vip_alarms` | Siren, spoken line, banner for a new VIP post; never buys | optional |
| Caller feeds | `twitter.py`, `telegram.py` | Count distinct callers per coin (X, public Telegram) | useful |
| Chain watcher | `watcherfeed.py`, `watcher/` (Rust sidecar) | Follows new pump.fun coins from creation; in progress, separate agent | useful |
| Replay lab | `replaylab.py` | Replays the last 14 days of decisions with today's settings; after each version and, overnight, after each training run | useful |
| Backtests reports | `reports/*.md` | Written by the learners, backtests and replay; listed in the Backtests view | useful |
| Decision log | `decisions.py` | Every decision as one JSON line; the input for all learners and reports | core |
| Alerts | `alerts.py` | Console, Discord, Telegram (Real mode) | useful |
| Morning summary | `morning.py` | Yesterday's paper result, best sim, learner changes; one card on Bot Calls | useful |
| Overnight mode | `overnight.py`, `monitor.night_*` | Paper-only night: learners every 2 h, swing tune at start and every 12 h, replay after training, stops at the wake time, report for the morning | optional |
| Health and problems | `diagnostics.py` | Errors per hour, problems log, suggestions, "report for Claude" | useful |
| Auto-update | `updater.py` | Checks GitHub releases about every 30 min; verifies SHA-256; installs | useful |
| Help texts | `helptext.py`, `GET /api/help` | The "?" popovers, one dict | useful |
| Local server | `server.py` | 127.0.0.1 only; reads open, writes need the per-launch token | core |
| Wallet link | `walletlink.py`, `ed25519.py`, `connect.py` | One-time nonce (5 min, used once, local computer only); the Ed25519 signature is checked in pure Python (RFC 8032); only the public address and the wallet kind (phantom or jupiter) are stored. Jupiter is found through Wallet Standard or `window.jupiter.solana` | useful |

## Endpoints (local server, token needed for writes and most reads)

`/connect` (local wallet-link page), `/api/wallet/nonce`, `/api/wallet/link`, `/api/wallet/unlink`, `/api/ext/download`, `/api/ext/pairing`, `/api/ext/pairing/reset`, `/api/sounds` (list, upload, `/api/sounds/<slot>` to play),
`/api/state`, `/api/config`, `/api/help` (open), `/api/overnight` (GET status, POST start or stop),
`/api/summary`, `/api/paper`, `/api/sims`, `/api/solo`, `/api/pnl`, `/api/journal`, `/api/journal.csv`,
`/api/backtests`, `/api/scores`, `/api/diagnostics`, `/api/coin`, `/api/watch`, `/api/suggestion`,
`/api/autotune/run`, `/api/autotune/undo`, `/api/update/check`, `/api/update/install`, `/api/report/save`.
