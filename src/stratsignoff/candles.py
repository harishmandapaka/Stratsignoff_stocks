"""Find candlestick and price-action patterns in daily prices, and measure how they worked.

``scan_candles`` finds every pattern of the pattern book (see ``candle_book.py``) and reports the signals of
the last bars with their prior trend, a confirmation flag and the support or resistance level that each
signal touches. ``pattern_stats`` measures, on the same prices, how often each pattern came before a move in
its direction, against the base rate of all bars. ``pattern_signals`` gives one True/False column for each
pattern, for your own research.

A match at bar t uses only the bars up to t. The prior trend comes from the bar before the first candle.
The confirmation flag and the statistics look at later bars, and the reports say so.
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field
from typing import Callable, Dict, Iterable, List, Optional, Set, Tuple

import numpy as np
import pandas as pd

from .candle_book import PatternBook, pattern_book
from .covered_call import PriceLevel, _to_date, atr, find_levels, load_prices

_TREND = {1: "up", -1: "down", 0: "flat"}


@dataclass(frozen=True)
class CandleRules:
    """Thresholds of the pattern rules. All sizes are relative, so the rules fit any price."""

    avg_bars: int = 10        # bars in the average body and the average range (the bars before the candle)
    long_body: float = 1.2    # a long body is at least this times the average body
    short_body: float = 0.6   # a short body is at most this times the average body
    doji_body: float = 0.1    # a doji body is at most this share of the range
    no_shadow: float = 0.05   # a shadow counts as none when it is at most this share of the range
    min_range: float = 0.5    # hammer family: the range is at least this times the average range
    equal: float = 0.05       # two prices are the same when they differ by at most this times the average range
    trend_bars: int = 10      # moving average for the prior trend
    trend_lag: int = 5        # the close this many bars before, for the prior trend


# ---------------------------------------------------------------------------- price arrays
def _shift(x: np.ndarray, k: int) -> np.ndarray:
    if k == 0:
        return x
    out = np.full(len(x), np.nan)
    if k < len(x):
        out[k:] = x[:-k]
    return out


class _View:
    """The candle k bars before each bar (k = 0 is the bar itself), as arrays."""

    def __init__(self, b: "_Bars", k: int):
        r = b.rules
        self.o, self.h, self.lo, self.c = (_shift(x, k) for x in (b.o, b.h, b.lo, b.c))
        self.ab, self.ar = _shift(b.avg_body, k), _shift(b.avg_range, k)
        with np.errstate(invalid="ignore"):
            self.body = np.abs(self.c - self.o)
            self.rng = self.h - self.lo
            self.top = np.maximum(self.o, self.c)
            self.bot = np.minimum(self.o, self.c)
            self.up = self.h - self.top
            self.dn = self.bot - self.lo
            self.mid = (self.o + self.c) / 2.0
            self.green = self.c > self.o
            self.red = self.c < self.o
            self.long = self.body >= r.long_body * self.ab
            self.short = self.body <= r.short_body * self.ab
            self.doji = (self.rng > 0) & (self.body <= r.doji_body * self.rng)
            self.no_up = self.up <= r.no_shadow * self.rng
            self.no_dn = self.dn <= r.no_shadow * self.rng
            self.has_up = self.up > r.no_shadow * self.rng
            self.has_dn = self.dn > r.no_shadow * self.rng


class _Bars:
    """OHLC arrays, averages of the bars before each bar, and the trend at each bar."""

    def __init__(self, df: pd.DataFrame, rules: CandleRules):
        self.rules = rules
        self.o, self.h, self.lo, self.c = (df[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close"))
        self.n = len(self.c)
        body, rng = np.abs(self.c - self.o), self.h - self.lo
        n_avg = rules.avg_bars
        self.avg_body = pd.Series(body).rolling(n_avg, min_periods=n_avg).mean().shift(1).to_numpy()
        self.avg_range = pd.Series(rng).rolling(n_avg, min_periods=n_avg).mean().shift(1).to_numpy()
        sma = pd.Series(self.c).rolling(rules.trend_bars, min_periods=rules.trend_bars).mean().to_numpy()
        lag = _shift(self.c, rules.trend_lag)
        with np.errstate(invalid="ignore"):
            up = (self.c > sma) & (self.c > lag)
            down = (self.c < sma) & (self.c < lag)
        self.trend = np.where(up, 1, np.where(down, -1, 0))
        self._views: Dict[int, _View] = {}
        with np.errstate(invalid="ignore"):
            self.eq = rules.equal * self.v(0).ar   # "same price" margin at each bar

    def v(self, k: int) -> _View:
        if k not in self._views:
            self._views[k] = _View(self, k)
        return self._views[k]


# ---------------------------------------------------------------------------- shared shapes
def _spin(x: _View, r: CandleRules) -> np.ndarray:
    return (x.body > r.doji_body * x.rng) & (x.body <= 0.33 * x.rng) & (x.up > x.body) & (x.dn > x.body)


def _long_legged(x: _View) -> np.ndarray:
    return x.doji & (x.up >= 0.3 * x.rng) & (x.dn >= 0.3 * x.rng) & (x.rng >= x.ar)


def _hammer_shape(x: _View, r: CandleRules) -> np.ndarray:
    return (x.dn >= 2.0 * x.body) & (x.dn >= 0.6 * x.rng) & (x.up <= 0.1 * x.rng) & (x.rng >= r.min_range * x.ar)


def _inverted_shape(x: _View, r: CandleRules) -> np.ndarray:
    return (x.up >= 2.0 * x.body) & (x.up >= 0.6 * x.rng) & (x.dn <= 0.1 * x.rng) & (x.rng >= r.min_range * x.ar)


def _engulf_up(p: _View, x: _View) -> np.ndarray:
    return p.red & x.green & (x.o <= p.c) & (x.c >= p.o) & (x.body > p.body)


def _engulf_down(p: _View, x: _View) -> np.ndarray:
    return p.green & x.red & (x.o >= p.c) & (x.c <= p.o) & (x.body > p.body)


def _harami_up(p: _View, x: _View) -> np.ndarray:
    return p.red & p.long & (x.top <= p.o) & (x.bot >= p.c) & (x.body <= 0.6 * p.body)


def _harami_down(p: _View, x: _View) -> np.ndarray:
    return p.green & p.long & (x.top <= p.c) & (x.bot >= p.o) & (x.body <= 0.6 * p.body)


def _morning(a: _View, p: _View, x: _View) -> np.ndarray:
    return a.red & a.long & p.short & (p.top <= a.c) & x.green & (x.c > a.mid)


def _evening(a: _View, p: _View, x: _View) -> np.ndarray:
    return a.green & a.long & p.short & (p.bot >= a.c) & x.red & (x.c < a.mid)


def _soldiers(a: _View, p: _View, x: _View) -> np.ndarray:
    return (a.green & p.green & x.green & a.long & (p.body >= 0.6 * a.body) & (x.body >= 0.6 * p.body)
            & (p.o >= a.o) & (p.o <= a.c) & (x.o >= p.o) & (x.o <= p.c) & (p.c > a.c) & (x.c > p.c)
            & (a.up <= 0.25 * a.body) & (p.up <= 0.25 * p.body) & (x.up <= 0.25 * x.body))


def _crows(a: _View, p: _View, x: _View) -> np.ndarray:
    return (a.red & p.red & x.red & a.long & (p.body >= 0.6 * a.body) & (x.body >= 0.6 * p.body)
            & (p.o <= a.o) & (p.o >= a.c) & (x.o <= p.o) & (x.o >= p.c) & (p.c < a.c) & (x.c < p.c)
            & (a.dn <= 0.25 * a.body) & (p.dn <= 0.25 * p.body) & (x.dn <= 0.25 * x.body))


def _three_methods(e1: _View, small: Tuple[_View, _View, _View], e5: _View, up: bool) -> np.ndarray:
    inside = [(e.body <= 0.5 * e1.body) & (e.h <= e1.h) & (e.lo >= e1.lo) for e in small]
    counter = sum((e.red if up else e.green).astype(int) for e in small)
    if up:
        ends = e1.green & e5.green & e5.long & (e5.c > e1.c)
    else:
        ends = e1.red & e5.red & e5.long & (e5.c < e1.c)
    return ends & e1.long & inside[0] & inside[1] & inside[2] & (counter >= 2)


# ---------------------------------------------------------------------------- rules
# Each rule gives the shape only. The scanner adds the prior trend from the pattern book.
Rule = Callable[[_Bars], object]


def _c1(fn) -> Rule:
    return lambda b: fn(b.v(0), b)


def _c2(fn) -> Rule:
    return lambda b: fn(b.v(1), b.v(0), b)


def _c3(fn) -> Rule:
    return lambda b: fn(b.v(2), b.v(1), b.v(0), b)


def _c4(fn) -> Rule:
    return lambda b: fn(b.v(3), b.v(2), b.v(1), b.v(0), b)


def _c5(fn) -> Rule:
    return lambda b: fn(b.v(4), b.v(3), b.v(2), b.v(1), b.v(0), b)


def _island(b: _Bars, up: bool) -> Tuple[np.ndarray, np.ndarray]:
    """Island reversals: candle 1, an island of 1 to 5 candles behind a gap, then a gap the other way."""
    n, h, lo = b.n, b.h, b.lo
    hit, span = np.zeros(n, dtype=bool), np.zeros(n, dtype=int)
    for t in range(2, n):
        for k in range(1, 6):
            s = t - k                       # first island candle; candle 1 is s - 1
            if s - 1 < 0:
                break
            if up and lo[t] > h[s:t].max() and h[s:t].max() < lo[s - 1]:
                hit[t], span[t] = True, k + 2
                break
            if not up and h[t] < lo[s:t].min() and lo[s:t].min() > h[s - 1]:
                hit[t], span[t] = True, k + 2
                break
    return hit, span


def _hikkake(b: _Bars, up: bool) -> Tuple[np.ndarray, np.ndarray]:
    """Inside bar, false break, then a close past the other side of the inside bar within 3 bars."""
    n, x = b.n, b.v(0)
    hit, span = np.zeros(n, dtype=bool), np.zeros(n, dtype=int)
    with np.errstate(invalid="ignore"):
        for k in (3, 2, 1):  # the shortest wait wins, so it is written last
            f, i, m = b.v(k), b.v(k + 1), b.v(k + 2)
            inside = (i.h < m.h) & (i.lo > m.lo)
            if up:
                ok = inside & (f.h < i.h) & (f.lo < i.lo) & (x.c > i.h)
                for j in range(1, k):
                    ok &= b.v(j).c <= i.h
            else:
                ok = inside & (f.h > i.h) & (f.lo > i.lo) & (x.c < i.lo)
                for j in range(1, k):
                    ok &= b.v(j).c >= i.lo
            hit |= ok
            span[ok] = k + 3
    return hit, span


def _j_hook(b: _Bars, up: bool, window: int = 20, leg_bars: int = 10, keep: float = 0.382) -> Tuple[np.ndarray, np.ndarray]:
    """A pullback (or bounce) that keeps most of the move, then a first close past the swing point."""
    n, h, lo, c, ar = b.n, b.h, b.lo, b.c, b.avg_range
    hit, span = np.zeros(n, dtype=bool), np.zeros(n, dtype=int)
    for t in range(3, n):
        if not ar[t] > 0:
            continue
        if up:
            win = h[max(0, t - window):t]
            p = t - 1 - int(np.argmax(win[::-1]))          # the latest swing high
            swing = h[p]
            if not (c[t] > swing >= c[t - 1]) or t - p < 3:
                continue
            pull = swing - lo[p + 1:t].min()
            leg = swing - lo[max(0, p - leg_bars):p + 1].min()
        else:
            win = lo[max(0, t - window):t]
            p = t - 1 - int(np.argmin(win[::-1]))          # the latest swing low
            swing = lo[p]
            if not (c[t] < swing <= c[t - 1]) or t - p < 3:
                continue
            pull = h[p + 1:t].max() - swing
            leg = h[max(0, p - leg_bars):p + 1].max() - swing
        if pull >= ar[t] and leg > 0 and pull <= (1.0 - keep) * leg:
            hit[t], span[t] = True, t - p + 1
    return hit, span


_RULES: Dict[str, Rule] = {
    # basic candles
    "long_green_candle": _c1(lambda x, b: x.green & x.long & (x.body >= 0.6 * x.rng)),
    "long_red_candle": _c1(lambda x, b: x.red & x.long & (x.body >= 0.6 * x.rng)),
    "short_green_candle": _c1(lambda x, b: x.green & x.short & (x.body >= 0.5 * x.rng)),
    "short_red_candle": _c1(lambda x, b: x.red & x.short & (x.body >= 0.5 * x.rng)),
    # marubozu and belt hold
    "green_marubozu": _c1(lambda x, b: x.green & x.long & x.no_up & x.no_dn),
    "red_marubozu": _c1(lambda x, b: x.red & x.long & x.no_up & x.no_dn),
    "bullish_closing_marubozu": _c1(lambda x, b: x.green & x.long & x.no_up & x.has_dn),
    "bearish_closing_marubozu": _c1(lambda x, b: x.red & x.long & x.no_dn & x.has_up),
    "bullish_opening_marubozu": _c1(lambda x, b: x.green & x.long & x.no_dn & x.has_up),
    "bearish_opening_marubozu": _c1(lambda x, b: x.red & x.long & x.no_up & x.has_dn),
    "bullish_belt_hold": _c1(lambda x, b: x.green & x.long & x.no_dn),
    "bearish_belt_hold": _c1(lambda x, b: x.red & x.long & x.no_up),
    # spinning tops
    "spinning_top": _c1(lambda x, b: _spin(x, b.rules)),
    "bullish_spinning_top": _c1(lambda x, b: _spin(x, b.rules) & x.green),
    "bearish_spinning_top": _c1(lambda x, b: _spin(x, b.rules) & x.red),
    "high_wave": _c1(lambda x, b: _spin(x, b.rules) & (x.up >= 3 * x.body) & (x.dn >= 3 * x.body) & (x.rng >= x.ar)),
    # doji
    "doji": _c1(lambda x, b: x.doji),
    "long_legged_doji": _c1(lambda x, b: _long_legged(x)),
    "rickshaw_man": _c1(lambda x, b: _long_legged(x) & (np.abs(x.mid - (x.h + x.lo) / 2.0) <= 0.1 * x.rng)),
    "cross_doji": _c1(lambda x, b: x.doji & x.has_up & (x.up < 0.25 * x.rng)),
    "inverted_cross_doji": _c1(lambda x, b: x.doji & x.has_dn & (x.dn < 0.25 * x.rng)),
    "dragonfly_doji": _c1(lambda x, b: x.doji & x.no_up),
    "gravestone_doji": _c1(lambda x, b: x.doji & x.no_dn),
    "northern_doji": _c1(lambda x, b: x.doji),
    "southern_doji": _c1(lambda x, b: x.doji),
    # hammer and shooting star (same shapes: the prior trend sets the name)
    "hammer": _c1(lambda x, b: _hammer_shape(x, b.rules)),
    "hanging_man": _c1(lambda x, b: _hammer_shape(x, b.rules)),
    "inverted_hammer": _c1(lambda x, b: _inverted_shape(x, b.rules)),
    "shooting_star": _c1(lambda x, b: _inverted_shape(x, b.rules)),
    "takuri_line": _c1(lambda x, b: _hammer_shape(x, b.rules) & (x.dn >= 3 * x.body) & x.no_up),
    # engulfing
    "bullish_engulfing": _c2(lambda p, x, b: _engulf_up(p, x)),
    "bearish_engulfing": _c2(lambda p, x, b: _engulf_down(p, x)),
    "last_engulfing_bottom": _c2(lambda p, x, b: _engulf_down(p, x)),
    "last_engulfing_top": _c2(lambda p, x, b: _engulf_up(p, x)),
    "three_outside_up": _c3(lambda a, p, x, b: _engulf_up(a, p) & x.green & (x.c > p.c)),
    "three_outside_down": _c3(lambda a, p, x, b: _engulf_down(a, p) & x.red & (x.c < p.c)),
    # harami
    "bullish_harami": _c2(lambda p, x, b: _harami_up(p, x)),
    "bearish_harami": _c2(lambda p, x, b: _harami_down(p, x)),
    "bullish_harami_cross": _c2(lambda p, x, b: _harami_up(p, x) & x.doji),
    "bearish_harami_cross": _c2(lambda p, x, b: _harami_down(p, x) & x.doji),
    "homing_pigeon": _c2(lambda p, x, b: _harami_up(p, x) & x.red),
    "three_inside_up": _c3(lambda a, p, x, b: _harami_up(a, p) & x.green & (x.c > a.o)),
    "three_inside_down": _c3(lambda a, p, x, b: _harami_down(a, p) & x.red & (x.c < a.o)),
    # piercing and neck lines
    "piercing_pattern": _c2(lambda p, x, b: p.red & p.long & x.green & (x.o < p.c) & (x.c > p.mid) & (x.c < p.o)),
    "dark_cloud_cover": _c2(lambda p, x, b: p.green & p.long & x.red & (x.o > p.c) & (x.c < p.mid) & (x.c > p.o)),
    "above_the_stomach": _c2(lambda p, x, b: p.red & x.green & (x.o >= p.mid) & (x.c >= p.mid)),
    "below_the_stomach": _c2(lambda p, x, b: p.green & x.red & (x.o <= p.mid) & (x.c <= p.mid)),
    "on_neck": _c2(lambda p, x, b: p.red & p.long & x.green & ~x.long & (x.o < p.lo) & (np.abs(x.c - p.lo) <= b.eq)),
    "in_neck": _c2(lambda p, x, b: p.red & p.long & x.green & ~x.long & (x.o < p.lo) & (x.c >= p.c - b.eq)
                   & (x.c <= p.c + 0.15 * p.body)),
    "thrusting": _c2(lambda p, x, b: p.red & p.long & x.green & (x.o < p.lo) & (x.c > p.c + 0.15 * p.body) & (x.c < p.mid)),
    # kickers and line pairs
    "bullish_kicker": _c2(lambda p, x, b: p.red & p.long & x.green & x.long & (x.o > p.o + b.eq)),
    "bearish_kicker": _c2(lambda p, x, b: p.green & p.long & x.red & x.long & (x.o < p.o - b.eq)),
    "bullish_meeting_line": _c2(lambda p, x, b: p.red & p.long & x.green & x.long & (x.o < p.c)
                                & (np.abs(x.c - p.c) <= b.eq)),
    "bearish_meeting_line": _c2(lambda p, x, b: p.green & p.long & x.red & x.long & (x.o > p.c)
                                & (np.abs(x.c - p.c) <= b.eq)),
    "bullish_separating_lines": _c2(lambda p, x, b: p.red & x.green & x.long & (np.abs(x.o - p.o) <= b.eq)),
    "bearish_separating_lines": _c2(lambda p, x, b: p.green & x.red & x.long & (np.abs(x.o - p.o) <= b.eq)),
    # tweezers and matching prices
    "tweezer_bottom": _c2(lambda p, x, b: p.red & x.green & (np.abs(x.lo - p.lo) <= b.eq)),
    "tweezer_top": _c2(lambda p, x, b: p.green & x.red & (np.abs(x.h - p.h) <= b.eq)),
    "matching_low": _c2(lambda p, x, b: p.red & p.long & x.red & (np.abs(x.c - p.c) <= b.eq)),
    "matching_high": _c2(lambda p, x, b: p.green & p.long & x.green & (np.abs(x.c - p.c) <= b.eq)),
    "bullish_stick_sandwich": _c3(lambda a, p, x, b: a.red & p.green & (p.lo > a.c) & x.red & (np.abs(x.c - a.c) <= b.eq)),
    "bearish_stick_sandwich": _c3(lambda a, p, x, b: a.green & p.red & (p.h < a.c) & x.green & (np.abs(x.c - a.c) <= b.eq)),
    # stars
    "morning_star": _c3(lambda a, p, x, b: _morning(a, p, x)),
    "evening_star": _c3(lambda a, p, x, b: _evening(a, p, x)),
    "morning_doji_star": _c3(lambda a, p, x, b: _morning(a, p, x) & p.doji),
    "evening_doji_star": _c3(lambda a, p, x, b: _evening(a, p, x) & p.doji),
    "bullish_doji_star": _c2(lambda p, x, b: p.red & p.long & x.doji & (x.top < p.c)),
    "bearish_doji_star": _c2(lambda p, x, b: p.green & p.long & x.doji & (x.bot > p.c)),
    "bullish_abandoned_baby": _c3(lambda a, p, x, b: _morning(a, p, x) & p.doji & (p.h < a.lo) & (x.lo > p.h)),
    "bearish_abandoned_baby": _c3(lambda a, p, x, b: _evening(a, p, x) & p.doji & (p.lo > a.h) & (x.h < p.lo)),
    "bullish_tri_star": _c3(lambda a, p, x, b: a.doji & p.doji & x.doji & (p.top < a.bot) & (p.top < x.bot)),
    "bearish_tri_star": _c3(lambda a, p, x, b: a.doji & p.doji & x.doji & (p.bot > a.top) & (p.bot > x.top)),
    # three-candle runs
    "three_white_soldiers": _c3(lambda a, p, x, b: _soldiers(a, p, x)),
    "three_black_crows": _c3(lambda a, p, x, b: _crows(a, p, x)),
    "identical_three_crows": _c3(lambda a, p, x, b: _crows(a, p, x) & (np.abs(p.o - a.c) <= b.eq)
                                 & (np.abs(x.o - p.c) <= b.eq)),
    "advance_block": _c3(lambda a, p, x, b: a.green & p.green & x.green & a.long & (p.body < a.body) & (x.body < p.body)
                         & (p.o > a.o) & (p.o <= a.c) & (x.o > p.o) & (x.o <= p.c) & (p.c > a.c) & (x.c > p.c)
                         & (x.up > a.up) & (x.up >= 0.5 * x.body)),
    "deliberation": _c3(lambda a, p, x, b: a.green & p.green & x.green & a.long & p.long & (p.o > a.o) & (p.o <= a.c)
                        & (p.c > a.c) & (x.body <= 0.5 * p.body) & (x.o >= p.c - 0.1 * p.body)),
    "three_line_strike_up": _c4(lambda d, a, p, x, b: d.red & a.red & p.red & (a.c < d.c) & (p.c < a.c) & x.green & x.long
                                & (x.o <= p.c) & (x.c > d.o)),
    "three_line_strike_down": _c4(lambda d, a, p, x, b: d.green & a.green & p.green & (a.c > d.c) & (p.c > a.c) & x.red
                                  & x.long & (x.o >= p.c) & (x.c < d.o)),
    "three_stars_in_the_south": _c3(lambda a, p, x, b: a.red & a.long & (a.dn >= 0.3 * a.rng) & p.red & (p.body < a.body)
                                    & (p.o > a.c) & (p.o <= a.h) & (p.lo > a.lo) & p.has_dn & x.red & x.short & x.no_up
                                    & x.no_dn & (x.h <= p.h) & (x.lo >= p.lo)),
    "unique_three_river": _c3(lambda a, p, x, b: a.red & a.long & p.red & (p.top <= a.o) & (p.bot >= a.c) & (p.lo < a.lo)
                              & x.green & x.short & (x.o > p.lo) & (x.c < p.c)),
    "two_crows": _c3(lambda a, p, x, b: a.green & a.long & p.red & (p.bot > a.c) & x.red & (x.o < p.o) & (x.o > p.c)
                     & (x.c < a.c) & (x.c > a.o)),
    "upside_gap_two_crows": _c3(lambda a, p, x, b: a.green & a.long & p.red & (p.bot > a.c) & x.red & (x.o > p.o)
                                & (x.c < p.c) & (x.c > a.c)),
    # three methods and holds
    "rising_three_methods": _c5(lambda e1, e2, e3, e4, e5, b: _three_methods(e1, (e2, e3, e4), e5, up=True)),
    "falling_three_methods": _c5(lambda e1, e2, e3, e4, e5, b: _three_methods(e1, (e2, e3, e4), e5, up=False)),
    "mat_hold": _c5(lambda e1, e2, e3, e4, e5, b: e1.green & e1.long & (e2.body <= 0.5 * e1.body) & (e2.bot > e1.c)
                    & (e3.body <= 0.5 * e1.body) & (e4.body <= 0.5 * e1.body) & (e3.c < e2.c) & (e4.c < e3.c)
                    & (np.minimum(np.minimum(e2.bot, e3.bot), e4.bot) >= e1.c - 0.3 * e1.body)
                    & e5.green & (e5.o > e4.c) & (e5.c > np.maximum(np.maximum(e2.h, e3.h), e4.h))),
    # windows and gaps
    "rising_window": _c2(lambda p, x, b: x.lo > p.h),
    "falling_window": _c2(lambda p, x, b: x.h < p.lo),
    "upside_tasuki_gap": _c3(lambda a, p, x, b: a.green & p.green & (p.bot > a.top) & x.red & (x.o < p.c) & (x.o > p.o)
                             & (x.c < p.o) & (x.c > a.top)),
    "downside_tasuki_gap": _c3(lambda a, p, x, b: a.red & p.red & (p.top < a.bot) & x.green & (x.o > p.c) & (x.o < p.o)
                               & (x.c > p.o) & (x.c < a.bot)),
    "upside_gap_three_methods": _c3(lambda a, p, x, b: a.green & a.long & p.green & p.long & (p.bot > a.top) & x.red
                                    & (x.o < p.c) & (x.o > p.o) & (x.c < a.c) & (x.c > a.o)),
    "downside_gap_three_methods": _c3(lambda a, p, x, b: a.red & a.long & p.red & p.long & (p.top < a.bot) & x.green
                                      & (x.o > p.c) & (x.o < p.o) & (x.c > a.c) & (x.c < a.o)),
    "bullish_side_by_side_white_lines": _c3(lambda a, p, x, b: a.green & p.green & x.green & (p.bot > a.top)
                                            & (np.abs(x.o - p.o) <= b.eq) & (np.abs(x.body - p.body) <= 0.3 * p.body)
                                            & (x.bot > a.top)),
    "bearish_side_by_side_white_lines": _c3(lambda a, p, x, b: a.red & p.green & x.green & (p.top < a.bot)
                                            & (np.abs(x.o - p.o) <= b.eq) & (np.abs(x.body - p.body) <= 0.3 * p.body)
                                            & (x.top < a.bot)),
    "bullish_island_reversal": lambda b: _island(b, up=True),
    "bearish_island_reversal": lambda b: _island(b, up=False),
    # long reversals
    "bullish_breakaway": _c5(lambda e1, e2, e3, e4, e5, b: e1.red & e1.long & e2.red & (e2.o < e1.c) & (e3.h < e2.h)
                             & (e3.lo < e2.lo) & e4.red & (e4.h < e3.h) & (e4.lo < e3.lo) & e5.green & (e5.c > e2.o)
                             & (e5.c < e1.c)),
    "bearish_breakaway": _c5(lambda e1, e2, e3, e4, e5, b: e1.green & e1.long & e2.green & (e2.o > e1.c) & (e3.h > e2.h)
                             & (e3.lo > e2.lo) & e4.green & (e4.h > e3.h) & (e4.lo > e3.lo) & e5.red & (e5.c < e2.o)
                             & (e5.c > e1.c)),
    "ladder_bottom": _c5(lambda e1, e2, e3, e4, e5, b: e1.red & e2.red & e3.red & (e2.o < e1.o) & (e3.o < e2.o)
                         & (e2.c < e1.c) & (e3.c < e2.c) & e4.red & (e4.up >= 0.25 * e4.rng) & e5.green & (e5.o > e4.o)
                         & (e5.c > e4.h)),
    "concealing_baby_swallow": _c4(lambda d, a, p, x, b: d.red & d.no_up & d.no_dn & a.red & a.no_up & a.no_dn & p.red
                                   & (p.o < a.c) & (p.h > a.c) & x.red & (x.o > p.h) & (x.c < p.lo)),
    # price-action setups
    "inside_bar": _c2(lambda p, x, b: (x.h < p.h) & (x.lo > p.lo)),
    "outside_bar": _c2(lambda p, x, b: (x.h > p.h) & (x.lo < p.lo)),
    "bullish_key_reversal": _c2(lambda p, x, b: (x.lo < p.lo) & (x.c > p.h)),
    "bearish_key_reversal": _c2(lambda p, x, b: (x.h > p.h) & (x.c < p.lo)),
    "bullish_hikkake": lambda b: _hikkake(b, up=True),
    "bearish_hikkake": lambda b: _hikkake(b, up=False),
    "bullish_j_hook": lambda b: _j_hook(b, up=True),
    "bearish_j_hook": lambda b: _j_hook(b, up=False),
}


def rule_ids() -> List[str]:
    """Ids of the patterns that have a detection rule."""
    return list(_RULES)


def _detect(b: _Bars, book: PatternBook, ids: Iterable[str]) -> Dict[str, Tuple[np.ndarray, np.ndarray]]:
    """For each pattern: (match at bar t, number of candles of the match), with the prior trend applied."""
    out = {}
    with np.errstate(invalid="ignore"):
        for pid in ids:
            p = book.patterns[pid]
            res = _RULES[pid](b)
            if isinstance(res, tuple):
                hit, span = res
            else:
                hit, span = res, np.full(b.n, p.candles, dtype=int)
            hit = np.asarray(hit, dtype=bool) & (np.arange(b.n) - span >= -1)
            if p.prior_trend != "any":
                before = np.arange(b.n) - span            # the bar before the first candle
                want = 1 if p.prior_trend == "up" else -1
                hit &= (before >= 0) & (b.trend[np.clip(before, 0, None)] == want)
            out[pid] = (hit, span)
    return out


def _most_specific(ids: Set[str], book: PatternBook) -> Set[str]:
    """Drop a match when a stricter form (variant_of) or a larger pattern (contains) ends on the same bar."""
    drop: Set[str] = set()
    for a in ids:
        drop |= book.ancestors(a) & ids
        for part in book.contained(a):
            drop |= {q for q in ids if q != a and part in book.kinds_of(q)}
    return ids - drop


def _prepare(prices, as_of) -> pd.DataFrame:
    df = load_prices(prices)
    as_of_d = _to_date(as_of)
    if as_of_d is not None and "date" in df:
        df = df[df["date"].dt.date <= as_of_d].reset_index(drop=True)
    if df.empty:
        raise ValueError("no prices on or before the analysis date")
    return df


def prices_until(prices, as_of=None) -> pd.DataFrame:
    """Daily prices from a CSV path, a DataFrame or a list of bars, without the rows after ``as_of``."""
    return _prepare(prices, as_of)


def _ids(book: PatternBook, patterns) -> List[str]:
    return [book.find(x).id for x in patterns] if patterns else [pid for pid in book.patterns if pid in _RULES]


def pattern_signals(prices, *, patterns=None, rules: Optional[CandleRules] = None, book: Optional[PatternBook] = None,
                    as_of=None) -> pd.DataFrame:
    """One True/False column for each pattern: True on the last bar of each match (all matches, no filter)."""
    book = book or pattern_book()
    df = _prepare(prices, as_of)
    found = _detect(_Bars(df, rules or CandleRules()), book, _ids(book, patterns))
    out = pd.DataFrame({pid: hit for pid, (hit, _span) in found.items()})
    if "date" in df:
        out.index = pd.DatetimeIndex(df["date"], name="date")
    return out


# ---------------------------------------------------------------------------- scan
@dataclass
class PatternMatch:
    """One pattern found in the prices."""

    pattern: str
    name: str
    signal: str
    direction: str
    kind: str
    role: str
    family: str
    candles: int
    start: int                     # bar index of the first candle
    end: int                       # bar index of the last candle
    start_date: str
    date: str                      # date of the last candle ("" without dates)
    close: float
    high: float                    # highest high of the pattern
    low: float                     # lowest low of the pattern
    prior_trend: str               # trend at the bar before the first candle: up, down or flat
    contested: bool = False
    confirmed: Optional[bool] = None   # next close in the signal direction; None for the last bar or a neutral pattern
    level: Optional[str] = None        # "support" or "resistance" when the pattern touches a strong level
    level_price: Optional[float] = None

    @property
    def at_level(self) -> str:
        return f"{self.level} {self.level_price:.2f}" if self.level and self.level_price is not None else ""

    def label(self) -> str:
        return self.date or f"bar {self.end}"

    def to_dict(self) -> dict:
        d = asdict(self)
        for k in ("close", "high", "low", "level_price"):
            if d[k] is not None:
                d[k] = round(float(d[k]), 4)
        return d


def _make_match(b: _Bars, p, t: int, span: int, dates: Optional[List[str]], last: int) -> PatternMatch:
    """The match of pattern ``p`` that ends on bar t. The confirmation uses bar t + 1 only if t + 1 <= ``last``."""
    s = t - span + 1
    conf = None
    if p.direction != "neutral" and t + 1 <= last:
        conf = bool(b.c[t + 1] > b.c[t]) if p.direction == "bullish" else bool(b.c[t + 1] < b.c[t])
    return PatternMatch(
        pattern=p.id, name=p.name, signal=p.signal, direction=p.direction, kind=p.kind, role=p.role,
        family=p.family, candles=span, start=s, end=t, start_date=dates[s] if dates else "",
        date=dates[t] if dates else "", close=float(b.c[t]), high=float(b.h[s:t + 1].max()),
        low=float(b.lo[s:t + 1].min()), prior_trend=_TREND[int(b.trend[s - 1])] if s >= 1 else "flat",
        contested=p.contested, confirmed=conf)


def _tolerance(atr14: float, price: float) -> float:
    return max(0.5 * atr14, 0.004 * price) if atr14 == atr14 else 0.004 * price


def _touch(m: PatternMatch, levels: List[PriceLevel], tol: float) -> Optional[PriceLevel]:
    """The strong level that a bullish pattern low or a bearish pattern high touches, if any."""
    if m.direction == "bearish":
        near = [lv for lv in levels if lv.strong and lv.price >= m.close and abs(m.high - lv.price) <= tol]
        return min(near, key=lambda lv: abs(m.high - lv.price)) if near else None
    if m.direction == "bullish":
        near = [lv for lv in levels if lv.strong and lv.price <= m.close and abs(m.low - lv.price) <= tol]
        return min(near, key=lambda lv: abs(m.low - lv.price)) if near else None
    return None


@dataclass
class CandleScan:
    """Result of ``scan_candles``: the matches of the last bars, newest first."""

    symbol: str
    as_of: str
    bars: int
    last: int
    trend: str                         # prior-trend rule at the last bar: up, down or flat
    matches: List[PatternMatch] = field(default_factory=list)
    rules: CandleRules = field(default_factory=CandleRules)

    def signals(self) -> List[PatternMatch]:
        return [m for m in self.matches if m.role == "signal"]

    def last_candle(self) -> List[PatternMatch]:
        """Every match that ends on the last bar (shapes and signals)."""
        return [m for m in self.matches if m.end == self.bars - 1]

    def latest(self, direction: Optional[str] = None) -> Optional[PatternMatch]:
        for m in self.signals():
            if direction is None or m.direction == direction:
                return m
        return None

    def counts(self) -> Dict[str, int]:
        out = {"bullish": 0, "bearish": 0, "neutral": 0}
        for m in self.signals():
            out[m.direction] += 1
        return out

    def to_dict(self) -> dict:
        return {"symbol": self.symbol, "as_of": self.as_of, "bars": self.bars, "last": self.last, "trend": self.trend,
                "counts": self.counts(), "last_candle": [m.name for m in self.last_candle()],
                "rules": asdict(self.rules), "matches": [m.to_dict() for m in self.matches]}

    def report(self, show_shapes: bool = False) -> str:
        who = self.symbol or "the prices"
        when = f" to {self.as_of}" if self.as_of else ""
        lines = [f"Candlestick scan of {who}: {self.bars} bars{when}",
                 f"Short-term trend at the last bar: {self.trend} (close against its 10-bar average and the close 5 bars before)"]
        last = self.last_candle()
        lines.append("Last candle: " + (", ".join(m.name for m in last) if last else "no named pattern"))
        rows = self.matches if show_shapes else self.signals()
        title = "Matches" if show_shapes else "Signals"
        lines += ["", f"{title} in the last {self.last} bars (newest first):"]
        if not rows:
            lines.append("  none")
        else:
            lines.append(f"  {'Date':<12}{'Pattern':<34}{'Signal':<24}{'Bars':>4}  {'Confirmed':<10}At level")
            for m in rows:
                conf = {True: "yes", False: "no", None: "-"}[m.confirmed]
                star = " *" if m.contested else ""
                lines.append(f"  {m.label():<12}{(m.name + star):<34}{m.signal:<24}{m.candles:>4}  {conf:<10}{m.at_level}".rstrip())
        c = self.counts()
        lines += ["", f"Summary: {c['bullish']} bullish and {c['bearish']} bearish signals."]
        latest = self.latest()
        if latest is not None:
            lines[-1] += f" Latest: {latest.name} on {latest.label()}" + (f" at {latest.at_level}." if latest.level else ".")
        if any(m.contested for m in rows):
            lines.append("* Tests disagree with the classic meaning of this pattern. See: stratsignoff candles info NAME")
        lines += ["Confirmed = the next close moved in the signal direction. '-' = no next bar yet.",
                  "A pattern is context, not a forecast. Measure it on this stock: stratsignoff candles stats"]
        return "\n".join(lines)


def scan_candles(prices, *, symbol: str = "", as_of=None, last: int = 30, patterns=None,
                 rules: Optional[CandleRules] = None, levels: bool = True, book: Optional[PatternBook] = None) -> CandleScan:
    """Find the patterns that end in the last ``last`` bars (0 = all bars), newest first.

    On each bar only the most specific matches stay (see ``variant_of`` and ``contains`` links). With
    ``levels``, each signal gets the strong support or resistance level that it touches, with the levels
    found from the prices up to that bar.
    """
    book = book or pattern_book()
    rules = rules or CandleRules()
    df = _prepare(prices, as_of)
    b = _Bars(df, rules)
    found = _detect(b, book, _ids(book, patterns))
    n = len(df)
    first = max(0, n - last) if last else 0
    by_bar: Dict[int, Set[str]] = {}
    for pid, (hit, _span) in found.items():
        for t in np.nonzero(hit[first:])[0] + first:
            by_bar.setdefault(int(t), set()).add(pid)
    order = {pid: i for i, pid in enumerate(book.patterns)}
    dates = [str(d.date()) for d in df["date"]] if "date" in df else None
    matches: List[PatternMatch] = []
    for t in sorted(by_bar, reverse=True):
        for pid in sorted(_most_specific(by_bar[t], book), key=order.get):
            matches.append(_make_match(b, book.patterns[pid], t, int(found[pid][1][t]), dates, last=n - 1))
    if levels:
        _add_levels(df, matches)
    return CandleScan(symbol=symbol, as_of=dates[-1] if dates else "", bars=n, last=last or n,
                      trend=_TREND[int(b.trend[-1])], matches=matches, rules=rules)


def _add_levels(df: pd.DataFrame, matches: List[PatternMatch], min_bars: int = 30) -> None:
    cache: Dict[int, Optional[Tuple[List[PriceLevel], float]]] = {}
    for m in matches:
        if m.role != "signal" or m.direction == "neutral" or m.end + 1 < min_bars:
            continue
        if m.end not in cache:
            sub = df.iloc[: m.end + 1]
            try:
                h, lo, c = (sub[k].to_numpy(dtype=float) for k in ("high", "low", "close"))
                cache[m.end] = (find_levels(sub, spot=float(c[-1])), atr(h, lo, c))
            except (ValueError, IndexError):
                cache[m.end] = None
        got = cache[m.end]
        if got is None:
            continue
        lv = _touch(m, got[0], _tolerance(got[1], m.close))
        if lv is not None:
            m.level, m.level_price = ("resistance" if m.direction == "bearish" else "support"), float(lv.price)


# ---------------------------------------------------------------------------- statistics
@dataclass
class PatternStat:
    """How one pattern worked on the prices."""

    pattern: str
    name: str
    signal: str
    direction: str
    matches: int                   # all matches
    count: int                     # matches with a full forward window (and a confirmation, if asked)
    hits: int = 0                  # moves in the signal direction
    hit_rate: Optional[float] = None
    base_rate: Optional[float] = None
    edge: Optional[float] = None   # hit rate minus base rate
    z: Optional[float] = None      # binomial z value of the edge
    avg_return: Optional[float] = None
    avg_abs_return: Optional[float] = None
    contested: bool = False

    def to_dict(self) -> dict:
        return {k: (round(v, 6) if isinstance(v, float) else v) for k, v in asdict(self).items()}


@dataclass
class PatternStats:
    """Result of ``pattern_stats``."""

    symbol: str
    as_of: str
    bars: int
    horizon: int
    confirm: bool
    min_count: int
    base_up: float
    base_down: float
    base_abs: float
    rows: List[PatternStat]

    def ranked(self) -> List[PatternStat]:
        """Patterns with enough matches, strongest evidence first."""
        ok = [r for r in self.rows if r.count >= self.min_count and r.z is not None]
        return sorted(ok, key=lambda r: -r.z)

    def to_frame(self) -> pd.DataFrame:
        return pd.DataFrame([r.to_dict() for r in self.rows])

    def to_dict(self) -> dict:
        return {"symbol": self.symbol, "as_of": self.as_of, "bars": self.bars, "horizon": self.horizon,
                "confirm": self.confirm, "min_count": self.min_count, "base_up": round(self.base_up, 6),
                "base_down": round(self.base_down, 6), "base_abs": round(self.base_abs, 6),
                "rows": [r.to_dict() for r in self.rows]}

    def report(self, top: int = 20) -> str:
        entry = "the close after the confirmation candle" if self.confirm else "the close of the last candle"
        lines = [f"Pattern statistics of {self.symbol or 'the prices'}: {self.bars} bars" + (f" to {self.as_of}" if self.as_of else ""),
                 f"Move measured over {self.horizon} bars from {entry}.",
                 f"Base rate (all bars): up {self.base_up:.1%}, down {self.base_down:.1%}, average size {self.base_abs:.2%}.",
                 ""]
        ranked = self.ranked()
        if ranked:
            lines.append(f"{'Pattern':<34}{'Signal':<24}{'Count':>6}{'Hits':>6}{'Hit rate':>10}{'Base':>8}{'Edge':>8}"
                         f"{'Avg move':>10}{'z':>7}")
            for r in ranked[:top]:
                lines.append(f"{(r.name + (' *' if r.contested else '')):<34}{r.signal:<24}{r.count:>6}{r.hits:>6}"
                             f"{r.hit_rate:>10.1%}{r.base_rate:>8.1%}{r.edge * 100:>+7.1f}%{r.avg_return:>+10.2%}{r.z:>7.2f}")
            if len(ranked) > top:
                lines.append(f"... {len(ranked) - top} more patterns in the JSON output.")
        else:
            lines.append(f"No directional pattern has {self.min_count} or more matches with a full forward window.")
        few = sum(1 for r in self.rows if r.direction != "neutral" and 0 < r.matches and r.count < self.min_count)
        none = sum(1 for r in self.rows if r.matches == 0)
        neutral = [r for r in self.rows if r.direction == "neutral" and r.count >= self.min_count]
        if neutral:
            lines += ["", "Neutral patterns (size of the next move against the base size):"]
            for r in sorted(neutral, key=lambda r: -(r.avg_abs_return or 0))[:5]:
                lines.append(f"  {r.name:<32}{r.count:>5} matches  average size {r.avg_abs_return:.2%} "
                             f"(base {self.base_abs:.2%})")
        lines += ["", f"Patterns with 1 to {self.min_count - 1} usable matches: {few}. Patterns with no match: {none}.",
                  "Edge = hit rate minus base rate. A z value under 2 is weak evidence, and many patterns tested",
                  "together make some high values by chance. Past behavior does not promise future behavior."]
        return "\n".join(lines)


def pattern_stats(prices, *, symbol: str = "", as_of=None, horizon: int = 5, confirm: bool = False, min_count: int = 5,
                  patterns=None, rules: Optional[CandleRules] = None, book: Optional[PatternBook] = None) -> PatternStats:
    """For each pattern: how often the close ``horizon`` bars later moved in the signal direction.

    The move starts at the close of the last candle of the match, or with ``confirm`` at the close of the next
    candle when that candle closed in the signal direction (unconfirmed matches are then left out). The base
    rate is the share of all bars with a move in the same direction over the same horizon.
    """
    if horizon < 1:
        raise ValueError("horizon must be 1 or more bars")
    book = book or pattern_book()
    df = _prepare(prices, as_of)
    b = _Bars(df, rules or CandleRules())
    found = _detect(b, book, _ids(book, patterns))
    n, c = b.n, b.c
    fwd = np.full(n, np.nan)
    if n > horizon:
        fwd[:-horizon] = c[horizon:] / c[:-horizon] - 1.0
    valid = ~np.isnan(fwd)
    if not valid.any():
        raise ValueError(f"need more than {horizon} bars of prices")
    base_up, base_down = float(np.mean(fwd[valid] > 0)), float(np.mean(fwd[valid] < 0))
    base_abs = float(np.mean(np.abs(fwd[valid])))
    rows = []
    for pid, (hit, _span) in found.items():
        p = book.patterns[pid]
        idx = np.nonzero(hit)[0]
        if confirm and p.direction != "neutral":
            sign = 1.0 if p.direction == "bullish" else -1.0
            entries = [t + 1 for t in idx if t + 1 < n and sign * (c[t + 1] - c[t]) > 0]
        else:
            entries = list(idx)
        e = np.array([t for t in entries if valid[t]], dtype=int)
        st = PatternStat(pattern=pid, name=p.name, signal=p.signal, direction=p.direction, matches=int(len(idx)),
                         count=int(len(e)), contested=p.contested)
        if len(e):
            r = fwd[e]
            st.avg_return = float(r.mean())
            st.avg_abs_return = float(np.abs(r).mean())
            if p.direction != "neutral":
                p0 = base_up if p.direction == "bullish" else base_down
                hits = int((r > 0).sum() if p.direction == "bullish" else (r < 0).sum())
                st.hits, st.hit_rate, st.base_rate = hits, hits / len(e), p0
                st.edge = st.hit_rate - p0
                sd = math.sqrt(len(e) * p0 * (1.0 - p0))
                st.z = (hits - len(e) * p0) / sd if sd > 0 else None
        rows.append(st)
    as_of_s = str(df["date"].iloc[-1].date()) if "date" in df else ""
    return PatternStats(symbol=symbol, as_of=as_of_s, bars=n, horizon=horizon, confirm=confirm, min_count=min_count,
                        base_up=base_up, base_down=base_down, base_abs=base_abs, rows=rows)
