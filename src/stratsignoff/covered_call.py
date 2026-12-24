"""Covered-call planner: find the call to sell for a 7, 14 or 21 day covered call.

The planner uses all the information that it gets:

* price history: trend (moving averages, ADX), momentum (RSI), performance from
  1 week to 1 year, realized volatility and ATR;
* support and resistance levels: zones of swing highs and lows, volume nodes and
  the 52-week high and low;
* the option chain: bid, ask, implied volatility, open interest and volume;
* known events: the next earnings date and the next ex-dividend date;
* your position: number of shares and cost basis.

Every call gets a score from six parts: income, chance to keep the shares, fit
to the trend, strike against resistance, premium against realized volatility,
and liquidity. The plan gives the best call for each tenor and the best call
overall, with the reasons and the risks to watch.

Without an option chain the planner uses Black-Scholes model prices. Those are
estimates, not quotes. This is a research tool, not investment advice.
"""
from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Sequence, Tuple, Union

import numpy as np
import pandas as pd
from numpy.lib.stride_tricks import sliding_window_view

from .market_calendar import trading_day_on_or_before, trading_days_between
from .scenarios import validate_ohlcv

DateLike = Union[str, date, datetime, pd.Timestamp, None]

CONTRACT_SIZE = 100
TRADING_DAYS = 252
MIN_BARS = 60
DEFAULT_TENORS = (7, 14, 21)
DEFAULT_WEIGHTS: Dict[str, float] = {
    "income": 0.30, "keep": 0.25, "trend_fit": 0.20, "levels": 0.15, "value": 0.05, "liquidity": 0.05,
}
# Target call delta for each trend: sell far from the price in a strong uptrend
# (keep the upside), nearer to the price when the trend is flat or down.
TREND_DELTA: Dict[str, float] = {
    "strong uptrend": 0.15, "uptrend": 0.20, "sideways": 0.30, "downtrend": 0.35, "strong downtrend": 0.35,
}
TREND_FIT_WIDTH = 0.15  # the trend-fit part falls to 0 at this distance from the target delta


# ---------------------------------------------------------------------------- option math
def _ncdf(x: float) -> float:
    return 0.5 * math.erfc(-x / math.sqrt(2.0))


def _d1_d2(spot: float, strike: float, t: float, vol: float, rate: float) -> Tuple[float, float]:
    sq = vol * math.sqrt(t)
    d1 = (math.log(spot / strike) + (rate + 0.5 * vol * vol) * t) / sq
    return d1, d1 - sq


def bs_call(spot: float, strike: float, t: float, vol: float, rate: float = 0.0) -> float:
    """Black-Scholes value of a European call. t in years, vol and rate as decimals."""
    if t <= 0 or vol <= 0:
        return max(spot - strike * math.exp(-rate * max(t, 0.0)), 0.0)
    d1, d2 = _d1_d2(spot, strike, t, vol, rate)
    return spot * _ncdf(d1) - strike * math.exp(-rate * t) * _ncdf(d2)


def call_delta(spot: float, strike: float, t: float, vol: float, rate: float = 0.0) -> float:
    """Black-Scholes delta of a call."""
    if t <= 0 or vol <= 0:
        return 1.0 if spot > strike else 0.0
    return _ncdf(_d1_d2(spot, strike, t, vol, rate)[0])


def prob_above(spot: float, strike: float, t: float, vol: float, rate: float = 0.0) -> float:
    """Risk-neutral chance that the price ends above the strike, N(d2)."""
    if t <= 0 or vol <= 0:
        return 1.0 if spot > strike else 0.0
    return _ncdf(_d1_d2(spot, strike, t, vol, rate)[1])


def implied_vol(price: float, spot: float, strike: float, t: float, rate: float = 0.0) -> Optional[float]:
    """Volatility that gives this call price (bisection). None if no volatility fits."""
    if t <= 0 or price <= 0 or spot <= 0:
        return None
    floor = max(spot - strike * math.exp(-rate * t), 0.0)
    if price <= floor + 1e-9 or price >= spot:
        return None
    lo, hi = 1e-4, 5.0
    if bs_call(spot, strike, t, hi, rate) < price:
        return None
    while hi - lo > 1e-7:
        mid = 0.5 * (lo + hi)
        if bs_call(spot, strike, t, mid, rate) > price:
            hi = mid
        else:
            lo = mid
    return 0.5 * (lo + hi)


# ---------------------------------------------------------------------------- indicators
def _rma(x: np.ndarray, n: int) -> np.ndarray:
    """Wilder moving average. The first n-1 values are NaN."""
    out = np.full(len(x), np.nan)
    if len(x) < n:
        return out
    out[n - 1] = float(np.mean(x[:n]))
    for i in range(n, len(x)):
        out[i] = (out[i - 1] * (n - 1) + x[i]) / n
    return out


def _true_range(h: np.ndarray, lo: np.ndarray, c: np.ndarray) -> np.ndarray:
    prev = np.concatenate([[c[0]], c[:-1]])
    return np.maximum(h - lo, np.maximum(np.abs(h - prev), np.abs(lo - prev)))


def rsi(close, n: int = 14) -> float:
    """Wilder RSI of the last bar."""
    d = np.diff(np.asarray(close, dtype=float))
    up, dn = _rma(np.clip(d, 0, None), n)[-1], _rma(np.clip(-d, 0, None), n)[-1]
    if not (np.isfinite(up) and np.isfinite(dn)):
        return float("nan")
    if dn == 0:
        return 100.0 if up > 0 else 50.0
    return float(100.0 - 100.0 / (1.0 + up / dn))


def atr(high, low, close, n: int = 14) -> float:
    """Wilder average true range of the last bar."""
    h, lo, c = (np.asarray(a, dtype=float) for a in (high, low, close))
    return float(_rma(_true_range(h, lo, c), n)[-1])


def adx(high, low, close, n: int = 14) -> float:
    """Wilder ADX (trend strength, 0-100) of the last bar."""
    h, lo, c = (np.asarray(a, dtype=float) for a in (high, low, close))
    up, dn = h[1:] - h[:-1], lo[:-1] - lo[1:]
    pdm = np.where((up > dn) & (up > 0), up, 0.0)
    mdm = np.where((dn > up) & (dn > 0), dn, 0.0)
    rng = _rma(_true_range(h, lo, c)[1:], n)
    with np.errstate(divide="ignore", invalid="ignore"):
        pdi = 100.0 * _rma(pdm, n) / rng
        mdi = 100.0 * _rma(mdm, n) / rng
        dx = np.where(pdi + mdi > 0, 100.0 * np.abs(pdi - mdi) / (pdi + mdi), 0.0)
    dx = dx[n - 1:]
    return float(_rma(dx, n)[-1]) if len(dx) >= n else float("nan")


