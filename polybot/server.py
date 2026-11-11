"""Localhost UI server. Binds 127.0.0.1 only."""
from __future__ import annotations
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from .config import Config
from .risk import RiskState
from .state import Store
from . import metrics

import json as _j, os as _o
_fz = Path("params/frozen.json")
cfg = Config(timeframe=_j.loads(_fz.read_text())["timeframe"]) if _fz.exists() and "POLYBOT_TIMEFRAME" not in _o.environ else Config()
store = Store(cfg.db_path)
risk = RiskState()
app = FastAPI(title="polybot")
from .paper import PaperLoop, events
loop = PaperLoop(cfg, store, risk)
from .ticks import Ticker
ticker = Ticker()
from .recorder import Recorder
from . import compare
recorder = Recorder(cfg.db_path, _j.loads(_fz.read_text()) if _fz.exists() else None)


@app.on_event("startup")
def _start():
    if cfg.mode in ("paper", "live"):
        loop.start()
    recorder.start()
    ticker.start()


@app.get("/api/candles")
def candles(since: int = 0):
    return {"candles": ticker.book.since(since), "error": ticker.error}


@app.get("/api/venues")
def venues():
    rows = recorder.db.execute("SELECT venue,tf,turn_start,side,up_fill_5,down_fill_5,up_won FROM quotes "
                               "ORDER BY turn_start DESC LIMIT 12").fetchall()
    cols = ["venue", "tf", "turn_start", "side", "up_fill_5", "down_fill_5", "up_won"]
    return {"report": compare.report(cfg.db_path), "recent": [dict(zip(cols, r)) for r in rows]}
UI = Path(__file__).parent / "ui" / "index.html"


@app.get("/")
def index():
    return FileResponse(UI)


@app.get("/boot")
def boot():
    return FileResponse(UI.parent / "boot.html")


@app.get("/favicon.png")
def favicon():
    return FileResponse(UI.parent / "favicon.png", media_type="image/png")


@app.get("/logo.svg")
def logo():
    return FileResponse(UI.parent / "logo.svg", media_type="image/svg+xml")


@app.get("/api/status")
def status():
    tr = store.trades()
    settled = [t["pnl"] for t in tr if t["pnl"] is not None]
    from .version import __version__
    return {"version": __version__, "mode": cfg.mode, "timeframe": cfg.timeframe, "killed": risk.killed,
            "realized_today": risk.realized_today, "caps": cfg.caps.__dict__,
            "loop": loop.state, "events": list(events), "summary": metrics.summarize(list(reversed(settled))).as_dict(), "trades": tr[:50]}


@app.get("/api/market")
def market():
    """Live snapshot of the current Polymarket BTC Up/Down turn (real public data only)."""
    import time, httpx
    from .data import polymarket as pm
    sec = cfg.turn_seconds
    now = int(time.time()); start = now - now % sec
    m = pm.market_by_slug(f"btc-updown-{cfg.timeframe}-{start}")
    if not m:
        return {"ok": False, "reason": "current market not found on Gamma"}
    toks = pm.token_ids(m)
    sides = {}
    for k in ("up", "down"):
        bk = pm.book(toks[k])
        asks = sorted((float(a["price"]), float(a["size"])) for a in bk.get("asks", []))[:5]
        bids = sorted(((float(b["price"]), float(b["size"])) for b in bk.get("bids", [])), reverse=True)[:5]
        sides[k] = {"asks": asks, "bids": bids}
    # Spot path from Coinbase 1m candles since turn start: a PROXY, not the Chainlink TWAP stream.
    r = httpx.get("https://api.exchange.coinbase.com/products/BTC-USD/candles",
                  params={"granularity": 60, "start": start - 60, "end": now}, timeout=10)
    c = sorted(r.json()) if r.status_code == 200 else []
    path = [[x[0], x[4]] for x in c if x[0] >= start]
    open_px = next((x[3] for x in c if x[0] == start), None)
    twap = sum(p for _, p in path) / len(path) if path else None
    return {"ok": True, "question": m["question"], "start": start, "end": start + sec, "now": now,
            "open_proxy": open_px, "twap_proxy": twap, "path": path, "book": sides}


@app.get("/api/bots")
def bots():
    import json as J
    d = Path("params/evo")
    rd = lambda n: J.loads((d / n).read_text()) if (d / n).exists() else None
    return {"roster": rd("roster.json"), "generations": rd("gen_log.json"),
            "test": rd("test_result_round2.json") or rd("test_result_round1.json") or rd("test_result.json")}


@app.get("/api/activity")
def activity_log(days: int = 1, kind: str | None = None, limit: int = 500):
    from . import activity
    return {"rows": activity.read(days, kind, limit)}


@app.post("/api/kill")
def kill():
    risk.killed = True
    from . import activity
    activity.record("control", "kill switch pressed")
    return {"killed": True}


def main():
    import threading, webbrowser, uvicorn
    url = f"http://{cfg.host}:{cfg.port}"
    threading.Timer(1.5, lambda: webbrowser.open(url)).start()
    print(f"Polybot UI: {url}")
    uvicorn.run(app, host=cfg.host, port=cfg.port)


if __name__ == "__main__":
    main()
