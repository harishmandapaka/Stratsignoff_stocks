"""Strategy interface.

A strategy may vectorise its indicators in ``prepare`` (fast, but the usual
place lookahead bugs hide) and makes decisions bar by bar in ``on_bar``.
"""
from __future__ import annotations

from typing import TYPE_CHECKING, Optional

import pandas as pd

if TYPE_CHECKING:  # pragma: no cover
    from .engine import Engine


class Strategy:
    name: str = "strategy"
    #: sides the strategy can trade; the checklist skips conditions for sides it never takes
    sides: tuple = ("long", "short")

    def prepare(self, data: pd.DataFrame) -> pd.DataFrame:
        """Return a DataFrame of indicators aligned to ``data``'s index.

        Values at row t must depend only on rows <= t. ``stratsignoff`` checks this.
        """
        return pd.DataFrame(index=data.index)

    def on_bar(self, ctx: "Context") -> None:  # pragma: no cover - interface
        raise NotImplementedError


class Context:
    """What a strategy is allowed to see and do at bar ``t``."""

    def __init__(self, engine: "Engine", t: int):
        self._e = engine
        self.t = t

    # ---- observation (no future data is reachable from here) ----
    @property
    def bar(self) -> pd.Series:
        return self._e.data.iloc[self.t]

    @property
    def ind(self) -> pd.Series:
        return self._e.indicators.iloc[self.t]

    def history(self, n: Optional[int] = None) -> pd.DataFrame:
        lo = 0 if n is None else max(0, self.t + 1 - n)
        return self._e.data.iloc[lo:self.t + 1]

    @property
    def position(self) -> float:
        return self._e.qty

    @property
    def equity(self) -> float:
        return self._e.equity_at(self.t)

    @property
    def stop(self) -> Optional[float]:
        return self._e.stop_price

    @property
    def candles(self):
        """The candle check of the pattern book on this bar (a ``CandleCheck``). It uses only bars up to t.

        For example: ``if ctx.candles.verdict("buy") == "CONFLICT": return``.
        """
        return self._e.candle_check_at(self.t)

    # ---- actions (market orders fill at the next tradable bar's open) ----
    def buy(self, qty: float, stop: Optional[float] = None) -> None:
        self._e.submit(qty, stop)

    def sell(self, qty: float, stop: Optional[float] = None) -> None:
        self._e.submit(-qty, stop)

    def target(self, qty: float, stop: Optional[float] = None) -> None:
        delta = qty - self._e.qty - self._e.pending_qty()
        if abs(delta) > 1e-12:
            self._e.submit(delta, stop)
        elif stop is not None:
            self._e.stop_price = stop

    def close(self) -> None:
        self.target(0.0)

    def set_stop(self, price: Optional[float]) -> None:
        self._e.stop_price = price
