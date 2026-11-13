"""Client for the chain watcher: a small Rust sidecar (watcher/, shipped as engine/watcher.exe) that
follows every new pump.fun coin from its creation while it still moves.

The watcher serves http://127.0.0.1:<watcher_port>/coins?active_since=SECONDS (one request per scan)
with rolling 1m/5m stats per coin, plus sniper_share (the share of supply held by the same-slot buyers).
This client turns that into rows keyed by mint. If the watcher is not running, every call returns None
and the engine works exactly as before; the reason is kept for the health line. Standard library only.
"""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request

# Localhost only, and never through a system proxy (an HTTP_PROXY setting must not catch this call).
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


class WatcherFeed:
    def __init__(self, port: int, timeout: float = 0.8):
        self.base = f"http://127.0.0.1:{int(port)}"
        self.timeout = timeout
        self.up = False
        self.error = "not asked yet"
        self.coins_last = 0
        self.last_ok = 0.0
        self.failures = 0

    def _get(self, path: str):
        with _OPENER.open(self.base + path, timeout=self.timeout) as r:
            return json.loads(r.read().decode("utf-8"))

    def coins(self, active_since: float = 600) -> list[dict] | None:
        """Coins with a trade in the last active_since seconds. None when the watcher is not answering."""
        try:
            data = self._get(f"/coins?active_since={int(active_since)}")
        except (OSError, ValueError) as e:  # URLError and timeouts are OSError; bad JSON is ValueError
            self._down(e)
            return None
        rows = [r for r in (data.get("coins") or []) if isinstance(r, dict) and r.get("mint")]
        self.up, self.error, self.coins_last, self.last_ok = True, "", len(rows), time.time()
        return rows

    def stats(self) -> dict | None:
        try:
            return self._get("/stats")
        except (OSError, ValueError) as e:
            self._down(e)
            return None

    def _down(self, e: Exception) -> None:
        self.up = False
        self.failures += 1
        reason = getattr(e, "reason", e)   # urllib wraps the socket error in URLError
        # a closed local port is refused on Linux but can time out on Windows: both mean "not running"
        self.error = ("not running" if isinstance(reason, (ConnectionRefusedError, TimeoutError, ConnectionResetError))
                      else type(reason).__name__)

    def status(self) -> dict:
        """One line for the health view: whether the watcher is answering and what it last saw."""
        return {"up": self.up, "coins": self.coins_last, "error": self.error, "failures": self.failures,
                "last_ok_age_s": round(time.time() - self.last_ok, 1) if self.last_ok else None}
