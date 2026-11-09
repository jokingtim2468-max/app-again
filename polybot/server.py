"""Localhost UI server. Binds 127.0.0.1 only."""
from __future__ import annotations
from pathlib import Path
from fastapi import FastAPI
from fastapi.responses import FileResponse
from .config import Config
from .risk import RiskState
from .state import Store
from . import metrics

cfg = Config()
store = Store(cfg.db_path)
risk = RiskState()
app = FastAPI(title="polybot")
UI = Path(__file__).parent / "ui" / "index.html"


@app.get("/")
def index():
    return FileResponse(UI)


@app.get("/api/status")
def status():
    tr = store.trades()
    settled = [t["pnl"] for t in tr if t["pnl"] is not None]
    return {"mode": cfg.mode, "timeframe": cfg.timeframe, "killed": risk.killed,
            "realized_today": risk.realized_today, "caps": cfg.caps.__dict__,
            "summary": metrics.summarize(list(reversed(settled))).as_dict(), "trades": tr[:50]}


@app.post("/api/kill")
def kill():
    risk.killed = True
    return {"killed": True}


def main():
    import uvicorn
    uvicorn.run(app, host=cfg.host, port=cfg.port)


if __name__ == "__main__":
    main()
