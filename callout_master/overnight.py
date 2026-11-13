"""Overnight mode: one switch that runs the bot on paper for the night and stops by itself at the wake time.

While it is on (PAPER ONLY, no real money):
- the mode is forced to Paper and the paper balance is unlimited (OVERRIDES);
- the learners run every 2 hours (learn_hours);
- the swing rules and the coin model are tuned once at the start and then every 12 hours (autotune_hours);
- a replay-lab run follows every training run;
- every guard stays as it is: older/newer adoption, the backtest-after-training rollback, Undo.
- the ten sims and the solo books always run, so nothing extra is switched on for them.

When it stops (wake time, or the button), the settings it changed are put back and a report of the night is
kept for the morning summary. The state is in overnight.json, so a restart in the middle of the night keeps it.

Windows sleep is not blocked from here: the app has no hook for it (nothing in shell/ calls
SetThreadExecutionState), so Help tells the user to set Windows sleep to Never for the night."""
from __future__ import annotations

import json
import re
import sqlite3
import time
from pathlib import Path

OVERRIDES = {"mode": "paper", "paper_unlimited": True, "learn_hours": 2.0, "autotune_hours": 12.0}
NIGHT_LEARN_HOURS = OVERRIDES["learn_hours"]
SWING_EVERY_HOURS = OVERRIDES["autotune_hours"]
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
# Lines the training run says aloud; these are kept in the night's report, with their numbers.
LEARNER_MARKERS = ("AUTO-IMPROVE", "MODEL:", "LEARNED", "BACKTEST AFTER TRAINING", "REPLAY after training")
REPORT_TTL = 14 * 3600   # a report is offered in the morning summary for this long after the night ends


def check_wake(wake: str) -> str:
    """Return the wake time as HH:MM, or raise ValueError."""
    if not isinstance(wake, str) or not TIME_RE.match(wake.strip()):
        raise ValueError("the wake time must look like 07:00 (24-hour clock)")
    return wake.strip()


def next_wake(wake: str, now: float) -> float:
    """The next time of day `wake` (HH:MM, local time) after `now`."""
    lt = time.localtime(now)
    at = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, int(wake[:2]), int(wake[3:5]), 0, 0, 0, -1))
    return at if at > now else at + 86400


class Night:
    """Overnight state, saved as overnight.json in the data directory."""

    def __init__(self, data_dir: Path):
        self.path = Path(data_dir) / "overnight.json"
        raw = {}
        try:
            raw = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
        if not isinstance(raw, dict):
            raw = {}
        self.state = {"on": bool(raw.get("on")), "started_at": float(raw.get("started_at") or 0),
                      "wake_at": float(raw.get("wake_at") or 0), "prev": dict(raw.get("prev") or {}),
                      "events": list(raw.get("events") or [])[-200:], "last_night": raw.get("last_night")}

    @property
    def on(self) -> bool:
        return self.state["on"]

    def _save(self) -> None:
        try:
            self.path.write_text(json.dumps(self.state, indent=2), encoding="utf-8")
        except OSError:
            pass

    def start(self, cfg, data_dir: Path, now: float, wake: str, mute: bool) -> None:
        """Turn the night on. Remembers the settings it changes; a second start only moves the wake time."""
        wake = check_wake(wake)
        if not self.on:
            self.state.update(on=True, started_at=now, events=[], prev={k: getattr(cfg, k) for k in OVERRIDES})
            for key, value in OVERRIDES.items():
                setattr(cfg, key, value)
        cfg.overnight_wake, cfg.overnight_mute = wake, bool(mute)
        self.state["wake_at"] = next_wake(wake, now)
        cfg.save(Path(data_dir))
        self._save()

    def stop(self, cfg, data_dir: Path, now: float, report: dict | None) -> None:
        """Turn the night off: put back the settings it changed and keep the report for the morning."""
        for key, value in self.state["prev"].items():
            if key in OVERRIDES:
                setattr(cfg, key, value)
        self.state.update(on=False, prev={}, wake_at=0.0, last_night=report)
        cfg.save(Path(data_dir))
        self._save()

    def guard(self, changes: dict) -> dict:
        """Settings from the window while the night is on: the forced values stay forced."""
        if not self.on:
            return changes
        kept = {k: v for k, v in changes.items() if k not in OVERRIDES}
        if "overnight_wake" in kept:   # a new wake time takes effect at once
            try:
                self.state["wake_at"] = next_wake(check_wake(kept["overnight_wake"]), time.time())
                self._save()
            except ValueError:
                pass
        return kept

    def note(self, text: str, now: float | None = None) -> None:
        """Keep a learner / training line for the night's report (only while the night is on)."""
        if not self.on or not any(m in text for m in LEARNER_MARKERS):
            return
        self.state["events"] = [*self.state["events"], {"t": now or time.time(), "text": text}][-200:]
        self._save()

    def last_report(self, now: float) -> dict | None:
        rep = self.state.get("last_night")
        return rep if rep and now - rep.get("ended_at", 0) < REPORT_TTL else None

    def view(self, cfg, now: float | None = None) -> dict:
        s = self.state
        return {"on": s["on"], "paper_only": True, "started_at": s["started_at"], "wake_at": s["wake_at"],
                "wake": cfg.overnight_wake, "mute": bool(cfg.overnight_mute),
                "learn_hours": NIGHT_LEARN_HOURS, "swing_hours": SWING_EVERY_HOURS,
                "events": s["events"][-30:], "report_id": (s["last_night"] or {}).get("ended_at"),
                "report_ready": bool(self.last_report(now or time.time()))}


def build_report(monitor, state: dict, now: float) -> dict:
    """The night in numbers: paper trades and profit by call type, the best sim, every learner line, rollbacks."""
    from . import morning
    start = state.get("started_at") or now
    try:
        categories = {r[0]: r[1] for r in monitor.tracker.db.execute("SELECT id, category FROM callouts")}
    except sqlite3.OperationalError:
        categories = {}
    paper = morning.yesterday_paper(monitor.paper, categories, start, now)
    events = state.get("events") or []
    return {"started_at": start, "ended_at": now, "wake_at": state.get("wake_at") or now, "paper": paper,
            "best_sim": morning.best_sim(getattr(getattr(monitor, "sims", None), "view", [])),
            "learners": [e["text"] for e in events], "rollbacks": sum("rolled back" in e["text"] for e in events)}
