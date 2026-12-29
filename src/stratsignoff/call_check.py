"""Call check: hold or close a covered call that you already sold.

You sold a call against your shares (for example the 460 call that expires on 2026-12-31). The call
check answers three questions on one date:

1. What is the chance that the stock ends at or below the strike, so that you keep the shares and the
   whole premium? And what is the chance of assignment?
2. Is it better on average to hold the call to expiration, or to buy it back (close it) now?
3. At which stock price does the answer change?

The chance comes from three sources, in this order:

* the market: the implied volatility of the call (from its bid/ask mid) gives the risk-neutral chance
  N(d2) that the price ends above the strike;
* the history of the stock: the share of its past moves over the same number of trading days that
  would end above the strike (the average drift is removed);
* a view: trend, momentum, candle signals of the pattern book, support and resistance between the
  price and the strike, and the tone of recent headlines. The view moves the blended chance by at most
  ``TILT_SIGMA`` standard deviations. It never replaces the market and the history.

Every part is in the report, so you can see why. Headline tone is a weak signal from words in titles.
This is a research tool, not investment advice.
"""
from __future__ import annotations

import html
import json
import math
import re
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta, timezone
from statistics import NormalDist
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from .covered_call import (CONTRACT_SIZE, DateLike, _atm_iv, _ex_div_spot, _rounded, _to_date, analyze_stock, bs_call,
                           call_delta, implied_vol, load_option_chain, load_prices, prob_above)
from .market_calendar import trading_days_between

_N = NormalDist()

#: the most that the view can move the chance, in standard deviations of the move to expiration
TILT_SIGMA = 0.25
#: the weight of each part of the view (the sum is 1)
DEFAULT_VIEW_WEIGHTS: Dict[str, float] = {"trend": 0.35, "momentum": 0.15, "candles": 0.20, "levels": 0.15,
                                          "news": 0.15}
TREND_VALUE: Dict[str, float] = {"strong uptrend": 1.0, "uptrend": 0.5, "sideways": 0.0, "downtrend": -0.5,
                                 "strong downtrend": -1.0}
MAX_SPREAD = 0.20  # a quote wider than this share of its mid gives no volatility
ROLL_MAX_PROB = 0.35  # a roll idea has at most this chance of assignment
MIN_HISTORY = 100  # windows of past moves that the history chance needs
VERDICTS = ("HOLD", "HOLD, WATCH", "TAKE PROFIT", "CLOSE", "HOLD, ASSIGNMENT OK")

# ---------------------------------------------------------------------------- headline tone
_POS = {"beat", "beats", "surge", "surges", "surged", "soar", "soars", "soared", "jump", "jumps", "jumped", "rally",
        "rallies", "rallied", "gain", "gains", "gained", "rise", "rises", "rose", "record", "upgrade", "upgrades",
        "upgraded", "outperform", "buy", "bullish", "strong", "stronger", "growth", "accelerating", "acceleration",
        "boost", "boosts", "raises", "raised", "tops", "top", "wins", "win", "approval", "approved", "breakthrough",
        "expands", "expansion", "profit", "profits", "optimism", "optimistic", "reaffirm", "reaffirms", "upside",
        "higher", "high", "rebound", "rebounds", "partnership", "demand", "calms"}
_NEG = {"miss", "misses", "missed", "plunge", "plunges", "plunged", "fall", "falls", "fell", "drop", "drops",
        "dropped", "slump", "slumps", "slide", "slides", "sink", "sinks", "sank", "tumble", "tumbles", "downgrade",
        "downgrades", "downgraded", "underperform", "sell", "bearish", "weak", "weaker", "cut", "cuts", "lawsuit",
        "sue", "sues", "probe", "investigation", "antitrust", "fine", "fined", "recall", "warning", "warns", "warn",
        "risk", "risks", "fears", "fear", "concern", "concerns", "losing", "loses", "loss", "losses", "lower", "low",
        "decline", "declines", "declined", "crash", "bubble", "layoffs", "delay", "delays", "halt", "halts",
        "shortage", "pressure", "worries", "worry", "cold", "short", "bankruptcy"}