def realized_vol(close, n: int) -> Optional[float]:
    """Annualized standard deviation of the last n daily log returns."""
    c = np.asarray(close, dtype=float)
    if len(c) < n + 1:
        return None
    r = np.diff(np.log(c[-(n + 1):]))
    return float(np.std(r, ddof=1) * math.sqrt(TRADING_DAYS))


def _sign(x: float, dead_band: float = 0.0) -> int:
    return 1 if x > dead_band else (-1 if x < -dead_band else 0)


def _swings(x: np.ndarray, k: int, highs: bool) -> List[int]:
    """Bars that are the highest (or lowest) of the k bars on each side."""
    x = np.asarray(x, dtype=float)
    if len(x) < 2 * k + 1:
        return []
    win = sliding_window_view(x, 2 * k + 1)        # row j is the window around bar j + k
    mid = x[k:len(x) - k]
    pivots = np.nonzero(mid >= win.max(axis=1) if highs else mid <= win.min(axis=1))[0] + k
    idx: List[int] = []
    for i in pivots.tolist():
        if idx and i - idx[-1] <= k:  # two pivots on the same swing: keep the extreme one
            j = idx[-1]
            if (highs and x[i] > x[j]) or (not highs and x[i] < x[j]):
                idx[-1] = i
            continue
        idx.append(i)
    return idx


def volume_nodes(high, low, volume, bins: int = 50, top: int = 3) -> List[Tuple[float, float]]:
    """Prices where the most volume traded (volume profile peaks): [(price, share of volume)]."""
    h, lo, v = (np.asarray(a, dtype=float) for a in (high, low, volume))
    p0, p1 = float(lo.min()), float(h.max())
    if p1 <= p0:
        return []
    edges = np.linspace(p0, p1, bins + 1)
    a = np.clip(np.searchsorted(edges, lo, side="right") - 1, 0, bins - 1)
    b = np.clip(np.searchsorted(edges, h, side="right") - 1, 0, bins - 1)
    cols = np.arange(bins)
    share = np.where((cols >= a[:, None]) & (cols <= b[:, None]), (v / (b - a + 1))[:, None], 0.0)
    prof = np.cumsum(share, axis=0)[-1]  # bar by bar, in order: the same sums as a loop
    total = prof.sum()
    if total <= 0:
        return []
    peaks = [i for i in range(1, bins - 1)
             if prof[i] >= prof[i - 1] and prof[i] >= prof[i + 1] and prof[i] >= 1.25 * prof.mean()]
    chosen: List[int] = []
    for i in sorted(peaks, key=lambda i: -prof[i]):
        if all(abs(i - j) >= 3 for j in chosen):
            chosen.append(i)
        if len(chosen) == top:
            break
    centers = (edges[:-1] + edges[1:]) / 2.0
    return [(float(centers[i]), float(prof[i] / total)) for i in chosen]


# ---------------------------------------------------------------------------- data
_CHAIN_ALIASES = {
    "expiration": ("expiration", "expiry", "expiration_date", "expiry_date", "exp", "exp_date"),
    "strike": ("strike", "strike_price"),
    "type": ("type", "option_type", "right", "cp", "call_put", "put_call"),
    "bid": ("bid", "bid_price"),
    "ask": ("ask", "ask_price", "offer"),
    "last": ("last", "last_price", "lastPrice", "mark"),
    "iv": ("iv", "implied_volatility", "impliedVolatility", "implied_vol"),
    "open_interest": ("open_interest", "openInterest", "oi"),
    "volume": ("volume",),
}


def _key(name) -> str:
    return re.sub(r"[^a-z0-9]", "", str(name).lower())


def _to_date(x: DateLike) -> Optional[date]:
    if x is None or (isinstance(x, float) and math.isnan(x)) or x == "":
        return None
    if isinstance(x, datetime):
        return x.date()
    if isinstance(x, date):
        return x
    return pd.Timestamp(x).date()


def load_prices(source) -> pd.DataFrame:
    """Daily prices from a CSV path or a DataFrame: [date,] open, high, low, close[, volume]."""
    df = pd.read_csv(source) if isinstance(source, str) else pd.DataFrame(source).copy()
    if isinstance(df.index, pd.DatetimeIndex):
        df = df.reset_index()
    df.columns = [str(c).strip().lower() for c in df.columns]
    missing = {"open", "high", "low", "close"} - set(df.columns)
    if missing:
        raise ValueError(f"price data is missing columns: {sorted(missing)}")
    out = pd.DataFrame({k: pd.to_numeric(df[k], errors="coerce") for k in ("open", "high", "low", "close")})
    out["volume"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0.0) if "volume" in df else 1.0
    date_col = next((c for c in ("date", "datetime", "timestamp", "time", "index") if c in df.columns), None)
    if date_col is not None:
        d = pd.to_datetime(df[date_col])
        if d.dt.tz is not None:
            d = d.dt.tz_localize(None)
        out.insert(0, "date", d.dt.normalize())
        out = out.dropna(subset=["date"]).sort_values("date").drop_duplicates("date", keep="last")
    out = out.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)
    if out.empty:
        raise ValueError("price data has no rows")
    try:
        validate_ohlcv(out)
    except AssertionError as exc:
        raise ValueError("price data failed the OHLC sanity test: " + str(exc).replace("scenario has", "a bar has")) from exc
    return out


def load_option_chain(source) -> pd.DataFrame:
    """Call quotes from a CSV path or a DataFrame.

    Columns (any case, common broker names accepted): expiration, strike, bid, ask,
    and optional type, last, iv, open_interest, volume. Rows with type put are dropped.
    """
    df = pd.read_csv(source) if isinstance(source, str) else pd.DataFrame(source).copy()
    keys = {_key(c): c for c in df.columns}
    cols: Dict[str, str] = {}
    for std, names in _CHAIN_ALIASES.items():
        for n in names:
            if _key(n) in keys:
                cols[std] = keys[_key(n)]
                break
    if "expiration" not in cols or "strike" not in cols:
        raise ValueError("option chain needs the columns expiration and strike")
    if not ({"bid", "ask"} <= set(cols) or "last" in cols):
        raise ValueError("option chain needs bid and ask columns (or a last column)")
    if "type" in cols:
        df = df[df[cols["type"]].astype(str).str.strip().str.lower().str[:1] == "c"]
    out = pd.DataFrame({"expiration": pd.to_datetime(df[cols["expiration"]]).dt.date})
    for k in ("strike", "bid", "ask", "last", "iv", "open_interest", "volume"):
        out[k] = pd.to_numeric(df[cols[k]], errors="coerce") if k in cols else np.nan
    if out["iv"].notna().any() and out["iv"].median() > 3:  # given in percent
        out["iv"] = out["iv"] / 100.0
    return out.dropna(subset=["expiration", "strike"]).reset_index(drop=True)


def _strike_step(price: float) -> float:
    for limit, step in ((25, 0.5), (150, 1.0), (500, 2.5), (1000, 5.0)):
        if price < limit:
            return step
    return 10.0


