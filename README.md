# polybot: Polymarket BTC Up/Down (5m/15m) research + paper/live bot

```bash
pip install -r requirements.txt
python -m pytest -q
python -m polybot.server   # http://127.0.0.1:8000
```
Modes: `POLYBOT_MODE=paper` (default) or `live`. Live refuses to place orders unless `LIVE=1`, `POLY_PRIVATE_KEY`
is set in `.env`, and `params/gate.json` records a holdout PF > 1 at recorded asks plus at least 14 days of paper trading with PF > 1.
No backtest results are claimed yet. See notes/.
