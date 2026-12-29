"""SPY and SPYX guide: when to buy, when to sell, and what the history of the fund says.

The guide is only for two exchange-traded funds that follow the S&P 500:

* ``SPY``: SPDR S&P 500 ETF Trust (prices since 1993);
* ``SPYX``: SPDR S&P 500 Fossil Fuel Reserves Free ETF (prices since 2015): the S&P 500 without the companies
  that own fossil fuel reserves.

Rules (well known for the S&P 500; the guide tests them on the history of the fund):

1. Trend rule: the 200-day average with a band of 1%. The rule goes IN after a close more than 1% above the
   200-day average, and OUT after a close more than 1% below it. Between the two lines the state stays, so a
   price near the line does not cause many trades.
2. Regime: the trend rule and the 50-day average against the 200-day average: uptrend (IN, 50-day at or above
   the 200-day), turning up (IN, 50-day below), turning down (OUT, 50-day at or above), downtrend (OUT, below).
3. Timing: a dip is an RSI(2) of 10 or less; extended is an RSI(14) of 70 or more, or a close 3 ATR or more
   above the 50-day average; else normal.

Entry action (you have no position): BUY (uptrend, a dip or normal), BUY ON PULLBACK (uptrend, extended: a buy
zone near the 20-day average), BUY HALF (turning up), WAIT (the trend rule is OUT).
Exit action (you hold the fund): SELL (the trend rule is OUT, or a close at or below your stop), TRIM (an RSI(14)
of 75 or more and a close 3.5 ATR or more above the 50-day average), HOLD, WATCH (a close below the 50-day
average, or at or below the protective stop), HOLD.

The evidence comes from the history of the fund, with the prices up to the analysis date only: what happened 5,
20 and 60 trading days later on all days and on the days with the same regime and timing; the chance to touch
the protective stop, to close below the trend exit, and to come down to the buy zone; and a test of the trend
rule against buy and hold. A bounded view (momentum, candle check, support and resistance, tone of headlines)
moves the chance of a higher close by at most ``TILT_SIGMA`` standard deviations.

A research tool, not investment advice.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field
from datetime import date
from statistics import NormalDist
from typing import Dict, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

from .call_check import fetch_yahoo_news, headline_tone
from .covered_call import DateLike, _rma, _rounded, _to_date, _true_range, analyze_stock, load_prices

_N = NormalDist()

#: the only symbols of the guide
SUPPORTED: Tuple[str, ...] = ("SPY", "SPYX")
FUND_NAMES: Dict[str, str] = {"SPY": "SPDR S&P 500 ETF Trust",
                              "SPYX": "SPDR S&P 500 Fossil Fuel Reserves Free ETF"}
#: words that make a headline about the market (the default of ``names``)
MARKET_WORDS: Tuple[str, ...] = ("SPY", "SPYX", "S&P", "S&P 500", "stock", "stocks", "stock market", "Wall Street",
                                 "Dow", "Nasdaq", "equities", "market", "markets")
TREND_BAND = 0.01        # the band around the 200-day average
TRAIL_ATR = 3.0          # the protective stop: ATRs below the highest close
TRIM_ATR = 3.5           # TRIM: ATRs above the 50-day average (with RSI(14) of TRIM_RSI14 or more)
EXTENDED_ATR = 3.0       # extended: ATRs above the 50-day average
DIP_RSI2 = 10.0
EXTENDED_RSI14 = 70.0
TRIM_RSI14 = 75.0
TRIM_SHARE = 0.25        # the share of the position that TRIM sells
HORIZONS: Tuple[int, ...] = (5, 20, 60)
FILL_DAYS = 10           # trading days for the chance to come down to the buy zone
HIGH_DAYS = 63           # without an entry date, the protective stop uses the highest close of these days
MIN_SAME = 30            # past days that a group of the statistics needs
MIN_BARS = 260           # the 200-day average and 60 days more
TILT_SIGMA = 0.10        # the most that the view can move the chance, in standard deviations
DEFAULT_VIEW_WEIGHTS: Dict[str, float] = {"momentum": 0.30, "candles": 0.25, "levels": 0.20, "news": 0.25}
REGIMES: Tuple[str, ...] = ("uptrend", "turning up", "turning down", "downtrend")
TIMINGS: Tuple[str, ...] = ("dip", "normal", "extended")
ENTRY_ACTIONS: Tuple[str, ...] = ("BUY", "BUY ON PULLBACK", "BUY HALF", "WAIT")
EXIT_ACTIONS: Tuple[str, ...] = ("HOLD", "HOLD, WATCH", "TRIM", "SELL")
LOW_DOLLAR_VOLUME = 50e6  # below this average dollar volume a day, the guide tells you to use limit orders


def check_symbol(symbol: str) -> str:
    """The symbol in uppercase; a ValueError for a symbol that is not SPY or SPYX."""
    s = str(symbol or "").strip().upper()
    if s not in SUPPORTED:
        raise ValueError(f"the SPY guide is only for SPY and SPYX, not {symbol!r}")
    return s


# ---------------------------------------------------------------------------- series
def _sma(x: np.ndarray, n: int) -> np.ndarray:
    return pd.Series(x).rolling(n).mean().to_numpy()


def _rsi_series(close: np.ndarray, n: int) -> np.ndarray:
    """Wilder RSI of each bar (the last value is ``covered_call.rsi``)."""
    d = np.diff(close)
    up, dn = _rma(np.clip(d, 0, None), n), _rma(np.clip(-d, 0, None), n)
    with np.errstate(divide="ignore", invalid="ignore"):
        r = np.where(dn > 0, 100.0 - 100.0 / (1.0 + up / dn), np.where(up > 0, 100.0, 50.0))
    r = np.where(np.isfinite(up) & np.isfinite(dn), r, np.nan)
    return np.concatenate([[np.nan], r])


def _trend_state(close: np.ndarray, sma200: np.ndarray, band: float) -> np.ndarray:
    """1 (IN) or 0 (OUT) on each bar; NaN before the 200-day average. The state changes only after a close past
    the far side of the band."""
    st = np.full(len(close), np.nan)
    cur = -1.0
    for i in range(len(close)):
        s = sma200[i]
        if not np.isfinite(s):
            continue
        c = close[i]
        if cur < 0:
            cur = 1.0 if c > s else 0.0
        elif cur == 1.0 and c < s * (1.0 - band):
            cur = 0.0
        elif cur == 0.0 and c > s * (1.0 + band):
            cur = 1.0
        st[i] = cur
    return st


def _series(df: pd.DataFrame, band: float) -> Dict[str, np.ndarray]:
    c, h, lo = (df[k].to_numpy(dtype=float) for k in ("close", "high", "low"))
    sma20, sma50, sma200 = _sma(c, 20), _sma(c, 50), _sma(c, 200)
    atr = _rma(_true_range(h, lo, c), 14)
    rsi2, rsi14 = _rsi_series(c, 2), _rsi_series(c, 14)
    state = _trend_state(c, sma200, band)
    with np.errstate(invalid="ignore"):
        up50 = sma50 >= sma200
        regime = np.where(state == 1.0, np.where(up50, 0, 1), np.where(up50, 2, 3))
        regime = np.where(np.isfinite(state) & np.isfinite(sma50), regime, -1)
        dip = rsi2 <= DIP_RSI2
        ext = (rsi14 >= EXTENDED_RSI14) | (c >= sma50 + EXTENDED_ATR * atr)
    timing = np.where(dip, 0, np.where(ext, 2, 1))
    timing = np.where(np.isfinite(rsi2) & np.isfinite(rsi14) & np.isfinite(atr) & np.isfinite(sma50), timing, -1)
    return {"close": c, "high": h, "low": lo, "sma20": sma20, "sma50": sma50, "sma200": sma200, "atr": atr,
            "rsi2": rsi2, "rsi14": rsi14, "state": state, "regime": regime, "timing": timing}


def _fwd_return(a: np.ndarray, h: int) -> np.ndarray:
    out = np.full(len(a), np.nan)
    if len(a) > h:
        out[:-h] = a[h:] / a[:-h] - 1.0
    return out


def _fwd_min(x: np.ndarray, h: int) -> np.ndarray:
    """The lowest value of the next h bars (today not included); NaN when the h bars are not all known."""
    return pd.Series(x).rolling(h).min().shift(-h).to_numpy()


def _fwd_max(x: np.ndarray, h: int) -> np.ndarray:
    return pd.Series(x).rolling(h).max().shift(-h).to_numpy()


def _outcome(x: np.ndarray) -> dict:
    x = x[np.isfinite(x)]
    if len(x) == 0:
        return {"days": 0, "up": None, "median": None, "mean": None, "p10": None, "p90": None}
    return {"days": int(len(x)), "up": float(np.mean(x > 0)), "median": float(np.median(x)),
            "mean": float(np.mean(x)), "p10": float(np.percentile(x, 10)), "p90": float(np.percentile(x, 90))}


GROUPS: Tuple[str, ...] = ("regime and timing", "regime", "all days")


def _group(s: Dict[str, np.ndarray], known: np.ndarray, regime: int, timing: int, group: str,
           keep: Optional[np.ndarray] = None) -> np.ndarray:
    """The past days of one group among the days with a known result (and in ``keep``)."""
    m = known & (s["regime"] >= 0) & (s["timing"] >= 0)
    if keep is not None:
        m = m & keep
    if group == "regime and timing":
        return m & (s["regime"] == regime) & (s["timing"] == timing)
    if group == "regime":
        return m & (s["regime"] == regime)
    return m


def _touch(fext: np.ndarray, close: np.ndarray, atr: np.ndarray, dist_atr: float, mask: np.ndarray, down: bool
           ) -> Tuple[Optional[float], int]:
    """Share of the days of ``mask`` on which the price reached a level ``dist_atr`` ATR below (or above) the close
    of that day, in the next days (``fext``: the lowest low or the highest high of those days)."""
    if dist_atr <= 0:
        return 1.0, int(mask.sum())
    lvl = close - dist_atr * atr if down else close + dist_atr * atr
    ok = mask & np.isfinite(fext) & np.isfinite(lvl)
    n = int(ok.sum())
    if n == 0:
        return None, 0
    hit = fext[ok] <= lvl[ok] if down else fext[ok] >= lvl[ok]
    return float(np.mean(hit)), n


def _backtest(a: np.ndarray, state: np.ndarray, dates: Sequence[str], cost: float, cash_rate: float) -> dict:
    """The trend rule against buy and hold. The state of the close of day i holds from day i to day i + 1."""
    ok = np.where(np.isfinite(state))[0]
    if len(ok) < 2:
        return {}
    i0, n = int(ok[0]), len(a)
    pos = state[i0:n - 1].astype(float)
    r = a[i0 + 1:] / a[i0:n - 1] - 1.0
    prev = np.concatenate([[0.0], pos[:-1]])
    switch = np.abs(pos - prev)
    cash_d = (1.0 + cash_rate) ** (1.0 / 252.0) - 1.0
    strat = pos * r + (1.0 - pos) * cash_d - cost * switch
    years = len(r) / 252.0

    def stats(daily: np.ndarray) -> dict:
        curve = np.cumprod(1.0 + daily)
        end = float(curve[-1])
        dd = float(np.min(curve / np.maximum.accumulate(curve) - 1.0))
        return {"yearly_return": (end ** (1.0 / years) - 1.0) if years > 0 and end > 0 else None,
                "total_return": end - 1.0, "max_drawdown": min(dd, 0.0),
                "volatility": float(np.std(daily, ddof=1) * math.sqrt(252.0)) if len(daily) > 1 else None}

    rule, hold = stats(strat), stats(r)
    entries = np.where((pos == 1.0) & (prev == 0.0))[0]
    closed = wins = 0
    for e in entries:
        j = int(e)
        while j < len(pos) and pos[j] == 1.0:
            j += 1
        if j < len(pos):  # the trade is closed: the exit cost is on day j
            closed += 1
            wins += int(float(np.prod(1.0 + strat[e:j])) * (1.0 - cost) > 1.0)
    rule.update({"time_in_market": float(pos.mean()), "trades": int(len(entries)), "closed_trades": closed,
                 "winning_trades": (wins / closed) if closed else None})
    hold.update({"time_in_market": 1.0, "trades": 1, "closed_trades": 0, "winning_trades": None})
    return {"start": str(dates[i0]), "end": str(dates[n - 1]), "years": years, "cost": cost, "cash_rate": cash_rate,
            "rule": rule, "buy_hold": hold}


# ---------------------------------------------------------------------------- data
def _frame(source) -> pd.DataFrame:
    df = pd.read_csv(source) if isinstance(source, str) else pd.DataFrame(source).copy()
    if isinstance(df.index, pd.DatetimeIndex):
        df = df.reset_index()
    return df


def _adjusted(raw: pd.DataFrame, df: pd.DataFrame) -> Optional[np.ndarray]:
    """The adjusted close (dividends included) on the dates of ``df``, or None when the data has none."""
    keys = {re.sub(r"[^a-z]", "", str(c).lower()): c for c in raw.columns}
    col = keys.get("adjclose") or keys.get("adjustedclose")
    date_col = next((c for c in raw.columns if str(c).strip().lower() in ("date", "datetime", "timestamp", "time",
                                                                          "index")), None)
    if col is None or date_col is None or "date" not in df:
        return None
    d = pd.to_datetime(raw[date_col])
    if d.dt.tz is not None:
        d = d.dt.tz_localize(None)
    s = pd.Series(pd.to_numeric(raw[col], errors="coerce").to_numpy(), index=d.dt.normalize().to_numpy())
    s = s[~s.index.duplicated(keep="last")]
    vals = s.reindex(df["date"].to_numpy()).to_numpy(dtype=float)
    if not np.all(np.isfinite(vals)) or np.any(vals <= 0):
        return None
    return vals


def _prepare(prices, as_of: DateLike) -> Tuple[pd.DataFrame, Optional[np.ndarray], bool]:
    raw = _frame(prices)
    df = load_prices(raw)
    if "date" not in df:
        raise ValueError("the SPY guide needs a date column in the prices")
    adj = _adjusted(raw, df)
    keys = {str(c).strip().lower() for c in raw.columns}
    has_volume = "volume" in keys
    as_of_d = _to_date(as_of)
    if as_of_d is not None:
        keep = (df["date"].dt.date <= as_of_d).to_numpy()
        df = df[keep].reset_index(drop=True)
        adj = adj[keep] if adj is not None else None
    if len(df) < MIN_BARS:
        raise ValueError(f"the SPY guide needs at least {MIN_BARS} daily bars up to the analysis date, got {len(df)}")
    return df, adj, has_volume


def fetch_spy_data(symbol: str, news: bool = True):
    """The whole price history (with the adjusted close) of SPY or SPYX from Yahoo Finance, the SPY prices as the
    reference of SPYX, and recent market headlines. Needs the optional ``yfinance`` package.

    Returns (prices, reference, headlines); the reference is None for SPY. Yahoo data is for personal use only.
    """
    sym = check_symbol(symbol)
    from .covered_call import _yahoo_ticker

    def history(s: str) -> pd.DataFrame:
        h = _yahoo_ticker(s).history(period="max", auto_adjust=False)
        if h is None or len(h) == 0:
            raise RuntimeError(f"Yahoo Finance gave no price history for {s}")
        idx = pd.DatetimeIndex(h.index)
        if idx.tz is not None:
            idx = idx.tz_localize(None)
        out = pd.DataFrame({"date": idx.normalize(), "open": h["Open"].to_numpy(), "high": h["High"].to_numpy(),
                            "low": h["Low"].to_numpy(), "close": h["Close"].to_numpy(),
                            "volume": h["Volume"].to_numpy()})
        if "Adj Close" in h:
            out["adj_close"] = h["Adj Close"].to_numpy()
        return out.dropna(subset=["open", "high", "low", "close"]).reset_index(drop=True)

    prices = history(sym)
    reference = history("SPY") if sym == "SPYX" else None
    headlines: List[dict] = []
    if news:
        for s in dict.fromkeys(("SPY", sym)):
            headlines += fetch_yahoo_news(s)
    return prices, reference, headlines


# ---------------------------------------------------------------------------- result
@dataclass
class SpyGuide:
    """Entry and exit guide for SPY or SPYX on one date."""

    symbol: str
    name: str
    as_of: str
    close: float
    bars: int
    history_start: str
    adjusted: bool                 # returns include dividends (adjusted close)
    sma20: float
    sma50: float
    sma200: float
    atr14: float
    rsi2: float
    rsi14: float
    high_52w: float                # the highest close of the last 252 bars
    trend_state: str               # IN or OUT
    trend_since: str
    regime: str
    timing: str
    enter_above: float             # the trend rule goes IN after a close above this price
    exit_below: float              # the trend rule goes OUT after a close below this price
    entry_action: str
    exit_action: str
    buy_limit: Optional[float]     # the highest price to pay now (BUY, BUY HALF)
    buy_zone: Optional[Tuple[float, float]]  # BUY ON PULLBACK
    trim_above: float
    highest_close: float
    protective_stop: float         # max(trend exit, highest close - trail_atr ATR)
    horizon: int
    outcomes: Dict[str, Dict[str, dict]]   # {"20": {"all": {...}, "same": {...}}}
    basis: str                     # the days of "same": regime and timing, regime, or all days
    prob_up_history: float
    history_days: int              # the past days of prob_up_history
    prob_up: float                 # with the view
    prob_exit: Optional[float]     # IN: a close below the trend exit within the horizon
    prob_reentry: Optional[float]  # OUT: a close above the re-entry line within the horizon
    prob_stop: Optional[float]     # a low at or below the protective stop within the horizon
    prob_zone: Optional[float]     # BUY ON PULLBACK: a low in the buy zone within FILL_DAYS
    view: Dict[str, dict]
    tilt: float
    backtest: dict
    entry_reasons: List[str] = field(default_factory=list)
    exit_reasons: List[str] = field(default_factory=list)
    position: Optional[dict] = None
    size: Optional[dict] = None
    reference: Optional[dict] = None   # SPYX: SPY on the same date, its statistics and the tracking
    history_source: str = ""
    news: dict = field(default_factory=dict)
    candles: dict = field(default_factory=dict)
    warnings: List[str] = field(default_factory=list)
    notes: List[str] = field(default_factory=list)
    params: dict = field(default_factory=dict)

    def headline(self) -> str:
        return (f"{self.symbol} on {self.as_of}: entry {self.entry_action}, exit {self.exit_action}; "
                f"{self.prob_up:.0%} chance of a higher close in {self.horizon} trading days")

    def order(self) -> Optional[dict]:
        """An order for ``stratsignoff check-order``: SELL or TRIM of your shares, or the buy of a new position
        (with a size from ``account``). None when the guide gives no order."""
        held = (self.position or {}).get("shares") or 0
        if held > 0:
            if self.exit_action == "SELL":
                qty = held
            elif self.exit_action == "TRIM":
                qty = max(1, int(held * TRIM_SHARE))
            else:
                return None
            return {"symbol": self.symbol, "side": "sell", "qty": qty, "price": round(self.close, 2),
                    "asset_class": "equity"}
        if self.size and self.size.get("shares") and self.entry_action != "WAIT":
            return {"symbol": self.symbol, "side": "buy", "qty": int(self.size["shares"]),
                    "price": round(self.size["price"], 2), "stop_price": round(self.size["stop"], 2),
                    "asset_class": "equity"}
        return None

    def to_dict(self) -> dict:
        d = dict(self.__dict__)
        d["buy_zone"] = list(self.buy_zone) if self.buy_zone else None
        d["headline"] = self.headline()
        d["order"] = self.order()
        return _rounded(d)

    def report(self) -> str:
        p = self.params
        h = self.horizon
        lines = [f"{self.symbol} guide on {self.as_of}: close {self.close:.2f}",
                 f"{self.name} | {self.bars:,} days of prices from {self.history_start} | "
                 + ("returns with dividends (adjusted close)" if self.adjusted else "price returns (no dividends)"),
                 "", self.headline(), ""]
        lines.append("Trend and timing:")
        dist = self.close / self.sma200 - 1.0
        lines.append(f"  trend rule  {self.trend_state} since {self.trend_since}: the close is {abs(dist):.1%} "
                     f"{'above' if dist >= 0 else 'below'} the 200-day average {self.sma200:.2f}")
        rel = "at or above" if self.sma50 >= self.sma200 else "below"
        lines.append(f"  regime      {self.regime} (50-day average {self.sma50:.2f} {rel} the 200-day average)")
        ext = (self.close - self.sma50) / self.atr14 if self.atr14 > 0 else 0.0
        lines.append(f"  timing      {self.timing}: RSI(2) {self.rsi2:.0f}, RSI(14) {self.rsi14:.0f}, "
                     f"close {ext:+.1f} ATR from the 50-day average (ATR {self.atr14:.2f})")
        lines.append(f"  high        {self.close / self.high_52w - 1.0:+.1%} from the highest close of 52 weeks "
                     f"{self.high_52w:.2f}")
        lines += ["", f"If you have no position: {self.entry_action}"]
        lines += [f"  - {r}" for r in self.entry_reasons]
        if self.size:
            z = self.size
            lines.append(f"  - size: {z['shares']} shares at {z['price']:.2f} ({z['share_of_account']:.0%} of "
                         f"{z['account']:,.0f}), stop {z['stop']:.2f}: at most {z['max_loss']:,.0f} "
                         f"({z['risk']:.1%} of the account) at the stop")
        lines += ["", f"If you hold it: {self.exit_action}"]
        lines += [f"  - {r}" for r in self.exit_reasons]
        if self.position:
            q = self.position
            lines.append(f"  - your position: {q['shares']:g} shares, entry {q['entry_price']:.2f}"
                         + (f" on {q['entry_date']}" if q.get("entry_date") else "")
                         + f", gain {q['gain']:+,.0f} ({q['gain_pct']:+.1%})")
        hz = [k for k in self.outcomes]
        o = self.outcomes[str(h)]

        def row(label: str, out: Dict[str, Dict[str, dict]], key: str) -> str:
            cells = [f"{out[k][key]['up']:.0%} up {out[k][key]['median']:+.1%}" if out[k][key]["days"] else "no days"
                     for k in hz]
            return f"  {label + ' (' + format(out[str(h)][key]['days'], ',') + ')':<34}" + "".join(f"{c:>16}" for c in cells)

        lines += ["", f"What happened next ({self.history_source}; share of days up, median return; "
                      f"days of the {h}-day results):",
                  "  " + " " * 34 + "".join(f"{k + ' days':>16}" for k in hz),
                  row("all days", self.outcomes, "all")]
        if self.basis != "all days":
            lines.append(row(f"same {self.basis}", self.outcomes, "same"))
        ref = self.reference or {}
        if ref.get("outcomes") and ref["outcomes"][str(h)]["same"]["days"]:
            lines.append(row(f"SPY before {self.history_start}, same", ref["outcomes"], "same"))
        worst = [f"{lab} {o[k]['p10']:+.1%}" for k, lab in (("all", "all days"), ("same", "same")) if o[k]["days"]]
        lines.append(f"  worst 10% of the {h}-day results: " + ", ".join(worst))
        lines += ["", f"Chance of a higher close in {h} trading days:"]
        hist_label = f"history ({self.basis}, {self.history_days:,} days)"
        view_label = f"with the view (tilt {self.tilt:+.2f})"
        width = max(len(hist_label), len(view_label)) + 2
        lines.append(f"  {hist_label:<{width}}{self.prob_up_history:6.1%}")
        lines.append(f"  {view_label:<{width}}{self.prob_up:6.1%}")
        lines += ["", "View (each part from -1 to +1; + favours a higher price):"]
        for k, v in self.view.items():
            lines.append(f"  {k:<9} {v['value']:+.2f} x {v['weight']:.2f}  {v['reason']}")
        b = self.backtest
        if b:
            lines += ["", f"Test of the trend rule on {self.symbol} ({b['start']} to {b['end']}, cost {b['cost']:.2%} "
                          f"a trade, cash earns {b['cash_rate']:.1%} a year):",
                      f"  {'':<14}{'yearly return':>14}{'max drawdown':>14}{'in market':>11}{'trades':>8}{'winning':>9}"]
            for key, label in (("rule", "trend rule"), ("buy_hold", "buy and hold")):
                x = b[key]
                yr = f"{x['yearly_return']:.1%}" if x["yearly_return"] is not None else "-"
                win = f"{x['winning_trades']:.0%}" if x.get("winning_trades") is not None else "-"
                lines.append(f"  {label:<14}{yr:>14}{x['max_drawdown']:>14.1%}{x['time_in_market']:>11.0%}"
                             f"{x['trades']:>8}{win:>9}")
        if self.reference:
            r = self.reference
            lines += ["", "SPY on the same date (the reference of SPYX):",
                      f"  trend rule {r['trend_state']}, regime {r['regime']}, timing {r['timing']}, "
                      f"close {r['close']:.2f}"]
            t = r.get("tracking") or {}
            if t:
                lines.append(f"  tracking: correlation {t['correlation']:.3f} and beta {t['beta']:.2f} of the daily "
                             f"returns (last {t['window']} days); yearly return {t['yearly_return']:.1%} against "
                             f"{t['reference_yearly_return']:.1%} for SPY since {t['since']}")
        if self.news.get("items"):
            lines += ["", f"Headlines ({self.news['counted']} counted, tone {self.news['score']:+.2f}):"]
            for it in self.news["items"][:6]:
                mark = {1: "+", -1: "-", 0: " "}[it["tone"]]
                lines.append(f"  {mark} {(it['date'] or ''):<10} {it['title'][:100]}")
        if self.warnings:
            lines += ["", "Warnings:"] + [f"  ! {w}" for w in self.warnings]
        if self.notes:
            lines += ["", "Notes:"] + [f"  - {n}" for n in self.notes]
        lines += ["", f"Settings: band {p['band']:.1%}, protective stop {p['trail_atr']:g} ATR, horizon {h} days. "
                      "A research tool, not investment advice. The chances are estimates, not promises."]
        return "\n".join(lines)


# ---------------------------------------------------------------------------- the guide
def _clip(x: float, lo: float = -1.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, float(x)))


def _since(state: np.ndarray, dates: Sequence[str]) -> str:
    cur = state[-1]
    i = len(state) - 1
    while i > 0 and np.isfinite(state[i - 1]) and state[i - 1] == cur:
        i -= 1
    return str(dates[i])


def _stats(s: Dict[str, np.ndarray], a: np.ndarray, regime: int, timing: int, horizons: Sequence[int], basis: str,
           keep: Optional[np.ndarray] = None) -> Tuple[Dict[str, Dict[str, dict]], Dict[int, np.ndarray]]:
    """What happened after each horizon on all days and on the days of the group ``basis``."""
    out: Dict[str, Dict[str, dict]] = {}
    same: Dict[int, np.ndarray] = {}
    for k in horizons:
        fwd = _fwd_return(a, k)
        known = np.isfinite(fwd)
        same[k] = _group(s, known, regime, timing, basis, keep)
        out[str(k)] = {"all": _outcome(fwd[_group(s, known, regime, timing, "all days", keep)]),
                       "same": _outcome(fwd[same[k]])}
    return out, same


def _reference_data(reference, as_of_d: date, band: float):
    rdf, radj, _ = _prepare(reference, as_of_d)
    rs = _series(rdf, band)
    return rdf, radj, rs, (radj if radj is not None else rs["close"]), [str(d.date()) for d in rdf["date"]]


def spy_guide(prices, *, symbol: str = "SPY", as_of: DateLike = None, reference=None, shares: float = 0,
              entry_price: Optional[float] = None, entry_date: DateLike = None, stop: Optional[float] = None,
              account: Optional[float] = None, risk: float = 0.01, horizon: int = 20, band: float = TREND_BAND,
              trail_atr: float = TRAIL_ATR, cost: float = 0.0005, cash_rate: float = 0.0, headlines=None,
              names: Optional[Sequence[str]] = None, news_days: int = 7, candles: bool = True,
              view_weights: Optional[Dict[str, float]] = None) -> SpyGuide:
    """Entry and exit guide for SPY or SPYX on one date, with the evidence of the history of the fund.

    prices: CSV path or DataFrame of daily prices with a date column (an ``adj_close`` column adds dividends to the
    returns). Rows after ``as_of`` are not used. reference: the SPY prices, for SPYX only. shares, entry_price,
    entry_date, stop: your position. account, risk: the size of a new position (risk is the share of the account
    to lose at the stop). headlines: strings or dicts (title, time), or a JSON or text file; names: words that
    make a headline count (default: market words).
    """
    sym = check_symbol(symbol)
    horizon = int(horizon)
    if not 1 <= horizon <= 250:
        raise ValueError("horizon must be from 1 to 250 trading days")
    if not 0 <= band < 0.2:
        raise ValueError("band must be from 0 to 0.2")
    if not trail_atr > 0:
        raise ValueError("trail_atr must be more than 0")
    if cost < 0 or cash_rate <= -1:
        raise ValueError("cost must be 0 or more, and cash_rate more than -1")
    if shares < 0:
        raise ValueError("shares must be 0 or more")
    if entry_price is not None and not entry_price > 0:
        raise ValueError("entry_price must be more than 0")
    if stop is not None and not stop > 0:
        raise ValueError("stop must be more than 0")
    if account is not None and not account > 0:
        raise ValueError("account must be more than 0")
    if not 0 < risk < 1:
        raise ValueError("risk must be more than 0 and less than 1 (0.01 is 1% of the account)")
    if reference is not None and sym != "SPYX":
        raise ValueError("a reference is for SPYX only: give the SPY prices as the reference of SPYX")
    vw = {**DEFAULT_VIEW_WEIGHTS, **(view_weights or {})}
    if set(vw) != set(DEFAULT_VIEW_WEIGHTS):
        raise ValueError(f"unknown view weights: {sorted(set(vw) - set(DEFAULT_VIEW_WEIGHTS))}")
    total_w = sum(vw.values())
    if total_w <= 0 or any(w < 0 for w in vw.values()):
        raise ValueError("view weights must be 0 or more, with a sum more than 0")
    vw = {k: w / total_w for k, w in vw.items()}

    df, adj, has_volume = _prepare(prices, as_of)
    dates = [str(d.date()) for d in df["date"]]
    as_of_s = dates[-1]
    as_of_d = date.fromisoformat(as_of_s)
    s = _series(df, band)
    a = adj if adj is not None else s["close"]
    c = s["close"]
    close, atr = float(c[-1]), float(s["atr"][-1])
    sma20, sma50, sma200 = float(s["sma20"][-1]), float(s["sma50"][-1]), float(s["sma200"][-1])
    rsi2, rsi14 = float(s["rsi2"][-1]), float(s["rsi14"][-1])
    reg_i, tim_i = int(s["regime"][-1]), int(s["timing"][-1])
    state_in = s["state"][-1] == 1.0
    regime, timing = REGIMES[reg_i], TIMINGS[tim_i]
    since = _since(s["state"], dates)
    high_52w = float(np.max(c[-252:]))
    warnings: List[str] = []
    notes: List[str] = []
    if as_of is not None and str(_to_date(as_of)) != as_of_s:
        notes.append(f"No price on {_to_date(as_of)}: the guide uses the last price before it ({as_of_s}).")

    # ---- levels
    enter_above, exit_below = sma200 * (1.0 + band), sma200 * (1.0 - band)
    trim_above = sma50 + TRIM_ATR * atr
    e_d = _to_date(entry_date)
    if e_d is not None and e_d > as_of_d:
        raise ValueError(f"the entry date {e_d} is after the analysis date {as_of_s}")
    if e_d is not None:
        since_entry = c[df["date"].dt.date.to_numpy() >= e_d]
        highest = float(np.max(since_entry)) if len(since_entry) else close
    else:
        highest = float(np.max(c[-HIGH_DAYS:]))
    protective = max(exit_below, highest - trail_atr * atr)
    buy_limit = buy_zone = None

    def initial_stop(price: float) -> float:
        return max(exit_below, price - trail_atr * atr)

    # ---- entry action
    entry_reasons: List[str] = []
    if not state_in:
        entry = "WAIT"
        entry_reasons.append(f"the trend rule is OUT since {since}: buy again after a close above {enter_above:.2f} "
                             f"(the 200-day average + {band:.0%})")
        if regime == "turning down":
            entry_reasons.append("the 50-day average is still at or above the 200-day average: the break can be short")
        if close / high_52w - 1.0 <= -0.20:
            entry_reasons.append(f"the price is {1 - close / high_52w:.0%} below its highest close of 52 weeks: long-term buyers "
                                 "who buy in small parts sometimes start here, but the trend rule says wait")
    elif regime == "turning up" or close < sma200:
        entry = "BUY HALF"
        buy_limit = close + 0.25 * atr
        if regime == "turning up":
            entry_reasons.append("the trend rule is IN, but the 50-day average is still below the 200-day average: buy "
                                 "half now, and the other half after the 50-day average goes above the 200-day average")
        else:
            entry_reasons.append(f"the trend rule is IN, but the close is below the 200-day average {sma200:.2f}, near "
                                 f"the trend exit {exit_below:.2f}: buy half now, and the other half after a close above "
                                 f"{sma200:.2f}")
        entry_reasons.append(f"pay at most {buy_limit:.2f} (the close + 0.25 ATR)")
    elif timing == "extended":
        entry = "BUY ON PULLBACK"
        hi = min(sma20 + 0.25 * atr, close - 0.25 * atr)
        lo = min(sma20 - 0.5 * atr, hi - 0.5 * atr)
        buy_zone = (lo, hi)
        why = f"RSI(14) {rsi14:.0f}" if rsi14 >= EXTENDED_RSI14 else \
            f"the close is {(close - sma50) / atr:.1f} ATR above the 50-day average"
        entry_reasons.append(f"the trend is up, but the price is extended ({why}): buy in the zone {lo:.2f} to "
                             f"{hi:.2f}, near the 20-day average {sma20:.2f}")
        entry_reasons.append(f"buy at once only after a dip: an RSI(2) of {DIP_RSI2:g} or less")
    else:
        entry = "BUY"
        buy_limit = close + 0.25 * atr
        if timing == "dip":
            entry_reasons.append(f"a dip in an uptrend: RSI(2) is {rsi2:.0f} ({DIP_RSI2:g} or less)")
        else:
            entry_reasons.append("the trend is up, and the price is not extended")
        entry_reasons.append(f"pay at most {buy_limit:.2f} (the close + 0.25 ATR)")

    # ---- exit action
    exit_reasons: List[str] = []
    if stop is not None and close <= stop:
        exit_a = "SELL"
        exit_reasons.append(f"the close {close:.2f} is at or below your stop {stop:.2f}")
    elif not state_in and close >= sma200:
        exit_a = "HOLD, WATCH"
        exit_reasons.append(f"the trend rule is OUT since {since}, but the close is back above the 200-day average "
                            f"{sma200:.2f}, inside the band: if you still hold, sell after a close below {sma200:.2f}; "
                            f"the rule is IN again after a close above {enter_above:.2f}")
    elif not state_in:
        exit_a = "SELL"
        exit_reasons.append(f"the trend rule is OUT since {since} (a close below the 200-day average - {band:.0%}), "
                            f"and the close is below the 200-day average {sma200:.2f}; the rule is IN again after a "
                            f"close above {enter_above:.2f}")
    elif rsi14 >= TRIM_RSI14 and close >= trim_above:
        exit_a = "TRIM"
        exit_reasons.append(f"the price is very extended: RSI(14) {rsi14:.0f} and a close above {trim_above:.2f} "
                            f"(the 50-day average + {TRIM_ATR:g} ATR): sell about {TRIM_SHARE:.0%}, keep the rest")
    elif close <= protective and protective > exit_below:
        exit_a = "HOLD, WATCH"
        exit_reasons.append(f"the close is at or below the protective stop {protective:.2f} ({trail_atr:g} ATR below "
                            f"the highest close {highest:.2f}): a trader sells here; the trend rule still holds")
    elif close < sma50:
        exit_a = "HOLD, WATCH"
        exit_reasons.append(f"the close is below the 50-day average {sma50:.2f}: the trend is weaker")
    else:
        exit_a = "HOLD"
        exit_reasons.append("the trend rule is IN")
    if state_in:
        exit_reasons.append(f"trend exit: sell after a close below {exit_below:.2f} (the 200-day average - {band:.0%})")
        if protective > exit_below and exit_a != "HOLD, WATCH":
            exit_reasons.append(f"protective stop for traders: {protective:.2f} ({trail_atr:g} ATR below the highest "
                                f"close {highest:.2f})")
        if exit_a != "TRIM":
            exit_reasons.append(f"take some profit above {trim_above:.2f} with an RSI(14) of {TRIM_RSI14:g} or more")

    # ---- statistics of the history (SPYX: with the SPY history before the first SPYX price)
    horizons = sorted(set(HORIZONS) | {horizon})
    known_h = np.isfinite(_fwd_return(a, horizon))
    ref = None
    if reference is not None:
        rdf, radj, rs, ra, rdates = _reference_data(reference, as_of_d, band)
        keep = np.array([d < dates[0] for d in rdates], dtype=bool)
        r_known = np.isfinite(_fwd_return(ra, horizon))
        ref = (rdf, radj, rs, ra, rdates, keep, r_known)

    def count(group: str) -> int:
        n = int(_group(s, known_h, reg_i, tim_i, group).sum())
        if ref is not None:
            n += int(_group(ref[2], ref[6], reg_i, tim_i, group, ref[5]).sum())
        return n

    basis = next((g for g in GROUPS if count(g) >= MIN_SAME), "all days")
    outcomes, same = _stats(s, a, reg_i, tim_i, horizons, basis)
    own = outcomes[str(horizon)]["same"]
    if own["days"] == 0 and ref is None:
        raise ValueError(f"no past day with a known {horizon}-day result: give a longer price history")
    p_hist, n_hist = (own["up"] or 0.0), own["days"]
    history_source = f"{sym} history from {dates[0]}"
    ref_info: Optional[dict] = None
    if ref is not None:
        rdf, radj, rs, ra, rdates, keep, _ = ref
        r_out, _ = _stats(rs, ra, reg_i, tim_i, horizons, basis, keep)
        ref_info = {"symbol": "SPY", "as_of": rdates[-1], "close": float(rs["close"][-1]), "history_start": rdates[0],
                    "trend_state": "IN" if rs["state"][-1] == 1.0 else "OUT", "regime": REGIMES[int(rs["regime"][-1])],
                    "timing": TIMINGS[int(rs["timing"][-1])], "outcomes": r_out, "basis": basis,
                    "tracking": _tracking(df, adj, rdf, ra)}
        r_same = r_out[str(horizon)]["same"]
        if r_same["days"]:
            p_hist = (n_hist * p_hist + r_same["days"] * r_same["up"]) / (n_hist + r_same["days"])
            n_hist += r_same["days"]
            history_source = f"{sym} history from {dates[0]}, and the SPY history before it"
            notes.append(f"The chance pools the {sym} days and the SPY days before {dates[0]} by their number of days "
                         f"({sym} follows SPY: refer to the tracking).")
        if n_hist == 0:
            raise ValueError(f"no past day with a known {horizon}-day result: give a longer price history")
        if ref_info["trend_state"] != ("IN" if state_in else "OUT") or ref_info["regime"] != regime:
            warnings.append(f"SPY does not agree: SPY is {ref_info['trend_state']} ({ref_info['regime']}), {sym} is "
                            f"{'IN' if state_in else 'OUT'} ({regime}). Wait until both agree, or use smaller parts.")
    if basis != "regime and timing":
        notes.append(f"Fewer than {MIN_SAME} past days have the same regime and timing: the 'same' group uses "
                     f"{'the same regime' if basis == 'regime' else 'all days'}.")
    notes.append("The results of the days overlap (each day starts a new window), so the days are not independent "
                 "results.")
    notes.append("The trend rule protects against long falls (refer to the test of the trend rule); it is not a "
                 "forecast of the next days.")
    if adj is None:
        notes.append("The prices have no adjusted close: the returns and the test do not include the dividends.")

    # the chances to touch a level: in ATR units, on the days of the group (SPYX: also the SPY days before it)
    def sources(h: int):
        out = [(s, _group(s, np.isfinite(_fwd_return(a, h)), reg_i, tim_i, basis))]
        if ref is not None:
            out.append((ref[2], _group(ref[2], np.isfinite(_fwd_return(ref[3], h)), reg_i, tim_i, basis, ref[5])))
        return out

    def touch(h: int, dist_atr: float, field: str, down: bool) -> Optional[float]:
        if dist_atr <= 0:
            return 1.0
        hit = days = 0.0
        for ser, m in sources(h):
            fext = _fwd_min(ser[field], h) if down else _fwd_max(ser[field], h)
            p, n = _touch(fext, ser["close"], ser["atr"], dist_atr, m, down)
            if p is not None and n:
                hit, days = hit + p * n, days + n
        return hit / days if days else None

    prob_exit = prob_reentry = prob_stop = prob_zone = None
    if state_in:
        prob_exit = touch(horizon, (close - exit_below) / atr, "close", True)
        prob_stop = touch(horizon, (close - protective) / atr, "low", True)
    else:
        prob_reentry = touch(horizon, (enter_above - close) / atr, "close", False)
    if buy_zone is not None:
        prob_zone = touch(FILL_DAYS, (close - buy_zone[1]) / atr, "low", True)
        entry_reasons.append(f"the price came down to the zone within {FILL_DAYS} trading days on "
                             f"{prob_zone:.0%} of the similar past days" if prob_zone is not None else
                             "no similar past days for the chance to reach the zone")
    if prob_exit is not None:
        exit_reasons.append(f"a close below the trend exit within {horizon} trading days: {prob_exit:.0%} of the similar "
                            "past days")
    if prob_reentry is not None:
        entry_reasons.append(f"a close above {enter_above:.2f} within {horizon} trading days: {prob_reentry:.0%} of the "
                             "similar past days")

    # ---- the view
    view, news, cand = _view(df, s, sym, candles, headlines, names, as_of_d, news_days)
    for k in view:
        view[k]["weight"] = vw[k]
        view[k]["value"] = round(float(view[k]["value"]), 4)
    tilt = _clip(sum(v["value"] * v["weight"] for v in view.values()))
    pb = min(max(p_hist, 1e-4), 1 - 1e-4)
    p_up = _N.cdf(_N.inv_cdf(pb) + TILT_SIGMA * tilt)

    # ---- position and size
    position = None
    if shares > 0 or entry_price is not None:
        ep = float(entry_price) if entry_price is not None else close
        qty = int(shares) if float(shares).is_integer() else float(shares)
        position = {"shares": qty, "entry_price": ep, "entry_date": str(e_d) if e_d else None,
                    "value": qty * close, "gain": qty * (close - ep), "gain_pct": close / ep - 1.0,
                    "stop": stop, "highest_close": highest}
        if entry_price is None:
            notes.append("No entry price: the gain uses the close as the entry price.")
    size = None
    if account is not None:
        price = buy_limit if buy_limit is not None else (sum(buy_zone) / 2.0 if buy_zone else None)
        if price is None:
            notes.append("No size: the entry action is WAIT.")
        else:
            st = initial_stop(price)
            rps = price - st
            n_sh = int(min(account * risk / rps, account / price)) if rps > 0 else 0
            if entry == "BUY HALF":
                n_sh //= 2
            size = {"account": float(account), "risk": float(risk), "price": price, "stop": st, "risk_per_share": rps,
                    "shares": n_sh, "cost": n_sh * price, "share_of_account": n_sh * price / account,
                    "max_loss": n_sh * rps, "half": entry == "BUY HALF"}

    # ---- trading and the reference
    if has_volume and "volume" in df:
        dv = float((df["close"] * df["volume"]).tail(20).mean())
        if 0 < dv < LOW_DOLLAR_VOLUME:
            vol_sh = float(df["volume"].tail(20).mean())
            warnings.append(f"{sym} trades about {vol_sh:,.0f} shares a day (about {dv / 1e6:,.1f} million dollars): use "
                            "limit orders near the middle of the bid and the ask, not market orders.")
    backtest = _backtest(a, s["state"], dates, cost, cash_rate)

    return SpyGuide(
        symbol=sym, name=FUND_NAMES[sym], as_of=as_of_s, close=close, bars=len(df), history_start=dates[0],
        adjusted=adj is not None, sma20=sma20, sma50=sma50, sma200=sma200, atr14=atr, rsi2=rsi2, rsi14=rsi14,
        high_52w=high_52w, trend_state="IN" if state_in else "OUT", trend_since=since, regime=regime, timing=timing,
        enter_above=enter_above, exit_below=exit_below, entry_action=entry, exit_action=exit_a, buy_limit=buy_limit,
        buy_zone=buy_zone, trim_above=trim_above, highest_close=highest, protective_stop=protective, horizon=horizon,
        outcomes=outcomes, basis=basis, prob_up_history=p_hist, history_days=n_hist, prob_up=p_up, prob_exit=prob_exit,
        prob_reentry=prob_reentry, prob_stop=prob_stop, prob_zone=prob_zone, view=view, tilt=tilt, backtest=backtest,
        entry_reasons=entry_reasons, exit_reasons=exit_reasons, position=position, size=size, reference=ref_info,
        history_source=history_source, news=news, candles=cand, warnings=warnings, notes=notes,
        params={"band": band, "trail_atr": trail_atr, "horizon": horizon, "cost": cost, "cash_rate": cash_rate,
                "risk": risk, "news_days": news_days, "view_weights": vw, "tilt_sigma": TILT_SIGMA,
                "names": list(names) if names else list(MARKET_WORDS), "candles": candles})


def _view(df: pd.DataFrame, s: Dict[str, np.ndarray], sym: str, candles: bool, headlines, names, as_of_d: date,
          news_days: int) -> Tuple[Dict[str, dict], dict, dict]:
    sv = analyze_stock(df.tail(300).reset_index(drop=True), symbol=sym, candles=candles)
    c = s["close"]
    parts: Dict[str, dict] = {}
    k = min(63, len(c) - 1)
    r = math.log(c[-1] / c[-1 - k])
    sd = (sv.hv60 or sv.hv20) * math.sqrt(k / 252.0)
    z = r / sd if sd > 0 else 0.0
    parts["momentum"] = {"value": _clip(z / 2.0), "reason": f"3-month return {math.expm1(r):+.1%} "
                                                            f"({z:+.1f} standard deviations)"}
    cb = (sv.candles or {}).get("bias", "neutral") if candles else "neutral"
    parts["candles"] = {"value": {"bullish": 1.0, "bearish": -1.0}.get(cb, 0.0),
                        "reason": (sv.candle_note or f"candles {cb}") if candles else "not used (no candles)"}
    spot, atr = float(c[-1]), float(s["atr"][-1])
    sup = [lv for lv in sv.levels if lv.strong and spot - atr <= lv.price < spot]
    res = [lv for lv in sv.levels if lv.strong and spot < lv.price <= spot + atr]
    if sup and not res:
        lv = max(sup, key=lambda x: x.price)
        parts["levels"] = {"value": 0.5, "reason": f"strong support at {lv.price:.2f}, within 1 ATR below the price "
                                                   f"({lv.describe()})"}
    elif res and not sup:
        lv = min(res, key=lambda x: x.price)
        parts["levels"] = {"value": -0.5, "reason": f"strong resistance at {lv.price:.2f}, within 1 ATR above the "
                                                    f"price ({lv.describe()})"}
    elif sup and res:
        parts["levels"] = {"value": 0.0, "reason": "strong support and strong resistance within 1 ATR"}
    else:
        parts["levels"] = {"value": 0.0, "reason": "no strong level within 1 ATR of the price"}
    nm = list(names) if names else list(MARKET_WORDS)
    if headlines is not None:
        news = headline_tone(headlines, nm, as_of_d, news_days)
        parts["news"] = {"value": news["score"], "reason": f"{news['counted']} headlines in {news_days} days: "
                                                           f"{news['positive']} positive, {news['negative']} negative"}
    else:
        news = {"score": 0.0, "counted": 0, "positive": 0, "negative": 0, "items": []}
        parts["news"] = {"value": 0.0, "reason": "no headlines given"}
    cs = sv.candles or {}
    return parts, news, {"bias": cs.get("bias"), "score": cs.get("score")}


def _tracking(df: pd.DataFrame, adj: Optional[np.ndarray], rdf: pd.DataFrame, ra: np.ndarray) -> dict:
    """SPYX against SPY: correlation and beta of the daily returns (last 252 common days), and the yearly returns."""
    fa = adj if adj is not None else df["close"].to_numpy(dtype=float)
    both = pd.concat([pd.Series(fa, index=df["date"].to_numpy()), pd.Series(ra, index=rdf["date"].to_numpy())],
                     axis=1, join="inner").dropna()
    if len(both) <= 60:
        return {}
    win = both.pct_change().dropna().tail(252)
    var = float(win.iloc[:, 1].var())
    years = (len(both) - 1) / 252.0
    return {"since": str(pd.Timestamp(both.index[0]).date()), "days": int(len(both)), "window": int(len(win)),
            "correlation": float(win.iloc[:, 0].corr(win.iloc[:, 1])),
            "beta": float(win.iloc[:, 0].cov(win.iloc[:, 1]) / var) if var > 0 else None,
            "yearly_return": float((both.iloc[-1, 0] / both.iloc[0, 0]) ** (1 / years) - 1),
            "reference_yearly_return": float((both.iloc[-1, 1] / both.iloc[0, 1]) ** (1 / years) - 1)}
