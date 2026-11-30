"""Bar-by-bar discretionary trading harness for an AI trader. One decision per day at 10:00 ET.

  python3 harness.py next      -> shows the NEXT trading day's context: the last 20 daily bars, and today's
                                  09:30-09:55 5-minute bars. Nothing after 10:00 is ever shown before you decide.
  python3 harness.py act LONG|SHORT|NONE [stop_price] [target_price] "reason"
                               -> enters at the 10:00 bar open; the rest of the day is simulated
                                  (stop first if both are hit in a bar, flat at 15:55). Prints the result, then the next day is unlocked.
  python3 harness.py status    -> P&L so far.

Scoring: R multiples. 1R = |entry - stop|. Costs: 1 NQ tick entry slippage, 2 on stops, plus commission, the same as the engine.
The data lives in a sealed file that the trader must not read directly (that would be looking at the future)."""
import csv, json, sys
from collections import OrderedDict
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parent.parent / "mt5-scalper/backtest/idx/qqq_5m_1y.csv"
STATE = HERE / "state.json"
START_DAY = "2026-07-01"           # after the model's training cutoff
K, TICK = 41.0, 0.25               # NQ points per QQQ dollar; NQ tick
SLIP_E, SLIP_S, COMM_R = 1, 2, 1.20


def days():
    d = OrderedDict()
    for r in csv.DictReader(open(DATA)):
        d.setdefault(r["t"][:10], []).append((r["t"][11:16], float(r["o"]), float(r["h"]), float(r["l"]), float(r["c"])))
    return d


def state():
    return json.loads(STATE.read_text()) if STATE.exists() else {"i": None, "log": []}


def save(s): STATE.write_text(json.dumps(s, indent=1))


def tradable(D):
    return [d for d in D if d >= START_DAY and len(D[d]) >= 70]


def cmd_next():
    D = days(); s = state(); T = tradable(D)
    if s["i"] is None: s["i"] = 0
    if s["i"] >= len(T): print("DONE - no more days. Run status."); save(s); return
    day = T[s["i"]]; keys = list(D); prior = keys[max(0, keys.index(day) - 20):keys.index(day)]
    print(f"=== DAY {s['i']+1}/{len(T)}: {day}  (decide at 10:00 ET) ===")
    print("Last 20 daily bars (date, open, high, low, close):")
    for p in prior:
        b = D[p]; print(f"  {p} {b[0][1]:.2f} {max(x[2] for x in b):.2f} {min(x[3] for x in b):.2f} {b[-1][4]:.2f}")
    print("Today 5-minute bars so far (time, o, h, l, c):")
    for t, o, h, l, c in D[day]:
        if t < "10:00": print(f"  {t} {o:.2f} {h:.2f} {l:.2f} {c:.2f}")
    s["pending"] = day; save(s)


def cmd_act(args):
    D = days(); s = state(); day = s.get("pending")
    if not day: print("Run `next` first."); return
    side = args[0].upper(); reason = args[-1] if len(args) > 1 and not _num(args[-1]) else ""
    rec = {"day": day, "side": side, "reason": reason, "R": 0.0}
    if side in ("LONG", "SHORT"):
        stop, tgt = float(args[1]), (float(args[2]) if len(args) > 2 and _num(args[2]) else None)
        bars = [b for b in D[day] if b[0] >= "10:00"]
        e = bars[0][1] + (SLIP_E * TICK / K) * (1 if side == "LONG" else -1)
        risk = abs(e - stop)
        if risk <= 0 or (side == "LONG" and stop >= e) or (side == "SHORT" and stop <= e):
            print(f"Invalid stop {stop} for {side} entry {e:.2f}. Use NONE or a stop on the correct side."); return
        x, why = None, "flat 15:55"
        for t, o, h, l, c in bars:
            if side == "LONG":
                if l <= stop: x, why = min(o, stop) - SLIP_S * TICK / K, "stop"; break
                if tgt and h >= tgt: x, why = max(o, tgt), "target"; break
            else:
                if h >= stop: x, why = max(o, stop) + SLIP_S * TICK / K, "stop"; break
                if tgt and l <= tgt: x, why = min(o, tgt), "target"; break
            if t >= "15:55": x = c; break
        if x is None: x = bars[-1][4]
        mv = (x - e) if side == "LONG" else (e - x)
        comm_qqq = COMM_R / (K * 2.0)
        rec.update(entry=round(e, 3), stop=stop, target=tgt, exit=round(x, 3), why=why, R=round((mv - comm_qqq) / risk, 3))
    s["log"].append(rec); s["i"] += 1; s.pop("pending", None); save(s)
    print(json.dumps(rec)); _status(s)


def _num(v):
    try: float(v); return True
    except ValueError: return False


def _status(s):
    tr = [r for r in s["log"] if r["side"] != "NONE"]; R = [r["R"] for r in tr]
    if R:
        m = sum(R) / len(R); sd = (sum((x - m) ** 2 for x in R) / max(len(R) - 1, 1)) ** .5
        print(f"Days {len(s['log'])} | trades {len(R)} | total {sum(R):+.2f}R | avg {m:+.3f}R | win {sum(x>0 for x in R)/len(R)*100:.0f}% | t {m/(sd/len(R)**.5) if sd else 0:.2f}")
    else:
        print(f"Days {len(s['log'])} | no trades yet")


if __name__ == "__main__":
    c = sys.argv[1] if len(sys.argv) > 1 else "status"
    if c == "next": cmd_next()
    elif c == "act": cmd_act(sys.argv[2:])
    else: _status(state())