_WORD = re.compile(r"[a-z]+")


def _headline_items(headlines) -> List[dict]:
    """Headlines from a list of strings or dicts (title, time), a JSON file, or a text file (one per line)."""
    if headlines is None:
        return []
    if isinstance(headlines, str):
        with open(headlines, encoding="utf-8") as f:
            text = f.read()
        try:
            headlines = json.loads(text)
        except json.JSONDecodeError:
            headlines = [line.strip() for line in text.splitlines() if line.strip()]
    if isinstance(headlines, dict):
        headlines = headlines.get("news") or headlines.get("headlines") or []
    out = []
    for h in headlines:
        if isinstance(h, str):
            out.append({"title": html.unescape(h), "time": None})
        elif isinstance(h, dict):
            c = h.get("content") if isinstance(h.get("content"), dict) else h  # new yfinance news layout
            title = c.get("title") or h.get("title") or ""
            t = (c.get("pubDate") or c.get("time") or h.get("time") or h.get("providerPublishTime")
                 or h.get("published"))
            if title:
                out.append({"title": html.unescape(str(title)), "time": t})  # "S&amp;P" of a web page is "S&P"
    return out


def _headline_date(t) -> Optional[date]:
    if t is None or t == "":
        return None
    try:
        if isinstance(t, (int, float)):
            return datetime.fromtimestamp(float(t), timezone.utc).date()
        ts = pd.Timestamp(t)
        if ts.tzinfo is not None:  # a time in UTC: move it to New York, the market's day
            ts = ts.tz_convert("America/New_York")
        return ts.date()
    except (ValueError, TypeError, OverflowError):
        return None


def headline_tone(headlines, names: Sequence[str] = (), as_of: DateLike = None, days: int = 7) -> dict:
    """Tone of the headlines about the stock: a score from -1 (negative) to +1 (positive).

    A headline counts when its title names the stock (one of ``names``; all count when ``names`` is empty)
    and its date is in the ``days`` before ``as_of`` (up to the next morning). Each headline scores +1, -1
    or 0 from positive and negative words. The score is the average, shrunk when fewer than 3 headlines count.
    """
    as_of_d = _to_date(as_of)
    pats = [re.compile(r"(?<![a-z0-9])" + re.escape(n.lower()) + r"(?![a-z0-9])") for n in names if n]
    items, scores = [], []
    for h in _headline_items(headlines):
        title = h["title"]
        low = title.lower()
        if pats and not any(p.search(low) for p in pats):
            continue
        d = _headline_date(h.get("time"))
        if as_of_d is not None and d is not None and not (as_of_d - timedelta(days=days) <= d <= as_of_d + timedelta(days=1)):
            continue
        words = _WORD.findall(low)
        pos, neg = sum(w in _POS for w in words), sum(w in _NEG for w in words)
        s = (pos > neg) - (neg > pos)
        scores.append(s)
        items.append({"title": title, "date": str(d) if d else None, "tone": s})
    n = len(scores)
    score = (sum(scores) / n) * min(1.0, n / 3.0) if n else 0.0
    return {"score": round(score, 4), "counted": n, "positive": scores.count(1), "negative": scores.count(-1),
            "items": items}


# ---------------------------------------------------------------------------- result
@dataclass
class RollIdea:
    """A later call that you can sell after you close the current call."""

    expiration: str
    strike: float
    bid: float
    net_credit: float      # new bid - cost to close the current call, for each share
    prob_above: float      # market chance that the price ends above the new strike

    def to_dict(self) -> dict:
        return _rounded(self.__dict__.copy())


