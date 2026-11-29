"""Nasdaq swing bot - QQQ, 1h breakout, chandelier exit, fixed % risk at every balance. PAPER trading only.

Usage:
  python bot.py replay --csv ../mt5-scalper/backtest/idx/qqq_1h.csv   # offline replay of history (no keys needed)
  python bot.py status                                                # paper account + current signal
  python bot.py run                                                   # live paper loop (Ctrl+C to stop)

Loop (run mode), every 60 s while the market is open:
  - hard stop: if holding and the latest price <= stop, sell everything at market.
  - after each 1h bar closes (10:30, 11:30, ... 16:00 ET): rebuild bars, evaluate, BUY / SELL.
State is saved to state.json so a restart keeps the open trade's stop and highest close.
Every decision is logged to logs/bot.log (and the console); trades also go to logs/trades.csv."""
import argparse, csv, json, logging, os, sys, time
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from strategy import Bar, PositionState, evaluate, position_size, hourly_from_30m

HERE = Path(__file__).resolve().parent
SYMBOL = os.environ.get("BOT_SYMBOL", "QQQ")
RISK_PCT = float(os.environ.get("BOT_RISK_PCT", "0.01"))
STATE = HERE / "state.json"
LOGDIR = HERE / "logs"


def setup_log():
    LOGDIR.mkdir(exist_ok=True)
    log = logging.getLogger("bot"); log.setLevel(logging.INFO)
    if not log.handlers:
        fmt = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
        fh = RotatingFileHandler(LOGDIR / "bot.log", maxBytes=2_000_000, backupCount=5); fh.setFormatter(fmt)
        sh = logging.StreamHandler(sys.stdout); sh.setFormatter(fmt)
        log.addHandler(fh); log.addHandler(sh)
    return log


def load_env():
    f = HERE / ".env"
    if f.exists():
        for line in f.read_text().splitlines():
            if "=" in line and not line.strip().startswith("#"):
                k, v = line.split("=", 1); os.environ.setdefault(k.strip(), v.strip())


def load_state():
    if STATE.exists():
        return PositionState(**json.loads(STATE.read_text()))
    return PositionState()


def save_state(p): STATE.write_text(json.dumps(p.to_dict(), indent=2))


def record_trade(row):
    f = LOGDIR / "trades.csv"; new = not f.exists()
    with open(f, "a", newline="") as fh:
        w = csv.writer(fh)
        if new: w.writerow(["time", "side", "qty", "price", "equity_before", "reason"])
        w.writerow(row)


def act(broker, bars, pos, price, log, now, save=True):
    """Evaluate the latest closed bar and place orders. Returns the updated PositionState."""
    sig = evaluate(bars, pos)
    log.info(f"{bars[-1].t} {sig.action}: {sig.reason} {sig.info}")
    acct = broker.account()
    if sig.action == "BUY":
        qty = position_size(acct["equity"], acct["cash"], price, sig.stop, RISK_PCT)
        if qty <= 0:
            log.warning("size 0 - skipped"); return pos
        r = broker.buy_qty(SYMBOL, qty)
        fill = float(r.get("filled_avg_price") or price)
        pos = PositionState(True, fill, fill - sig.stop, fill, qty, now)
        log.info(f"BUY {qty} {SYMBOL} ~{fill:.2f} stop {pos.stop:.2f} risk {RISK_PCT*100:.1f}% of {acct['equity']:.2f}")
        record_trade([now, "BUY", qty, round(fill, 4), round(acct["equity"], 2), sig.reason])
    elif sig.action == "SELL":
        pos = close(broker, pos, price, log, now, sig.reason, acct)
    elif sig.action == "HOLD" and pos.in_position:
        pos.highest_close = max(pos.highest_close, bars[-1].c)
    if save: save_state(pos)
    return pos


def close(broker, pos, price, log, now, reason, acct=None):
    acct = acct or broker.account()
    r = broker.sell_all(SYMBOL) or {}
    fill = float(r.get("filled_avg_price") or price)
    log.info(f"SELL all {SYMBOL} ~{fill:.2f} ({reason}); entry {pos.entry:.2f} -> {((fill/pos.entry)-1)*100:+.2f}%")
    record_trade([now, "SELL", pos.qty, round(fill, 4), round(acct["equity"], 2), reason])
    return PositionState()


