import sqlite3
from polybot.data import kalshi
from polybot.recorder import Recorder, walk
from polybot import compare


def test_kalshi_fee_rounds_up_to_cent():
    assert kalshi.fee(1, 0.5) == 0.02          # .07*.25 = .0175 -> .02
    assert kalshi.fee(100, 0.5) == 1.75


def test_walk_avg_price():
    avg, _ = walk([(0.5, 4), (0.6, 100)], 5.0)
    assert 0.5 < avg < 0.6


def test_recorder_refuses_after_open_window(tmp_path):
    r = Recorder(str(tmp_path / "q.db"), None)
    lad = {"up": [(0.5, 100)], "down": [(0.5, 100)]}
    assert r.save("kalshi", "15m", 1000, 1, "T", lad, now=1005) is True
    assert r.save("kalshi", "15m", 2000, 1, "T", lad, now=2030) is False


def test_compare_pf_dollars(tmp_path):
    db = str(tmp_path / "q.db"); r = Recorder(db, None)
    lad = {"up": [(0.40, 100)], "down": [(0.60, 100)]}
    for i, won in enumerate([1, 1, 0]):
        r.save("kalshi", "15m", 1000 * (i + 1), 1, "T", lad, now=1000 * (i + 1))
        r.db.execute("UPDATE quotes SET up_won=? WHERE turn_start=?", (won, 1000 * (i + 1)))
    r.db.commit()
    rep = compare.report(db, {"15m": 0.6})[0]
    f = 0.07 * .4 * .6 / .4
    assert rep["settled"] == 3
    assert abs(rep["pf"] - (2 * (1 / .4 - 1 - f)) / (1 + f)) < 1e-9
