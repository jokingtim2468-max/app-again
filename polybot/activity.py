"""One structured activity log for everything Polybot does: decisions, orders, settlements,
training generations, updates, errors. JSON Lines, one file per UTC day under logs/,
so it can be grepped, loaded with pandas, or extended with new fields without breaking readers.

Each line: {"ts": unix, "time": ISO-UTC, "kind": "...", "msg": "...", ...extra fields}
"""
from __future__ import annotations
import json, threading, time
from pathlib import Path

DIR = Path("logs")
_lock = threading.Lock()
KEEP_DAYS = 60


def record(kind: str, msg: str = "", **fields) -> dict:
    ts = time.time()
    row = {"ts": round(ts, 3), "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(ts)), "kind": kind, "msg": msg, **fields}
    line = json.dumps(row, default=str)
    with _lock:
        DIR.mkdir(exist_ok=True)
        with open(DIR / f"activity-{time.strftime('%Y-%m-%d', time.gmtime(ts))}.jsonl", "a", encoding="utf-8") as f:
            f.write(line + "\n")
    return row


def read(days: int = 1, kind: str | None = None, limit: int = 500) -> list[dict]:
    files = sorted(DIR.glob("activity-*.jsonl"))[-days:]
    out = []
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except ValueError:
                continue
            if kind is None or r.get("kind") == kind:
                out.append(r)
    return out[-limit:]


def prune(keep_days: int = KEEP_DAYS) -> int:
    files = sorted(DIR.glob("activity-*.jsonl"))
    old = files[:-keep_days] if len(files) > keep_days else []
    for f in old:
        f.unlink()
    return len(old)