@dataclass
class CallCheck:
    """The hold-or-close check of one covered call on one date."""

    symbol: str
    as_of: str
    spot: float
    strike: float
    expiration: str
    days_left: int               # calendar days to expiration
    trading_days_left: int
    contracts: int
    bid: float
    ask: float
    quote_source: str            # quotes, your quote, or model
    vol: float                   # volatility used (implied from the mid when possible)
    vol_source: str
    prob_market: float           # chance to end above the strike, from the option price
    prob_history: Optional[float]  # same, from the past moves of the stock
    history_windows: int
    prob_blend: float            # before the view
    view: Dict[str, dict]        # each part: value, weight, reason
    tilt: float                  # -1 .. +1 (positive: the view favours a higher price)
    prob_above: float            # final chance of assignment at expiration
    expected_payoff: float       # expected value of the call at expiration under the final view, per share
    close_cost: float            # cost to buy back the call now, per share (ask + fee per share)
    hold_edge: float             # close_cost - expected_payoff, per share: > 0 means holding is better on average
    premium: Optional[float]
    captured: Optional[float]    # premium - close_cost, per share
    captured_share: Optional[float]
    intrinsic: float
    extrinsic: float
    delta: float
    trigger_price: float         # a close at or above this price moves the chance of assignment to close_prob
    keep_shares: bool
    verdict: str
    reasons: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    news: dict = field(default_factory=dict)
    candles: dict = field(default_factory=dict)
    trend: str = ""
    rolls: List[RollIdea] = field(default_factory=list)
    params: dict = field(default_factory=dict)

    @property
    def prob_keep(self) -> float:
        """Chance to keep the shares and the whole premium (the call expires worthless)."""
        return 1.0 - self.prob_above

    def headline(self) -> str:
        return (f"{self.verdict}: {self.prob_keep:.0%} chance to keep the shares and the whole premium, "
                f"{self.prob_above:.0%} chance of assignment at {self.strike:g}")

    def trigger_text(self) -> str:
        """The close trigger in words: still ahead, or already passed."""
        if self.spot >= self.trigger_price:
            return (f"the price {self.spot:.2f} is already at or above the close trigger {self.trigger_price:.2f}")
        return f"a price of {self.trigger_price:.2f} or more ({self.trigger_price / self.spot - 1:+.1%} from {self.spot:.2f})"

    def order(self) -> dict:
        """The buy-to-close order of the call for ``stratsignoff check-order`` (OCC option symbol)."""
        und = (self.symbol or "STOCK").upper()
        root = re.sub(r"[^A-Z0-9]", "", und)[:6] or "STOCK"
        exp = date.fromisoformat(self.expiration)
        occ = f"{root}{exp:%y%m%d}C{int(round(self.strike * 1000)):08d}"
        return {"symbol": occ, "side": "buy", "qty": self.contracts, "price": round(self.ask, 2),
                "asset_class": "option", "option_type": "call", "underlying": und}

    def to_dict(self) -> dict:
        d = {k: v for k, v in self.__dict__.items() if k != "rolls"}
        d["rolls"] = [r.to_dict() for r in self.rolls]
        d["prob_keep"] = self.prob_keep
        d["headline"] = self.headline()
        d["order"] = self.order()
        return _rounded(d)

    def report(self) -> str:
        c, m = self.contracts, CONTRACT_SIZE
        lines = [f"Call check for {self.symbol or 'the stock'} {self.expiration} {self.strike:g} call on {self.as_of}",
                 f"Price {self.spot:.2f} | {self.days_left} calendar days ({self.trading_days_left} trading days) left | "
                 f"{c} contract{'s' if c != 1 else ''} | call {self.bid:.2f} bid / {self.ask:.2f} ask ({self.quote_source})",
                 "",
                 self.headline(),
                 ""]
        lines.append("Chance that the price ends above the strike (assignment):")
        rows = [(f"market (implied volatility {self.vol:.1%}, {self.vol_source})", f"{self.prob_market:6.1%}"),
                (f"history ({self.history_windows} past {self.trading_days_left}-day moves)",
                 f"{self.prob_history:6.1%}" if self.prob_history is not None else "not enough data"),
                ("blend", f"{self.prob_blend:6.1%}"),
                (f"with the view (tilt {self.tilt:+.2f})", f"{self.prob_above:6.1%}")]
        width = max(len(a) for a, _ in rows) + 2
        lines += [f"  {a:<{width}}{b}" for a, b in rows]
        lines += ["", "View (each part from -1 to +1; + favours a higher price):"]
        for k, v in self.view.items():
            lines.append(f"  {k:<9} {v['value']:+.2f} x {v['weight']:.2f}  {v['reason']}")
        lines += ["", "Hold or close (for each share; x{} for your position):".format(c * m)]
        lines.append(f"  cost to close now (ask + fee)          {self.close_cost:8.2f}")
        lines.append(f"  expected value of the call at expiration {self.expected_payoff:6.2f}")
        lines.append(f"  edge of holding                        {self.hold_edge:+8.2f}  "
                     f"({self.hold_edge * c * m:+,.0f} for the position)")
        if self.premium is not None:
            lines.append(f"  premium received {self.premium:.2f}: closing now keeps {self.captured:+.2f} "
                         f"({self.captured_share:.0%} of the premium)")
        lines.append(f"  time value left {self.extrinsic:.2f} | intrinsic value {self.intrinsic:.2f} | delta {self.delta:.2f}")
        lines.append(f"  close trigger: {self.trigger_text()}")
        lines += ["", f"Verdict: {self.verdict}"]
        lines += [f"  - {r}" for r in self.reasons]
        if self.rolls:
            lines += ["", "Roll ideas (close this call, sell a later one):"]
            for r in self.rolls:
                lines.append(f"  {r.expiration} {r.strike:g} call  bid {r.bid:.2f}  net {r.net_credit:+.2f}  "
                             f"chance above {r.prob_above:.0%}")
        if self.news.get("items"):
            lines += ["", f"Headlines ({self.news['counted']} counted, tone {self.news['score']:+.2f}):"]
            for it in self.news["items"][:6]:
                mark = {1: "+", -1: "-", 0: " "}[it["tone"]]
                lines.append(f"  {mark} {(it['date'] or ''):<10} {it['title'][:100]}")
        if self.warnings:
            lines += ["", "Warnings:"] + [f"  ! {w}" for w in self.warnings]
        if self.notes:
            lines += ["", "Notes:"] + [f"  - {n}" for n in self.notes]
        lines += ["", "A research tool, not investment advice. The chances are estimates, not promises."]
        return "\n".join(lines)


