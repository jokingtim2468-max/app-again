import json
from polybot import activity


def test_jsonl_roundtrip_filter_and_prune(tmp_path, monkeypatch):
    monkeypatch.setattr(activity, "DIR", tmp_path)
    activity.record("trade", "entered", side="Up", ask=0.42)
    activity.record("settle", "WIN", pnl=1.31)
    rows = activity.read()
    assert [r["kind"] for r in rows] == ["trade", "settle"] and rows[0]["ask"] == 0.42
    assert activity.read(kind="settle")[0]["pnl"] == 1.31
    for d in range(3):
        (tmp_path / f"activity-2026-01-0{d+1}.jsonl").write_text(json.dumps({"kind": "x"}) + "\n")
    assert activity.prune(keep_days=2) == 2
