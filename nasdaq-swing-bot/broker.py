"""Broker adapters.
AlpacaPaper: Alpaca PAPER trading only (paper-api.alpaca.markets). The live endpoint is never used.
SimBroker  : in-memory broker for replaying history and for tests."""
import os, json, urllib.request, urllib.parse
from datetime import datetime, timedelta, timezone
from strategy import Bar

PAPER_URL = "https://paper-api.alpaca.markets"
DATA_URL = "https://data.alpaca.markets"


class AlpacaPaper:
    def __init__(self, key=None, secret=None, feed="iex"):
        self.key = key or os.environ.get("ALPACA_KEY_ID", "")
        self.secret = secret or os.environ.get("ALPACA_SECRET_KEY", "")
        if not self.key or not self.secret:
            raise SystemExit("Set ALPACA_KEY_ID and ALPACA_SECRET_KEY (paper keys) in .env or the environment.")
        self.feed = feed

    def _req(self, base, path, method="GET", body=None, params=None):
        url = base + path + ("?" + urllib.parse.urlencode(params) if params else "")
        data = json.dumps(body).encode() if body is not None else None
        r = urllib.request.Request(url, data=data, method=method, headers={
            "APCA-API-KEY-ID": self.key, "APCA-API-SECRET-KEY": self.secret, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(r, timeout=30) as resp:
                txt = resp.read().decode()
                return json.loads(txt) if txt else {}
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            raise RuntimeError(f"Alpaca {method} {path} -> {e.code}: {e.read().decode()[:300]}")

    def account(self):
        a = self._req(PAPER_URL, "/v2/account")
        return {"equity": float(a["equity"]), "cash": float(a["cash"]), "status": a["status"]}

    def clock(self):
        return self._req(PAPER_URL, "/v2/clock")

    def position_qty(self, symbol):
        p = self._req(PAPER_URL, f"/v2/positions/{symbol}")
        return float(p["qty"]) if p else 0.0

    def last_price(self, symbol):
        t = self._req(DATA_URL, f"/v2/stocks/{symbol}/trades/latest", params={"feed": self.feed})
        return float(t["trade"]["p"])

    def bars_30m(self, symbol, days=150):
        start = (datetime.now(timezone.utc) - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        out, token = [], None
        from zoneinfo import ZoneInfo
        ny = ZoneInfo("America/New_York")
        while True:
            params = {"timeframe": "30Min", "start": start, "limit": 10000, "feed": self.feed, "adjustment": "split"}
            if token: params["page_token"] = token
            r = self._req(DATA_URL, f"/v2/stocks/{symbol}/bars", params=params)
            for b in r.get("bars") or []:
                t = datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(ny).strftime("%Y-%m-%d %H:%M")
                out.append(Bar(t, b["o"], b["h"], b["l"], b["c"]))
            token = r.get("next_page_token")
            if not token: break
        return out

    def buy_qty(self, symbol, qty):
        return self._req(PAPER_URL, "/v2/orders", "POST", {"symbol": symbol, "qty": str(qty), "side": "buy",
                                                            "type": "market", "time_in_force": "day"})

    def sell_all(self, symbol):
        return self._req(PAPER_URL, f"/v2/positions/{symbol}", "DELETE")


class SimBroker:
    """Fills market orders at a given price; cost = round-trip fraction split per side."""
    def __init__(self, cash=100.0, cost=0.0002):
        self.cash, self.qty, self.cost, self.px = cash, 0.0, cost, 0.0

    def account(self):
        return {"equity": self.cash + self.qty * self.px, "cash": self.cash, "status": "SIM"}

    def position_qty(self, symbol): return self.qty

    def buy_qty(self, symbol, qty):
        fill = self.px * (1 + self.cost / 2)
        self.cash -= qty * fill; self.qty += qty
        return {"filled_avg_price": fill, "qty": qty}

    def sell_all(self, symbol):
        fill = self.px * (1 - self.cost / 2)
        self.cash += self.qty * fill; q, self.qty = self.qty, 0.0
        return {"filled_avg_price": fill, "qty": q}
