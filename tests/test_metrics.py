import pytest
from polybot import metrics as m


def test_ev_breakeven_and_multiplier():
    assert m.payout_multiplier(0.5) == pytest.approx(1.0)
    assert m.ev_per_dollar(0.5618, 0.5618) == pytest.approx(0.0)
    assert m.ev_per_dollar(0.6337, 0.65) < 0           # orderbook trap
    assert m.ev_per_dollar(0.6337, 0.80) == pytest.approx(-0.207875, abs=1e-6)
    assert m.breakeven_ask(0.6337) == 0.6337


def test_pf_is_dollar_based_not_count_based():
    # 2 wins at ask .8 (+0.25 each), 1 loss at $1 -> PF .5 even though 2/3 win
    pnls = [m.trade_pnl(1, .8, True)] * 2 + [m.trade_pnl(1, .8, False)]
    assert m.profit_factor(pnls) == pytest.approx(0.5)
    assert m.profit_factor([0.5]) == pytest.approx(0.5 / 1e-6)


def test_drawdown():
    assert m.max_drawdown([1, -2, -1, 3]) == 3


def test_bad_ask():
    with pytest.raises(ValueError):
        m.trade_pnl(1, 1.0, True)


def test_fees_raise_breakeven():
    # at 0.50 with rate .07: fee/share = .07*.25 = .0175 -> need 51.75% to break even
    assert m.fee_breakeven_win_rate(0.50, 0.07) == pytest.approx(0.5175)
    win, loss = m.trade_pnl(1, .5, True, .07), m.trade_pnl(1, .5, False, .07)
    assert win == pytest.approx(1 - 0.035) and loss == pytest.approx(-1.035)
    assert 0.5175 * win + 0.4825 * loss == pytest.approx(0.0, abs=1e-12)
