"""Run every account through the bars (paper trading on historical / live-fed data)."""
import logging
from .data import group_by_day, daily_ohlc
from .strategy import find_signal

log = logging.getLogger("nybot")


def _manage(acc, bar, cfg):
    p = acc.position
    long = p["side"] == "long"
    # pessimistic: if a bar touches both, assume the stop hit first
    if (long and bar.low <= p["stop"]) or (not long and bar.high >= p["stop"]):
        acc.close(p["stop"], bar.time, "stop" if p["stop"] != p["entry"] else "breakeven")
        return
    if (long and bar.high >= p["target"]) or (not long and bar.low <= p["target"]):
        acc.close(p["target"], bar.time, "target")
        return
    r = abs(p["entry"] - p["init_stop"])
    best = bar.high - p["entry"] if long else p["entry"] - bar.low
    if best >= cfg.breakeven_at_r * r:
        p["stop"] = p["entry"]


def run(bars, accounts, cfg):
    days = group_by_day(bars)
    history = []
    for day in days:
        for a in accounts:
            a.new_day()
            if a.position:
                a.position["days_held"] += 1
                if a.position["days_held"] > cfg.max_hold_days:
                    a.close(day[0].open, day[0].time, "time")
        sig = find_signal(day, history, cfg)
        for bar in day:
            for a in accounts:
                if a.position and bar.time > a.position["time"]:
                    _manage(a, bar, cfg)
                if sig and bar.time == sig.time and a.can_trade():
                    qty = a.size_for(sig.entry, sig.stop)
                    if qty > 0:
                        a.position = dict(side=sig.side, time=sig.time, entry=sig.entry,
                                          stop=sig.stop, init_stop=sig.stop, target=sig.target,
                                          qty=qty, days_held=0)
                        log.info("%s %s %s @ %.2f stop %.2f target %.2f qty %.4f", a.name,
                                 sig.time, sig.side, sig.entry, sig.stop, sig.target, qty)
        history.append(daily_ohlc(day))
    last = bars[-1]
    for a in accounts:
        if a.position:
            a.close(last.close, last.time, "end_of_data")
    return accounts
