"""One risk policy, enforced twice: as risk rules in backtests and as a
pre-trade guard in live/paper trading."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from typing import List, Optional

CANDLE_MODES = ("off", "warn", "enforce")


@dataclass(frozen=True)
class Policy:
    allowed_symbols: List[str] = field(default_factory=list)  # empty = any symbol
    max_order_notional: float = 25_000.0
    max_position_notional: float = 50_000.0
    max_gross_leverage: float = 1.0
    max_drawdown_pct: float = 0.25          # backtest rule
    max_daily_loss_pct: float = 0.03        # live kill switch (fraction of equity)
    require_stop: bool = True
    max_stop_distance_pct: float = 0.10
    max_orders_per_day: int = 50
    forbid_naked_short_calls: bool = True
    max_price_age_seconds: Optional[float] = 60.0
    kill_switch: bool = False               # operator-set: blocks all risk-increasing orders
    candle_check: str = "warn"              # off | warn | enforce: the candle check of the pattern book
    candle_min_score: float = 2.0           # evidence score that sets a bullish or bearish candle bias

    def __post_init__(self):
        if self.candle_check not in CANDLE_MODES:
            raise ValueError(f"candle_check must be one of {list(CANDLE_MODES)}, not {self.candle_check!r}")
        if not isinstance(self.candle_min_score, (int, float)) or not self.candle_min_score > 0:
            raise ValueError("candle_min_score must be a number more than 0")

    @classmethod
    def from_dict(cls, d: dict) -> "Policy":
        unknown = set(d) - set(cls.__dataclass_fields__)
        if unknown:
            raise ValueError(f"unknown policy fields: {sorted(unknown)}")  # fail closed on typos
        if "allowed_symbols" in d:
            d = {**d, "allowed_symbols": [s.upper() for s in d["allowed_symbols"]]}
        return cls(**d)

    @classmethod
    def from_json(cls, path: str) -> "Policy":
        with open(path, encoding="utf-8") as f:
            return cls.from_dict(json.load(f))

    def to_dict(self) -> dict:
        return asdict(self)

    def fingerprint(self) -> str:
        blob = json.dumps(self.to_dict(), sort_keys=True).encode()
        return hashlib.sha256(blob).hexdigest()[:12]

    def as_rules(self):
        """Turn the policy into backtest risk rules."""
        from .rules import max_drawdown, max_leverage, no_fill_during_halt, no_trade_against_candles, stop_within
        rules = [max_drawdown(self.max_drawdown_pct), max_leverage(self.max_gross_leverage), no_fill_during_halt()]
        if self.require_stop:
            rules.append(stop_within(1))
        if self.candle_check != "off":
            rules.append(no_trade_against_candles(soft=self.candle_check == "warn", min_score=self.candle_min_score))
        return rules