def _nearest_friday(d: date) -> date:
    back, fwd = (d.weekday() - 4) % 7, (4 - d.weekday()) % 7
    return d - timedelta(days=back) if back < fwd else d + timedelta(days=fwd)


def _ex_div_spot(spot: float, as_of: date, exp: date, ex_div: Optional[date], dividend: float, rate: float) -> float:
    """Spot less the present value of a dividend paid before expiration."""
    if ex_div is not None and dividend > 0 and as_of < ex_div <= exp:
        return spot - dividend * math.exp(-rate * (ex_div - as_of).days / 365.0)
    return spot


def _atm_iv(rows: pd.DataFrame, spot: float, as_of: date, exp: date, ex_div: Optional[date], dividend: float,
            rate: float) -> Optional[float]:
    """Implied volatility of the call with the strike nearest to the price (from the bid/ask mid)."""
    rows = rows[(rows["bid"] > 0) & (rows["ask"] >= rows["bid"])]
    if rows.empty:
        return None
    row = rows.iloc[int((rows["strike"] - spot).abs().to_numpy().argmin())]
    s_eff = _ex_div_spot(spot, as_of, exp, ex_div, dividend, rate)
    return implied_vol((row["bid"] + row["ask"]) / 2.0, s_eff, float(row["strike"]), (exp - as_of).days / 365.0, rate)


def model_chain(spot: float, as_of: DateLike, tenors: Sequence[int] = DEFAULT_TENORS, vol: float = 0.25,
                rate: float = 0.04, ex_dividend: DateLike = None, dividend: float = 0.0) -> pd.DataFrame:
    """Black-Scholes call prices on the Friday nearest to each tenor (the trading day before it when the
    Friday is a market holiday). Estimates, not quotes."""
    as_of_d, ex_d = _to_date(as_of), _to_date(ex_dividend)
    step, rows, seen = _strike_step(spot), [], set()
    for tenor in tenors:
        friday = _nearest_friday(as_of_d + timedelta(days=int(tenor)))
        exp = trading_day_on_or_before(friday)
        if exp <= as_of_d:
            exp = trading_day_on_or_before(friday + timedelta(days=7))
        if exp in seen:
            continue
        seen.add(exp)
        t = (exp - as_of_d).days / 365.0
        s_eff = _ex_div_spot(spot, as_of_d, exp, ex_d, dividend, rate)
        k, top = math.floor(spot * 0.97 / step) * step, spot * (1 + 3 * vol * math.sqrt(t))
        while k <= top:
            px = round(bs_call(s_eff, k, t, vol, rate), 2)
            rows.append({"expiration": exp, "strike": round(k, 2), "bid": px, "ask": px, "last": px, "iv": vol,
                         "open_interest": np.nan, "volume": np.nan})
            k += step
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------- stock view
@dataclass
class PriceLevel:
    """A support or resistance zone."""

    price: float
    kind: str              # "resistance" (above the price) or "support" (below the price)
    touches: int           # swing highs and lows in the zone
    strength: int          # touches + 1 for each confirmation (volume node, 52-week high or low)
    sources: List[str]
    last_seen: str = ""    # date of the last swing in the zone

    @property
    def strong(self) -> bool:
        return self.strength >= 2

    def describe(self) -> str:
        parts = [f"{self.touches} touch" + ("es" if self.touches != 1 else "")] if self.touches else []
        return ", ".join(parts + [s for s in self.sources if s != "swing"])

    def to_dict(self) -> dict:
        return {**asdict(self), "price": round(self.price, 4), "strong": self.strong}


def find_levels(prices, spot: Optional[float] = None, lookback: int = TRADING_DAYS, swing: int = 5) -> List[PriceLevel]:
    """Support and resistance zones from swing highs and lows, volume nodes and the 52-week high and low."""
    df = load_prices(prices).tail(lookback).reset_index(drop=True)
    h, lo, c, v = (df[k].to_numpy(dtype=float) for k in ("high", "low", "close", "volume"))
    dates = [str(d.date()) for d in df["date"]] if "date" in df else None
    return _levels(h, lo, c, v, spot=spot, swing=swing, dates=dates)


def _levels(h: np.ndarray, lo: np.ndarray, c: np.ndarray, v: np.ndarray, spot: Optional[float] = None, swing: int = 5,
            dates: Optional[Sequence[str]] = None) -> List[PriceLevel]:
    """``find_levels`` on arrays of the bars to use, oldest first (the last 252 bars or fewer)."""
    n = len(c)
    spot = float(c[-1]) if spot is None else float(spot)
    tol = max(0.5 * atr(h, lo, c), 0.004 * spot)  # half-width of a zone

    def stamp(i: int) -> str:
        return dates[i] if dates is not None else f"{n - 1 - i} bars ago"

    def zone_price(z: dict) -> float:
        if not z["swings"]:
            return z["anchor"]
        if z.get("n") != len(z["swings"]):  # the mean changes only when a swing joins the zone
            z["mean"], z["n"] = float(np.mean(z["swings"])), len(z["swings"])
        return z["mean"]

    zones: List[dict] = []
    pts = sorted([(float(h[i]), i) for i in _swings(h, swing, True)] + [(float(lo[i]), i) for i in _swings(lo, swing, False)])
    for p, i in pts:
        if zones and zones[-1]["swings"] and abs(p - zone_price(zones[-1])) <= tol:
            zones[-1]["swings"].append(p)
            zones[-1]["bars"].append(i)
        else:
            zones.append({"swings": [p], "bars": [i], "sources": ["swing"], "anchor": p})

    def confirm(price: float, source: str, bar: Optional[int] = None) -> None:
        near = [z for z in zones if abs(zone_price(z) - price) <= tol]
        if near:
            z = min(near, key=lambda z: abs(zone_price(z) - price))
            if source not in z["sources"]:
                z["sources"].append(source)
        else:
            zones.append({"swings": [], "bars": [bar] if bar is not None else [], "sources": [source], "anchor": price})

    span = "52-week" if n >= TRADING_DAYS - 2 else f"{n}-day"
    confirm(float(h.max()), f"{span} high", int(h.argmax()))
    confirm(float(lo.min()), f"{span} low", int(lo.argmin()))
    for price, _share in volume_nodes(h, lo, v):
        confirm(price, "volume node")

    levels = []
    for z in zones:
        price = zone_price(z)
        touches = len(z["swings"])
        bonus = sum(1 for s in z["sources"] if s != "swing")
        levels.append(PriceLevel(price=price, kind="resistance" if price > spot else "support", touches=touches,
                                 strength=touches + bonus, sources=list(z["sources"]),
                                 last_seen=stamp(max(z["bars"])) if z["bars"] else ""))
    return sorted(levels, key=lambda lv: lv.price)


