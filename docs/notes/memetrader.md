---
tags: [memetrader, trading, ml, genetic-algorithm, reinforcement-learning]
---
# memetrader notes

## Data sources (free, verified working 2026-12-02)
- DexScreener search `api.dexscreener.com/latest/dex/search?q=SYM`: pick the top 4 pools by liquidity, keep the one with the longest history (the most liquid pool is often brand new).
- GeckoTerminal OHLCV `/networks/{net}/pools/{pool}/ohlcv/hour?limit=1000&before_timestamp=`: about 30 requests a minute, so the fetcher sleeps 2.2 s between calls.
- Whale trades: `/pools/{pool}/trades?trade_volume_in_usd_greater_than=5000`. This only covers the most recent trades, so the history uses a whale proxy instead (a volume z-score weighted by candle body size).
- Promotions: `token-boosts/latest/v1` and `token-boosts/top/v1`.
- X/Twitter: returns 401 without a paid API token; the feature is filled with 0 when no token is set.

## Run 1 (2026-12-02): 21 coins, same window of 1997 hours, 10 train / 11 unseen
- Unseen coins: buy-and-hold $20 → $13.78 on average (the market fell 31%).
- Genetic algorithm (small mode): $20 → $19.81 on average, 4 of 11 coins profitable, 6.8% drawdown.
- RL hybrid: $20 → $20.10 on average; at $1000 → $979.91.
- Conclusion: no real edge found. The models learned to mostly stay out of the market, which beat buy-and-hold only because the market fell.
