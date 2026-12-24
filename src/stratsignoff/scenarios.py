"""Seeded stress scenarios for backtests.

Generates seed-reproducible OHLCV paths made of market regimes, with random
events (overnight gaps, trading halts, flash crashes). Every generated path is
sanity-checked against OHLC rules before it is returned.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional

import numpy as np
import pandas as pd

# drift and volatility per bar (log-return space)
REGIMES: Dict[str, Dict[str, float]] = {
    "bull":     {"drift": 0.0008,  "vol": 0.010},
    "bear":     {"drift": -0.0008, "vol": 0.012},
    "sideways": {"drift": 0.0,     "vol": 0.006},
    "high_vol": {"drift": 0.0,     "vol": 0.030},
    "crash":    {"drift": -0.0120, "vol": 0.035},
    "rally":    {"drift": 0.0100,  "vol": 0.025},
}
EVENTS = ("gap_up", "gap_down", "halt", "flash_crash")

DEFAULT_REGIME_WEIGHTS = {"bull": 0.25, "bear": 0.2, "sideways": 0.25, "high_vol": 0.15, "crash": 0.075, "rally": 0.075}
DEFAULT_EVENT_RATES = {"gap_up": 0.004, "gap_down": 0.004, "halt": 0.002, "flash_crash": 0.002}


@dataclass
class ScenarioGenerator:
    """Seeded generator. Same seed + same market mix => identical bars."""

    start_price: float = 100.0
    min_segment: int = 20
    max_segment: int = 80

    def generate(
        self,
        seed: int,
        n_bars: int = 500,
        regime_weights: Optional[Dict[str, float]] = None,
        event_rates: Optional[Dict[str, float]] = None,
    ) -> pd.DataFrame:
        rng = np.random.default_rng(seed)
        weights = dict(DEFAULT_REGIME_WEIGHTS if regime_weights is None else regime_weights)
        rates = dict(DEFAULT_EVENT_RATES)
        if event_rates:
            rates.update(event_rates)
        names = [r for r in REGIMES if weights.get(r, 0) > 0]
        if not names:
            raise ValueError("regime_weights must give at least one regime a positive weight")
        p = np.array([weights[r] for r in names], dtype=float)
        p /= p.sum()

        # regime schedule
        regimes = []
        while len(regimes) < n_bars:
            r = names[rng.choice(len(names), p=p)]
            seg = int(rng.integers(self.min_segment, self.max_segment + 1))
            # crashes and rallies are short by nature
            if r in ("crash", "rally"):
                seg = max(5, seg // 4)
            regimes.extend([r] * seg)
        regimes = regimes[:n_bars]

        rows = []
        prev_close = self.start_price
        halt_left = 0
        pending_open: Optional[float] = None  # reopening price after a halt
        for t in range(n_bars):
            reg = REGIMES[regimes[t]]
            event = ""
            if halt_left == 0 and t > 0:
                for ev in EVENTS:
                    if rng.random() < rates.get(ev, 0.0):
                        event = ev
                        break
                if event == "halt":
                    halt_left = int(rng.integers(2, 6))
            if halt_left > 0:
                halt_left -= 1
                rows.append((prev_close, prev_close, prev_close, prev_close, 0.0, regimes[t], "halt", True))
                if halt_left == 0:
                    pending_open = prev_close * float(np.exp(rng.normal(0, 0.04)))
                continue

            gap = rng.normal(0, reg["vol"] * 0.2)
            if event == "gap_up":
                gap = float(rng.uniform(0.03, 0.08))
            elif event == "gap_down":
                gap = -float(rng.uniform(0.03, 0.08))
            o = prev_close * float(np.exp(gap))
            if pending_open is not None:
                o, pending_open = pending_open, None
            ret = reg["drift"] + reg["vol"] * float(rng.standard_t(5) / np.sqrt(5 / 3))
            c = o * float(np.exp(ret))
            wick = reg["vol"] * 0.5
            h = max(o, c) * float(np.exp(abs(rng.normal(0, wick))))
            lo = min(o, c) * float(np.exp(-abs(rng.normal(0, wick))))
            if event == "flash_crash":
                lo = min(o, c) * (1 - float(rng.uniform(0.08, 0.15)))
            vol = float(rng.lognormal(13, 0.4)) * (3.0 if event else 1.0)
            rows.append((o, h, lo, c, vol, regimes[t], event, False))
            prev_close = c

        df = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume", "regime", "event", "halted"])
        df.attrs["seed"] = seed
        validate_ohlcv(df)
        return df

    def describe(self) -> str:
        return "synthetic stress scenarios (6 market regimes; gaps, halts and flash crashes)"

    def replay_args(self) -> str:
        return ""


def validate_ohlcv(df: pd.DataFrame) -> None:
    """Data sanity check: a broken scenario must never reach a strategy."""
    if (df[["open", "high", "low", "close"]] <= 0).any().any():
        raise AssertionError("scenario has a non-positive price")
    if (df["high"] + 1e-12 < df[["open", "close"]].max(axis=1)).any():
        raise AssertionError("scenario has a high below the open or close")
    if (df["low"] - 1e-12 > df[["open", "close"]].min(axis=1)).any():
        raise AssertionError("scenario has a low above the open or close")


def block_bootstrap(df: pd.DataFrame, seed: int, block: int = 20, n_bars: Optional[int] = None) -> pd.DataFrame:
    """Stationary-style block bootstrap of real history: keeps short-range structure,
    produces many plausible alternative paths from one real series."""
    rng = np.random.default_rng(seed)
    n = n_bars or len(df)
    lr = np.log(df["close"].to_numpy(dtype=float))
    rets = np.diff(lr)
    if len(rets) < block:
        raise ValueError("history shorter than block size")
    body = (df[["open", "high", "low"]].to_numpy(dtype=float) / df["close"].to_numpy(dtype=float)[:, None])[1:]
    out_ret, out_body = [], []
    while len(out_ret) < n:
        s = int(rng.integers(0, len(rets) - block + 1))
        out_ret.extend(rets[s:s + block])
        out_body.extend(body[s:s + block])
    out_ret = np.array(out_ret[:n])
    out_body = np.array(out_body[:n])
    close = float(df["close"].iloc[0]) * np.exp(np.cumsum(out_ret))
    o, hi, lo = (out_body * close[:, None]).T
    hi = np.maximum.reduce([hi, o, close])
    lo = np.minimum.reduce([lo, o, close])
    res = pd.DataFrame({"open": o, "high": hi, "low": lo, "close": close,
                        "volume": 1.0, "regime": "bootstrap", "event": "", "halted": False})
    res.attrs["seed"] = seed
    validate_ohlcv(res)
    return res


#: thresholds of ``label_history``: an event has the same size as an event of the generator
GAP_EVENT = 0.03            # open at least 3% above or below the last close
FLASH_EVENT = 0.08          # low at least 8% below the lower end of the body


def label_history(df: pd.DataFrame, window: int = 20, fast: int = 5) -> pd.DataFrame:
    """Label each bar of real daily history with a market regime and a market event.

    The labels let the market-condition checklist count real history. The regimes are
    relative to the volatility of the stock itself (sigma: the median 20-bar volatility
    of daily log returns). Each label uses only the bar and the bars before it:

    - crash / rally: the 5-bar return is at or below -2 x sigma x sqrt(5) / at or above +2 x sigma x sqrt(5)
    - high_vol: the 20-bar volatility is 1.5 x sigma or more
    - bull / bear: the 20-bar return is at or above +sigma x sqrt(20) / at or below -sigma x sqrt(20)
    - sideways: all other bars (also the first bars, before a window is full)

    Events: gap_up / gap_down when the open is 3% or more above / below the last close,
    flash_crash when the low is 8% or more below the lower end of the body. Daily bars
    cannot show a trading halt, so no bar gets the event halt.
    """
    o, h, lo, c = (df[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close"))
    n = len(c)
    lr = pd.Series(np.r_[np.nan, np.diff(np.log(c))])
    vol = lr.rolling(window, min_periods=window).std()
    sigma = float(np.nanmedian(vol.to_numpy())) if vol.notna().any() else float(np.nanstd(lr.to_numpy()))
    r_fast = lr.rolling(fast, min_periods=fast).sum().to_numpy()
    r_slow = lr.rolling(window, min_periods=window).sum().to_numpy()
    v = vol.to_numpy()
    regime = np.full(n, "sideways", dtype=object)
    if sigma > 0 and np.isfinite(sigma):
        with np.errstate(invalid="ignore"):
            regime[r_slow >= sigma * np.sqrt(window)] = "bull"
            regime[r_slow <= -sigma * np.sqrt(window)] = "bear"
            regime[v >= 1.5 * sigma] = "high_vol"
            regime[r_fast >= 2.0 * sigma * np.sqrt(fast)] = "rally"
            regime[r_fast <= -2.0 * sigma * np.sqrt(fast)] = "crash"
    event = np.full(n, "", dtype=object)
    prev = np.r_[np.nan, c[:-1]]
    with np.errstate(invalid="ignore", divide="ignore"):
        gap = o / prev - 1.0
        event[gap >= GAP_EVENT] = "gap_up"
        event[gap <= -GAP_EVENT] = "gap_down"
        event[lo <= np.minimum(o, c) * (1.0 - FLASH_EVENT)] = "flash_crash"
    out = df.copy()
    out["regime"], out["event"] = regime, event
    if "halted" not in out:
        out["halted"] = False
    out.attrs["sigma"] = sigma
    return out


class HistoryScenarios:
    """Stress scenarios from the daily history of one stock, for ``signoff(generator=...)``.

    Each scenario is a block bootstrap of the history: random blocks of real bars, with
    the regime and event labels of ``label_history``. The same seed gives the same path.
    A market mix steers a scenario, so the targeted rounds of a sign-off also work:
    ``regime_weights`` selects the blocks by their regimes, and ``event_rates`` adds
    overnight gaps, trading halts and flash crashes at these rates (the random phase adds
    no events: it uses only the events of the history).
    """

    def __init__(self, history: pd.DataFrame, block: int = 20, symbol: str = "", first_date: str = "",
                 last_date: str = ""):
        if block < 2:
            raise ValueError("block must be 2 bars or more")
        if len(history) < block + 2:
            raise ValueError(f"the history has {len(history)} bars; it must have more than block + 1 = {block + 1}")
        cols = ["open", "high", "low", "close"] + (["volume"] if "volume" in history else [])
        base = history[cols].astype(float).reset_index(drop=True)
        if "volume" not in base:
            base["volume"] = 1.0
        validate_ohlcv(base)
        self.block, self.symbol = int(block), symbol
        self.first_date, self.last_date = first_date, last_date
        self.path = ""                  # the CSV file, when the history came from from_csv()
        self.history = label_history(base)
        c = self.history["close"].to_numpy(dtype=float)
        self._lr = np.r_[0.0, np.diff(np.log(c))]
        self._body = self.history[["open", "high", "low"]].to_numpy(dtype=float) / c[:, None]
        self._regime = self.history["regime"].to_numpy(dtype=object)
        self._volume = self.history["volume"].to_numpy(dtype=float)
        self._starts = np.arange(1, len(c) - self.block + 1)

    @classmethod
    def from_csv(cls, path: str, block: int = 20, symbol: str = "") -> "HistoryScenarios":
        """Read daily prices (columns open, high, low, close[, volume][, date]) from a CSV file."""
        raw = pd.read_csv(path)
        raw.columns = [str(x).strip().lower() for x in raw.columns]
        first = last = ""
        if "date" in raw:
            raw["date"] = pd.to_datetime(raw["date"])
            raw = raw.sort_values("date").reset_index(drop=True)
            first, last = str(raw["date"].iloc[0].date()), str(raw["date"].iloc[-1].date())
        missing = {"open", "high", "low", "close"} - set(raw.columns)
        if missing:
            raise ValueError(f"CSV is missing columns: {sorted(missing)}")
        raw = raw.dropna(subset=["open", "high", "low", "close"])
        import os
        sym = symbol or os.path.splitext(os.path.basename(path))[0].upper()
        hs = cls(raw, block=block, symbol=sym, first_date=first, last_date=last)
        hs.path = path
        return hs

    def replay_args(self) -> str:
        """The options that replay a scenario of this history with ``stratsignoff replay``."""
        return f"--prices {self.path} --block {self.block}" if self.path else ""

    def regime_counts(self) -> Dict[str, int]:
        """Bars of each regime in the history."""
        return {r: int((self._regime == r).sum()) for r in REGIMES}

    def describe(self) -> str:
        span = f", {self.first_date} to {self.last_date}" if self.first_date else ""
        who = f"{self.symbol} " if self.symbol else ""
        return (f"block bootstrap of the {who}daily history ({len(self.history)} bars{span}), "
                f"{self.block}-bar blocks; targeted runs add gaps, halts and flash crashes")

    def generate(self, seed: int, n_bars: int = 500, regime_weights: Optional[Dict[str, float]] = None,
                 event_rates: Optional[Dict[str, float]] = None) -> pd.DataFrame:
        rng = np.random.default_rng(seed)
        p = None
        if regime_weights is not None:
            w = np.array([float(regime_weights.get(r, 0.0)) for r in self._regime])
            cs = np.r_[0.0, np.cumsum(w)]
            bw = (cs[self._starts + self.block] - cs[self._starts]) / self.block
            if bw.sum() > 0:
                p = bw / bw.sum()
        idx: list = []
        while len(idx) < n_bars:
            s = int(self._starts[rng.choice(len(self._starts), p=p)])
            idx.extend(range(s, s + self.block))
        idx = np.array(idx[:n_bars])
        close = float(self.history["close"].iloc[0]) * np.exp(np.cumsum(self._lr[idx]))
        body = self._body[idx] * close[:, None]
        o, hi, lo = body[:, 0], body[:, 1], body[:, 2]
        hi = np.maximum.reduce([hi, o, close])
        lo = np.minimum.reduce([lo, o, close])
        regime, volume = self._regime[idx], self._volume[idx]

        rates = {e: float((event_rates or {}).get(e, 0.0)) for e in EVENTS} if event_rates is not None else None
        rows = []
        shift, prev_close = 0.0, None
        for t in range(n_bars):
            ev = ""
            if rates is not None and t > 0:
                for e in EVENTS:
                    if rng.random() < rates[e]:
                        ev = e
                        break
            if ev == "halt":
                for _ in range(int(rng.integers(2, 6))):
                    rows.append((prev_close, prev_close, prev_close, prev_close, 0.0, regime[t], "halt", True))
                shift += float(rng.normal(0, 0.04))          # the reopening price after the halt
                ev = ""
            elif ev == "gap_up":
                shift += float(rng.uniform(0.03, 0.08))
            elif ev == "gap_down":
                shift -= float(rng.uniform(0.03, 0.08))
            f = float(np.exp(shift))
            bo, bh, bl, bc = o[t] * f, hi[t] * f, lo[t] * f, close[t] * f
            if ev == "flash_crash":
                bl = min(bo, bc) * (1.0 - float(rng.uniform(0.08, 0.15)))
            rows.append((bo, max(bh, bo, bc), min(bl, bo, bc), bc, float(volume[t]), regime[t], ev, False))
            prev_close = bc
        rows = rows[:n_bars]
        df = pd.DataFrame(rows, columns=["open", "high", "low", "close", "volume", "regime", "event", "halted"])
        # the events of the history (and the reopening gaps) come from the prices of the path
        o2, c2, l2 = (df[k].to_numpy(dtype=float) for k in ("open", "close", "low"))
        prev = np.r_[np.nan, c2[:-1]]
        free = (df["event"] == "").to_numpy() & ~df["halted"].to_numpy(dtype=bool)
        with np.errstate(invalid="ignore", divide="ignore"):
            gap = o2 / prev - 1.0
            df.loc[free & (gap >= GAP_EVENT), "event"] = "gap_up"
            df.loc[free & (gap <= -GAP_EVENT), "event"] = "gap_down"
            df.loc[free & (l2 <= np.minimum(o2, c2) * (1.0 - FLASH_EVENT)), "event"] = "flash_crash"
        df.attrs.update(seed=seed, symbol=self.symbol, source="history")
        validate_ohlcv(df)
        return df


def load_ohlcv_csv(path: str) -> pd.DataFrame:
    """Load real history (columns: open, high, low, close[, volume]); any case."""
    df = pd.read_csv(path)
    df.columns = [c.strip().lower() for c in df.columns]
    missing = {"open", "high", "low", "close"} - set(df.columns)
    if missing:
        raise ValueError(f"CSV is missing columns: {sorted(missing)}")
    if "volume" not in df:
        df["volume"] = 1.0
    df = df[["open", "high", "low", "close", "volume"]].astype(float).reset_index(drop=True)
    df["regime"], df["event"], df["halted"] = "history", "", False
    validate_ohlcv(df)
    return df
