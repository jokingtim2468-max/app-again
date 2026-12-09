#!/usr/bin/env python3
"""Sum Claude Code token usage from local session transcripts."""
import argparse, json, os, sys
from collections import defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

FIELDS = ("input_tokens", "output_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")
LABELS = ("input", "output", "cache write", "cache read")

def scan(root, since):
    seen, rows = set(), []
    for f in Path(root).expanduser().rglob("*.jsonl"):
        project = f.relative_to(Path(root).expanduser()).parts[0]
        try:
            lines = f.open(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for line in lines:
            try:
                e = json.loads(line)
            except ValueError:
                continue
            msg = e.get("message") if isinstance(e, dict) else None
            if not isinstance(msg, dict) or not isinstance(msg.get("usage"), dict):
                continue
            key = (msg.get("id"), e.get("requestId"))
            if key != (None, None):
                if key in seen:
                    continue
                seen.add(key)
            ts = e.get("timestamp", "")
            try:
                t = datetime.fromisoformat(ts.replace("Z", "+00:00"))
            except ValueError:
                t = None
            if since and t and t < since:
                continue
            u = msg["usage"]
            rows.append((project, msg.get("model", "?"), t.date().isoformat() if t else "?",
                         [int(u.get(k) or 0) for k in FIELDS]))
    return rows

def fmt(n): return f"{n:,}"

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--days", type=int)
    p.add_argument("--by", choices=["project", "model", "day"], default="model")
    p.add_argument("--dir", default="~/.claude/projects")
    a = p.parse_args()
    since = datetime.now(timezone.utc) - timedelta(days=a.days) if a.days else None
    rows = scan(a.dir, since)
    if not rows:
        print("No token usage found in", a.dir); return
    tot = [sum(r[3][i] for r in rows) for i in range(4)]
    print(f"Token usage{' (last %d days)' % a.days if a.days else ' (all time)'} — {len(rows):,} API calls")
    for l, v in zip(LABELS, tot): print(f"  {l:<12}{fmt(v):>18}")
    print(f"  {'TOTAL':<12}{fmt(sum(tot)):>18}\n")
    idx = {"project": 0, "model": 1, "day": 2}[a.by]
    g = defaultdict(lambda: [0]*4)
    for r in rows:
        for i in range(4): g[r[idx]][i] += r[3][i]
    keys = sorted(g) if a.by == "day" else sorted(g, key=lambda k: -sum(g[k]))
    w = max(len(a.by), *(len(k) for k in keys))
    print(f"{a.by:<{w}}  " + "  ".join(f"{l:>14}" for l in LABELS) + f"  {'total':>15}")
    for k in keys:
        print(f"{k:<{w}}  " + "  ".join(f"{fmt(v):>14}" for v in g[k]) + f"  {fmt(sum(g[k])):>15}")

if __name__ == "__main__":
    main()
