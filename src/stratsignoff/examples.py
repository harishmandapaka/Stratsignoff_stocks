"""Built-in example strategies used by ``stratsignoff demo`` and the tests."""
from __future__ import annotations

import math

import pandas as pd

from .strategy import Context, Strategy


def _atr(d: pd.DataFrame, n: int = 14) -> pd.Series:
    prev = d["close"].shift(1)
    tr = pd.concat([d["high"] - d["low"], (d["high"] - prev).abs(), (d["low"] - prev).abs()], axis=1).max(axis=1)
    return tr.rolling(n).mean()


class SmaCrossWithStop(Strategy):
    """Trend follower with an ATR stop, half-equity sizing. Designed to pass."""
    name = "sma_cross_with_stop"
    sides = ("long",)

    def __init__(self, fast: int = 10, slow: int = 30, atr_mult: float = 3.0, size: float = 0.5,
                 breaker: float = 0.12):
        self.fast, self.slow, self.atr_mult, self.size, self.breaker = fast, slow, atr_mult, size, breaker
        self.peak = None

    def prepare(self, d):
        return pd.DataFrame({"fast": d["close"].rolling(self.fast).mean(),
                             "slow": d["close"].rolling(self.slow).mean(),
                             "atr": _atr(d)})

    def on_bar(self, ctx: Context):
        i, bar = ctx.ind, ctx.bar
        if bar["halted"] or pd.isna(i["slow"]) or pd.isna(i["atr"]):
            return
        self.peak = max(self.peak or ctx.equity, ctx.equity)
        if self.breaker and ctx.equity < self.peak * (1 - self.breaker):
            if ctx.position:
                ctx.close()  # circuit breaker: stand aside after a 12% drawdown
            return
        stop = bar["close"] - self.atr_mult * i["atr"]
        if ctx.position == 0 and i["fast"] > i["slow"]:
            qty = math.floor(ctx.equity * self.size / bar["close"])
            if qty > 0:
                ctx.buy(qty, stop=stop)
        elif ctx.position > 0:
            if i["fast"] < i["slow"]:
                ctx.close()
            elif ctx.stop is not None and stop > ctx.stop:
                ctx.set_stop(stop)  # trail


class LeakyMomentum(SmaCrossWithStop):
    """Same idea, but the signal peeks one bar ahead (a classic vectorised bug)."""
    name = "leaky_momentum"

    def prepare(self, d):
        ind = super().prepare(d)
        ind["fast"] = d["close"].shift(-1).rolling(self.fast).mean()  # BUG: uses tomorrow's close
        return ind


class AllInBreakout(Strategy):
    """Buys breakouts with 2x leverage and no stop. Designed to fail."""
    name = "all_in_breakout"
    sides = ("long",)

    def prepare(self, d):
        return pd.DataFrame({"hi": d["high"].rolling(20).max().shift(1), "lo": d["low"].rolling(10).min().shift(1)})

    def on_bar(self, ctx: Context):
        i, bar = ctx.ind, ctx.bar
        if bar["halted"] or pd.isna(i["hi"]):
            return
        if ctx.position == 0 and bar["close"] > i["hi"]:
            ctx.buy(math.floor(ctx.equity * 2.0 / bar["close"]))
        elif ctx.position > 0 and bar["close"] < i["lo"]:
            ctx.close()


BUILTIN = {c.name: c for c in (SmaCrossWithStop, LeakyMomentum, AllInBreakout)}
