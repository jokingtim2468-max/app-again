from polybot.config import RiskCaps
from polybot.risk import RiskState, approve
from polybot.state import Store


def test_caps_never_exceeded():
    ok, _, stake = approve(RiskCaps(), RiskState(), 50.0, 0.50, 0.60)
    assert ok and stake == 5.0


def test_breakeven_gate_blocks_trap():
    ok, why, _ = approve(RiskCaps(), RiskState(), 1.0, 0.65, 0.6337)
    assert not ok and "breakeven" in why


def test_daily_stop_trips_kill():
    st = RiskState(realized_today=-10.0)
    assert not approve(RiskCaps(), st, 1, 0.5, 0.6)[0]
    assert st.killed


def test_restart_never_reconstructs(tmp_path):
    s = Store(str(tmp_path / "s.db"))
    assert s.lock(1000, 1, now=900) is True
    assert s.lock(2000, 1, now=2005) is False      # turn already started -> SKIPPED
    assert s.status(2000) == "SKIPPED"
