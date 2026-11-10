"""Settings. Everything is overridable from config.json in the data directory."""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


def default_data_dir() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "CalloutMaster"
    return Path.home() / ".callout_master"


@dataclass
class Config:
    # What to watch
    chains: list[str] = field(default_factory=lambda: ["solana", "base", "ethereum", "bsc"])
    poll_seconds: int = 30
    watch_hours: float = 6.0  # keep re-checking a discovered token for this long

    # Hard filters: a token failing any of these is never called
    min_liquidity_usd: float = 15_000
    min_market_cap_usd: float = 30_000
    max_market_cap_usd: float = 20_000_000
    min_m5_txns: int = 8
    max_h24_drop_pct: float = -70.0
    liquidity_pull_ratio: float = 0.75  # liquidity below 75% of last poll = pulled
    use_rugcheck: bool = True
    # "flag" = still call coins RugCheck marks dangerous, labelled HIGH RISK (rug plays can pay
    # if you exit before the dev). "reject" = never call them.
    rug_mode: str = "flag"
    # Dev-sell exit: close the paper trade and alert when the creator wallet dumps.
    dev_sell_alerts: bool = True
    dev_sell_drop: float = 0.5      # creator balance down 50%+ since the callout = dev sold
    dev_check_seconds: int = 120
    migrated_bonus: float = 8       # extra score for a token that just graduated its launchpad

    # Callout thresholds (score is 0-100)
    callout_score: float = 65
    strong_score: float = 80
    cooldown_minutes: float = 60
    recall_score_jump: float = 15  # re-alert inside cooldown if score rose this much

    # Paper-trade tracking of every callout, to measure if callouts actually pay
    take_profit_pct: float = 50
    stop_loss_pct: float = -30
    track_hours: float = 24
    round_trip_cost_pct: float = 3.0  # fees + slippage assumed per trade

    # Alert channels (leave blank to disable)
    discord_webhook_url: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    auto_update: bool = True

    @classmethod
    def load(cls, data_dir: Path) -> "Config":
        path = data_dir / "config.json"
        cfg = cls()
        if path.exists():
            raw = json.loads(path.read_text(encoding="utf-8"))
            known = {f.name for f in fields(cls)}
            for key, value in raw.items():
                if key in known:
                    setattr(cfg, key, value)
        else:
            data_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
        return cfg
