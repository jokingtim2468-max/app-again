# Meme Coin Callout Master

A Windows desktop app that watches meme coins across Solana, Base, Ethereum and BSC, calls out
the ones showing signs of a run, flags launchpad migrations as they happen, and paper-trades
every callout so you can see whether the callouts actually make money.

It only alerts. It never places trades or touches a wallet — you act on callouts in your own
terminal (Axiom).

## Install (Windows)

Paste into Command Prompt:

```bat
curl -L -o "%TEMP%\CalloutMasterSetup.exe" https://github.com/jokingtim2468-max/app-again/releases/latest/download/CalloutMasterSetup.exe && "%TEMP%\CalloutMasterSetup.exe"
```

The wizard installs for your user only (no admin prompt). The app checks for a newer release
each time it opens and each time it closes, and installs it silently. Both the command above
and auto-update download from GitHub Releases without a login, so they work only while this
repository is public and a release has been published.

## The app

A native window (Rust + the WebView2 that ships with Windows — no Electron) over a local
monitor engine. Four feeds, refreshed every few seconds:

- **Radar** — every watched coin that passes the safety filters, ranked by score. Click a row
  for the reasons and warnings.
- **Buy / sell signals** — every buy signal, with its sell target, stop and time left, then how it ended.
- **Migrations** — pump.fun coins closing in on graduation, and coins that just migrated.
- **Callers** — posts from the Telegram channels (and X accounts) you follow, and the alert log.

The bar under the title shows the track record, split by coin type and by high-risk.
Paste any contract address into the box to watch it. Settings holds alert channels and
thresholds.

## Where coins come from

| Source | What it finds |
|---|---|
| DexScreener boosts and profiles | Coins being promoted right now |
| GeckoTerminal new pools | Every pool created in the last few minutes on each chain |
| GeckoTerminal pump.fun list | Most-traded coins still on the bonding curve |
| Telegram channels / X | Contract addresses posted by callers you follow |
| You | Addresses pasted into the app |

New pools are watched for 30 minutes; anything scoring 40+ is kept for two more hours and
re-scored every 30 seconds, which is how spikes are caught.

## Scoring

| Signal | Points | What it means |
|---|---|---|
| Volume acceleration | 25 | Last 5 minutes trading far faster than the coin's recent average |
| Buy pressure | 20 | Buys outnumber sells in the last 5m and 1h |
| Price momentum | 20 | Price starting to move (−10 if it already ran +200% in 1h: late) |
| Turnover | 10 | 1h volume large compared to pool liquidity |
| Freshness | 10 | Pair is hours old, not weeks |
| Attention | 10 | Active DexScreener boosts, socials listed |
| Trend | 5 | Price and trade count both up since the previous check |
| Fresh migration | +8 | Graduated from its launchpad in the last 6h |
| Callers | +6 | Enough followed callers posted it in the last hour |

Score ≥ 65 is a **CALLOUT**, ≥ 80 is **STRONG**. A pair under 10 minutes old gets no
acceleration or momentum points: there is no history to compare against.

Never called: liquidity under $15k, market cap outside $30k–$20M, fewer than 8 trades in 5m,
already down 70% on the day, nobody able to sell (honeypot pattern), liquidity dropping 25%+
between checks.

## Migrations

- **About to migrate** — a pump.fun coin at 85%+ of its bonding curve with real volume gets an
  alert. Progress is estimated from the coin's price using pump.fun's curve formula; pump.fun's
  own API blocks automated access, so this is not read from them directly.
- **Just migrated** — a launchpad coin whose open-market pool is under an hour old. These are
  called at a lower score (45) and tagged `MIGRATION`. Detection covers pump.fun → PumpSwap,
  LetsBonk and other Raydium LaunchLab pads, Meteora DBC, Moonshot and Boop on Solana, and
  four.meme on BSC, plus any coin the monitor saw on a curve earlier that now has a real pool.

## Rug plays and dev-sell exits

Solana coins that RugCheck marks dangerous are still called, labelled **HIGH RISK**, with the
reason shown (Settings can drop them instead). For every Solana callout the monitor records
the creator wallet's balance and re-checks it every 2 minutes; if it falls by half or more you
get a **DEV SOLD** alert and the paper trade closes at that price.

That check goes through RugCheck's API, so it lags the chain. Treat it as a backup: the real
exit is the sell-on-dev-sell order in Axiom, which reacts on-chain.

## Modes: Paper and Real

The switch at the top of the app:

- **Paper** (default): nothing goes to your phone or desktop notifications (except Whale alerts,
  see below).
