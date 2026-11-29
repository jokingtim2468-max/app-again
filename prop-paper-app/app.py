"""Prop Paper Trader - runs the NY-open NQ swing strategy on simulated prop accounts with live market data.

  python app.py live      # real-time QQQ 5m bars from Alpaca (free market-data key) -> dashboard at http://localhost:8765
  python app.py replay    # replay real historical 5m bars (no keys) at high speed -> same dashboard
  python app.py replay --fast   # no dashboard, just run and print the results (for testing)

Nothing is sent to a broker: orders are simulated against real prices, so this is pure paper trading.
Config: config.json (accounts, risk, start dates, prop rules). Logs: logs/app.log, logs/trades_<account>.csv."""
import argparse, csv, json, logging, os, sys, threading, time, urllib.parse, urllib.request
from datetime import datetime, timedelta, timezone
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from logging.handlers import RotatingFileHandler
from pathlib import Path

from engine import Engine, Bar, AccountCfg, Costs
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "propfirm-nq"))
from prop_engine import PropRules  # noqa: E402

HERE = Path(__file__).resolve().parent
LOGS = HERE / "logs"
DATA_DIR = HERE.parent / "mt5-scalper/backtest/idx"
STATE = {"snap": {}, "progress": 0.0, "mode": ""}


def setup_log():
    LOGS.mkdir(exist_ok=True)
    lg = logging.getLogger("app"); lg.setLevel(logging.INFO)
    if not lg.handlers:
        f = logging.Formatter("%(asctime)s | %(message)s")
        h = RotatingFileHandler(LOGS / "app.log", maxBytes=2_000_000, backupCount=5); h.setFormatter(f); lg.addHandler(h)
        s = logging.StreamHandler(sys.stdout); s.setFormatter(f); lg.addHandler(s)
    return lg


def load_cfg():
    p = HERE / "config.json"
    c = json.loads(p.read_text())
    for line in (HERE / ".env").read_text().splitlines() if (HERE / ".env").exists() else []:
        if "=" in line and not line.startswith("#"):
            k, v = line.split("=", 1); os.environ.setdefault(k.strip(), v.strip())
    return c


def make_engine(cfg, lg):
    accts = [AccountCfg(a["name"], a["risk_usd"], a.get("start_date", "")) for a in cfg["accounts"]]
    return Engine(accts, PropRules(**cfg["rules"]), cfg.get("nq_per_qqq", 41.0), Costs(**cfg.get("costs", {})),
                  cfg.get("min_room", 150.0), log=lg.info, ema_n=cfg.get("ema_n", 1560), rr=cfg.get("rr", 2.0),
                  vol_max=cfg.get("vol_max"))


def save_all(eng, last_t):
    st = eng.to_state(); st["last_bar_t"] = last_t
    (HERE / "state.json").write_text(json.dumps(st, indent=1)); write_trades(eng)


def write_trades(eng):
    for a in eng.accts:
        with open(LOGS / f"trades_{a.cfg.name}.csv", "w", newline="") as f:
            w = csv.DictWriter(f, fieldnames=["entry_t", "exit_t", "side", "n", "entry", "exit", "pnl", "why", "bal", "risk_per_contract", "pnl_per_contract"], extrasaction="ignore")
            w.writeheader(); w.writerows(a.trades)


