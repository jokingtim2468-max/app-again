# memetrader — evolved + reinforcement-learned meme-coin traders (research, paper trading)

| Command | What it does |
|---|---|
| `pip install -r requirements.txt` | install |
| `python -m memetrader fetch` | download ~2000 hourly bars for ~26 meme coins (DexScreener + GeckoTerminal, free), whale trades ≥ $5k, DexScreener paid promotions (boosts), and tweet counts if `X_BEARER_TOKEN` is set |
| `python -m memetrader evolve --mode small` / `--mode growth` | genetic breeding with mutation (rule-based trader) |
| `python -m memetrader rl` | reinforcement learning (REINFORCE policy gradient), bred with a genetic algorithm |
| `python -m memetrader watch --hours 2` | watcher finds promoted/trending Solana coins and starts one agent per coin that **paper-trades** with the RL policy |
| `pytest` | tests |

## Test protocol (no leakage)
- Every coin is cut to the **same time window** (all start and end together).
- Coins are split by a fixed shuffle into **train coins** and **unseen test coins**. Training never sees the test coins; the test is run once at the end.
- Features use only past data (unit-tested: adding future bars never changes earlier features).
- Costs are realistic for small accounts: 0.3% swap fee, price impact from pool liquidity, fixed network fee per swap (Solana $0.02, ETH $3), $1 minimum trade, entries at the *next* bar's open, stop-loss assumed to fill before take-profit.

## Breaking a cap
`evolve` widens a gene's allowed range when the best individuals sit at its limit (up to hard safety limits), and on a plateau it triples mutation and replaces 40% of the population with new random individuals.

## Modes
- `small`: optimised for a $20 start (fixed fees dominate, so it learns to trade rarely).
- `growth`: must hold up at $20, $500 and $5,000 at the same time (the score is the worst of the three), because price impact grows with size.

Logs: `~/.config/memetrader/logs/memetrader.log` (rotating, 1 MB × 5). Results: `results/`.

**Not financial advice. No live trading is implemented.**