@dataclass
class StockView:
    """Trend, performance, volatility and support/resistance of the stock on one date."""

    symbol: str
    as_of: str
    spot: float
    bars: int
    returns: Dict[str, float]
    sma20: float
    sma50: float
    sma200: Optional[float]
    rsi14: float
    adx14: float
    atr14: float
    hv20: float
    hv60: Optional[float]
    high_52w: float
    low_52w: float
    range_label: str
    trend: str
    signals: Dict[str, int]
    levels: List[PriceLevel] = field(default_factory=list)
    range_position: Optional[float] = None
    target_delta: float = 0.25
    target_reasons: List[str] = field(default_factory=list)
    candles: dict = field(default_factory=dict)  # the candle check of the pattern book on the last bar (summary)
    candle_note: str = ""                        # the candle bias that moved the target delta, if any

    @property
    def hv(self) -> float:
        """Realized volatility: average of the 20-day and 60-day values."""
        return (self.hv20 + self.hv60) / 2.0 if self.hv60 else self.hv20

    def resistance(self, strong_only: bool = True) -> List[PriceLevel]:
        """Levels above the price, nearest first."""
        return [lv for lv in self.levels if lv.price > self.spot and (lv.strong or not strong_only)]

    def support(self, strong_only: bool = True) -> List[PriceLevel]:
        """Levels below the price, nearest first."""
        out = [lv for lv in self.levels if lv.price < self.spot and (lv.strong or not strong_only)]
        return sorted(out, key=lambda lv: -lv.price)

    def nearest_resistance(self) -> Optional[PriceLevel]:
        r = self.resistance()
        return r[0] if r else None

    def nearest_support(self) -> Optional[PriceLevel]:
        s = self.support()
        return s[0] if s else None

    def trend_text(self) -> str:
        ups = sum(1 for x in self.signals.values() if x > 0)
        downs = sum(1 for x in self.signals.values() if x < 0)
        n = len(self.signals)
        if "up" in self.trend:
            return f"{ups} of {n} signals up"
        if "down" in self.trend:
            return f"{downs} of {n} signals down"
        return f"mixed signals ({ups} up, {downs} down)"

    def to_dict(self) -> dict:
        d = asdict(self)
        d["levels"] = [lv.to_dict() for lv in self.levels]
        d["hv"] = self.hv
        return _rounded(d)


def _target_delta(trend: str, rsi14: float, range_position: Optional[float], candle_adj: float = 0.0,
                  candle_reason: str = "") -> Tuple[float, List[str]]:
    base = TREND_DELTA[trend]
    reasons, adj = [f"{trend} {base:.2f}"], 0.0
    if rsi14 >= 70:
        adj += 0.05
        reasons.append("RSI overbought +0.05")
    elif rsi14 <= 30:
        adj -= 0.05
        reasons.append("RSI oversold -0.05")
    if range_position is not None and range_position >= 0.8:
        adj += 0.05
        reasons.append("price near resistance +0.05")
    elif range_position is not None and range_position <= 0.2:
        adj -= 0.05
        reasons.append("price near support -0.05")
    if candle_adj:
        adj += candle_adj
        reasons.append(candle_reason)
    return round(min(max(base + adj, 0.10), 0.45), 2), reasons


def analyze_stock(prices, symbol: str = "", as_of: DateLike = None, candles: bool = True) -> StockView:
    """Trend, momentum, performance, volatility, support/resistance and candle signals from daily prices.

    With a date column, rows after ``as_of`` are dropped, so a past date never sees later prices. With
    ``candles``, the candle check of the pattern book moves the target delta by 0.05 when it gives a bias.
    """
    df = load_prices(prices)
    as_of_d = _to_date(as_of)
    if "date" in df:
        if as_of_d is not None:
            df = df[df["date"].dt.date <= as_of_d].reset_index(drop=True)
        else:
            as_of_d = df["date"].iloc[-1].date()
    if len(df) < MIN_BARS:
        raise ValueError(f"need at least {MIN_BARS} daily bars of prices, got {len(df)}")
    h, lo, c = (df[k].to_numpy(dtype=float) for k in ("high", "low", "close"))
    n, spot = len(c), float(c[-1])
    returns = {lab: float(c[-1] / c[-1 - k] - 1.0)
               for lab, k in (("1W", 5), ("1M", 21), ("3M", 63), ("6M", 126), ("1Y", 252)) if n > k}
    sma20, sma50, sma50_prev = float(c[-20:].mean()), float(c[-50:].mean()), float(c[-60:-10].mean())
    sma200 = float(c[-200:].mean()) if n >= 200 else None
    band = 0.0005 * spot  # differences smaller than 0.05% of the price count as flat
    signals = {"price above SMA20": _sign(spot - sma20, band), "SMA20 above SMA50": _sign(sma20 - sma50, band),
               "SMA50 rising": _sign(sma50 - sma50_prev, band)}
    if sma200 is not None:
        signals["SMA50 above SMA200"] = _sign(sma50 - sma200, band)
    else:
        signals["3-month return positive"] = _sign(returns.get("3M", c[-1] / c[0] - 1.0), 0.005)
    adx14 = adx(h, lo, c)
    score, slope = sum(signals.values()), signals["SMA50 rising"]
    if score >= 2 and slope > 0:  # a trend needs a rising (or falling) 50-day average
        trend = "strong uptrend" if score == len(signals) and adx14 >= 25 else "uptrend"
    elif score <= -2 and slope < 0:
        trend = "strong downtrend" if score == -len(signals) and adx14 >= 25 else "downtrend"
    else:
        trend = "sideways"
    year = df.tail(TRADING_DAYS)
    view = StockView(symbol=symbol, as_of=str(as_of_d) if as_of_d else "", spot=spot, bars=n, returns=returns,
                     sma20=sma20, sma50=sma50, sma200=sma200, rsi14=rsi(c), adx14=adx14, atr14=atr(h, lo, c),
                     hv20=realized_vol(c, 20), hv60=realized_vol(c, 60),
                     high_52w=float(year["high"].max()), low_52w=float(year["low"].min()),
                     range_label="52-week range" if len(year) >= TRADING_DAYS - 2 else f"{len(year)}-day range",
                     trend=trend, signals=signals, levels=find_levels(df, spot=spot))
    r, s = view.nearest_resistance(), view.nearest_support()
    if r is not None and s is not None:
        view.range_position = (spot - s.price) / (r.price - s.price)
    candle_adj = 0.0
    if candles:
        from .candle_check import CandleTimeline  # late import: candle_check.py imports this module
        chk = CandleTimeline(df, symbol=symbol).check(levels=view.levels)
        view.candles = chk.summary("sell-call")
        if chk.bias != "neutral":  # bearish candles: a nearer strike; bullish candles: a farther strike
            candle_adj = 0.05 if chk.bias == "bearish" else -0.05
            lead = chk.lead()
            view.candle_note = f"candles {chk.bias}" + (f": {lead.label()}" if lead else "") + f" {candle_adj:+.2f}"
    view.target_delta, view.target_reasons = _target_delta(trend, view.rsi14, view.range_position, candle_adj,
                                                           view.candle_note)
    return view