# ---------------- data ----------------
def alpaca_bars(symbol, start, feed):
    key, sec = os.environ.get("ALPACA_KEY_ID"), os.environ.get("ALPACA_SECRET_KEY")
    if not key or not sec:
        raise SystemExit("Live mode needs ALPACA_KEY_ID / ALPACA_SECRET_KEY in prop-paper-app/.env (free market-data keys).")
    from zoneinfo import ZoneInfo
    ny = ZoneInfo("America/New_York"); out, tok = [], None
    while True:
        q = {"timeframe": "5Min", "start": start, "limit": 10000, "feed": feed, "adjustment": "split"}
        if tok: q["page_token"] = tok
        r = urllib.request.Request(f"https://data.alpaca.markets/v2/stocks/{symbol}/bars?" + urllib.parse.urlencode(q),
                                   headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": sec})
        j = json.loads(urllib.request.urlopen(r, timeout=30).read())
        for b in j.get("bars") or []:
            t = datetime.fromisoformat(b["t"].replace("Z", "+00:00")).astimezone(ny)
            if "09:30" <= t.strftime("%H:%M") < "16:00":
                out.append(Bar(t.strftime("%Y-%m-%d %H:%M"), b["o"], b["h"], b["l"], b["c"]))
        tok = j.get("next_page_token")
        if not tok: return out


def market_close_today(ny):
    """Today's real close time from Alpaca's market clock (handles 13:00 half days); 16:00 ET fallback."""
    key, sec = os.environ.get("ALPACA_KEY_ID"), os.environ.get("ALPACA_SECRET_KEY")
    try:
        r = urllib.request.Request("https://paper-api.alpaca.markets/v2/clock",
                                   headers={"APCA-API-KEY-ID": key, "APCA-API-SECRET-KEY": sec})
        j = json.loads(urllib.request.urlopen(r, timeout=15).read())
        nc = datetime.fromisoformat(j["next_close"]).astimezone(ny)
        if nc.date() == datetime.now(ny).date():
            return nc.strftime("%H:%M")
    except Exception:
        pass
    return "16:00"


def minus(hm, mins):
    h, m = map(int, hm.split(":")); t = h * 60 + m - mins
    return f"{t // 60:02d}:{t % 60:02d}"


def run_live(cfg, lg):
    """Live paper trading. Warm-up history only primes the strategy (EMA, opening range); accounts never trade it.
    Restarts resume from state.json. Positions are flattened by wall clock at 15:58 ET and the day is closed at
    16:01 ET even if the 15:55 bar never arrives."""
    from zoneinfo import ZoneInfo
    ny = ZoneInfo("America/New_York")
    eng = make_engine(cfg, lg); STATE["mode"] = "LIVE (paper)"
    eng.kill_file = HERE / "STOP"
    st_file = HERE / "state.json"; resume = None
    if st_file.exists():
        resume = json.loads(st_file.read_text()); eng.load_state(resume)
        lg.info(f"Resumed from state.json (last bar {resume.get('last_bar_t')}): "
                + ", ".join(f"{a.cfg.name} ${a.guard.bal:,.2f} {a.guard.status}" for a in eng.accts))
    for a in eng.accts:   # accounts start trading today unless a later start_date is set
        if not a.cfg.start_date: a.cfg.start_date = datetime.now(ny).strftime("%Y-%m-%d")
    start = (datetime.now(timezone.utc) - timedelta(days=45)).strftime("%Y-%m-%dT%H:%M:%SZ")
    lg.info("Loading 45 days of 5m history for warm-up (strategy only, no trades) ...")
    hist = alpaca_bars(cfg["symbol"], start, cfg.get("feed", "iex"))

    def closed(b):
        end = datetime.strptime(b.t, "%Y-%m-%d %H:%M").replace(tzinfo=ny) + timedelta(minutes=5)
        return datetime.now(ny) >= end + timedelta(seconds=20)
    last_t = resume.get("last_bar_t") if resume else None
    done = set()
    for i, b in enumerate(hist):
        if closed(b):
            if last_t and b.t <= last_t: done.add(b.t); continue      # already processed before the restart
            if resume:                                                  # catch up bars missed while stopped:
                eng.catching_up = True; eng.on_bar(b); eng.catching_up = False   # manage exits only, no new entries
            else: eng.warm(b)
            done.add(b.t); last_t = b.t
        STATE["progress"] = (i + 1) / len(hist)
    STATE["progress"] = 1.0; save_all(eng, last_t)
    lg.info(f"Warm-up done ({len(done)} bars). Watching live bars ...")
    flattened, day_closed, close_hm, close_day_for = None, None, "16:00", None
    while True:
        try:
            now = datetime.now(ny); today = now.strftime("%Y-%m-%d"); hm = now.strftime("%H:%M")
            if close_day_for != today: close_hm, close_day_for = market_close_today(ny), today
            if eng.kill_switch() and any(a.pos for a in eng.accts):
                eng.force_flat(eng.bars[-1].c, f"{today} {hm}", "KILL SWITCH flatten")
            since = (datetime.now(timezone.utc) - timedelta(hours=8)).strftime("%Y-%m-%dT%H:%M:%SZ")
            for b in alpaca_bars(cfg["symbol"], since, cfg.get("feed", "iex")):
                if b.t not in done and closed(b) and (not last_t or b.t > last_t):
                    eng.on_bar(b); done.add(b.t); last_t = b.t
            if hm >= minus(close_hm, 2) and flattened != today and any(a.pos for a in eng.accts):
                px = eng.bars[-1].c if eng.bars else None
                if px: eng.force_flat(px, f"{today} {hm}")
                flattened = today
            if hm >= minus(close_hm, -1) and day_closed != today and now.weekday() < 5 and last_t and last_t[:10] == today:
                eng.close_day(today); day_closed = today
            STATE["snap"] = eng.snapshot(); save_all(eng, last_t)
        except Exception as e:
            lg.exception(f"data error: {e}")
        time.sleep(30)


def run_replay(cfg, lg, speed, serve):
    eng = make_engine(cfg, lg); STATE["mode"] = "REPLAY (real historical bars)"
    rows = list(csv.DictReader(open(DATA_DIR / cfg.get("replay_csv", "qqq_5m_1y.csv"))))
    bars = [Bar(r["t"][:16], float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"])) for r in rows]
    for i, b in enumerate(bars):
        eng.on_bar(b); STATE["progress"] = (i + 1) / len(bars)
        if serve and i % 25 == 0: STATE["snap"] = eng.snapshot()
        if serve and speed and i > 1600: time.sleep(speed)
    if bars: eng.close_day(bars[-1].t[:10])
    STATE["snap"] = eng.snapshot(); write_trades(eng)
    lg.info("Replay finished: " + " | ".join(f"{a.cfg.name} ${a.guard.bal:,.2f} {a.guard.status} ({len(a.trades)} trades)" for a in eng.accts))
    return eng


# ---------------- dashboard ----------------
class H(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k): super().__init__(*a, directory=str(HERE / "web"), **k)
    def log_message(self, *a): pass
    def do_GET(self):
        if self.path.startswith("/api/state"):
            body = json.dumps({"mode": STATE["mode"], "progress": STATE["progress"], **(STATE["snap"] or {})}).encode()
            self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(body)
        else:
            super().do_GET()


def serve(port):
    srv = ThreadingHTTPServer(("127.0.0.1", port), H)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["live", "replay"])
    ap.add_argument("--fast", action="store_true", help="replay without dashboard"); ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--speed", type=float, default=0.01, help="replay seconds per bar")
    a = ap.parse_args(); lg = setup_log(); cfg = load_cfg()
    if a.mode == "replay" and a.fast:
        run_replay(cfg, lg, 0, False); sys.exit(0)
    serve(a.port); url = f"http://localhost:{a.port}"; lg.info(f"Dashboard: {url}")
    try:
        import webbrowser; webbrowser.open(url)
    except Exception:
        pass
    if a.mode == "live": run_live(cfg, lg)
    else:
        run_replay(cfg, lg, a.speed, True); lg.info("Replay done - dashboard stays up (Ctrl+C to quit)")
        while True: time.sleep(3600)
