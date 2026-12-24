"""Market-condition checklist: which situations did the backtests actually test?

A backtest report does not say if the strategy was ever long during a crash, or
if a price gap ever went through its stop-loss. The checklist sorts every bar of
every run into buckets and counts them. A condition with no bars is untested.

- ``Dimension``:   one way to sort a bar into buckets (regime, position, event, ...)
- ``Combination``: two or more dimensions together (for example regime x position)
- ``Checklist``:   a set of dimensions and combinations, with a percent-tested score
"""
from __future__ import annotations

from dataclasses import dataclass, field
from itertools import product
from typing import Callable, Dict, List, Optional, Sequence, Tuple

Snapshot = Dict


@dataclass
class Dimension:
    name: str
    value_fn: Callable[[Snapshot], object]
    buckets: Dict[str, Callable[[object], bool]]
    hits: Dict[str, int] = field(default_factory=dict)

    def __post_init__(self):
        self.hits = {b: 0 for b in self.buckets}

    def bucket_of(self, snapshot: Snapshot) -> Optional[str]:
        v = self.value_fn(snapshot)
        for b, f in self.buckets.items():
            if f(v):
                return b
        return None

    def record(self, snapshot: Snapshot) -> Optional[str]:
        b = self.bucket_of(snapshot)
        if b is not None:
            self.hits[b] += 1
        return b


@dataclass
class Combination:
    name: str
    dimensions: Tuple[Dimension, ...]
    skip: Callable[[Tuple[str, ...]], bool] = field(default=lambda combo: False)
    hits: Dict[Tuple[str, ...], int] = field(default_factory=dict)

    def __post_init__(self):
        combos = product(*[list(d.buckets) for d in self.dimensions])
        self.hits = {c: 0 for c in combos if not self.skip(c)}

    def record(self, snapshot: Snapshot) -> None:
        combo = tuple(d.bucket_of(snapshot) for d in self.dimensions)
        if combo in self.hits:
            self.hits[combo] += 1


class Checklist:
    def __init__(self, name: str, dimensions: Sequence[Dimension], combinations: Sequence[Combination] = ()):
        self.name, self.dimensions, self.combinations = name, list(dimensions), list(combinations)

    def record(self, snapshot: Snapshot) -> None:
        for d in self.dimensions:
            d.record(snapshot)
        for c in self.combinations:
            c.record(snapshot)

    def record_run(self, snapshots: Sequence[Snapshot]) -> "Checklist":
        for s in snapshots:
            self.record(s)
        return self

    def merge(self, other: "Checklist") -> None:
        for a, b in zip(self.dimensions, other.dimensions):
            for k, v in b.hits.items():
                a.hits[k] += v
        for a, b in zip(self.combinations, other.combinations):
            for k, v in b.hits.items():
                a.hits[k] += v

    # ---- reporting ----
    def items(self) -> List[Tuple[str, str, int]]:
        rows = [(d.name, b, n) for d in self.dimensions for b, n in d.hits.items()]
        rows += [(c.name, " x ".join(k), n) for c in self.combinations for k, n in c.hits.items()]
        return rows

    def percent_tested(self) -> float:
        rows = self.items()
        return 100.0 * sum(1 for *_, n in rows if n > 0) / len(rows) if rows else 100.0

    def untested(self) -> List[Tuple[str, str]]:
        return [(g, b) for g, b, n in self.items() if n == 0]


def default_checklist(sides=("long", "short")) -> Checklist:
    """Regime x position x market-event checklist for a single-instrument strategy.

    ``sides`` removes the conditions a strategy can never be in: a long-only
    strategy is not marked down for never being short.
    """
    from .scenarios import REGIMES

    regime = Dimension("regime", lambda s: s["regime"], {r: (lambda v, r=r: v == r) for r in REGIMES})
    pos_buckets = {"flat": lambda v: v == 0, "long": lambda v: v > 0, "short": lambda v: v < 0}
    position = Dimension("position", lambda s: s["qty"],
                         {k: f for k, f in pos_buckets.items() if k == "flat" or k in sides})
    event = Dimension("event", lambda s: s["event"], {
        "gap_up": lambda v: v == "gap_up", "gap_down": lambda v: v == "gap_down",
        "halt": lambda v: v == "halt", "flash_crash": lambda v: v == "flash_crash"})
    stop = Dimension("stop_behaviour", lambda s: (s["stop_triggered"], s["gap_through_stop"]), {
        "stop_filled_at_level": lambda v: v[0] and not v[1],
        "gap_through_stop": lambda v: v[0] and v[1]})
    # the position held while a regime or an event is happening (bar granularity)
    regime_x_pos = Combination("regime_x_position", (regime, position))
    event_x_pos = Combination("event_x_position", (event, position), skip=lambda c: c[1] == "flat")
    return Checklist("market_conditions", [regime, position, event, stop], [regime_x_pos, event_x_pos])