def replay(csv_path, cash, log):
    """Offline replay: same rules, the next bar's open as fill, intrabar hard stop. Verifies the bot vs the backtest."""
    from broker import SimBroker
    rows = list(csv.DictReader(open(csv_path)))
    allbars = [Bar(r["t"], float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"])) for r in rows]
    broker = SimBroker(cash); pos = PositionState(); pending = None; rs = []
    log.setLevel(logging.WARNING)
    for i, b in enumerate(allbars):
        broker.px = b.o
        if pending == "BUY":
            sig = evaluate(allbars[:i], PositionState())
            acct = broker.account(); qty = position_size(acct["equity"], acct["cash"], b.o, sig.stop, RISK_PCT)
            if qty > 0:
                broker.buy_qty(SYMBOL, qty); pos = PositionState(True, b.o, b.o - sig.stop, b.o, qty, b.t)
        elif pending == "SELL" and pos.in_position:
            rs.append((b.o - pos.entry) / (pos.entry - pos.stop)); broker.sell_all(SYMBOL); pos = PositionState()
        pending = None
        if pos.in_position and b.l <= pos.stop:
            px = min(b.o, pos.stop); broker.px = px
            rs.append((px - pos.entry) / (pos.entry - pos.stop)); broker.sell_all(SYMBOL); pos = PositionState()
            continue
        broker.px = b.c
        sig = evaluate(allbars[:i + 1], pos)
        if sig.action in ("BUY", "SELL"): pending = sig.action
        elif pos.in_position: pos.highest_close = max(pos.highest_close, b.c)
    if pos.in_position: broker.px = allbars[-1].c
    eq = broker.account()["equity"]
    w = sum(r for r in rs if r > 0); l = -sum(r for r in rs if r <= 0)
    print(f"Replay {Path(csv_path).name}: {allbars[0].t} -> {allbars[-1].t}")
    print(f"  trades {len(rs)}  win {sum(r>0 for r in rs)/max(len(rs),1)*100:.1f}%  PF {w/l if l else 0:.2f}  "
          f"start ${cash:.2f} -> end ${eq:.2f} ({(eq/cash-1)*100:+.1f}%)  [real share sizing, incl. 0.02% cost]")
    return rs, eq


def run(log):
    from broker import AlpacaPaper
    br = AlpacaPaper(); pos = load_state(); last_bar = None
    log.info(f"Starting PAPER bot {SYMBOL} risk {RISK_PCT*100:.1f}% | account {br.account()} | state {pos.to_dict()}")
    held = br.position_qty(SYMBOL)
    if pos.in_position and held == 0:
        log.warning("state says in position but broker has none - resetting state"); pos = PositionState(); save_state(pos)
    while True:
        try:
            clk = br.clock()
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            price = br.last_price(SYMBOL)
            if clk["is_open"] and pos.in_position and price <= pos.stop:
                pos = close(br, pos, price, log, now, f"hard stop {pos.stop:.2f}"); save_state(pos)
            # After the close the 15:30 bar is final: evaluate it once; a market 'day' order placed now
            # fills at the next open, which is exactly what the backtest assumes.
            bars = hourly_from_30m(br.bars_30m(SYMBOL, days=150))
            # the last hourly bar is still forming unless its slot has ended; drop it if so
            closed = [b for b in bars if not bar_open(b)]
            if closed and closed[-1].t != last_bar:
                last_bar = closed[-1].t
                pos = act(br, closed, pos, price, log, now)
        except Exception as e:  # keep running; log and retry
            log.exception(f"loop error: {e}")
        time.sleep(60 if clk_open(br) else 300)


def clk_open(br):
    try:
        return br.clock()["is_open"]
    except Exception:
        return False


def bar_open(b):
    """True if this 09:30-anchored hourly bar has not finished yet (US/Eastern)."""
    from zoneinfo import ZoneInfo
    now = datetime.now(ZoneInfo("America/New_York"))
    end_h, end_m = int(b.t[11:13]) + 1, int(b.t[14:16])
    end = min(end_h * 60 + end_m, 16 * 60)
    return now.strftime("%Y-%m-%d") == b.t[:10] and now.hour * 60 + now.minute < end


def status(log):
    from broker import AlpacaPaper
    br = AlpacaPaper(); pos = load_state()
    bars = [b for b in hourly_from_30m(br.bars_30m(SYMBOL)) if not bar_open(b)]
    sig = evaluate(bars, pos)
    print(json.dumps({"account": br.account(), "held_qty": br.position_qty(SYMBOL), "state": pos.to_dict(),
                      "last_bar": bars[-1].t if bars else None, "signal": sig.action, "reason": sig.reason, "info": sig.info}, indent=2))


if __name__ == "__main__":
    load_env(); log = setup_log()
    ap = argparse.ArgumentParser(); ap.add_argument("mode", choices=["run", "status", "replay"])
    ap.add_argument("--csv"); ap.add_argument("--cash", type=float, default=100.0)
    a = ap.parse_args()
    if a.mode == "replay": replay(a.csv, a.cash, log)
    elif a.mode == "status": status(log)
    else: run(log)