- **Real**: BUY / TRIM / SELL signals go to your phone (Discord / Telegram) and desktop
  (extension) for you to trade on Axiom.

The paper account is fully automatic in both modes: a pretend account starting at $1,000 trades
every signal as if you had followed each one. The installer sets the app to start with Windows,
because nothing — paper trades, sell alerts — runs while the app is closed.

## Whale watch (celebrity posts → new coins)

The **🐋 Whale** tab follows famous accounts through free public Telegram mirrors (no X API):
`tweetsofelon` (Elon Musk), `trumptruthposts` (Trump's Truth Social) and `WatcherGuru` (viral
"JUST IN" news), checked every 15 seconds. Change the list in Settings.

- Each new post is read for words a coin could be named after: $TICKERS, #hashtags, "quoted
  phrases", Names And Phrases, SHOUTED words. Mirror headers and filler words are ignored.
- For 30 minutes the app searches DexScreener for coins with those names created after the post
  (launchpad curves included), every 20 seconds per word.
- The first match with real trading (5+ trades in 5 minutes) is alerted **with the post
  attached**, to your phone even in Paper mode (Settings can turn that off), along with how many
  copycats share the name, a RugCheck danger flag and the exit plan.
- It becomes a CELEB signal with an exit plan built for big multiples: sell 50% at +100%, 25% at
  +300%, the rest rides a 25% trailing stop that arms at +50%; stop −35%; out after 3 hours. The
  paper account buys it at half a normal signal's size.

Set expectations from what the live check found: coins do launch off these posts (three
"locked and loaded" coins within 45 minutes of one Trump post), but nearly all sat at $1.5k–3k
market cap afterwards. Bots buy within seconds, so you are never first. The Paper tab will show
whether the occasional runner pays for the rest before you put real money on it.

## Paper trading

The **Paper** tab shows the paper balance, profit today / this week / this month / all time, a
balance chart, open positions and every fill. It is built to be honest rather than flattering:

- **Reaction time.** Each buy fills 20 seconds after the signal (seeing the alert, opening
  Axiom, clicking) and each sell or trim 10 seconds after, at the price at that moment, not the
  alert price. The fills table shows how far the price moved while "you" reacted.
- **Price impact.** Fills use the pool's real size: a big order in a small pool fills worse.
- **Fees.** 1% platform fee per side plus $0.05 network fee per transaction.
- **Sizing.** The same risk rule as the BUY alerts, applied to the paper balance: a stop-loss
  costs 2% of it, at most 25% of it per coin, at most 1% of the pool.
- If the paper balance runs out, signals are skipped and listed. **Reset…** starts over with
  any balance. All the delays and fees are in Settings.

## Buy and sell signals

Every callout is a **BUY** alert with its exit plan in real prices:

```
BUY near $0.0001 | SELL at $0.00012 (+20%) | STOP $0.00008 (-20%) | trailing 10% once +15% | max hold 60m
```

After that the app tracks the coin. **TRIM** alerts take profit in steps: sell 50% of the
position at +20%, another 25% at +50% (change the steps in Settings, or leave them empty to sell
everything at the take-profit). After the first trim the stop moves up to break-even, so the rest
can't turn into a loss on a slow fade. **SELL NOW** comes when the first of these happens:

| Exit | Default |
|---|---|
| Trims | 50% at +20%, 25% at +50%, the rest rides |
| Trailing stop | price falls 10% from its high after being up 15%+ |
| Stop loss | −20% |
| Dev sold | creator wallet dumped half or more (Solana) |
| Time up | 1 hour after the buy |

All of these are in Settings. The **Buy / sell signals** feed shows each open signal's sell
price, stop and minutes left. Coins already up 100%+ in the last 5 minutes are marked down
hard, so the app does not call the top of a pump.

The app does not trade. Set the same targets as limit orders in Axiom when you buy, because
SELL alerts arrive up to 30 seconds after the move (2 minutes for dev sells).

The track-record bar applies the same exits to every signal, minus 3% assumed fees and
slippage, and splits results by coin type. Stops are recorded at the real price, so a coin that
gaps from −10% to −80% between checks counts as −80%.

## Protecting your money

- **Holder check** (Solana). Every coin about to be called is checked for how much of the supply
  the 10 biggest wallets hold, leaving out pools and lockers. 30%+ is a warning; 50%+ marks it
  HIGH RISK. Linked insider wallets (funded from the same source) holding 5%+ is a warning, 20%+
  is HIGH RISK. The radar shows each coin's top-10 share.
- **Position size.** Enter your bankroll in Settings → Stake. Every BUY then says how much
  to put in: enough that hitting the stop loses 2% of your bankroll, never more than 25% of it,
  and never more than 1% of the pool's liquidity, so you can still get out.
