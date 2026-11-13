"""Decision log: everything the bot decides, one JSON object per line, so it can be studied and
the rules improved.

Files: <data dir>/logs/decisions-YYYY-MM-DD.jsonl (UTC days, last 14 kept). Each line has
"t" (unix time), "kind" and the details. Kinds:

  eval    a watched coin was scored. Logged when its verdict changes (score moves 10+ points,
          the reject reason changes, or it becomes callable) - not every 30 seconds.
          Fields: chain, addr, sym, how (how we found it), score, level, rejected, cat,
          mcap, liq, price, age_h, c5, c1h, c6h, v1h, reasons, warnings, and the trader population:
          buyers_5m, sellers_5m, buyers_1h, sellers_1h (buy and sell TRANSACTIONS from DexScreener,
          not distinct wallets - no source gives unique buyers) and holders (RugCheck holder count,
          Solana, only when that coin's report was fetched; otherwise None).
  price   a watched coin's price, market cap, liquidity, volume and buys/sells, at most every 30
          minutes. With "eval" this answers "what happened to the coins we skipped?", and it is
          the coin model's training data: every coin the bot watched, including the ones that died.
  skip    a watched coin was dropped without a call, with the reason (reason=...). Logged once per
          coin per reason, so a coin that stays under the line is not written every poll.
  pos     an open call's price, with buyers_5m / sellers_5m (buy and sell transactions in 5 minutes)
          when the source sent them: the price path the sell-rule learner replays.
  swing   one swing chart check: addr, sym, ok, why, mcap.
  trader  a followed trader bought or sold: wallet, name, side, mint, sym, usd / result_pct.
  alert   every message the bot sent (or would send in Paper mode): text.

Reading it: `python -m callout_master decisions` prints a summary, including the skipped coins
that later ran. Logging never stops the bot: any write error is swallowed.
"""
from __future__ import annotations

import json
import time
from pathlib import Path

KEEP_DAYS = 14
PRICE_EVERY_S = 1800
MIN_REAL_MCAP = 5_000    # readings below this market cap are placeholders from brand-new pools