# ---------------------------------------------------------------------------- the check
def _clip(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _history_prob(close: np.ndarray, spot: float, strike: float, h: int, lookback: int) -> Tuple[Optional[float], int]:
    c = close[-(lookback + h):] if len(close) > lookback + h else close
    if len(c) <= h:
        return None, 0
    r = np.log(c[h:] / c[:-h])
    if len(r) < MIN_HISTORY:
        return None, len(r)
    r = r - r.mean()  # no drift: the history gives the size of the moves, not their direction
    return float(np.mean(spot * np.exp(r) > strike)), len(r)


def _quote_row(chain: pd.DataFrame, exp: date, strike: float) -> Optional[pd.Series]:
    rows = chain[(chain["expiration"] == exp) & ((chain["strike"] - strike).abs() < 1e-6)]
    return None if rows.empty else rows.iloc[0]


def check_covered_call(prices, *, strike: float, expiration: DateLike, symbol: str = "", as_of: DateLike = None,
                       chain=None, bid: Optional[float] = None, ask: Optional[float] = None,
                       premium: Optional[float] = None, contracts: int = 1, keep_shares: bool = True,
                       earnings: DateLike = None, ex_dividend: DateLike = None, dividend: Optional[float] = 0.0,
                       rate: float = 0.04, iv: Optional[float] = None, headlines=None,
                       names: Optional[Sequence[str]] = None, news_days: int = 7, close_prob: float = 0.50,
                       watch_prob: float = 0.35, take_profit: float = 0.80, fee: float = 0.65, candles: bool = True,
                       lookback: int = 500, market_weight: float = 0.6,
                       view_weights: Optional[Dict[str, float]] = None) -> CallCheck:
    """Check a covered call that you sold: the chance to keep the shares, and hold or close.

    prices: CSV path or DataFrame of daily prices (rows after ``as_of`` are not used). chain: CSV path or
    DataFrame of call quotes; or give ``bid`` and ``ask`` of your call; without both, model prices.
    premium: what you received for each share when you sold the call. headlines: strings or dicts
    (title, time), or a JSON or text file. names: words that name the stock in a headline (default: the symbol).
    """
    strike = float(strike)
    if not strike > 0:
        raise ValueError("strike must be more than 0")
    if contracts < 1:
        raise ValueError("contracts must be 1 or more")
    if not 0 < close_prob < 1 or not 0 < watch_prob < 1 or watch_prob > close_prob:
        raise ValueError("need 0 < watch_prob <= close_prob < 1")
    if not 0 < take_profit <= 1:
        raise ValueError("take_profit must be more than 0 and at most 1")
    if not 0 <= market_weight <= 1:
        raise ValueError("market_weight must be from 0 to 1")
    vw = {**DEFAULT_VIEW_WEIGHTS, **(view_weights or {})}
    if set(vw) != set(DEFAULT_VIEW_WEIGHTS):
        raise ValueError(f"unknown view weights: {sorted(set(vw) - set(DEFAULT_VIEW_WEIGHTS))}")
    total_w = sum(vw.values())
    if total_w <= 0 or any(w < 0 for w in vw.values()):
        raise ValueError("view weights must be 0 or more, with a sum more than 0")
    vw = {k: w / total_w for k, w in vw.items()}
    exp = _to_date(expiration)
    if exp is None:
        raise ValueError("give the expiration date of the call")

    df = load_prices(prices)
    view = analyze_stock(df, symbol=symbol, as_of=as_of, candles=candles)
    as_of_d = _to_date(as_of) or _to_date(view.as_of)
    if as_of_d is None:
        raise ValueError("the prices have no date column: give the analysis date (as_of, --as-of)")
    if exp < as_of_d:
        raise ValueError(f"the call expired on {exp}, before the analysis date {as_of_d}")
    if "date" in df:
        df = df[df["date"].dt.date <= as_of_d].reset_index(drop=True)
    spot = view.spot
    close = df["close"].to_numpy(dtype=float)
    days = (exp - as_of_d).days
    t = max(days, 0.25) / 365.0  # on the expiration day, a quarter of a day is left
    tdays = max(trading_days_between(as_of_d, exp), 1)
    exd, div = _to_date(ex_dividend), float(dividend or 0.0)
    s_eff = _ex_div_spot(spot, as_of_d, exp, exd, div, rate)
    notes: List[str] = []
    warnings: List[str] = []

    # ---- the quote of the call
    row = table = None
    if chain is not None:
        table = load_option_chain(chain)
        row = _quote_row(table, exp, strike)
        if row is None and (bid is None or ask is None):
            notes.append(f"The option chain has no {exp} {strike:g} call: the check uses model prices.")
    quote_source = "model"
    if bid is not None and ask is not None:
        q_bid, q_ask, quote_source = float(bid), float(ask), "your quote"
    elif row is not None and pd.notna(row["bid"]) and pd.notna(row["ask"]) and row["ask"] > 0:
        q_bid, q_ask, quote_source = float(row["bid"]), float(row["ask"]), "quotes"
    elif row is not None and pd.notna(row.get("last")) and row.get("last", 0) > 0:
        q_bid = q_ask = float(row["last"])
        quote_source = "last trade"
    else:
        q_bid = q_ask = None
    if q_bid is not None and q_ask < q_bid:
        raise ValueError(f"the ask {q_ask} is below the bid {q_bid}")

    # ---- volatility: implied from the mid of a tight quote; else the at-the-money call of the same expiration,
    # your value, the chain IV, or the realized volatility. A wide quote (deep in the money) gives no usable volatility.
    vol, vol_source = None, ""
    if q_bid is not None:
        mid = (q_bid + q_ask) / 2.0
        wide = q_ask - q_bid > MAX_SPREAD * mid
        own = None if wide else implied_vol(mid, s_eff, strike, t, rate)
        if own is not None:
            vol, vol_source = own, "implied from the mid"
        elif wide:
            notes.append(f"The quote {q_bid:.2f}/{q_ask:.2f} is wide (more than {MAX_SPREAD:.0%} of the mid): "
                         "its volatility is not used.")
        else:
            notes.append(f"No volatility fits the mid {mid:.2f} (at or below the intrinsic value).")
    if vol is None and table is not None:
        atm = _atm_iv(table[table["expiration"] == exp], spot, as_of_d, exp, exd, div, rate)
        if atm is not None and 0.02 < atm < 5:
            vol, vol_source = atm, "at-the-money call of this expiration"
    if vol is None and iv:
        vol, vol_source = float(iv), "your volatility"
    if vol is None and row is not None and pd.notna(row.get("iv")) and 0.02 < float(row["iv"]) < 5:
        vol, vol_source = float(row["iv"]), "chain IV"
    if vol is None:
        vol, vol_source = view.hv, "realized 20/60-day"
    if q_bid is None:
        q_bid = q_ask = round(bs_call(s_eff, strike, t, vol, rate), 2)
        notes.append(f"No quote for the call: the bid and the ask are a Black-Scholes estimate ({q_ask:.2f}). "
                     "Get the real quote before you trade.")
    mid = (q_bid + q_ask) / 2.0
    sd = vol * math.sqrt(t)

    # ---- chances
    p_mkt = prob_above(s_eff, strike, t, vol, rate)
    p_hist, windows = _history_prob(close, s_eff, strike, tdays, lookback)
    if p_hist is None:
        p_blend = p_mkt
        notes.append(f"History: {windows} windows of {tdays} trading days; {MIN_HISTORY} are necessary. "
                     "The blend uses the market chance only.")
    else:
        p_blend = market_weight * p_mkt + (1 - market_weight) * p_hist

    # ---- the view
    parts: Dict[str, dict] = {}
    tv = TREND_VALUE[view.trend]
    parts["trend"] = {"value": tv, "reason": f"{view.trend} ({view.trend_text()}, ADX {view.adx14:.0f})"}
    k5 = min(5, len(close) - 1)
    r5 = math.log(close[-1] / close[-1 - k5]) if k5 > 0 else 0.0
    z5 = r5 / (view.hv * math.sqrt(k5 / 252.0)) if k5 > 0 and view.hv > 0 else 0.0
    parts["momentum"] = {"value": _clip(z5 / 2.0),
                         "reason": f"{k5}-day return {math.expm1(r5):+.1%} ({z5:+.1f} standard deviations), RSI {view.rsi14:.0f}"}
    cb = (view.candles or {}).get("bias", "neutral")
    cv = {"bullish": 1.0, "bearish": -1.0}.get(cb, 0.0)
    parts["candles"] = {"value": cv, "reason": (view.candle_note or f"candles {cb}") if candles else "not used (--no-candles)"}
    lo_p, hi_p = sorted((spot, strike))
    between = [lv for lv in view.levels if lv.strong and lo_p < lv.price < hi_p]
    if between:
        lv = min(between, key=lambda x: abs(x.price - spot))
        lval = 0.5 if spot > strike else -0.5
        word = "support" if spot > strike else "resistance"
        parts["levels"] = {"value": lval, "reason": f"strong {word} at {lv.price:.2f} between the price and the strike "
                                                   f"({lv.describe()})"}
    else:
        parts["levels"] = {"value": 0.0, "reason": "no strong level between the price and the strike"}
    nm = list(names) if names else [n for n in (symbol,) if n]
    news = headline_tone(headlines, nm, as_of_d, news_days) if headlines is not None else {"score": 0.0, "counted": 0,
                                                                                          "items": []}
    parts["news"] = {"value": news["score"],
                     "reason": (f"{news['counted']} headlines in {news_days} days: {news.get('positive', 0)} positive, "
                                f"{news.get('negative', 0)} negative") if headlines is not None else "no headlines given"}
    for k in parts:
        parts[k]["weight"] = vw[k]
        parts[k]["value"] = round(float(parts[k]["value"]), 4)
    tilt = _clip(sum(p["value"] * p["weight"] for p in parts.values()))
    pb = min(max(p_blend, 1e-4), 1 - 1e-4)
    z = _N.inv_cdf(pb) + TILT_SIGMA * tilt
    p_final = _N.cdf(z)

    # ---- hold or close
    ln_f = math.log(strike) + z * sd + 0.5 * sd * sd  # a forward with this chance of ending above the strike
    if sd > 0:
        expected = math.exp(ln_f) * _N.cdf(z + sd) - strike * p_final
    else:
        expected = max(s_eff - strike, 0.0)
    close_cost = q_ask + fee / CONTRACT_SIZE
    hold_edge = close_cost - expected
    intrinsic = max(spot - strike, 0.0)
    extrinsic = max(mid - intrinsic, 0.0)
    delta = call_delta(s_eff, strike, t, vol, rate)
    captured = captured_share = None
    if premium is not None:
        premium = float(premium)
        captured = premium - close_cost
        captured_share = captured / premium if premium > 0 else None

    t1 = max(t - 1 / 365.0, 0.25 / 365.0)
    sd1 = vol * math.sqrt(t1)
    trigger = strike * math.exp((_N.inv_cdf(close_prob) - TILT_SIGMA * tilt) * sd1 + 0.5 * sd1 * sd1)

    # ---- events
    if exd is not None and as_of_d < exd <= exp and div > 0:
        if div > extrinsic and spot > strike:
            warnings.append(f"Ex-dividend date {exd} before expiration: the dividend {div:.2f} is more than the time "
                            f"value {extrinsic:.2f}, so early assignment on {exd - timedelta(days=1)} is likely.")
        else:
            notes.append(f"Ex-dividend date {exd} before expiration (dividend {div:.2f}).")
    earn = _to_date(earnings)
    if earn is not None and as_of_d <= earn <= exp:
        warnings.append(f"Earnings on {earn}, before expiration: the price can jump past the strike.")

    # ---- verdict
    reasons: List[str] = []
    if p_final >= close_prob and keep_shares:
        verdict = "CLOSE"
        reasons.append(f"the chance of assignment is {p_final:.0%}, at or above your limit {close_prob:.0%}, "
                       "and you want to keep the shares: buy the call back, or roll it")
    elif p_final >= close_prob:
        verdict = "HOLD, ASSIGNMENT OK"
        reasons.append(f"the chance of assignment is {p_final:.0%}, but you accept to sell the shares at "
                       f"{strike:g} (you keep the whole premium in both cases)")
    elif captured_share is not None and captured_share >= take_profit:
        verdict = "TAKE PROFIT"
        reasons.append(f"closing now keeps {captured_share:.0%} of the premium (your limit is {take_profit:.0%}): "
                       f"the {close_cost:.2f} that is left is small for the risk of {p_final:.0%} assignment")
    elif p_final >= watch_prob:
        verdict = "HOLD, WATCH"
        reasons.append(f"the chance of assignment is {p_final:.0%}: hold, but close at {trigger:.2f} or more")
    else:
        verdict = "HOLD"
        reasons.append(f"the chance to keep the shares is {1 - p_final:.0%}")
    reasons.append(f"holding is worth {hold_edge:+.2f} a share on average against closing now"
                   + (" (closing costs more than the expected value of the call)" if hold_edge > 0 else
                      " (the expected value of the call is more than the cost to close)"))
    if warnings and verdict in ("HOLD", "HOLD, WATCH"):
        reasons.append("read the warnings: an event before expiration can change the answer")

    # ---- roll ideas
    rolls: List[RollIdea] = []
    if verdict in ("CLOSE", "TAKE PROFIT") and table is not None:
        later = table[(table["expiration"] > exp) & (table["expiration"] <= exp + timedelta(days=35))
                      & (table["strike"] >= strike) & (table["bid"] > 0)]
        skipped = 0
        for _, r in later.iterrows():
            e = r["expiration"]
            if earn is not None and earn <= e and earn > exp:  # never roll into an earnings report
                skipped += 1
                continue
            tt = (e - as_of_d).days / 365.0
            se = _ex_div_spot(spot, as_of_d, e, exd, div, rate)
            rv = implied_vol((r["bid"] + r["ask"]) / 2.0, se, float(r["strike"]), tt, rate) if r["ask"] >= r["bid"] else None
            pa = prob_above(se, float(r["strike"]), tt, rv or vol, rate)
            net = float(r["bid"]) - fee / CONTRACT_SIZE - close_cost
            if net >= 0 and pa <= min(p_final, ROLL_MAX_PROB):
                rolls.append(RollIdea(str(e), float(r["strike"]), float(r["bid"]), net, pa))
        rolls.sort(key=lambda x: (x.expiration, -x.net_credit))  # the nearest expiration first, then the most credit
        rolls = rolls[:3]
        if not rolls:
            notes.append(f"No later call (up to 35 days, before earnings) gives a credit with at most {ROLL_MAX_PROB:.0%} "
                         "chance of assignment: a roll costs money, so compare it with a plain close.")
        if skipped:
            notes.append(f"Roll ideas leave out the expirations on or after the earnings date {earn}.")

    notes.append(f"The view moves the chance by at most {TILT_SIGMA} standard deviations of the move to expiration; "
                 f"the blend is {market_weight:.0%} market and {1 - market_weight:.0%} history.")
    cs = view.candles or {}
    return CallCheck(
        symbol=symbol, as_of=str(as_of_d), spot=spot, strike=strike, expiration=str(exp), days_left=days,
        trading_days_left=tdays, contracts=int(contracts), bid=q_bid, ask=q_ask, quote_source=quote_source, vol=vol,
        vol_source=vol_source, prob_market=p_mkt, prob_history=p_hist, history_windows=windows, prob_blend=p_blend,
        view=parts, tilt=tilt, prob_above=p_final, expected_payoff=expected, close_cost=close_cost,
        hold_edge=hold_edge, premium=premium, captured=captured, captured_share=captured_share, intrinsic=intrinsic,
        extrinsic=extrinsic, delta=delta, trigger_price=trigger, keep_shares=keep_shares, verdict=verdict,
        reasons=reasons, warnings=warnings, notes=notes, news=news,
        candles={"bias": cs.get("bias"), "score": cs.get("score")}, trend=view.trend, rolls=rolls,
        params={"rate": rate, "fee": fee, "close_prob": close_prob, "watch_prob": watch_prob,
                "take_profit": take_profit, "market_weight": market_weight, "news_days": news_days,
                "lookback": lookback, "view_weights": vw, "tilt_sigma": TILT_SIGMA, "names": nm})


def fetch_yahoo_news(symbol: str) -> List[dict]:
    """Recent headlines of the stock from Yahoo Finance (optional ``yfinance`` package). Personal use only."""
    from .covered_call import _yahoo_ticker
    try:
        news = _yahoo_ticker(symbol).news or []
    except Exception:  # headlines are optional: never stop the check for them
        return []
    return _headline_items(news)



_SUFFIX = {"inc", "inc.", "corp", "corp.", "corporation", "co", "co.", "ltd", "plc", "holdings", "group", "company",
           "class", "ag", "sa", "nv", "the", "&", "and"}


def company_words(name: str) -> List[str]:
    """Words that name a company in a headline: 'Microsoft Corporation' gives ['Microsoft']."""
    words = [w.strip(",.") for w in str(name or "").split()]
    words = [w for w in words if w and w.lower() not in _SUFFIX and len(w) > 2]
    return [" ".join(words[:2])] if len(words) >= 2 and words[0].lower() in {"applied", "advanced"} else words[:1]


def yahoo_company_words(symbol: str) -> List[str]:
    """The company name of the symbol from Yahoo Finance, as headline words (empty when unknown)."""
    from .covered_call import _yahoo_ticker
    try:
        info = _yahoo_ticker(symbol).info or {}
    except Exception:  # the name is optional
        return []
    return company_words(info.get("shortName") or info.get("longName") or "")
