"""The candle check: the pattern book in each stock decision.

For one bar (the decision bar), the check reads the candlestick signals of the last bars from the pattern
book and turns them into evidence:

- A signal is a pattern of the book with a direction (bullish or bearish) and the role ``signal``.
- A contested pattern does not count. A signal that the next close did not confirm does not count.
- Weight: 1 for a confirmed signal, 0.5 before its confirmation bar, times 2 when the signal touches a
  strong support level (bullish) or resistance level (bearish).
- Signals of the same direction that share a candle are one event. The event counts one time, with the
  highest weight.
- Score = bullish weight - bearish weight. A score of ``min_score`` or more sets the bias.

The verdict of an action is AGREE when the bias has the direction of the action, CONFLICT when the bias has
the opposite direction, and NEUTRAL when there is no bias. The same check runs in ``stratsignoff candles
check``, in the pre-trade guard, in the MCP server, in backtests and in the covered-call planner. It uses only
the bars up to the decision bar.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple, Union

import numpy as np

from .candle_book import PatternBook, pattern_book
from .candles import (_TREND, CandleRules, PatternMatch, _Bars, _detect, _ids, _make_match, _most_specific, _prepare,
                      _tolerance, _touch)
from .covered_call import TRADING_DAYS, PriceLevel, _levels, _rma, _true_range

#: action -> (direction, description). +1: the action gains when the price rises. -1: when it falls.
ACTIONS: Dict[str, Tuple[int, str]] = {
    "buy": (1, "Buy shares"),
    "sell": (-1, "Sell shares or sell short"),
    "sell-call": (-1, "Sell a covered call"),
    "buy-call": (1, "Buy a call"),
    "buy-put": (-1, "Buy a put"),
    "sell-put": (1, "Sell a put"),
}
_ALIASES = {"long": "buy", "short": "sell", "covered-call": "sell-call", "call": "buy-call", "put": "buy-put"}
VERDICTS = ("AGREE", "NEUTRAL", "CONFLICT")
DEFAULT_RECENT = 3          # bars of signals that the check reads: the decision bar and the 2 bars before it
DEFAULT_MIN_SCORE = 2.0     # score that sets a bias
MIN_BARS = 30               # bars that the check needs before the decision bar, including it
WEIGHT_CONFIRMED = 1.0
WEIGHT_OPEN = 0.5           # a signal on the decision bar: its confirmation bar is not known yet
LEVEL_FACTOR = 2.0
HISTORY_BARS = 5            # forward bars for the track record of a pattern on the same prices


def action_direction(action) -> int:
    """+1 for an action that gains when the price rises (buy, buy-call, sell-put), -1 for the others."""
    if isinstance(action, (int, np.integer)) and int(action) in (1, -1):
        return int(action)
    key = str(action).strip().lower().replace("_", "-").replace(" ", "-")
    key = _ALIASES.get(key, key)
    if key not in ACTIONS:
        raise ValueError(f"unknown action {action!r}: use one of {', '.join(ACTIONS)}")
    return ACTIONS[key][0]


def action_name(action) -> str:
    key = str(action).strip().lower().replace("_", "-").replace(" ", "-")
    key = _ALIASES.get(key, key)
    if key in ACTIONS:
        return ACTIONS[key][1]
    return "a bullish action" if action_direction(action) > 0 else "a bearish action"


def order_direction(order: dict) -> int:
    """The direction of an order: a buy is +1 and a sell is -1. For a put option, the direction is opposite."""
    d = 1 if str(order.get("side", "")).lower() == "buy" else -1
    if str(order.get("asset_class", "")).lower() == "option" and str(order.get("option_type", "")).lower() == "put":
        d = -d
    return d


@dataclass
class Evidence:
    """One candlestick signal of the last bars, and how the candle check uses it."""

    match: PatternMatch
    status: str = "counted"          # counted | same event | contested | failed
    weight: float = 0.0              # the weight in the score (0 when the signal does not count)
    why: str = ""
    about: str = ""                  # what the pattern book says about the pattern
    note: str = ""
    history: Optional[dict] = None   # the track record of the pattern on the same prices, before this signal

    @property
    def counted(self) -> bool:
        return self.status == "counted"

    def label(self) -> str:
        m = self.match
        return f"{m.name} {m.label()}" + (f" at {m.at_level}" if m.level else "")

    def to_dict(self) -> dict:
        d = self.match.to_dict()
        d.update(status=self.status, weight=self.weight, why=self.why, about=self.about, note=self.note,
                 history=self.history)
        return d


@dataclass
class CandleCheck:
    """Result of the candle check on one bar."""

    symbol: str
    as_of: str
    bar: int
    close: float
    trend: str                       # short-term trend at the decision bar: up, down or flat
    recent: int
    min_score: float
    score: float
    bull: float
    bear: float
    bias: str                        # bullish | bearish | neutral
    evidence: List[Evidence] = field(default_factory=list)
    support: Optional[PriceLevel] = None
    resistance: Optional[PriceLevel] = None

    def verdict(self, action) -> str:
        """AGREE, CONFLICT or NEUTRAL for an action ('buy', 'sell', 'sell-call', ...) or a direction (+1 or -1)."""
        s = self.score * action_direction(action)
        if s >= self.min_score - 1e-9:
            return "AGREE"
        if s <= -self.min_score + 1e-9:
            return "CONFLICT"
        return "NEUTRAL"

    def counted(self) -> List[Evidence]:
        return [e for e in self.evidence if e.counted]

    def lead(self) -> Optional[Evidence]:
        """The counted signal of the bias direction with the highest weight (the newest one on a tie)."""
        pool = [e for e in self.counted() if e.match.direction == self.bias]
        return max(pool, key=lambda e: (e.weight, e.match.end)) if pool else None

    def headline(self) -> str:
        lead = self.lead()
        return f"candles {self.bias} (score {self.score:+.1f})" + (f": {lead.label()}" if lead else "")

    def reasons(self, action) -> List[str]:
        d, v = action_direction(action), self.verdict(action)
        side = "bullish" if d > 0 else "bearish"
        if v == "NEUTRAL":
            out = [f"no candle bias: the score is {self.score:+.1f}, and a bias needs {self.min_score:g} or more"]
        else:
            word = "agrees with" if v == "AGREE" else "goes against"
            out = [f"the candles are {self.bias} (score {self.score:+.1f}), so the {side} action {word} them"]
        out += [f"{e.label()}: {e.match.signal}, weight {e.weight:g} ({e.why})" for e in self.counted()]
        return out

    def summary(self, action=None) -> dict:
        """A short form for the pre-trade guard and the covered-call planner."""
        d = {"as_of": self.as_of, "score": round(self.score, 4), "bias": self.bias, "min_score": self.min_score,
             "signals": [{"pattern": e.match.pattern, "name": e.match.name, "date": e.match.date, "bar": e.match.end,
                          "direction": e.match.direction, "status": e.status, "weight": e.weight,
                          "confirmed": e.match.confirmed, "level": e.match.at_level} for e in self.evidence]}
        if action is not None:
            d["direction"] = "bullish" if action_direction(action) > 0 else "bearish"
            d["verdict"] = self.verdict(action)
        return d

    def to_dict(self, action=None) -> dict:
        d = {"symbol": self.symbol, "as_of": self.as_of, "bar": self.bar, "close": round(self.close, 4),
             "trend": self.trend, "recent": self.recent, "min_score": self.min_score, "score": round(self.score, 4),
             "bullish_weight": round(self.bull, 4), "bearish_weight": round(self.bear, 4), "bias": self.bias,
             "verdicts": {a: self.verdict(a) for a in ACTIONS},
             "support": round(self.support.price, 4) if self.support else None,
             "resistance": round(self.resistance.price, 4) if self.resistance else None,
             "evidence": [e.to_dict() for e in self.evidence]}
        if action is not None:
            d.update(action=str(action), verdict=self.verdict(action), reasons=self.reasons(action))
        return d

    def report(self, action=None) -> str:
        who = self.symbol or "the prices"
        lines = [f"Candle check of {who} on {self.as_of or 'bar ' + str(self.bar)} (close {self.close:.2f})"]
        lv = []
        if self.support:
            lv.append(f"support {self.support.price:.2f}")
        if self.resistance:
            lv.append(f"resistance {self.resistance.price:.2f}")
        lines.append(f"Short-term trend: {self.trend}. Nearest strong levels: {', '.join(lv) if lv else 'none'}.")
        lines += ["", f"Signals of the last {self.recent} bars (newest first):"]
        if not self.evidence:
            lines.append("  none")
        else:
            lines.append(f"  {'Date':<12}{'Pattern':<32}{'Signal':<22}{'Confirmed':<11}{'At level':<20}{'Weight':>6}  Status")
            for e in self.evidence:
                m = e.match
                conf = {True: "yes", False: "no", None: "-"}[m.confirmed]
                star = " *" if m.contested else ""
                lines.append(f"  {m.label():<12}{(m.name + star):<32}{m.signal:<22}{conf:<11}{m.at_level:<20}"
                             f"{e.weight:>6g}  {e.status}")
        lines += ["", f"Score {self.score:+.1f} (bullish {self.bull:g}, bearish {self.bear:g}): {self.bias.upper()}. "
                      f"A bias needs {self.min_score:g} or more."]
        if action is None:
            lines += ["", "Decisions:"]
            lines += [f"  {text:<28}{self.verdict(a)}" for a, (_d, text) in ACTIONS.items()]
        else:
            lines += ["", f"Decision: {action_name(action)} -> {self.verdict(action)}"]
            lines += [f"  - {r}" for r in self.reasons(action)]
        shown = [e for e in self.evidence if e.status in ("counted", "same event")]
        if shown:
            lines += ["", "What the pattern book says:"]
            for e in shown:
                lines.append(f"  {e.match.name}: {e.about}")
                h = e.history
                if h and h.get("count"):
                    word = "higher" if e.match.direction == "bullish" else "lower"
                    lines.append(f"    On these prices before this signal: {h['count']} matches, {h['hits']} closed "
                                 f"{word} {h['horizon']} bars later ({h['hit_rate']:.0%}, base {h['base_rate']:.0%}).")
                elif h is not None:
                    lines.append("    On these prices before this signal: no earlier match.")
        if any(e.match.contested for e in self.evidence):
            lines.append("* Contested: tests disagree with the classic signal. See: stratsignoff candles info NAME")
        lines += ["Weight: 1 for a confirmed signal, 0.5 before its confirmation bar, x2 at a strong level.",
                  "Signals that share a candle and a direction count as one event.",
                  "The candle check is context, not a forecast. It is not investment advice."]
        return "\n".join(lines)


class CandleTimeline:
    """Pattern matches of a full price series, found one time. ``check(t)`` uses only the bars up to t.

    Backtests and strategies use one timeline for each run, so the patterns are found only one time.
    """

    def __init__(self, prices, *, symbol: str = "", rules: Optional[CandleRules] = None,
                 book: Optional[PatternBook] = None):
        self.book = book or pattern_book()
        self.rules = rules or CandleRules()
        self.df = _prepare(prices, None)
        self.symbol = symbol
        self.b = _Bars(self.df, self.rules)
        self.n = self.b.n
        self.found = _detect(self.b, self.book, _ids(self.book, None))
        at: List[List[str]] = [[] for _ in range(self.n)]
        for pid, (hit, _span) in self.found.items():
            for t in np.nonzero(hit)[0].tolist():
                at[t].append(pid)
        self._at = at
        self._order = {pid: i for i, pid in enumerate(self.book.patterns)}
        self._specific: Dict[int, List[str]] = {}
        self._levels: Dict[int, List[PriceLevel]] = {}
        self._checks: Dict[tuple, CandleCheck] = {}
        self.dates = [str(d.date()) for d in self.df["date"]] if "date" in self.df else None
        self._v = self.df["volume"].to_numpy(dtype=float)
        self._atr = _rma(_true_range(self.b.h, self.b.lo, self.b.c), 14)

    def __len__(self) -> int:
        return self.n

    def specific_at(self, e: int) -> List[str]:
        """Ids of the most specific patterns that end on bar e."""
        if e not in self._specific:
            self._specific[e] = sorted(_most_specific(set(self._at[e]), self.book), key=self._order.get)
        return self._specific[e]

    def matches_at(self, e: int, last: Optional[int] = None) -> List[PatternMatch]:
        """The most specific matches that end on bar e, with the confirmation that is known on bar ``last``."""
        last = e if last is None else last
        return [_make_match(self.b, self.book.patterns[pid], e, int(self.found[pid][1][e]), self.dates, last)
                for pid in self.specific_at(e)]

    def levels_at(self, t: int) -> List[PriceLevel]:
        """Support and resistance levels from the last 252 bars up to bar t (the same as ``find_levels``)."""
        if t not in self._levels:
            a = max(0, t + 1 - TRADING_DAYS)
            dates = self.dates[a:t + 1] if self.dates else None
            self._levels[t] = _levels(self.b.h[a:t + 1], self.b.lo[a:t + 1], self.b.c[a:t + 1], self._v[a:t + 1],
                                      dates=dates)
        return self._levels[t]

    def history(self, pid: str, end: int, horizon: int = HISTORY_BARS) -> Optional[dict]:
        """The track record of a pattern on the bars before ``end``: the same values as ``pattern_stats``."""
        k = end + 1 - horizon            # bars of the prefix with a full forward window
        if k <= 0:
            return None
        c = self.b.c
        fwd = c[horizon:end + 1] / c[:k] - 1.0
        idx = np.nonzero(self.found[pid][0][:k])[0]
        r = fwd[idx]
        p = self.book.patterns[pid]
        out = {"horizon": horizon, "count": int(len(idx)), "hits": None, "hit_rate": None, "base_rate": None,
               "edge": None, "z": None, "avg_return": round(float(r.mean()), 6) if len(r) else None}
        if p.direction == "neutral":
            return out
        p0 = float(np.mean(fwd > 0)) if p.direction == "bullish" else float(np.mean(fwd < 0))
        out["base_rate"] = round(p0, 6)
        if len(idx):
            hits = int((r > 0).sum()) if p.direction == "bullish" else int((r < 0).sum())
            sd = math.sqrt(len(idx) * p0 * (1.0 - p0))
            out.update(hits=hits, hit_rate=round(hits / len(idx), 6), edge=round(hits / len(idx) - p0, 6),
                       z=round((hits - len(idx) * p0) / sd, 6) if sd > 0 else None)
        return out

    def empty_check(self, t: int, *, recent: int = DEFAULT_RECENT, min_score: float = DEFAULT_MIN_SCORE) -> CandleCheck:
        """A NEUTRAL check with no signals on bar t: for bars before the check has enough history."""
        t = int(t)
        if not 0 <= t < self.n:
            raise IndexError(f"bar {t} is not in the prices (0 to {self.n - 1})")
        return CandleCheck(symbol=self.symbol, as_of=self.dates[t] if self.dates else "", bar=t,
                           close=float(self.b.c[t]), trend=_TREND[int(self.b.trend[t])], recent=int(recent),
                           min_score=float(min_score), score=0.0, bull=0.0, bear=0.0, bias="neutral")

    def check(self, t: Optional[int] = None, *, recent: int = DEFAULT_RECENT, min_score: float = DEFAULT_MIN_SCORE,
              levels: Union[bool, List[PriceLevel]] = True, detail: bool = False) -> CandleCheck:
        """The candle check on bar t (default: the last bar). It uses only the bars up to t.

        ``levels``: True finds the levels from the prices, False uses no levels, a list uses these levels.
        ``detail``: also give the nearest strong levels and the track record of each signal.
        """
        t = self.n - 1 if t is None else int(t)
        if not 0 <= t < self.n:
            raise IndexError(f"bar {t} is not in the prices (0 to {self.n - 1})")
        if t + 1 < MIN_BARS:
            raise ValueError(f"the candle check needs at least {MIN_BARS} daily bars, got {t + 1}")
        if recent < 1:
            raise ValueError("recent must be 1 or more bars")
        if not min_score > 0:
            raise ValueError("min_score must be more than 0")
        key = (t, recent, float(min_score), levels if isinstance(levels, bool) else id(levels), detail)
        if key in self._checks:
            return self._checks[key]

        items: List[Evidence] = []
        for e in range(t, max(0, t - recent + 1) - 1, -1):   # newest first
            for m in self.matches_at(e, last=t):
                if m.role == "signal" and m.direction != "neutral":
                    p = self.book.patterns[m.pattern]
                    items.append(Evidence(match=m, about=p.about, note=p.note))

        live = [ev for ev in items if not ev.match.contested and ev.match.confirmed is not False]
        lv_list: Optional[List[PriceLevel]] = None
        if isinstance(levels, list):
            lv_list = levels
        elif levels and (live or detail):
            lv_list = self.levels_at(t)
        tol = _tolerance(float(self._atr[t]), float(self.b.c[t]))

        for ev in items:
            m = ev.match
            if m.contested:
                ev.status, ev.why = "contested", "contested in the pattern book: not counted"
                continue
            if m.confirmed is False:
                ev.status, ev.why = "failed", "the next close went against the signal: not counted"
                continue
            w = WEIGHT_CONFIRMED if m.confirmed else WEIGHT_OPEN
            parts = ["confirmed" if m.confirmed else "no confirmation bar yet"]
            if lv_list is not None:
                lv = _touch(m, lv_list, tol)
                if lv is not None:
                    m.level = "resistance" if m.direction == "bearish" else "support"
                    m.level_price = float(lv.price)
                    w *= LEVEL_FACTOR
                    parts.append(f"at {m.at_level}")
            ev.weight, ev.status, ev.why = w, "counted", ", ".join(parts)

        # Signals of one direction that share a candle are one event: the highest weight counts.
        totals = {"bullish": 0.0, "bearish": 0.0}
        for direction in totals:
            group = sorted((ev for ev in items if ev.counted and ev.match.direction == direction),
                           key=lambda ev: (ev.match.start, ev.match.end))
            events: List[List[Evidence]] = []
            for ev in group:
                if events and ev.match.start <= max(x.match.end for x in events[-1]):
                    events[-1].append(ev)
                else:
                    events.append([ev])
            for event in events:
                best = max(event, key=lambda ev: (ev.weight, ev.match.end, -self._order[ev.match.pattern]))
                totals[direction] += best.weight
                for ev in event:
                    if ev is not best:
                        ev.status, ev.why = "same event", f"shares a candle with {best.match.name}, which counts"
        bull, bear = totals["bullish"], totals["bearish"]
        score = round(bull - bear, 6)
        bias = "bullish" if score >= min_score - 1e-9 else ("bearish" if score <= -min_score + 1e-9 else "neutral")

        support = resistance = None
        if detail:
            for ev in items:
                ev.history = self.history(ev.match.pattern, ev.match.end)
            if lv_list is not None:
                spot = float(self.b.c[t])
                above = [x for x in lv_list if x.strong and x.price > spot]
                below = [x for x in lv_list if x.strong and x.price < spot]
                resistance = min(above, key=lambda x: x.price) if above else None
                support = max(below, key=lambda x: x.price) if below else None

        chk = CandleCheck(symbol=self.symbol, as_of=self.dates[t] if self.dates else "", bar=t,
                          close=float(self.b.c[t]), trend=_TREND[int(self.b.trend[t])], recent=recent,
                          min_score=float(min_score), score=score, bull=bull, bear=bear, bias=bias, evidence=items,
                          support=support, resistance=resistance)
        self._checks[key] = chk
        return chk


def candle_check(prices, *, symbol: str = "", as_of=None, recent: int = DEFAULT_RECENT,
                 min_score: float = DEFAULT_MIN_SCORE, levels: Union[bool, List[PriceLevel]] = True, detail: bool = True,
                 rules: Optional[CandleRules] = None, book: Optional[PatternBook] = None) -> CandleCheck:
    """The candle check on the last bar of the prices (or on ``as_of``).

    ``prices``: a CSV path, a DataFrame or a list of bars with open, high, low, close[, volume, date].
    """
    df = _prepare(prices, as_of)
    return CandleTimeline(df, symbol=symbol, rules=rules, book=book).check(recent=recent, min_score=min_score,
                                                                            levels=levels, detail=detail)
