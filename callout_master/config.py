"""Settings. Everything is overridable from config.json in the data directory."""
from __future__ import annotations

import copy
import json
import os
import sys
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path


def default_data_dir() -> Path:
    if sys.platform == "win32":
        return Path(os.environ.get("APPDATA", Path.home())) / "CalloutMaster"
    return Path.home() / ".callout_master"


# Free public Telegram channels that post Solana contract addresses (checked Nov 2026: public,
# active that week). Several are paid promotion; the caller leaderboard shows which ones pay.
# Traders followed out of the box (public wallets; verified on GMGN / Kolscan).
# Picked 2026-11-11 from GMGN's 30-day Solana leaderboard: profitable over 30 days, 74%+ win rate
# over both 7 and 30 days, holds long enough for a human to follow (hours, not seconds), no bot /
# sandwich / arbitrage tags, no serial token launchers, and under 5k followers.
DEFAULT_TRADERS = [
    "unipcs:5M8ACGKEXG1ojKDTMH3sMqhTihTgHYMSsZc6W8i7QW3Y",       # Bonk Guy, @theunipcs
    "6kkj:6kkjU6JUUwP7v3wsZPvXbmEjvTTQvfAiUhWZTCQ8p1Qh",
    "J6mE:J6mE1hRVPbouz86YDAMDU1MWRNFdgWccuLBwMTKH2u3j",
    "866S:866SrsMfwKsErATZDCLAPbxH3NuqjKn7zQ1xXMqixoz1",
    "GeUn:GeUnv1jmtviRbR7Gu1JnXSGkUMUgFVBHuEVQVpTaUX1W",
    "twam:twamwHjS9pQcaV2drMjYVyfMFRRhyXeEac2AT7jd9LU",
    "ENsk:ENskGQev2bXPjaCYPV9bUcPLv3635Y18BWzLN95x4soC",
    "8xiS:8xiSugaCSFAMd1Cfosz82wiUKvHDmzKYPTjE4sAVaftH",
]
# Famous accounts whose new posts fire the VIP tweet alarm (any post, not only ones with a coin).
DEFAULT_VIP_ACCOUNTS = ["elonmusk", "cz_binance", "VitalikButerin", "saylor", "realDonaldTrump",
                        "brian_armstrong", "aeyakovenko", "cobie"]
# Paper sims: ten paper books that see the same scored coins as the live bot and decide and exit with
# their own overrides on top of the live settings. Evidence only; they never change live settings.
DEFAULT_PAPER_SIMS = [
    {"name": "Live settings", "overrides": {}},
    {"name": "Migrations only", "overrides": {"callout_score": 101.0}},
    {"name": "No migrations", "overrides": {"migration_min_score": 101.0}},
    {"name": "Strict (call line +10)", "overrides": {"callout_score": 75.0}},
    {"name": "Loose (call line -10)", "overrides": {"callout_score": 55.0}},
    {"name": "Quick profits (lock at +25%)", "overrides": {"lock_after_pct": 25.0}},
    {"name": "Let winners run (lock at +80%, trail 35%)", "overrides": {"lock_after_pct": 80.0, "trail_drop_pct": 35.0}},
    {"name": "Tight stop (-15%)", "overrides": {"stop_loss_pct": -15.0}},
    {"name": "Strong calls only (score 80+)", "overrides": {"callout_score": 80.0}},
    {"name": "Safety-paranoid (high-risk skipped)", "overrides": {"rug_mode": "reject", "max_top10_pct": 25.0}},
    {"name": "INU only", "overrides": {}, "only": "INU"},   # evidence: do INU coins really outperform? (traction.py)
]
DEFAULT_TG_CHANNELS = ["spydefi", "dexscreener_trending", "crypto_kingcall", "Maestrosdegen", "Memecoin_ChanneI"]


