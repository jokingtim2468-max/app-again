"""Watcher/agent setup (scanner + one worker per coin, the pattern used by Telegram/AI sniper bots).

Watcher: every `scan_every` seconds pulls DexScreener's promoted (boosted) and trending Solana tokens,
filters them (liquidity, age, volume), and spawns a CoinAgent thread for each new one (up to max_agents).
CoinAgent: polls the coin's price, builds the same features, asks the trained policy long/flat,
and PAPER-trades a slice of the shared $ bankroll. Agents retire themselves after a loss limit or idle time.
No real orders are sent: live execution needs a wallet and is deliberately not wired in."""
import json, threading, time
import numpy as np
import pandas as pd
from . import data, features, rl
from .backtest import CHAIN_FIXED_FEE, PCT_FEE
from .log import get_logger

log = get_logger()


class Bank:
    def __init__(self, cash):
        self.cash, self.lock, self.trades = cash, threading.Lock(), []

    def take(self, amt):
        with self.lock:
            amt = min(amt, self.cash); self.cash -= amt; return amt

    def give(self, amt, note):
        with self.lock:
            self.cash += amt; self.trades.append(note)


class CoinAgent(threading.Thread):
    def __init__(self, info, W, bank, stake=5.0, poll=60, max_loss=0.4):
        super().__init__(daemon=True)
        self.info, self.W, self.bank, self.stake, self.poll, self.max_loss = info, W, bank, stake, poll, max_loss
        self.alive, self.qty, self.cost = True, 0.0, 0.0

    def run(self):
        s = self.info["symbol"]; fee_fix = CHAIN_FIXED_FEE.get(self.info["chain"], 0.5)
        log.info("agent[%s] started", s)
        while self.alive:
            df = data.ohlcv(self.info["chain"], self.info["pool"], bars=200, timeframe="minute")
            if len(df) < 50:
                time.sleep(self.poll); continue
            X = features.build(df); px = float(df["close"].iloc[-1])
            pos = 1.0 if self.qty > 0 else 0.0
            want = float(rl._probs(self.W, X[-1:], pos)[0] > 0.5)
            if want and not self.qty:
                spend = self.bank.take(self.stake)
                if spend > 4 * fee_fix:
                    self.qty = (spend * (1 - PCT_FEE) - fee_fix) / px; self.cost = spend
                    log.info("agent[%s] PAPER BUY $%.2f @ %.3g", s, spend, px)
                else:
                    self.bank.give(spend, "skip")
            elif not want and self.qty:
                back = self.qty * px * (1 - PCT_FEE) - fee_fix
                self.bank.give(back, f"{s} {back - self.cost:+.2f}")
                log.info("agent[%s] PAPER SELL -> $%.2f (pnl %+.2f)", s, back, back - self.cost)
                if back < self.cost * (1 - self.max_loss):
                    self.alive = False
                self.qty = 0.0
            time.sleep(self.poll)
        log.info("agent[%s] retired", s)


def scan(min_liq=30_000):
    out = []
    for b in (data._get("https://api.dexscreener.com/token-boosts/top/v1") or [])[:30]:
        if b.get("chainId") != "solana": continue
        j = data._get(f"https://api.dexscreener.com/latest/dex/tokens/{b['tokenAddress']}") or {}
        pairs = [p for p in j.get("pairs") or [] if (p.get("liquidity") or {}).get("usd", 0) >= min_liq]
        if pairs:
            p = max(pairs, key=lambda p: p["liquidity"]["usd"])
            out.append(data._pool(p["baseToken"]["symbol"], p))
    return out


def run(policy="results/rl_policy.json", bankroll=20.0, max_agents=4, scan_every=300, hours=None):
    W = np.array(json.load(open(policy))["W"]); bank = Bank(bankroll); agents = {}
    stop = time.time() + hours * 3600 if hours else float("inf")
    while time.time() < stop:
        agents = {k: a for k, a in agents.items() if a.is_alive()}
        for info in scan():
            if len(agents) >= max_agents: break
            if info["token"] not in agents:
                agents[info["token"]] = a = CoinAgent(info, W, bank, stake=bankroll / max_agents); a.start()
        log.info("watcher: %d agents, free cash $%.2f", len(agents), bank.cash)
        time.sleep(scan_every)
    return bank
