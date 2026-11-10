from polybot.ticks import Candles1s


def T(i, sec, px):
    return {"trade_id": i, "price": str(px), "time": f"2026-11-10T00:00:{sec:02d}.5Z"}


def test_ohlc_dedupe_and_no_invented_seconds():
    b = Candles1s()
    # newest-first like the API; second :02 has no trades
    assert b.add([T(4, 3, 99), T(3, 1, 98), T(2, 1, 103), T(1, 1, 100)]) == 4
    assert b.add([T(4, 3, 99), T(5, 3, 101)]) == 1          # trade 4 not double counted
    rows = b.since(0)
    assert [r[1:] for r in rows] == [[100, 103, 98, 98], [99, 101, 99, 101]]
    assert rows[1][0] - rows[0][0] == 2                      # gap left empty
