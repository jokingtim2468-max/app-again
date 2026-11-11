"""Real Polymarket BTC Up/Down history: per closed market, the Up-token price path
(CLOB prices-history, ~1 point/min), official outcome, volume and that market's fee rate.
Resumable: one Parquet file per UTC day in data_cache/pm_<tf>/.  Usage:
    python -m polybot.dataset 5m [max_days]
"""
from __future__ import annotations
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import httpx
import pandas as pd

GAMMA = "https://gamma-api.polymarket.com/markets"
HIST = "https://clob.polymarket.com/prices-history"
SECS = {"5m": 300, "15m": 900}
_c = httpx.Client(timeout=20, headers={"User-Agent": "polybot"}, limits=httpx.Limits(max_connections=16))


def _get(url, params):
    for i in range(5):
        try:
            r = _c.get(url, params=params)
            if r.status_code == 200:
                return r.json()
            if r.status_code not in (429, 500, 502, 503, 504):
                return None
        except httpx.HTTPError:
            pass
        time.sleep(1.5 * (i + 1))
    return None


def _hist(m, L):
    st = m["start"]
    js = _get(HIST, {"market": m["up_token"], "startTs": st - 120, "endTs": st + L + 30, "fidelity": 1})
    h = (js or {}).get("history", [])
    m["t"] = [int(x["t"]) - st for x in h]
    m["p"] = [float(x["p"]) for x in h]
    return m


def fetch_day(tf: str, day_start: int) -> pd.DataFrame:
    L = SECS[tf]
    starts = list(range(day_start, day_start + 86400, L))
    metas = []
    for i in range(0, len(starts), 40):
        chunk = starts[i:i + 40]
        js = _get(GAMMA, [("slug", f"btc-updown-{tf}-{s}") for s in chunk] + [("closed", "true"), ("limit", "100")]) or []
        for g in js:
            try:
                op = json.loads(g["outcomePrices"]); toks = json.loads(g["clobTokenIds"])
                outs = [o.lower() for o in json.loads(g["outcomes"])]
                if set(op) != {"0", "1"}:
                    continue  # not cleanly resolved
                up = outs.index("up")
                fs = g.get("feeSchedule") or {}
                metas.append({"start": int(g["slug"].rsplit("-", 1)[1]), "up_won": op[up] == "1",
                              "volume": float(g.get("volume") or 0), "up_token": toks[up],
                              "fee_rate": float(fs.get("rate") or 0) if g.get("feesEnabled") else 0.0,
                              "fee_exp": float(fs.get("exponent") or 1)})
            except (KeyError, ValueError, TypeError):
                continue
    with ThreadPoolExecutor(8) as ex:
        rows = list(ex.map(lambda m: _hist(m, L), metas))
    return pd.DataFrame(rows)


def build(tf: str, max_days: int = 400, out: str = "data_cache", first: int = 1) -> None:
    d = Path(out) / f"pm_{tf}"; d.mkdir(parents=True, exist_ok=True)
    today = int(time.time()) // 86400 * 86400
    empty = 0
    for k in range(first, max_days + 1):          # newest first, so partial runs are contiguous
        day = today - k * 86400
        f = d / f"{day}.parquet"
        if f.exists():
            continue
        df = fetch_day(tf, day)
        if len(df) == 0:
            empty += 1
            print(time.strftime("%Y-%m-%d", time.gmtime(day)), "no markets", flush=True)
            if empty >= 5:
                break                          # before launch
            continue
        empty = 0
        df.drop(columns=["up_token"]).to_parquet(f)
        print(time.strftime("%Y-%m-%d", time.gmtime(day)), len(df), "markets", f"{df['t'].map(len).mean():.1f} pts", flush=True)


def load(tf: str, out: str = "data_cache") -> pd.DataFrame:
    fs = sorted((Path(out) / f"pm_{tf}").glob("*.parquet"))
    return pd.concat([pd.read_parquet(f) for f in fs]).sort_values("start").reset_index(drop=True)


if __name__ == "__main__":
    build(sys.argv[1] if len(sys.argv) > 1 else "5m", int(sys.argv[2]) if len(sys.argv) > 2 else 400,
          first=int(sys.argv[3]) if len(sys.argv) > 3 else 1)
