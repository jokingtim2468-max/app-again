"""Market mood: is the market kind to new coins right now?

Each poll the bot already fetches the 1-hour price change of every coin it watches. From those:
  - rug rate: share of coins that fell 80% or more in the last hour,
  - up share: share of coins up 100% or more in the last hour.
Both feed a score 0-100 (higher = friendlier market). The label is relative to the market's own last
24 hours: the lowest third of scores is "risk-off", the highest third "risk-on", the rest "normal".
Nothing here is tuned by hand beyond those thirds; learn.run_mood decides what each label may change
(the call line), on the bot's own closed calls.
"""
from __future__ import annotations

import time
from collections import deque

RUG_DROP_PCT = -80.0     # a coin down this much within the hour counts as a rug
RUN_UP_PCT = 100.0       # a coin up this much within the hour counts as a run
WINDOW_S = 24 * 3600     # the history the labels are judged against
MIN_POLLS = 30           # samples before labels mean anything; until then the label is "normal"
LABELS = ("risk-on", "normal", "risk-off")


def reading(changes: list[float]) -> dict | None:
    """Score and shares for one poll's 1h price changes (%). None when no coin had a price change."""
    vals = [c for c in changes if c is not None]
    if not vals:
        return None
    n = len(vals)
    rug = sum(1 for c in vals if c <= RUG_DROP_PCT) / n
    up = sum(1 for c in vals if c >= RUN_UP_PCT) / n
    score = round(100 * (0.5 * up + 0.5 * (1 - rug)))
    return {"score": score, "rug_rate": round(rug, 3), "up_share": round(up, 3), "coins": n}


def label(score: float, history: list[float]) -> str:
    """risk-off below the lowest third of the history, risk-on above the highest third, else normal."""
    if len(history) < MIN_POLLS:
        return "normal"
    ordered = sorted(history)
    lo, hi = ordered[len(ordered) // 3], ordered[(2 * len(ordered)) // 3]
    if lo == hi:
        return "normal"
    if score < lo:
        return "risk-off"
    if score > hi:
        return "risk-on"
    return "normal"


class Mood:
    """Keeps the last 24 hours of poll scores and says which label the market is in now."""

    def __init__(self) -> None:
        self.history: deque[tuple[float, float]] = deque()
        self.now: dict = {"label": "normal", "score": None, "rug_rate": None, "up_share": None, "coins": 0}

    def observe(self, changes: list[float], now: float | None = None) -> dict:
        """Feed one poll's 1h price changes. Returns the current mood (label, score, shares)."""
        now = now or time.time()
        r = reading(changes)
        if r is None:
            return dict(self.now)                 # nothing fetched this poll: keep the last reading
        self.history.append((now, r["score"]))
        while self.history and self.history[0][0] < now - WINDOW_S:
            self.history.popleft()
        self.now = {**r, "label": label(r["score"], [s for _, s in self.history])}
        return dict(self.now)

    def view(self) -> dict:
        return dict(self.now)


def offset(offsets: dict | None, mood_label: str | None) -> float:
    """The call-line offset learned for this mood band (0 when none)."""
    if not offsets or not mood_label:
        return 0.0
    try:
        return float(offsets.get(mood_label) or 0)
    except (TypeError, ValueError):
        return 0.0
