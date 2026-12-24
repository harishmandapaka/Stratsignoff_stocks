"""Independent P&L reconciliation (a shadow ledger).

The reconciler rebuilds cash, position and equity from the fill list and the
close prices only, with code that shares nothing with the engine. A bar where
the two disagree is a reconciliation break: an accounting error in the engine
or in an adapter, not a strategy result.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import List

from .engine import RunResult


@dataclass
class Break:
    t: int
    field: str
    engine: float
    reference: float


class Reconciler:
    def __init__(self, tolerance: float = 1e-6):
        self.tol = tolerance

    def check(self, run: RunResult) -> List[Break]:
        fee_rate = run.config.fee_bps / 1e4
        cash, qty = run.config.cash, 0.0
        by_bar = {}
        for f in run.fills:
            by_bar.setdefault(f.t, []).append(f)
        out: List[Break] = []
        for s in run.snapshots:
            for f in by_bar.get(s["t"], []):
                notional = f.qty * f.price
                cash -= notional + abs(notional) * fee_rate  # fee recomputed, not read from the fill
                qty += f.qty
            ref_equity = cash + qty * s["close"]
            for name, eng, ref in (("qty", s["qty"], qty), ("cash", s["cash"], cash), ("equity", s["equity"], ref_equity)):
                if abs(eng - ref) > self.tol * max(1.0, abs(ref)):
                    out.append(Break(s["t"], name, eng, ref))
        return out