@dataclass
class Config:
    # What to watch
    chains: list[str] = field(default_factory=lambda: ["solana", "base", "ethereum", "bsc"])
    poll_seconds: int = 30
    watch_hours: float = 6.0          # keep re-checking a boosted / tweeted token for this long
    new_pool_watch_minutes: float = 30  # brand-new pools get a shorter look unless they heat up
    max_watch: int = 1500
    gecko_seconds: int = 60           # how often to pull new pools + bonding-curve lists
    # Solana pump.fun coins are watched from launch, not only near migration (category LAUNCH).
    launch_watch: bool = True
    launch_watch_minutes: float = 20  # first look at a new curve coin; extended while it keeps scoring
    launch_max_minutes: float = 120   # hard limit on one launch watch
    max_launch_watch: int = 300       # most launch coins watched at once (bounds API calls)
    launch_min_buys: int = 3          # buy transactions in its first 5 minutes needed to be watched

    # Hard filters: a token failing any of these is never called
    min_liquidity_usd: float = 15_000
    min_market_cap_usd: float = 30_000
    max_market_cap_usd: float = 20_000_000
    min_m5_txns: int = 8
    # News coins: coins named after a news story (GTA6 trailer, a celebrity post...) are called as
    # their own NEWS category so their results are tracked separately and you see the tag. Not
    # ruled out. Edit this list as new stories trend.
    news_keywords: list[str] = field(default_factory=lambda: [
        "gta", "gta6", "gtavi", "gta 6", "leonida", "vicecity", "rockstar", "dacity"])
    # Fake-token filter: a real coin trades a decent slice of its market cap each day. Coins
    # claiming $30M+ "market cap" on ~$200k/day (UODF, XTO, USPR...) are fakes. Daily volume must
    # be at least this % of market cap. Only applies to coins 24h+ old, so new launches and
    # short-term callouts are never ruled out by it. 0 = off.
    min_daily_volume_pct_of_mcap: float = 2.0
    max_h24_drop_pct: float = -70.0
    liquidity_pull_ratio: float = 0.75  # liquidity below 75% of last poll = pulled
    use_rugcheck: bool = True
    # "flag" = still call coins RugCheck marks dangerous, labelled HIGH RISK (rug plays can pay
    # if you exit before the dev). "reject" = never call them.
    rug_mode: str = "reject"
    # Dev-sell exit: close the paper trade and alert when the creator wallet dumps.
    dev_sell_alerts: bool = True
    dev_sell_drop: float = 0.3      # creator balance down 30%+ since the callout = dev sold (2026-11-13; was 50%)
    dev_check_seconds: int = 120
    migrated_bonus: float = 8       # extra score for a token that just graduated its launchpad

    # Migration monitor
    migration_window_minutes: float = 60   # "just migrated" = graduated within this long
    migration_min_score: float = 45        # fresh migrations are called at this lower score
    near_migration_pct: float = 85         # alert when a bonding curve is this full
    near_migration_min_h1_volume: float = 3000
    pump_graduation_sol: float = 85        # SOL raised when a pump.fun curve completes (estimate basis)

    # Twitter / X caller feed (needs your own X API bearer token)
    x_bearer_token: str = ""
    x_accounts: list[str] = field(default_factory=list)  # caller handles to follow, without @
    x_min_mentions: int = 2            # distinct callers posting a coin before it is watched
    x_window_minutes: float = 60
    x_poll_seconds: int = 120
    x_mention_bonus: float = 6
    # VIP accounts: a NEW post from one of these fires the VIP alarm (sound, spoken, banner; phone in Real
    # mode). Posts are read through the same X feed; a VIP post never buys anything by itself.
    vip_alarm: bool = True
    vip_accounts: list[str] = field(default_factory=lambda: list(DEFAULT_VIP_ACCOUNTS))

    # Telegram caller channels (free: reads the public t.me/s/<channel> page)
    tg_channels: list[str] = field(default_factory=lambda: list(DEFAULT_TG_CHANNELS))  # usernames, no @
    tg_defaults_added: bool = True   # installs from before the default list get it added once
    tg_poll_seconds: int = 60

    # Holder risk (Solana, from RugCheck): % of supply in the 10 biggest non-pool wallets
    warn_top10_pct: float = 30
    max_top10_pct: float = 50       # at or above this the coin is HIGH RISK

    # Position sizing shown on every BUY (0 = off). Size so a stop-loss costs risk_per_trade_pct of
    # the bankroll, never more than max_position_pct of it, nor more than max_liq_pct of the pool.
    bankroll_usd: float = 0
    trade_usd: float = 25            # fixed size per buy, paper and alerts (0 = size by risk instead)
    risk_per_trade_pct: float = 2
    max_position_pct: float = 25
    max_liq_pct: float = 1

    # Loss guard: pause BUY alerts after a losing streak or a bad day
    guard_on: bool = True            # in Real mode
    guard_in_paper: bool = False     # Paper mode should test every signal, so off by default
    guard_losses_in_row: int = 3
    guard_day_loss_pct: float = 40   # summed % of signals closed in the last 24h
    guard_pause_hours: float = 2

    # Your wallets (read-only, public addresses). New coins you buy get the same sell signals.
    wallets: list[str] = field(default_factory=list)
    wallet_kind: str = ""            # "phantom" or "jupiter" for the linked wallet; "" (older configs) reads as phantom
    solana_rpc: str = "https://api.mainnet-beta.solana.com"
    wallet_seconds: int = 30
    # Traders you follow (e.g. FOMO traders) by their PUBLIC wallet: "Name:Address", comma
    # separated. Read-only. A trader's buys alert you only once they are proven: at least
    # trader_min_trades closed trades, win rate >= trader_min_win_rate %, and net profit.
    traders: list[str] = field(default_factory=lambda: list(DEFAULT_TRADERS))
    traders_defaults_seen: list[str] = field(default_factory=lambda: list(DEFAULT_TRADERS))  # each default added once
    trader_seconds: int = 90
    trader_min_trades: int = 5
    trader_min_win_rate: float = 55.0
    pnl_seconds: int = 300           # how often to value your wallets for the P&L page

    # Paper trading: a pretend account that buys every BUY signal and sells/trims on every exit,
    # with a human reaction delay, the price after the delay, pool price impact and fees.
    paper_start_usd: float = 100
    # True = unlimited: every call the paper account would take is taken at the fixed stake (trade_usd
    # or the pool cap), ignoring the cash left; the report shows total profit. False = the $100 balance
    # is the limit: a buy the cash can't cover is skipped.
    paper_unlimited: bool = True
    paper_reset_to: float = 0       # set once by an upgrade: the engine resets paper to this, then clears it
    paper_buy_delay_s: float = 20     # seeing the alert, opening Axiom, clicking buy
    paper_sell_delay_s: float = 10
    paper_fee_pct: float = 1.0        # trading-platform fee per side
    paper_tx_fee_usd: float = 0.05    # network + priority fee per transaction
    # Paper sims (sims.py): each {"name", "overrides"}; overrides are Config fields applied on top of the
    # live settings for that sim only. Set in config.json; not editable in the settings window.
    paper_sims: list[dict] = field(default_factory=lambda: copy.deepcopy(DEFAULT_PAPER_SIMS))

    # Multi-day traction and INU coins (traction.py): they add coins to the watch list and tag their calls
    traction_on: bool = True           # coins that spike at the same hours most days (category SESSION)
    traction_min_volume_usd: float = 500.0  # hourly volume a coin needs to be kept in the 14-day history
    traction_scan_minutes: float = 15  # how often the patterns are judged again
    traction_top: int = 10             # strongest patterns that are watched ahead of their window and shown
    inu_on: bool = True                # every INU coin, watched while it keeps trading (category INU)
    inu_watch_minutes: float = 30      # an INU coin stays watched this long after each trade it makes
    inu_idle_hours: float = 24         # an INU coin with no trade this long is let go until it trades again

    summary_hour: int = 22           # daily summary to Discord/Telegram at this local hour (-1 = off)

    # Mode: "paper" = the paper account trades every signal; nothing is sent to your phone.
    #       "real"  = signals go to you (phone, desktop) to trade yourself; the paper account pauses.
    mode: str = "paper"

    # Whale / celebrity watcher: free Telegram mirrors of famous accounts' posts (checked Nov 2026)
    celeb_channels: list[str] = field(default_factory=lambda: ["tweetsofelon", "trumptruthposts"])
    celeb_poll_seconds: float = 15
    celeb_search_seconds: float = 20    # how often each word is searched while hunting
    celeb_hunt_minutes: float = 30      # how long after a post to keep looking for its coins
    celeb_lookback_seconds: float = 180 # coins up to this long before the mirror saw the post count
    celeb_min_trades: int = 5           # trades in 5 minutes before a match counts
    celeb_max_searches: int = 12        # searches per round, to stay inside DexScreener's limits
    celeb_alerts_always: bool = True    # send celebrity alerts to your phone even in Paper mode
    # Exit plan for celebrity coins: built for big multis
    celeb_trims: list[str] = field(default_factory=lambda: ["100:50", "300:25"])
    celeb_stop_loss_pct: float = -35
    celeb_trail_arm_pct: float = 50
    celeb_trail_drop_pct: float = 25
    celeb_track_hours: float = 3
    celeb_risk_mult: float = 0.5        # size: half of a normal signal

    # Swing trades: coins worth holding hours to days (rules in swing.py, same as the backtest)
    swing_enabled: bool = True
    swing_scan_minutes: float = 10
    swing_max_charts: int = 12          # charts downloaded per scan (GeckoTerminal allows ~30 calls a minute)
    swing_trims: list[str] = field(default_factory=lambda: ["100:50", "300:25"])
    swing_stop_loss_pct: float = -30
    swing_trail_arm_pct: float = 40
    swing_trail_drop_pct: float = 30
    swing_track_hours: float = 168
    swing_entry: dict = field(default_factory=dict)   # entry values adopted by auto-improve
    # Auto-improve (autotune.py): backtest the swing rules daily and adopt a better set only if it
    # wins on data it was not chosen on. autotune_prev holds the values before the last change.
    update_check_minutes: float = 30   # look for a new release this often while the app is open
    autotune_on: bool = True
    autotune_hours: float = 24        # swing-rule chart backtest (downloads charts)
    learn_hours: float = 6            # train on the bot's own calls, then backtest the whole bot
    autotune_prev: dict = field(default_factory=dict)
    entry_filters: dict = field(default_factory=dict)   # buy filters learned from closed calls (learn.py)
    coinmodel_threshold: float | None = None   # coin model (modeltrain.py): swing buys need at least this chance; None = off
    # Specialist scorers (specialists.py): each votes on one side of a coin and the call score is the
    # weighted average of the votes. Weights are learned from logged votes (learn.run_weights) and
    # undone like the other learners. specialists_on False = the plain point sum from before 0.38.
    specialists_on: bool = True
    specialist_weights: dict = field(default_factory=lambda: {"order_flow": 1, "chart": 1, "crowd": 1, "coinmodel": 1, "smart": 1})

    dismissed_suggestions: list[str] = field(default_factory=list)  # suggestions you applied or dismissed

    # Chain watcher (watcher/, a Rust sidecar shipped as engine/watcher.exe; see watcherfeed.py). It follows
    # every new pump.fun coin from creation while it still moves. Not running = the engine works as before.
    # watcher_rpc_ws is a Solana websocket: paste a provider URL with its key here (local config only).
    watcher_on: bool = True
    watcher_rpc_ws: str = "wss://api.mainnet-beta.solana.com"
    watcher_port: int = 8766
    watcher_idle_minutes: float = 30     # a coin with no trade this long is dropped by the watcher
    watcher_max_mb: float = 3072         # RAM cap for the watcher's coin table
    watcher_active_minutes: float = 10   # coins with a trade this recently are merged into discovery
    watcher_watch_minutes: float = 15    # a merged coin stays on the watch list this long after its last trade

    # App
    port: int = 8765
    terminal_url: str = "https://axiom.trade/meme/{pair}"  # trade link shown for Solana coins

    # Callout thresholds (score is 0-100)
    callout_score: float = 65
    strong_score: float = 80
    cooldown_minutes: float = 60
    recall_score_jump: float = 15  # re-alert inside cooldown if score rose this much

    # Exit plan sent with every BUY, and the SELL alerts that follow it (also the paper trade)
    take_profit_pct: float = 100
    stop_loss_pct: float = -30
    trail_arm_pct: float = 60     # once up this much, a trailing stop is armed...
    trail_drop_pct: float = 35    # ...and fires when price falls this far from its high
    track_hours: float = 24       # max hold
    # Trimming: "gain%:sell%" steps, sell% of the ORIGINAL position. Empty = sell everything at
    # take_profit_pct instead. After the first trim the stop moves up to break-even.
    trims: list[str] = field(default_factory=lambda: ["100:33", "400:33"])
    # Profit lock: once a call has been up lock_after_pct, never let it fall below lock_share of
    # its best gain (a +90% peak keeps at least +45%). Open positions are priced every
    # position_check_seconds between scans so a crash is seen sooner.
    # One coin at a time: while you are in a trade, other calls are tracked and paper-traded
    # silently (no phone alert, no sound) so you never sell the wrong coin.
    one_coin_at_a_time: bool = True
    speak_alerts: bool = True        # say "Buy <coin>" / "Sell <coin>" out loud (Windows voice)
    lock_after_pct: float = 40
    lock_share: float = 0.5
    position_check_seconds: float = 10
    exits_version: int = 2
    dev_version: int = 1     # 2 = dev-sell trigger moved from 50% to 30% of the creator holding (2026-11-13)
    liq_version: int = 2     # 2 = broken liquidity floor (> $1M) repaired (2026-11-13)
    risk_version: int = 2    # 2 = no RugCheck-danger calls, no news-channel whale coins (2026-11-12 report)   # 2 = let winners run (2026-11-12); older installs are moved up once
    breakeven_after_trim: bool = True
    pumped_5m_pct: float = 100    # already up this much in 5m at callout = likely the top
    # Sell when the 5-minute sellers outnumber the buyers by this ratio (sell transactions / buy
    # transactions) while the call is in profit. None = off. Learned on real trades (learn.py), never
    # set by hand: it is only adopted when it wins on the newer trades.
    exit_on_sellers_ratio: float | None = None
    # Sell rules per call type, learned from real paths (learn.run_exits): {"LAUNCH": {lock_after_pct,
    # lock_share, trail_drop_pct, stop_loss_pct, exit_on_sellers_ratio}}. A category not listed sells by
    # the global rules above. Empty = the global rules for every call.
    exit_by_category: dict = field(default_factory=dict)
    # Market mood (mood.py): call-line offsets per mood band, {"risk-off": 5, ...}, learned in
    # learn.run_mood. Empty = no effect. Only ever raises the line.
    mood_offsets: dict = field(default_factory=dict)
    round_trip_cost_pct: float = 3.0  # fees + slippage assumed per trade

    # Alert channels (leave blank to disable)
    discord_webhook_url: str = ""
    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    auto_update: bool = True
    # Overnight mode (overnight.py): the wake time it stops at, and whether sounds and speech are muted
    # while it runs (the VIP siren still sounds). The on/off state itself lives in overnight.json.
    overnight_wake: str = "07:00"
    overnight_mute: bool = True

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
            if cfg.paper_sims and not any(sim.get("only") == "INU" for sim in cfg.paper_sims if isinstance(sim, dict)):
                cfg.paper_sims.append(copy.deepcopy(DEFAULT_PAPER_SIMS[-1]))   # the INU sim, for configs saved before it existed
            if cfg.mode not in ("paper", "real"):  # unknown or older value: alerts-only meant real
                cfg.mode = "real" if cfg.mode == "alerts" else "paper"
            changed = False
            if not raw.get("tg_defaults_added"):
                cfg.tg_channels = list(dict.fromkeys([*cfg.tg_channels, *DEFAULT_TG_CHANNELS]))
                cfg.tg_defaults_added = changed = True
            if "trade_usd" not in raw:
                # 0.25.0: $25 a trade from a $100 paper balance (the user's choice, 2026-11-12).
                cfg.trade_usd, cfg.paper_start_usd, cfg.paper_reset_to = 25.0, 100.0, 100.0
                changed = True
            if raw.get("exits_version", 1) < 2:
                # The first fast-trade exits sold half at +20% and gave up after an hour, cutting
                # winners on their first pump. Move installs still on those defaults to the new ones;
                # a value the user changed themselves is left alone.
                old = {"take_profit_pct": 20, "stop_loss_pct": -20, "trail_arm_pct": 15, "trail_drop_pct": 10,
                       "track_hours": 1, "trims": ["20:50", "50:25"]}
                fresh = cls()
                for key, value in old.items():
                    if raw.get(key, value) == value:
                        setattr(cfg, key, getattr(fresh, key))
                cfg.exits_version = 2
                changed = True
            if raw.get("liq_version", 1) < 2:
                # Report 2026-11-13: an escalating suggestion bug raised min_liquidity_usd to $837M, which
                # skipped nearly every coin. Any floor above $1M is that bug; put it back to the default.
                if float(raw.get("min_liquidity_usd", 0) or 0) > 1_000_000:
                    __import__("logging").getLogger("callout").warning("min_liquidity_usd %s looked broken; reset to the default", raw.get("min_liquidity_usd"))
                    cfg.min_liquidity_usd = Config().min_liquidity_usd
                cfg.liq_version = 2
                changed = True
            if raw.get("dev_version", 1) < 2:
                # The dev-sell trigger was 50% of the creator holding; the user asked for 30%. Installs still
                # on the old default move to 30%; a value the user set themselves is kept.
                if raw.get("dev_sell_drop", 0.5) == 0.5:
                    cfg.dev_sell_drop = 0.3
                cfg.dev_version = 2
                changed = True
            if raw.get("risk_version", 1) < 2:
                # Report 2026-11-12: HIGH RISK signals averaged -28.9% (8 closed, 25% won) against -0.6%
                # for clean ones; whale coins from the WatcherGuru news channel averaged -90.7% (3 of 3
                # lost). Move installs still on the old defaults; own choices are kept.
                if raw.get("rug_mode", "flag") == "flag":
                    cfg.rug_mode = "reject"
                cfg.celeb_channels = [c for c in cfg.celeb_channels if c.lower() != "watcherguru"]
                cfg.risk_version = 2
                changed = True
            seen = raw.get("traders_defaults_seen")
            if seen is None:  # 0.15.0 installs already got unipcs via a yes/no flag
                seen = DEFAULT_TRADERS[:1] if raw.get("traders_defaults_added") else []
            addr = lambda t: t.rpartition(":")[2]  # a default counts as seen by its wallet, whatever its label
            had = {addr(t) for t in [*seen, *cfg.traders]}
            new = [t for t in DEFAULT_TRADERS if addr(t) not in had and t not in seen]
            if new or "traders_defaults_seen" not in raw:
                cfg.traders = list(dict.fromkeys([*cfg.traders, *new]))
                cfg.traders_defaults_seen = [*seen, *new]
                changed = True
            if changed:
                path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
        else:
            data_dir.mkdir(parents=True, exist_ok=True)
            path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
        return cfg

    def apply(self, changes: dict) -> None:
        """Apply values from the settings screen, coerced to each field's type."""
        defaults = Config()
        for key, value in changes.items():
            if not hasattr(defaults, key) or key == "paper_sims":   # sims are set in config.json only
                continue
            kind = type(getattr(defaults, key))
            if kind is dict:
                if not isinstance(value, dict):
                    continue                     # only the engine writes these
            elif kind is list:
                value = [v.strip().lstrip("@") for v in (value.split(",") if isinstance(value, str) else value)]
                value = [v for v in value if v]
            elif key == "mode" and value not in ("paper", "real"):
                raise ValueError("mode must be paper or real")
            elif kind is bool:
                value = value in (True, "true", "True", "1", 1, "on")
            else:
                value = kind(value)
            setattr(self, key, value)

    def save(self, data_dir: Path) -> None:
        (data_dir / "config.json").write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