- **Loss guard.** After 3 losing signals in a row, or signals down 40% combined in 24 hours,
  BUY alerts pause for 2 hours and a red banner says why. Sell alerts keep running.
- **Your wallet (read-only).** Paste your Solana wallet's public address in Settings. Any new
  coin that lands in it, even one the app never called, gets the same exit plan, sell alerts
  and dev-wallet watch. When it leaves your wallet the app marks it "you sold". Only ever paste
  the public address: never a private key or seed phrase.
- **Caller leaderboard.** Each signal remembers which Telegram channels or X accounts posted the
  coin first. The Callers column ranks them by how their coins actually did.
- **Daily summary** to Discord or Telegram at 22:00 (change or turn off in Settings): signals
  closed, win rate, average, best and worst, and what the suggested sizes would have made.

## Wallet profit & loss

The **P&L / Journal** tab opens with what you actually made, from your wallet balance:
**Today**, **This week** (from Monday), **This month** and **All time**, in dollars and percent,
plus a wallet-value chart and a bar for each of the last 30 days.

- Connect Phantom in Settings → Wallet, or add public addresses there (several, comma separated, are
  added together). Trading on Axiom? Axiom's wallet is a normal Solana wallet: copy its address
  from Axiom's wallet menu and paste that. No Phantom needed, and never a private key. Every 5 minutes the app values them: SOL plus every coin held, at market
  price. Coins whose pool has under $500 of liquidity count as $0, so airdropped spam can't
  inflate your balance.
- Profit for a period = value now − value at the start − money you put in + money you took out.
  Sending SOL in or out is not profit, so:
  - when the SOL balance jumps while your coins stay the same, the move is listed under the
    charts with one switch: deposit (not profit) or not a deposit. Click to flip it any time.
    Until you flip it, it counts as profit or loss. These checks only appear on this tab (with a
    count on the tab name), never in the alert log or on your phone. Selling a coin is not
    flagged: the coin leaves your wallet or its value drops by about what the SOL went up;
  - you can also record a deposit or withdrawal yourself under the charts.
- Tracking starts when you add the wallet; earlier history isn't reconstructed.

## Trading journal

The **Journal** tab (top left) keeps your real trades, the way stock traders do.

- **Logs itself.** A coin landing in a watched wallet opens a trade; it closes when the coin
  leaves. **I took this** on a signal logs it with the suggested size and closes it when the
  signal closes. **Add trade** covers anything else. Automatic prices are the market price when
  the app saw the trade, so click any trade to correct entry, exit, size or fees.
- **Your notes on each trade:** did you follow your plan, mistakes (FOMO, chased a pump, ignored
  stop, sold too early, held too long, oversized, revenge trade, no plan, ignored warning), how you
  felt, a 1–5 rating of how well you traded it (not how it paid), and free notes.
- **Stats:** net P&L, win rate, average win and loss, profit factor, expectancy per trade, max
  drawdown, biggest win and loss, streaks, average hold, and an equity curve.
- **Breakdowns** by setup, plan discipline, mistake (what each one cost you), feeling, caller,
  hour you entered, day of week, and how the trade was logged.
- **Export CSV** for Excel or Google Sheets. The nightly summary includes your journal P&L.

## Chrome extension (for Axiom)

The installer puts the extension in `%LOCALAPPDATA%\Programs\CalloutMaster\extension`
(Start menu → Callout Master → Chrome extension folder). Add it once:

1. Open `chrome://extensions` and turn on **Developer mode** (top right).
2. Click **Load unpacked** and pick that folder.

App updates replace the folder; Chrome picks up the new version the next time it starts.

What it does, while the app is running:

- **BUY / SELL NOW notifications** in Windows, even when the app window is hidden. Clicking one
  opens the coin in Axiom.
- **Panel on Axiom coin pages** for coins the app called: buy price, take-profit and stop prices
  with copy buttons (paste them into Axiom's TP/SL), current P&L, time left, dev-wallet status.
  It turns red and flashes on SELL NOW.
- **On-chain dev-sell alarm.** It subscribes to the creator wallet through a Solana RPC
  websocket, so it reacts to the dev's transaction as soon as the network reports it (well under
  a second on a good RPC), instead of the app's 2-minute check. It then raises an alarm and
  brings the coin's Axiom tab to the front. A balance check every 10 seconds backs it up.

The extension never clicks or trades on Axiom. Your exits are the TP/SL and sell-on-dev-sell
orders you set in Axiom, which run on Axiom's servers and react fastest. The public Solana RPC
is rate-limited; for the quickest dev alarm, paste a free Helius or QuickNode URL into the
extension's settings (click its icon → Settings).

