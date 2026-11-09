"""Venue comparison from recorded real quotes. Usage: python -m polybot.compare [db]"""
from __future__ import annotations
import sqlite3, sys
from . import metrics
from .data import kalshi as ks

POLY_FEE = 0.07


def per_share_fee(venue, px):
    return POLY_FEE * px * (1 - px) if venue == "polymarket" else ks.FEE_RATE * px * (1 - px)


def report(db_path: str, win_rate_est: dict | None = None) -> list[dict]:
    db = sqlite3.connect(db_path)
    try:
        rows = db.execute("SELECT venue,tf,turn_start,side,up_fill_5,down_fill_5,up_won FROM quotes").fetchall()
    except sqlite3.OperationalError:
        return []
    out = {}
    for venue, tf, start, side, uf, df, up_won in rows:
        k = (venue, tf); o = out.setdefault(k, {"venue": venue, "tf": tf, "turns": 0, "signals": 0,
                                                "cheap": 0, "pnls": [], "asks": []})
        o["turns"] += 1
        if not side:
            continue
        o["signals"] += 1
        px = uf if side > 0 else df
        if px is None:
            continue
        o["asks"].append(px)
        wr = (win_rate_est or {}).get(tf, 0.55)
        if px + per_share_fee(venue, px) > wr - 0.02:
            continue  # bot would skip
        o["cheap"] += 1
        if up_won is None:
            continue
        won = bool(up_won) if side > 0 else not bool(up_won)
        sh = 1.0 / px
        o["pnls"].append((sh if won else 0.0) - 1.0 - sh * per_share_fee(venue, px))
    res = []
    for o in out.values():
        s = metrics.summarize(o["pnls"])
        res.append({"venue": o["venue"], "tf": o["tf"], "turns": o["turns"], "signals": o["signals"],
                    "tradeable": o["cheap"], "tradeable_pct": o["cheap"] / o["signals"] * 100 if o["signals"] else 0,
                    "avg_signal_ask": sum(o["asks"]) / len(o["asks"]) if o["asks"] else None,
                    "settled": s.trades, "win_rate": s.win_rate, "pf": s.profit_factor, "pnl": s.pnl_usd})
    return res


if __name__ == "__main__":
    for r in report(sys.argv[1] if len(sys.argv) > 1 else "polybot_state.sqlite"):
        print(r)
    print("NOT VERIFIED until each venue has >= 1 month of settled rows (Rule 26).")
