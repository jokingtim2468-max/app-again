# Meme Coin Callout Master

Watches DexScreener for meme coins showing the signs that tend to come before a run, sends a
callout (console, Discord, Telegram), then paper-trades every callout so you can see whether
the callouts actually make money before risking any.

It only alerts. It never places trades or touches a wallet — you act on callouts in your own
terminal (Axiom).

## What triggers a callout

Every 30 seconds it pulls newly boosted / newly profiled tokens on Solana, Base, Ethereum and
BSC, and scores each 0–100:

| Signal | Points | What it means |
|---|---|---|
| Volume acceleration | 25 | Last 5 minutes trading far faster than the hourly average |
| Buy pressure | 20 | Buys outnumber sells in the last 5m and 1h |
| Price momentum | 20 | Price starting to move (−10 if it already ran +200% in 1h: late) |
| Turnover | 10 | 1h volume large compared to pool liquidity |
| Freshness | 10 | Pair is hours old, not weeks |
| Attention | 10 | Active DexScreener boosts, socials listed |
| Trend | 5 | Price and trade count both up since the previous check |
| Fresh migration | +8 | Token graduated from its launchpad in the last 6h |

Score ≥ 65 is a **CALLOUT**, ≥ 80 is **STRONG**. Each one is tagged `MIGRATED`, `BONDING`,
`NEW PAIR` or `ESTABLISHED`.

Never called: liquidity under $15k, market cap outside $30k–$20M, fewer than 8 trades in 5m,
already down 70% on the day, nobody able to sell (honeypot pattern), liquidity dropping 25%+
between checks.

### Rug plays and dev-sell exits

Solana tokens that RugCheck marks dangerous are still called, labelled **HIGH RISK**, with the
reason shown (set `"rug_mode": "reject"` to drop them instead). For every Solana callout the
monitor records the creator wallet's balance and re-checks it every 2 minutes; if it falls by
half or more you get a **DEV SOLD** alert and the paper trade closes at that price.

That check goes through RugCheck's API, so it lags the chain. Treat it as a backup: the real
exit is the sell-on-dev-sell order in Axiom, which reacts on-chain.

## Is it making money?

```bash
python -m callout_master stats
```

Each callout is entered at the alert price and closed at +50% (take profit), −30% (stop),
dev sell, or after 24h, minus 3% assumed fees and slippage. Results are split by coin type and
by clean vs high-risk, so you can see which kind of callout pays. Stops are recorded at the
real price, so a coin that gaps from −10% to −80% between checks counts as −80%.

## Run it

Windows: download `CalloutMasterSetup.exe` from the repo's Releases page and run the wizard.
The app checks for a newer release each time it starts and updates itself.

From source (Python 3.10+, no dependencies):

```bash
python -m callout_master          # monitor forever
python -m callout_master once     # one scan
python -m unittest discover -s tests
```

## Settings

`config.json` is created on first run in `%APPDATA%\CalloutMaster` (Windows) or
`~/.callout_master`. Every threshold above is in there. For phone alerts fill in either:

- `discord_webhook_url` — Server Settings → Integrations → Webhooks → copy URL
- `telegram_bot_token` + `telegram_chat_id` — create a bot with @BotFather

## Releasing an update

Bump `__version__` in `callout_master/__init__.py`, commit, then push a matching tag
(`v0.1.1`). GitHub Actions builds the installer and publishes the release.

Auto-update downloads from GitHub Releases without a login, so it only works while this
repository is public.
