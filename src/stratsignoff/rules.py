"""Risk rules, checked on every bar of a backtest.

Each bar of a run produces an account snapshot (position, cash, equity,
drawdown, leverage, stop price, market regime and event). A rule is checked on
every snapshot, and each breach records the exact bar, so the run can be
replayed from its seed.

- ``Limit``:     a condition that must hold on every bar (for example leverage <= 1x)
- ``Prohibit``:  a situation that must never occur (for example a fill during a halt)
- ``TimeLimit``: after a trigger, an action must follow within N bars
                 (for example a stop-loss within 1 bar of a new position)

Rules are hard limits by default: a breach fails the sign-off. A soft limit
(``soft=True``) is reported but does not change the decision.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, Dict, List, Sequence

Snapshot = Dict
Test = Callable[[Snapshot], bool]


@dataclass
class Breach:
    rule: str
    t: int
    message: str


@dataclass
class Rule:
    name: str
    description: str = ""
    soft: bool = False  # False: hard limit, a breach fails the sign-off. True: soft limit, reported only.

    def check(self, snapshots: Sequence[Snapshot]) -> List[Breach]:  # pragma: no cover
        raise NotImplementedError


@dataclass
class Limit(Rule):
    """``ok(snapshot)`` must be true on every bar."""
    ok: Test = field(default=lambda s: True)
    detail: Callable[[Snapshot], str] = field(default=lambda s: "")

    def check(self, snapshots):
        return [Breach(self.name, s["t"], self.detail(s) or self.description)
                for s in snapshots if not self.ok(s)]


@dataclass
class Prohibit(Rule):
    """``when(snapshot)`` must never be true."""
    when: Test = field(default=lambda s: False)
    detail: Callable[[Snapshot], str] = field(default=lambda s: "")

    def check(self, snapshots):
        return [Breach(self.name, s["t"], self.detail(s) or self.description)
                for s in snapshots if self.when(s)]


@dataclass
class TimeLimit(Rule):
    """When ``start`` is true at bar t, ``done`` must be true at some bar from t to t + ``bars``.

    A time limit that is still open when the run ends is not a breach.
    """
    start: Test = field(default=lambda s: False)
    done: Test = field(default=lambda s: True)
    bars: int = 0

    def check(self, snapshots):
        out = []
        for i, s in enumerate(snapshots):
            if not self.start(s):
                continue
            window = snapshots[i:i + self.bars + 1]
            if any(self.done(w) for w in window):
                continue
            if len(window) < self.bars + 1:
                continue  # still open at the end of the run
            out.append(Breach(self.name, s["t"], self.description))
        return out


def with_prev(snapshots: Sequence[Snapshot]) -> List[Snapshot]:
    """Add the previous bar's position, so a rule can see when a position opens."""
    out, prev_qty = [], 0.0
    for s in snapshots:
        s2 = dict(s)
        s2["prev_qty"] = prev_qty
        prev_qty = s["qty"]
        out.append(s2)
    return out


# ---------------- ready-made risk rules ----------------

def max_drawdown(limit: float) -> Rule:
    return Limit(f"max_drawdown<={limit:.0%}", f"drawdown must stay at or below {limit:.0%}",
                 ok=lambda s: s["drawdown"] <= limit + 1e-12,
                 detail=lambda s: f"drawdown {s['drawdown']:.1%} exceeds {limit:.0%}")


def max_leverage(limit: float) -> Rule:
    return Limit(f"max_leverage<={limit:g}x", f"gross leverage must stay at or below {limit:g}x",
                 ok=lambda s: s["leverage"] <= limit + 1e-9,
                 detail=lambda s: f"leverage {s['leverage']:.2f}x exceeds {limit:g}x")


class _NewPositionTimeLimit(TimeLimit):
    def check(self, snapshots):
        return super().check(with_prev(snapshots))


def stop_within(n: int) -> Rule:
    """Every new position must have a stop-loss within n bars of entry."""
    return _NewPositionTimeLimit(f"stop_within_{n}_bars", f"a stop must be in place within {n} bar(s) of opening a position",
                                 start=lambda s: s["prev_qty"] == 0 and s["qty"] != 0,
                                 done=lambda s: s["qty"] == 0 or s["stop"] is not None, bars=n)


def no_fill_during_halt() -> Rule:
    return Prohibit("no_fill_during_halt", "no order may fill while trading is halted",
                    when=lambda s: s["halted"] and s["fills_this_bar"] > 0)


@dataclass
class CandleRule(Prohibit):
    """A risk-increasing order that goes against the candle check of the pattern book (verdict CONFLICT).

    The engine records the candle check only when a rule of this type is active (see ``config_for_rules``).
    """
    min_score: float = 2.0
    recent: int = 3
    needs_candles = True  # class attribute: the engine must record the candle check


def no_trade_against_candles(soft: bool = True, min_score: float = 2.0, recent: int = 3) -> Rule:
    """No risk-increasing order may go against the candles: a soft limit by default."""
    return CandleRule("candle_conflict", "no risk-increasing order may go against the candle check of the pattern book",
                      soft=soft, when=lambda s: s.get("candle_verdict") == "CONFLICT",
                      detail=lambda s: f"order against the candles: {s.get('candle_signal') or 'candle signals'} "
                                       f"(score {s.get('candle_score') or 0:+.1f})",
                      min_score=min_score, recent=recent)


def check_all(rules: Sequence[Rule], snapshots: Sequence[Snapshot]) -> Dict[str, List[Breach]]:
    return {r.name: r.check(snapshots) for r in rules}