# ---------------------------------------------------------------------------- calls and plan
@dataclass
class CallCandidate:
    """One call that you can sell against your shares, with its metrics and score."""

    tenor: int
    expiration: str
    dte: int
    strike: float
    bid: float
    ask: float
    mid: float
    fill: float              # expected sale price: between the bid and the mid
    iv: float
    iv_source: str           # "quote mid" (solved from bid/ask), "quote iv", "realized" or "model"
    delta: float
    p_keep: float            # risk-neutral chance that the call expires worthless
    p_touch: float           # approximate chance that the price touches the strike before expiration
    premium_yield: float     # (fill - fee) / price
    annual_yield: float      # premium_yield * 365 / dte
    if_called: float         # (fill - fee + strike - price) / price
    upside_cap: float        # (strike - price) / price
    breakeven: float
    fair_value: float        # call value at realized volatility
    edge: float              # fill - fair_value
    spread_pct: Optional[float]
    open_interest: Optional[float]
    volume: Optional[float]
    flags: List[str] = field(default_factory=list)
    components: Dict[str, float] = field(default_factory=dict)
    score: float = 0.0

    def to_dict(self) -> dict:
        return _rounded(asdict(self))


def _rounded(obj):
    if isinstance(obj, float):
        return None if not math.isfinite(obj) else round(obj, 4)
    if isinstance(obj, dict):
        return {k: _rounded(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_rounded(v) for v in obj]
    return obj


def _clip(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return float(min(max(x, lo), hi))


def _num(x) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


@dataclass
class CoveredCallPlan:
    """Result of ``pick_covered_call``: the stock view, every scored call and the best ones."""

    view: StockView
    source: str                       # "quotes" or "model"
    chain_label: str
    contracts: int
    params: Dict[str, object]
    events: Dict[str, object]
    candidates: List[CallCandidate]
    best_by_tenor: Dict[int, CallCandidate]
    best: Optional[CallCandidate]
    excluded: Dict[str, int]
    notes: List[str]

    # ---- explanations
    def why(self) -> List[str]:
        b, v = self.best, self.view
        if b is None:
            return []
        out = []
        r = v.nearest_resistance()
        if r is None:
            out.append("no strong resistance level above the price: the strike comes from the trend and delta")
        elif b.strike >= r.price:
            out.append(f"strike {b.strike:g} is at or above resistance {r.price:.2f} ({r.describe()})")
        else:
            out.append(f"strike {b.strike:g} is below resistance {r.price:.2f}: a rise to that level puts the call in the money")
        gap = b.delta - v.target_delta
        rel = "close to" if abs(gap) <= 0.05 else ("above" if gap > 0 else "below")
        out.append(f"delta {b.delta:.2f} is {rel} the target {v.target_delta:.2f} for this {v.trend}")
        basis = "model prices" if self.source == "model" else "option prices"
        out.append(f"{b.p_keep:.0%} chance (from {basis}) that the call expires worthless and you keep the shares")
        out.append(f"premium {b.fill:.2f} is {b.premium_yield:.2%} of the price in {b.dte} days "
                   f"({b.annual_yield:.1%} a year after fees)")
        out.append(f"if the shares are called away: {b.if_called:+.2%} (premium plus the gain to the strike)")
        if self.source == "quotes":
            ratio = b.iv / v.hv if v.hv else float("nan")
            word = "rich" if ratio >= 1.1 else ("cheap" if ratio <= 0.9 else "fair")
            out.append(f"implied volatility {b.iv:.1%} against realized {v.hv:.1%}: the premium is {word}")
            if b.spread_pct is not None:
                oi = f", open interest {b.open_interest:,.0f}" if b.open_interest is not None else ""
                out.append(f"bid-ask spread {b.spread_pct:.1%} of the mid price{oi}")
        return out

    def watch(self) -> List[str]:
        b, v = self.best, self.view
        if b is None:
            return []
        out = []
        s, r = v.nearest_support(), v.nearest_resistance()
        out.append(f"breakeven {b.breakeven:.2f}" + (f", nearest support level {s.price:.2f} ({s.describe()})" if s else ""))
        if r is not None:
            out.append(f"a close above {r.price:.2f} breaks the resistance: assignment becomes more likely")
        e, x, d = self.events.get("earnings"), self.events.get("ex_dividend"), self.events.get("dividend") or 0.0
        if "earnings" in b.flags:
            out.append(f"earnings on {e} come before expiration: a price gap can jump past the strike "
                       f"(score x{self.params['earnings_penalty']})")
        if "IV jump" in b.flags:
            out.append("implied volatility jumps at this expiration: the market expects an event before it "
                       f"(score x{self.params['earnings_penalty']})")
        if "ex-div" in b.flags:
            out.append(f"ex-dividend on {x} ({d:.2f} a share): if the call is in the money before that date, "
                       "early assignment can take the shares and the dividend")
        if "wide spread" in b.flags:
            out.append("wide bid-ask spread: use a limit order, never a market order")
        if "low OI" in b.flags:
            out.append("low open interest: the order can be slow to fill")
        later = [f"{name} {day}" for name, day, flag in (("ex-dividend date", x, "ex-div"), ("earnings", e, "earnings"))
                 if day and flag not in b.flags and day > b.expiration]
        if later:
            out.append(f"the call expires before the {' and the '.join(later)}")
        if "down" in v.trend:
            out.append("the trend is down: the premium is only a small cushion against a fall in the price")
        return out

    # ---- outputs
    def order(self) -> Optional[dict]:
        """The best call as an order for ``stratsignoff check-order`` (OCC option symbol)."""
        b = self.best
        if b is None:
            return None
        und = (self.view.symbol or "STOCK").upper()
        root = re.sub(r"[^A-Z0-9]", "", und)[:6] or "STOCK"
        exp = date.fromisoformat(b.expiration)
        occ = f"{root}{exp:%y%m%d}C{int(round(b.strike * 1000)):08d}"
        return {"symbol": occ, "side": "sell", "qty": self.contracts, "price": round(b.fill, 2),
                "asset_class": "option", "option_type": "call", "underlying": und}

    def to_dict(self) -> dict:
        return {
            "symbol": self.view.symbol, "as_of": self.view.as_of, "source": self.source, "chain": self.chain_label,
            "contracts": self.contracts, "params": _rounded(self.params), "events": _rounded(self.events),
            "view": self.view.to_dict(),
            "best": self.best.to_dict() if self.best else None,
            "best_by_tenor": {str(k): c.to_dict() for k, c in self.best_by_tenor.items()},
            "why": self.why(), "watch": self.watch(), "order": self.order(),
            "excluded": dict(self.excluded), "notes": list(self.notes),
            "candidates": [c.to_dict() for c in self.candidates],
        }

    def report(self, top: int = 3) -> str:
        v, model = self.view, self.source == "model"
        lines = [f"Covered call plan for {v.symbol or 'the stock'} on {v.as_of}"]
        src = "model prices (no quotes)" if model else f"quotes from {self.chain_label or 'the option chain'}"
        lines.append(f"Price {v.spot:.2f} | {self.contracts} contract{'s' if self.contracts != 1 else ''} "
                     f"({self.contracts * CONTRACT_SIZE} shares) | {src}")
        lines += ["", "STOCK VIEW"]
        lines.append(f"  Trend          {v.trend}: {v.trend_text()}, ADX {v.adx14:.1f}")
        tag = " (overbought)" if v.rsi14 >= 70 else (" (oversold)" if v.rsi14 <= 30 else "")
        lines.append(f"  Momentum       RSI(14) {v.rsi14:.1f}{tag}")
        lines.append("  Performance    " + "   ".join(f"{k} {x:+.1%}" for k, x in v.returns.items()))
        vol = f"realized 20d {v.hv20:.1%}" + (f", 60d {v.hv60:.1%}" if v.hv60 else "")
        lines.append(f"  Volatility     {vol} | ATR(14) {v.atr14:.2f} ({v.atr14 / v.spot:.1%})")
        lines.append(f"  {v.range_label:<15}{v.low_52w:.2f} - {v.high_52w:.2f} (price is {v.spot / v.high_52w - 1:+.1%} from the high)")
        lines.append(f"  Averages       SMA20 {v.sma20:.2f} | SMA50 {v.sma50:.2f}" + (f" | SMA200 {v.sma200:.2f}" if v.sma200 else ""))

        def lv_text(levels: List[PriceLevel]) -> str:
            return " | ".join(f"{lv.price:.2f} ({lv.describe()})" for lv in levels[:3]) or "none with 2 or more touches"

        lines.append(f"  Resistance     {lv_text(v.resistance())}")
        lines.append(f"  Support        {lv_text(v.support())}")
        if self.params.get("candles", True) and v.candles:
            c = v.candles
            rank = {"counted": 0, "same event": 1, "failed": 2, "contested": 3}
            order = sorted(c["signals"], key=lambda x: (rank.get(x["status"], 4), -x["weight"], -x["bar"]))
            sigs = [f"{x['name']} {x['date']} ({_signal_state(x)})" for x in order[:4]]
            more = f" (+{len(order) - 4} more)" if len(order) > 4 else ""
            lines.append(f"  Candles        {c['bias']}, score {c['score']:+.1f}"
                         + (": " + "; ".join(sigs) + more if sigs else ": no signal in the last 3 bars"))
        lines.append(f"  Target delta   {v.target_delta:.2f} ({', '.join(v.target_reasons)})")
        if self.candidates:
            lines += ["", f"CALLS (best {top} for each tenor; * = best for the tenor, >> = best overall)"]
            lines.append(f"   {'Tenor':<6}{'Expiration':<12}{'DTE':>4}{'Strike':>9}{'Bid':>7}{'Ask':>7}{'Fill':>7}{'Delta':>7}"
                         f"{'Keep':>6}{'Yield/yr':>10}{'If called':>11}{'Score':>7}  Flags")
        for tenor in sorted(self.best_by_tenor):
            rows = sorted((c for c in self.candidates if c.tenor == tenor), key=lambda c: -c.score)[:top]
            for c in rows:
                mark = ">>" if c is self.best else ("*" if c is self.best_by_tenor[tenor] else "")
                bid, ask = ("-", "-") if model else (f"{c.bid:.2f}", f"{c.ask:.2f}")
                lines.append(f"{mark:<3}{str(c.tenor) + 'd':<6}{c.expiration:<12}{c.dte:>4}{c.strike:>9.2f}{bid:>7}{ask:>7}"
                             f"{c.fill:>7.2f}{c.delta:>7.2f}{c.p_keep:>6.0%}{c.annual_yield:>10.1%}{c.if_called:>+11.1%}"
                             f"{c.score:>7.3f}  {', '.join(c.flags)}".rstrip())
        lines.append("")
        b = self.best
        if b is None:
            lines.append("NO CALL PASSES THE FILTERS: change --cost-basis, --max-delta, --min-open-interest or --tenors.")
        else:
            income = (b.fill * CONTRACT_SIZE - self.params["fee"]) * self.contracts
            lines.append(f"BEST: sell {self.contracts} {v.symbol or 'stock'} {b.expiration} {b.strike:g} call, "
                         f"limit {b.fill:.2f} (income about ${income:,.2f} after fees)")
            lines.append("  Why")
            lines += [f"    - {s}" for s in self.why()]
            lines.append("  Watch")
            lines += [f"    - {s}" for s in self.watch()]
        notes = list(self.notes)
        if self.excluded:
            parts = ", ".join(f"{n} {k}" for k, n in sorted(self.excluded.items(), key=lambda kv: -kv[1]))
            notes.append(f"Filters removed {sum(self.excluded.values())} calls: {parts}.")
        if notes:
            lines += ["", "NOTES"] + [f"  - {s}" for s in notes]
        lines += ["", "Keep = chance from option prices that the call expires worthless. It is not a forecast.",
                  "This is a research tool, not investment advice."]
        return "\n".join(lines)


def _signal_state(x: dict) -> str:
    if x["status"] in ("failed", "contested", "same event"):
        return x["status"]
    state = "confirmed" if x["confirmed"] else "not confirmed yet"
    return state + (f", at {x['level']}" if x["level"] else "")


def pick_covered_call(prices, chain=None, *, symbol: str = "", as_of: DateLike = None,
                      tenors: Sequence[int] = DEFAULT_TENORS, shares: int = 100, cost_basis: Optional[float] = None,
                      earnings: DateLike = None, ex_dividend: DateLike = None, dividend: Optional[float] = 0.0,
                      rate: float = 0.04, iv: Optional[float] = None, fee: float = 0.65, max_delta: float = 0.50,
                      min_delta: float = 0.05, min_premium: float = 0.05, min_open_interest: float = 10,
                      max_spread: float = 0.50, fill_haircut: float = 0.25, earnings_penalty: float = 0.75,
                      weights: Optional[Dict[str, float]] = None, chain_label: Optional[str] = None,
                      candles: bool = True) -> CoveredCallPlan:
    """Score every call for each tenor and return the plan with the best call.

    prices: CSV path or DataFrame of daily prices. chain: CSV path or DataFrame of call
    quotes, or None for Black-Scholes model prices. Dates are 'YYYY-MM-DD' strings or dates.
    With ``candles``, a reversal pattern of the last 3 bars at a strong level moves the target delta.
    """
    if shares < CONTRACT_SIZE:
        raise ValueError("a covered call needs at least 100 shares")
    contracts = int(shares // CONTRACT_SIZE)
    view = analyze_stock(prices, symbol=symbol, as_of=as_of, candles=candles)
    as_of_d = _to_date(as_of) or _to_date(view.as_of)
    if as_of_d is None:
        raise ValueError("the prices have no date column: give the analysis date (as_of, --as-of)")
    view.as_of = str(as_of_d)
    spot, hv = view.spot, view.hv
    earn_d, exd_d, dividend = _to_date(earnings), _to_date(ex_dividend), float(dividend or 0.0)
    w = {**DEFAULT_WEIGHTS, **(weights or {})}
    if set(w) != set(DEFAULT_WEIGHTS):
        raise ValueError(f"unknown weights: {sorted(set(w) - set(DEFAULT_WEIGHTS))}")
    notes: List[str] = []

    if chain is None:
        vol = float(iv) if iv else hv
        table = model_chain(spot, as_of_d, tenors, vol, rate, exd_d, dividend)
        source = "model"
        why_vol = "your volatility" if iv else "average of 20-day and 60-day realized volatility"
        notes.append(f"No option quotes: prices are Black-Scholes estimates with volatility {vol:.1%} ({why_vol}) "
                     f"and rate {rate:.1%}, on the Friday nearest to each tenor (the trading day before it when the Friday is a market holiday). "
                     "After a large move, the realized volatility can be much higher than the implied volatility of the "
                     "market, and then these prices are too high. Get real quotes before you trade.")
    else:
        table = load_option_chain(chain)
        source = "quotes"
    if table.empty:
        table = pd.DataFrame(columns=["expiration", "strike", "bid", "ask", "last", "iv", "open_interest", "volume"])
    table = table[table["expiration"] > as_of_d]

    # one expiration for each tenor
    exps = sorted(set(table["expiration"]))
    tenor_exp: Dict[int, date] = {}
    for tenor in tenors:
        if not exps:
            notes.append("The option chain has no expiration after the analysis date.")
            break
        best_e = min(exps, key=lambda e: (abs((e - as_of_d).days - tenor), (e - as_of_d).days))
        dte = (best_e - as_of_d).days
        if abs(dte - tenor) > max(3, round(0.3 * tenor)):
            notes.append(f"No expiration near {tenor} days (nearest: {best_e}, {dte} days): the {tenor}-day tenor is not used.")
        elif best_e in tenor_exp.values():
            notes.append(f"The {tenor}-day tenor has the same expiration ({best_e}) as a shorter tenor: it is not shown twice.")
        else:
            tenor_exp[tenor] = best_e

    jumps: Dict[date, Tuple[float, float]] = {}
    if source == "quotes":
        atm = {e: _atm_iv(table[table["expiration"] == e], spot, as_of_d, e, exd_d, dividend, rate) for e in exps}
        for e in tenor_exp.values():
            before = [x for x in exps if x < e and (x - as_of_d).days >= 5 and atm.get(x)]
            if not (before and atm.get(e)):
                continue
            p = before[-1]
            # Compare the variance for each trading day: weekends and holidays have no trading, so the
            # quoted (calendar-day) volatility of short expirations is not comparable without this step.
            n_p, n_f = trading_days_between(as_of_d, p), trading_days_between(p, e)
            w_p, w_e = atm[p] ** 2 * (p - as_of_d).days / 365.0, atm[e] ** 2 * (e - as_of_d).days / 365.0
            if n_p < 1 or n_f < 1 or w_e <= w_p:
                continue
            daily_p, daily_f = w_p / n_p, (w_e - w_p) / n_f
            if daily_f > 1.44 * daily_p:  # the forward volatility is more than 1.2 x the volatility before
                fwd = math.sqrt(daily_f * TRADING_DAYS)
                jumps[e] = (atm[p], atm[e])
                if earn_d is not None and p < earn_d <= e:
                    continue  # the earnings date explains the jump
                notes.append(f"Implied volatility jumps at {e}: from {p} to {e} the market prices {fwd:.1%} "
                             f"volatility for each trading day, against {math.sqrt(daily_p * TRADING_DAYS):.1%} "
                             f"before {p} (at-the-money {atm[p]:.1%} -> {atm[e]:.1%}). The market expects an event "
                             "(for example earnings) before that date.")

    excluded: Counter = Counter()
    cands: List[CallCandidate] = []
    for tenor, exp in tenor_exp.items():
        dte = (exp - as_of_d).days
        t = dte / 365.0
        s_eff = _ex_div_spot(spot, as_of_d, exp, exd_d, dividend, rate)
        flags_exp = []
        if earn_d is not None and as_of_d < earn_d <= exp:
            flags_exp.append("earnings")
        if exd_d is not None and dividend > 0 and as_of_d < exd_d <= exp:
            flags_exp.append("ex-div")
        if exp in jumps and "earnings" not in flags_exp:
            flags_exp.append("IV jump")
        for row in table[table["expiration"] == exp].sort_values("strike").itertuples(index=False):
            k = float(row.strike)
            bid, ask, last = _num(row.bid), _num(row.ask), _num(row.last)
            spread = None
            if source == "model":
                mid = fill = bid or 0.0
            elif bid is not None and ask is not None and bid > 0 and ask >= bid:
                mid = (bid + ask) / 2.0
                fill = max(round(mid - fill_haircut * (ask - bid), 2), bid)
                spread = (ask - bid) / mid
            elif bid is None and ask is None and last is not None and last > 0:
                mid = fill = last
            else:
                excluded["no bid (you cannot sell)"] += 1
                continue
            if source == "model":
                vol_i, iv_src = float(row.iv), "model"
            else:
                vol_i, iv_src = implied_vol(mid, s_eff, k, t, rate), "quote mid"
                q_iv = _num(row.iv)
                if vol_i is None and q_iv is not None and 0.01 < q_iv < 5:
                    vol_i, iv_src = q_iv, "quote iv"
                if vol_i is None:
                    vol_i, iv_src = hv, "realized"
            delta = call_delta(s_eff, k, t, vol_i, rate)
            oi = _num(row.open_interest)
            if delta > max_delta:
                excluded["delta above the maximum"] += 1
            elif delta < min_delta:
                excluded["delta below the minimum"] += 1
            elif fill < min_premium:
                excluded["premium below the minimum"] += 1
            elif cost_basis is not None and k < cost_basis:
                excluded["strike below your cost basis"] += 1
            elif spread is not None and spread > max_spread:
                excluded["bid-ask spread too wide"] += 1
            elif source == "quotes" and oi is not None and oi < min_open_interest:
                excluded["open interest too low"] += 1
            else:
                p_itm = prob_above(s_eff, k, t, vol_i, rate)
                net = fill - fee / CONTRACT_SIZE
                fair = bs_call(s_eff, k, t, hv, rate)
                flags = list(flags_exp)
                if spread is not None and spread > 0.15:
                    flags.append("wide spread")
                if source == "quotes" and oi is not None and oi < 100:
                    flags.append("low OI")
                if iv_src == "realized":
                    flags.append("no IV")
                cands.append(CallCandidate(
                    tenor=tenor, expiration=str(exp), dte=dte, strike=k, bid=bid or 0.0, ask=ask or 0.0, mid=mid,
                    fill=fill, iv=vol_i, iv_source=iv_src, delta=delta, p_keep=1.0 - p_itm, p_touch=min(1.0, 2.0 * p_itm),
                    premium_yield=net / spot, annual_yield=net / spot * 365.0 / dte, if_called=(net + k - spot) / spot,
                    upside_cap=(k - spot) / spot, breakeven=spot - net, fair_value=fair, edge=fill - fair,
                    spread_pct=spread, open_interest=oi, volume=_num(row.volume), flags=flags))

    # score
    r_level = view.nearest_resistance()
    top_yield = max((c.annual_yield for c in cands), default=0.0)
    for c in cands:
        if r_level is None:
            lv = 0.5
        elif c.strike >= r_level.price:
            lv = 1.0
        else:
            lv = _clip((c.strike - spot) / (r_level.price - spot))
        if source == "model":
            liq = 1.0
        else:
            sp = _clip(1.0 - (c.spread_pct or 0.0) / 0.30)
            liq = 0.5 * sp + 0.5 * (_clip(math.log10(1.0 + c.open_interest) / 3.0) if c.open_interest is not None else sp)
        comp = {
            "income": _clip(c.annual_yield / top_yield) if top_yield > 0 else 0.0,
            "keep": c.p_keep,
            "trend_fit": _clip(1.0 - abs(c.delta - view.target_delta) / TREND_FIT_WIDTH),
            "levels": lv,
            "value": _clip(1.0 - 0.5 * c.fair_value / c.fill) if c.fill > 0 else 0.0,
            "liquidity": liq,
        }
        score = sum(w[k] * comp[k] for k in comp) / sum(w.values())
        if "earnings" in c.flags or "IV jump" in c.flags:
            score *= earnings_penalty
        c.components = {k: round(x, 4) for k, x in comp.items()}
        c.score = round(score, 4)

    def rank(c: CallCandidate) -> Tuple[float, float]:
        return (c.score, c.p_keep)

    best_by_tenor = {}
    for tenor in tenor_exp:
        group = [c for c in cands if c.tenor == tenor]
        if group:
            best_by_tenor[tenor] = max(group, key=rank)
    best = max(best_by_tenor.values(), key=rank) if best_by_tenor else None
    if r_level is None:
        notes.append("No strong resistance level above the price (for example, at a new high): "
                     "the levels part of the score is neutral.")
    if cost_basis is not None and best is None and excluded.get("strike below your cost basis"):
        notes.append(f"All calls near the price have strikes below your cost basis {cost_basis:g}.")
    params = {"tenors": list(tenors), "shares": shares, "cost_basis": cost_basis, "rate": rate, "iv": iv, "fee": fee,
              "max_delta": max_delta, "min_delta": min_delta, "min_premium": min_premium,
              "min_open_interest": min_open_interest, "max_spread": max_spread, "fill_haircut": fill_haircut,
              "earnings_penalty": earnings_penalty, "weights": w, "candles": candles}
    events = {"earnings": str(earn_d) if earn_d else None, "ex_dividend": str(exd_d) if exd_d else None,
              "dividend": dividend}
    return CoveredCallPlan(view=view, source=source, chain_label=chain_label or ("model" if source == "model" else ""),
                           contracts=contracts, params=params, events=events, candidates=cands,
                           best_by_tenor=best_by_tenor, best=best, excluded=dict(excluded), notes=notes)


# ---------------------------------------------------------------------------- live data (optional)
def _first_date_on_or_after(value, day: date) -> Optional[date]:
    vals = value if isinstance(value, (list, tuple)) else [value]
    found = []
    for x in vals:
        try:
            if x is None or pd.isna(x):
                continue
            d = pd.Timestamp(x).date()
        except (TypeError, ValueError):
            continue
        if d >= day:
            found.append(d)
    return min(found) if found else None


def _yahoo_ticker(symbol: str):
    try:
        import yfinance as yf
    except ImportError as exc:
        raise RuntimeError("the yfinance package is not installed: pip install yfinance") from exc
    return yf.Ticker(symbol)


def _yahoo_history(tk, symbol: str, period: str = "2y") -> pd.DataFrame:
    hist = tk.history(period=period, auto_adjust=False)
    if hist is None or len(hist) == 0:
        raise RuntimeError(f"Yahoo Finance gave no price history for {symbol}")
    idx = pd.DatetimeIndex(hist.index)
    if idx.tz is not None:
        idx = idx.tz_localize(None)
    cols = {"open": "Open", "high": "High", "low": "Low", "close": "Close", "volume": "Volume"}
    return pd.DataFrame({"date": idx.normalize(), **{k: hist[v].to_numpy() for k, v in cols.items()}}).dropna()


def fetch_yahoo_prices(symbol: str, period: str = "2y") -> pd.DataFrame:
    """Daily prices from Yahoo Finance with the optional ``yfinance`` package. Yahoo data is for personal use only."""
    return _yahoo_history(_yahoo_ticker(symbol), symbol, period)


def fetch_yahoo(symbol: str, max_days: int = 45):
    """Read prices, call quotes and events from Yahoo Finance with the optional ``yfinance`` package.

    Returns (prices, chain, events). Yahoo data is for personal use only. Quotes
    outside market hours can have a zero bid; the planner drops those calls.
    """
    tk = _yahoo_ticker(symbol)
    prices = _yahoo_history(tk, symbol)
    last = prices["date"].iloc[-1].date()
    frames = []
    for e in tk.options or ():
        exp = pd.Timestamp(e).date()
        if not 0 < (exp - last).days <= max_days:
            continue
        calls = tk.option_chain(e).calls
        if calls is None or len(calls) == 0:
            continue
        names = {"strike": "strike", "bid": "bid", "ask": "ask", "last": "lastPrice", "iv": "impliedVolatility",
                 "open_interest": "openInterest", "volume": "volume"}
        frames.append(pd.DataFrame({"expiration": exp, **{k: calls[v] for k, v in names.items()}}))
    chain = pd.concat(frames, ignore_index=True) if frames else None
    events: Dict[str, object] = {"earnings": None, "ex_dividend": None, "dividend": 0.0}
    try:
        cal = tk.calendar
    except Exception:  # calendar is optional: never stop the plan for it
        cal = None
    if isinstance(cal, pd.DataFrame) and not cal.empty:  # old yfinance versions
        cal = {str(k): list(v.dropna()) for k, v in cal.iterrows()} if "Earnings Date" in cal.index else cal.to_dict("list")
    if isinstance(cal, dict):
        events["earnings"] = _first_date_on_or_after(cal.get("Earnings Date"), last)
        events["ex_dividend"] = _first_date_on_or_after(cal.get("Ex-Dividend Date"), last)
    try:
        divs = tk.dividends
        if divs is not None and len(divs):
            events["dividend"] = float(divs.iloc[-1])
    except Exception:  # dividends are optional
        pass
    return prices, chain, events
