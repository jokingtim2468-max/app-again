"""Prop-firm account: $10,000 start, risk per trade, daily loss + max drawdown rules."""
from dataclasses import dataclass, field

STARTING_BALANCE = 10_000.0


@dataclass
class PropRules:
    risk_pct: float = 0.5          # % of balance risked per trade
    daily_loss_pct: float = 5.0    # of start-of-day balance
    max_drawdown_pct: float = 10.0 # static, from starting balance
    profit_target_pct: float = 10.0


@dataclass
class Account:
    name: str
    rules: PropRules = field(default_factory=PropRules)
    balance: float = STARTING_BALANCE
    day_start_balance: float = STARTING_BALANCE
    status: str = "active"          # active | passed | failed
    position: dict | None = None
    trades: list = field(default_factory=list)

    def __post_init__(self):
        self.balance = self.day_start_balance = STARTING_BALANCE

    def new_day(self):
        self.day_start_balance = self.balance

    def floor(self):
        """Lowest equity allowed right now (max of daily and total limits)."""
        r = self.rules
        return max(self.day_start_balance * (1 - r.daily_loss_pct / 100),
                   STARTING_BALANCE * (1 - r.max_drawdown_pct / 100))

    def size_for(self, entry, stop):
        """Units sized so the stop loses risk_pct, never more than the room left to the floor."""
        risk_cash = min(self.balance * self.rules.risk_pct / 100, self.balance - self.floor())
        per_unit = abs(entry - stop)
        return risk_cash / per_unit if per_unit > 0 and risk_cash > 0 else 0.0

    def can_trade(self):
        return self.status == "active" and self.position is None

    def close(self, price, when, reason):
        p = self.position
        pnl = (price - p["entry"]) * p["qty"] * (1 if p["side"] == "long" else -1)
        self.balance += pnl
        self.trades.append({**p, "exit": price, "exit_time": when, "pnl": pnl, "reason": reason})
        self.position = None
        self.check_rules()

    def check_rules(self):
        r = self.rules
        if self.balance <= self.floor() + 1e-9:
            self.status = "failed"
        elif self.balance >= STARTING_BALANCE * (1 + r.profit_target_pct / 100):
            self.status = "passed"
