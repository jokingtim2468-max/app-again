"""python -m nybot --data bars.csv --accounts accounts.json"""
import argparse
import json
import logging
import os
from logging.handlers import RotatingFileHandler

from .account import Account, PropRules
from .backtest import run
from .data import load_csv
from .sample import generate
from .strategy import StrategyConfig


def main(argv=None):
    ap = argparse.ArgumentParser(description="NY breakout swing bot (paper) for prop accounts")
    ap.add_argument("--data", help="CSV of 5m bars (NY time). Omit to use synthetic demo data.")
    ap.add_argument("--accounts", help="JSON list of accounts; default: 3 accounts")
    ap.add_argument("--log", default="logs/nybot.log")
    a = ap.parse_args(argv)

    os.makedirs(os.path.dirname(a.log) or ".", exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[RotatingFileHandler(a.log, maxBytes=1_000_000, backupCount=5),
                                  logging.StreamHandler()])
    data = a.data
    if not data:
        data = "sample_bars.csv"
        generate(data)
        logging.info("No --data given; generated synthetic demo bars at %s", data)

    specs = json.load(open(a.accounts)) if a.accounts else [
        {"name": "Prop-A"}, {"name": "Prop-B", "risk_pct": 1.0}, {"name": "Prop-C", "risk_pct": 0.25}]
    accounts = [Account(s["name"], PropRules(**{k: v for k, v in s.items() if k != "name"}))
                for s in specs]
    run(load_csv(data), accounts, StrategyConfig())

    print(f"\n{'Account':10} {'Start':>10} {'Balance':>11} {'P/L':>10} {'Trades':>6} {'Win%':>5}  Status")
    for acc in accounts:
        n = len(acc.trades)
        wins = sum(t["pnl"] > 0 for t in acc.trades)
        print(f"{acc.name:10} {10000:>10,.2f} {acc.balance:>11,.2f} {acc.balance-10000:>10,.2f} "
              f"{n:>6} {100*wins/n if n else 0:>5.0f}  {acc.status}")


if __name__ == "__main__":
    main()
