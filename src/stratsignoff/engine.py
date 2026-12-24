"""Small, explicit bar-by-bar backtest engine.

Rules: market orders fill at the next non-halted bar's open with slippage and
fees; a protective stop fills at the stop price, or at the open when the bar
gaps through it (realistic, and a common surprise). No fills during halts.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

import pandas as pd

from .strategy import Context, Strategy

MIN_CANDLE_BARS = 30            # the candle check needs this many bars (candle_check.MIN_BARS)


@dataclass
class EngineConfig:
    cash: float = 100_000.0
    fee_bps: float = 1.0          # fee as basis points of notional
    slippage_bps: float = 2.0     # adverse slippage on market orders
    planted_error: Optional[str] = None  # plant a known accounting error for a control test ("drop_fees")
    candle_check: bool = False    # record the candle check of the pattern book for each risk-increasing order
    candle_min_score: float = 2.0
    candle_recent: int = 3


@dataclass
class Fill:
    t: int
    qty: float
    price: float
    fee: float
    reason: str  # "market" | "stop"


@dataclass
class RunResult:
    data: pd.DataFrame
    fills: List[Fill]
    snapshots: List[Dict]
    config: EngineConfig
    strategy_name: str
    seed: Optional[int] = None
    meta: Dict = field(default_factory=dict)

    @property
    def equity(self) -> pd.Series:
        return pd.Series([s["equity"] for s in self.snapshots])


class Engine:
    def __init__(self, strategy: Strategy, data: pd.DataFrame, config: Optional[EngineConfig] = None):
        self.strategy = strategy
        self.data = data.reset_index(drop=True)
        self.cfg = config or EngineConfig()
        if self.cfg.planted_error not in (None, "drop_fees"):
            raise ValueError(f"unknown planted_error: {self.cfg.planted_error!r} (use 'drop_fees')")
        self.indicators = strategy.prepare(self.data)
        if len(self.indicators) != len(self.data):
            raise ValueError("prepare() must return one row per bar")
        self.indicators = self.indicators.reset_index(drop=True)
        self.cash = self.cfg.cash
        self.qty = 0.0
        self.stop_price: Optional[float] = None
        self._pending: List[tuple] = []  # (qty, stop)
        self.fills: List[Fill] = []
        self.snapshots: List[Dict] = []
        self._t = 0
        self._timeline = None           # candle timeline of this run, made on first use
        self._candle_bar: Optional[Dict] = None

    # ---- candles (the pattern book) ----
    def candle_timeline(self):
        """The candlestick patterns of this run, found one time from the full data. They are causal."""
        if self._timeline is None:
            from .candle_check import CandleTimeline
            tl = CandleTimeline(self.data, symbol=str(self.data.attrs.get("symbol", "")))
            if len(tl) != len(self.data):
                raise ValueError("the candle check needs complete open, high, low and close prices on every bar")
            self._timeline = tl
        return self._timeline

    def candle_check_at(self, t: int):
        """The candle check on bar t: it uses only the bars up to t.

        Before bar 30 there are too few bars for the check: the result is NEUTRAL with no signals.
        """
        tl = self.candle_timeline()
        if t + 1 < MIN_CANDLE_BARS:
            return tl.empty_check(t, recent=self.cfg.candle_recent, min_score=self.cfg.candle_min_score)
        return tl.check(t, recent=self.cfg.candle_recent, min_score=self.cfg.candle_min_score)

    def _note_candles(self, direction: int) -> None:
        if self._t + 1 < MIN_CANDLE_BARS:  # too few bars for the candle check
            return
        chk = self.candle_check_at(self._t)
        verdict = chk.verdict(direction)
        rank = {"AGREE": 0, "NEUTRAL": 1, "CONFLICT": 2}
        if self._candle_bar is None or rank[verdict] > rank[self._candle_bar["verdict"]]:
            lead = chk.lead()
            self._candle_bar = {"verdict": verdict, "score": chk.score, "signal": lead.label() if lead else ""}

    # ---- order handling ----
    def submit(self, qty: float, stop: Optional[float]) -> None:
        qty = float(qty)
        if self.cfg.candle_check and qty != 0:
            cur = self.qty + self.pending_qty()
            new = cur + qty
            if abs(new) > abs(cur) + 1e-12 or (cur != 0 and new * cur < 0):  # risk-increasing, as in the guard
                self._note_candles(1 if qty > 0 else -1)
        self._pending.append((qty, stop))

    def pending_qty(self) -> float:
        return sum(q for q, _ in self._pending)

    def _fill(self, t: int, qty: float, price: float, reason: str) -> None:
        fee = abs(qty * price) * self.cfg.fee_bps / 1e4
        self.cash -= qty * price
        if self.cfg.planted_error != "drop_fees":
            self.cash -= fee
        self.qty += qty
        if abs(self.qty) < 1e-12:
            self.qty = 0.0
            self.stop_price = None
        self.fills.append(Fill(t, qty, price, fee, reason))

    def equity_at(self, t: int) -> float:
        return self.cash + self.qty * float(self.data["close"].iloc[t])

    # ---- main loop ----
    def run(self) -> RunResult:
        d = self.data
        peak = self.cfg.cash
        bars_in_pos = 0
        for t in range(len(d)):
            bar = d.iloc[t]
            halted = bool(bar.get("halted", False))
            n_fills_before = len(self.fills)
            stop_triggered = gap_through_stop = False

            if not halted:
                # 1) pending market orders at the open
                for qty, stop in self._pending:
                    side = 1 if qty > 0 else -1
                    px = float(bar["open"]) * (1 + side * self.cfg.slippage_bps / 1e4)
                    self._fill(t, qty, px, "market")
                    if stop is not None and self.qty != 0:
                        self.stop_price = float(stop)
                self._pending = []
                # 2) protective stop
                if self.qty != 0 and self.stop_price is not None:
                    o, h, lo = float(bar["open"]), float(bar["high"]), float(bar["low"])
                    if self.qty > 0 and lo <= self.stop_price:
                        gap_through_stop = o < self.stop_price
                        px = o if gap_through_stop else self.stop_price
                        stop_triggered = True
                        self._fill(t, -self.qty, px, "stop")
                    elif self.qty < 0 and h >= self.stop_price:
                        gap_through_stop = o > self.stop_price
                        px = o if gap_through_stop else self.stop_price
                        stop_triggered = True
                        self._fill(t, -self.qty, px, "stop")

            # 3) strategy decides on the closed bar (orders go to the next bar)
            self._t, self._candle_bar = t, None
            self.strategy.on_bar(Context(self, t))
            candle = self._candle_bar or {}

            close = float(bar["close"])
            equity = self.cash + self.qty * close
            peak = max(peak, equity)
            bars_in_pos = bars_in_pos + 1 if self.qty != 0 else 0
            exposure = abs(self.qty * close)
            self.snapshots.append({
                "t": t,
                "close": close,
                "qty": self.qty,
                "cash": self.cash,
                "equity": equity,
                "exposure": exposure,
                "leverage": exposure / equity if equity > 0 else float("inf"),
                "drawdown": 1 - equity / peak if peak > 0 else 0.0,
                "stop": self.stop_price,
                "regime": bar.get("regime", ""),
                "event": bar.get("event", ""),
                "halted": halted,
                "fills_this_bar": len(self.fills) - n_fills_before,
                "stop_triggered": stop_triggered,
                "gap_through_stop": gap_through_stop,
                "bars_in_position": bars_in_pos,
                "pending": len(self._pending),
                "candle_verdict": candle.get("verdict", ""),
                "candle_score": candle.get("score"),
                "candle_signal": candle.get("signal", ""),
            })
        return RunResult(d, self.fills, self.snapshots, self.cfg, getattr(self.strategy, "name", "strategy"),
                         seed=d.attrs.get("seed"))