## Callers feed

- **Telegram (free):** comes with five public channels that post Solana contract addresses:
  `spydefi`, `dexscreener_trending`, `crypto_kingcall`, `Maestrosdegen`, `Memecoin_ChanneI`
  (checked November 2026; several are paid promotion, so watch the caller leaderboard). Add or
  remove channels in Settings. The app reads each channel's public page every minute; no
  account or key. Private channels can't be read.
- **X (optional):** needs a paid X API token plus the account handles.

A coin posted by 2 different callers within an hour joins the watchlist and gets a score bonus.
Posts already on a channel when the app starts are shown but not counted.

## Alerts on your phone

Settings → Discord webhook URL (Server Settings → Integrations → Webhooks), or a Telegram bot
token and chat ID (create a bot with @BotFather).

## Swing trades (hold for hours to days)

The **📈 Swing** tab looks for coins worth holding rather than flipping. Every 10 minutes it
reads the 15-minute charts of trending and on-radar coins and signals a **📈 SWING BUY** when all
of these hold:

- 6+ hours of trading history, market cap $250k–$50M
- price above its 8-hour average, and that average rising
- within 10% of its 24-hour high, on 4-hour volume at least 1.5x the 4 hours before
- not up more than 150% in 4 hours (not late), not more than 50% below its all-time high (not dead)

Exit plan: sell 50% at 2x and 25% at 4x, move the stop to break-even, let the rest ride a 30%
trailing stop (armed at +40%) for up to 7 days; stop-loss −30%. The paper account trades every
swing signal automatically. The rules live in one file (`callout_master/swing.py`) shared by the
app and the backtest, so a backtest result is a result for the bot you run.

### Backtest

```bash
python -m callout_master backtest
```

Downloads up to ~10 days of 15-minute charts for GeckoTerminal's trending, busiest and launchpad
coins (plus name searches), then runs the swing bot through all of them on one clock in a
simulated FOMO-style account: $1,000, 1% fee per buy and sell, price impact from pool size, buys
at the next candle's open after a signal, stops filled at the open when the price gaps through
them. Each coin is labelled a "gem" by its own chart (10x from first candle to best), not by hand.
The report lists every trade and why it was made, gems vs normal coins, and gems the bot missed.

First run (78 coins, ~20 days): $1,000 → $1,084.92, 27 trades, 33% won; trades on gems
+$206, on normal coins −$121. Full report: `docs/backtest-2026-11-11.md`.

Limits: the history is ~10 days, so older coins start mid-life; pool depth in the past is
estimated from today's; and the coin lists are what is busy *now*, which favours survivors — a
backtest on them flatters any strategy.

## Logs, health and getting fixes

- **Logs** are in `%APPDATA%\CalloutMaster\logs`: `engine.log` (data-source failures, alerts
  that didn't send, update checks, crashes with full error details; 5 files of 2 MB, oldest
  dropped) and `app.log` (the window: start-up problems and updates).
- **Health** (top right) turns amber or red when problems pile up. It shows the problems,
  grouped, with error details.
- **Suggested changes:** the app reads its own results and proposes setting changes with the
  numbers behind them — e.g. raise minimum liquidity when stops keep gapping far past the stop,
  stop following a Telegram channel whose coins lose, shorten the max hold when time-outs lose.
  Each needs 10–15 closed signals of its kind first. Nothing changes until you press **Apply**;
  **Dismiss** hides it for good.
- **Copy report for Claude** puts a ready-made prompt on the clipboard: problems, signal results
  by type, risk and caller, how stops actually filled, the paper account, the suggestions and the
  settings with every token, webhook and key blanked out. Paste it into Claude Code with this
  repository open to get fixes. A copy is saved daily in `%APPDATA%\CalloutMaster\reports`
  (the last 30 are kept).
- The app only manages signals and paper positions **while it is running**. Close it with coins
  open and no SELL alerts fire; keep your stop orders in Axiom as well.

## Development

```bash
python -m unittest discover -s tests       # tests (Python 3.10+, no dependencies)
python -m callout_master serve --open       # engine + page in your browser
python -m callout_master stats              # track record as JSON
```

Layout: `callout_master/` is the engine (sources, scoring, tracker, local server, page);
`shell/` is the Rust window; `installer/` is the Inno Setup wizard.

Every push builds the installer in GitHub Actions and test-installs it. To publish an update,
bump `__version__` in `callout_master/__init__.py` and `version` in `shell/Cargo.toml`, then
push. The build publishes `v<version>` as the latest release if it does not exist yet.
