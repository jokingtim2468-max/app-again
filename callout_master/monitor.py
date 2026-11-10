"""The polling loop: discover -> fetch -> score -> alert -> track outcomes."""
from __future__ import annotations

import sys
import time
from pathlib import Path

from . import alerts, signals, sources
from .config import Config
from .tracker import Tracker


class Monitor:
    def __init__(self, cfg: Config, data_dir: Path, src=sources):
        self.cfg, self.src = cfg, src
        self.tracker = Tracker(data_dir / "callouts.db")
        self.watch: dict[tuple[str, str], float] = {}  # token -> last time discovery saw it
        self.prev: dict[tuple[str, str], dict] = {}    # token -> previous snapshot
        self.rug: dict[str, dict | None] = {}          # solana address -> rugcheck summary
        self.last_dev_check = 0.0

    def poll(self) -> list[str]:
        """One cycle. Returns the alert messages it sent."""
        cfg, now, sent = self.cfg, time.time(), []
        for key in self.src.discover(cfg.chains):
            self.watch[key] = now
        self.watch = {k: t for k, t in self.watch.items() if now - t < cfg.watch_hours * 3600}
        dev_sold = self._dev_sellers(now)
        open_tokens = set(self.tracker.open_tokens())

        by_chain: dict[str, list[str]] = {}
        for chain, addr in set(self.watch) | open_tokens:
            by_chain.setdefault(chain, []).append(addr)

        for chain, addrs in by_chain.items():
            pairs = self.src.fetch_pairs(chain, addrs)
            for addr in addrs:
                key, pair = (chain, addr), pairs.get(addr)
                snap = signals.snapshot(pair) if pair else None

                if key in open_tokens:
                    if addr in dev_sold:
                        sent.append(self._say(f"🚨 DEV SOLD: creator wallet dumped {addr} - exit now"))
                    for row in self.tracker.update(chain, addr, snap and snap["price"], cfg, now, addr in dev_sold):
                        sent.append(self._say(
                            f"📊 RESULT ${row['symbol']}: {row['status'].upper()} at {row['result_pct']:+.1f}% "
                            f"after costs (peak {(row['peak_price'] / row['entry_price'] - 1) * 100:+.0f}%)"))
                if not pair or key not in self.watch:
                    continue

                ev = signals.evaluate(pair, self.prev.get(key), None, cfg)
                check_rug = bool(ev.level(cfg)) and chain == "solana" and cfg.use_rugcheck
                if check_rug:
                    # Only spend RugCheck calls on tokens about to be called.
                    if addr not in self.rug:
                        self.rug[addr] = self.src.rugcheck_summary(addr)
                    ev = signals.evaluate(pair, self.prev.get(key), self.rug[addr], cfg)
                    if self.rug[addr] is None:
                        ev.warnings.append("rugcheck unavailable - contract risk unchecked")
                self.prev[key] = snap

                level = ev.level(cfg)
                if level and self._should_alert(chain, addr, ev.score, now):
                    dev_bal = self.src.creator_balance(addr) if check_rug and cfg.dev_sell_alerts else None
                    if dev_bal == 0:
                        ev.warnings.append("dev wallet already holds 0 - dev-sell trigger won't fire")
                    self.tracker.record(chain, addr, (pair.get("baseToken") or {}).get("symbol", "?"),
                                        pair.get("url", ""), ev.score, snap["price"], now,
                                        ev.category, ev.risky, dev_bal)
                    sent.append(self._say(alerts.format_callout(level, pair, ev, snap)))
        return sent

    def _dev_sellers(self, now: float) -> set[str]:
        """Addresses of open callouts whose creator wallet dumped since we called them."""
        cfg, sold = self.cfg, set()
        if not cfg.dev_sell_alerts or now - self.last_dev_check < cfg.dev_check_seconds:
            return sold
        self.last_dev_check = now
        for row in self.tracker.open_rows():
            if row["chain"] != "solana" or not row["dev_balance"]:
                continue
            bal = self.src.creator_balance(row["address"])
            if bal is not None and bal <= row["dev_balance"] * (1 - cfg.dev_sell_drop):
                sold.add(row["address"])
        return sold

    def _should_alert(self, chain: str, addr: str, score: float, now: float) -> bool:
        last = self.tracker.last_callout(chain, addr)
        if not last or now - last["called_at"] >= self.cfg.cooldown_minutes * 60:
            return True
        return score >= last["score"] + self.cfg.recall_score_jump

    def _say(self, text: str) -> str:
        alerts.send(text, self.cfg)
        return text

    def run_forever(self) -> None:
        print(f"Watching {', '.join(self.cfg.chains)} every {self.cfg.poll_seconds}s. Ctrl+C to stop.", flush=True)
        while True:
            started = time.time()
            try:
                self.poll()
                print(f"[{time.strftime('%H:%M:%S')}] watching {len(self.watch)} tokens", flush=True)
            except Exception as exc:  # keep the monitor alive through any single bad cycle
                print(f"[warn] poll failed: {exc!r}", file=sys.stderr)
            time.sleep(max(1.0, self.cfg.poll_seconds - (time.time() - started)))