class DecisionLog:
    def __init__(self, folder: Path):
        self.folder = Path(folder)
        self.last_eval: dict[str, tuple] = {}
        self.last_price: dict[str, float] = {}
        self.last_skip: dict[str, str] = {}
        self._day = ""

    def write(self, kind: str, now: float | None = None, **fields) -> None:
        """Append one line. The file is opened and closed each time, so Windows never finds it
        locked (open files there cannot be deleted, moved or cleaned up)."""
        try:
            now = now or time.time()
            day = time.strftime("%Y-%m-%d", time.gmtime(now))
            if day != self._day:
                self._day = day
                self.folder.mkdir(parents=True, exist_ok=True)
                for old in sorted(self.folder.glob("decisions-*.jsonl"))[:-KEEP_DAYS]:
                    old.unlink(missing_ok=True)
            line = json.dumps({"t": round(now, 1), "kind": kind, **fields}, ensure_ascii=False, default=str)
            with open(self.folder / f"decisions-{day}.jsonl", "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except Exception:
            pass

    def skip(self, addr: str, reason: str, now: float | None = None, dedupe: bool = True, **fields) -> None:
        """A coin dropped without a call, and why. The same reason for the same coin is written once."""
        if dedupe and self.last_skip.get(addr) == reason:
            return
        self.last_skip[addr] = reason
        self.write("skip", now, addr=addr, reason=reason, **fields)

    def scored(self, chain: str, addr: str, sym: str, ev, level: str, snap: dict, how: list[str], now: float,
               holders: int | None = None, mood: str | None = None) -> None:
        votes = getattr(ev, "votes", None) or None   # specialist votes (specialists on only)
        verdict = (int(ev.score // 10), ev.rejected.split(" ")[0] if ev.rejected else "", bool(level))
        if self.last_eval.get(addr) != verdict:
            self.last_eval[addr] = verdict
            self.write("eval", now, chain=chain, addr=addr, sym=sym, how=how, score=round(ev.score, 1),
                       level=level, rejected=ev.rejected, cat=ev.category,
                       price=snap["price"],   # meme prices like 0.00004 must not be rounded to 0
                       **{k: round(snap[k], 4) if isinstance(snap[k], float) else snap[k]
                          for k in ("mcap", "liq", "age_h", "c5", "c1h", "c6h", "v1h")},
                       buyers_5m=snap.get("b5"), sellers_5m=snap.get("s5"),
                       buyers_1h=snap.get("b1h"), sellers_1h=snap.get("s1h"), holders=holders, mood=mood,
                       votes=votes, vote_adj=getattr(ev, "vote_adj", 0.0) if votes else None,
                       safety=getattr(ev, "safety", "ok") if votes else None,
                       bundle_share=getattr(ev, "bundle_share", None), sniper_share=getattr(ev, "sniper_share", None),
                       dev_pct=getattr(ev, "dev_pct", None), smart_buyers=getattr(ev, "smart_buyers", None),
                       reasons=ev.reasons, warnings=ev.warnings)
        if now - self.last_price.get(addr, 0) >= PRICE_EVERY_S:
            self.last_price[addr] = now
            self.write("price", now, addr=addr, sym=sym, price=snap["price"], mcap=round(snap["mcap"]),
                       liq=round(snap["liq"]), v1h=round(snap["v1h"]), v24h=round(snap.get("v24h", 0)),
                       b1h=snap.get("b1h", 0), s1h=snap.get("s1h", 0), age_h=round(snap["age_h"], 2))


def load(folder: Path, days: int = 30, kinds=None, contains: str | None = None) -> list[dict]:
    """Rows of the last `days` log files. kinds = only these kinds; contains = only lines holding this text (an
    address). Both are checked on the raw line first, so the other lines are never parsed: the learners read only
    eval and pos lines, a coin's page reads only its own. Each file is read one at a time."""
    wanted = None if kinds is None else set(kinds)
    needles = None if wanted is None else tuple(f'"kind": "{k}"' for k in wanted)
    rows = []
    for path in sorted(Path(folder).glob("decisions-*.jsonl"))[-days:]:
        for line in path.read_text(encoding="utf-8").splitlines():
            if contains is not None and contains not in line:
                continue
            if needles is not None and not any(n in line for n in needles):
                continue
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if wanted is not None and row.get("kind") not in wanted:
                continue
            rows.append(row)
    return rows


def summary(rows: list[dict], ran_x: float = 3.0) -> str:
    """What the bot did, and the coins it saw but did not call that later went up ran_x or more."""
    from collections import Counter
    kinds = Counter(r["kind"] for r in rows)
    lines = [f"Decision log: {len(rows)} entries " + ", ".join(f"{k} {n}" for k, n in kinds.most_common())]
    import re
    rejects = Counter(re.sub(r"\s*[-$]?[\d,.]+%?.*$", "", r["rejected"].split(":")[0]).strip() or r["rejected"]
                      for r in rows if r["kind"] == "eval" and r.get("rejected"))
    if rejects:
        lines += ["", "Why coins were skipped:"] + [f"  {n:5}  {why}" for why, n in rejects.most_common(12)]
    called = {r["addr"] for r in rows if r["kind"] == "eval" and r.get("level")}
    called |= {r["addr"] for r in rows if r["kind"] == "swing" and r.get("ok")}
    first: dict[str, dict] = {}
    best: dict[str, float] = {}
    for r in rows:
        # A brand-new pool's first quote can be a placeholder (no liquidity, market cap ~$0), which
        # would make any later price look like a billion-x: start from the first real reading.
        real = r.get("price") and (r.get("mcap") or 0) >= MIN_REAL_MCAP and (r.get("liq") is None or r["liq"] > 0)
        if r["kind"] in ("eval", "price") and real:
            first.setdefault(r["addr"], r)
            best[r["addr"]] = max(best.get(r["addr"], 0), r["price"])
    missed = sorted(((best[a] / f["price"], f) for a, f in first.items()
                     if a not in called and f["price"] > 0 and best[a] / f["price"] >= ran_x), key=lambda x: -x[0])
    lines += ["", f"Seen but never called, then went up {ran_x:.0f}x+ ({len(missed)}):"]
    for x, f in missed[:25]:
        last = next((r for r in reversed(rows) if r["kind"] == "eval" and r["addr"] == f["addr"]), {})
        lines.append(f"  {f.get('sym', '?')[:14]:14} {x:6.1f}x from MC ${f.get('mcap', 0):,.0f} | "
                     f"bot said: {last.get('rejected') or 'score %s' % last.get('score', '?')}")
    return "\n".join(lines)
