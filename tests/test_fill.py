from polybot.data.polymarket import fill_cost


def test_walks_thin_book():
    bk = {"asks": [{"price": "0.57", "size": "5"}, {"price": "0.60", "size": "100"}]}
    shares, avg = fill_cost(bk, 5.0)
    assert round(shares, 4) == round(5 + (5 - 2.85) / 0.60, 4)
    assert 0.57 < avg < 0.60
