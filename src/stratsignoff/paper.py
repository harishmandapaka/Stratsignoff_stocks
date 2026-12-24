"""Paper trading: a virtual account without money, to test your theories forward in time.

- ``PaperAccount``: cash, stock and option positions, market and limit orders, protective stops,
  option expiration and assignment, fees, and an independent check of the cash and the positions.
  Each order goes through the pre-trade guard of the risk policy, with the candle check.
- Price feeds: ``CsvFeed`` (daily prices in files; also for a replay of past days) and ``YahooFeed``
  (needs the ``yfinance`` package).
- Theories: ``candles`` (the candle check), ``covered_call`` (the covered-call planner) and
  ``strategy`` (any stratsignoff ``Strategy`` class). Each theory has its own account.
- ``Journal``: each assessment (for example "bullish for 5 bars" or "the call expires worthless,
  chance 76%") and its result when its time comes, with a scorecard for each theory.
- ``run_cycle``, ``replay`` and ``run_forever``: one daily cycle, a replay of past days, or a loop
  that runs each trading day after the market close.

No order goes to a broker. The account is a JSON file.
"""
from __future__ import annotations

import json
import math
import os
import time
from datetime import date, datetime, timedelta
from typing import Callable, Dict, List, Optional

import numpy as np
import pandas as pd

from .covered_call import atr, bs_call, load_prices, pick_covered_call, realized_vol
from .guard import PreTradeGuard
from .market_calendar import is_trading_day
from .policy import Policy

CONTRACT = 100
THEORY_TYPES = ("candles", "covered_call", "strategy")


def _d(x) -> Optional[date]:
    if x is None or x == "":
        return None
    if isinstance(x, date) and not isinstance(x, datetime):
        return x
    return pd.Timestamp(x).date()


def _s(x) -> Optional[str]:
    d = _d(x)
    return d.isoformat() if d else None


def _round(x, n=6):
    return None if x is None else round(float(x), n)


def parse_occ(symbol: str) -> Dict:
    """OCC option symbol (ROOT + YYMMDD + C/P + strike x 1000, 8 digits) to its parts."""
    s = symbol.strip().upper()
    if len(s) < 16 or s[-9] not in "CP" or not s[-8:].isdigit() or not s[-15:-9].isdigit():
        raise ValueError(f"not an OCC option symbol: {symbol!r} (example: MSFT270115C00485000)")
    root, ymd = s[:-15], s[-15:-9]
    return {"underlying": root, "expiration": date(2000 + int(ymd[:2]), int(ymd[2:4]), int(ymd[4:6])).isoformat(),
            "option_type": "call" if s[-9] == "C" else "put", "strike": int(s[-8:]) / 1000.0}


def occ_symbol(underlying: str, expiration, option_type: str, strike: float) -> str:
    e = _d(expiration)
    return f"{underlying.upper()}{e:%y%m%d}{'C' if option_type == 'call' else 'P'}{int(round(strike * 1000)):08d}"


# ----------------------------------------------------------------------------------- price feeds
class CsvFeed:
    """Daily prices from files in one folder.

    FOLDER/SYMBOL.csv: date, open, high, low, close[, volume]. FOLDER/chains/SYMBOL_chain.csv
    (optional): call quotes of the last date of the prices. FOLDER/events.json (optional): the
    next earnings date, the ex-dividend date and the dividend of each symbol. ``as_of`` replays a
    past day: the feed then gives only the bars up to that day.
    """

    def __init__(self, folder: str, as_of=None):
        self.folder = folder
        self.as_of: Optional[date] = _d(as_of)
        self._px: Dict[str, pd.DataFrame] = {}
        self._events: Optional[Dict] = None

    def _all(self, symbol: str) -> pd.DataFrame:
        sym = symbol.upper()
        if sym not in self._px:
            path = os.path.join(self.folder, f"{sym}.csv")
            if not os.path.exists(path):
                raise ValueError(f"no price file for {sym}: {path}")
            self._px[sym] = load_prices(path)
        return self._px[sym]

    def dates(self, symbol: str) -> List[date]:
        return [d.date() for d in self._all(symbol)["date"]]

    def bars(self, symbol: str) -> pd.DataFrame:
        df = self._all(symbol)
        if self.as_of is not None:
            df = df[df["date"].dt.date <= self.as_of]
        if df.empty:
            raise ValueError(f"no bars for {symbol.upper()} up to {self.as_of}")
        return df.reset_index(drop=True)

    def bar(self, symbol: str) -> Optional[dict]:
        """The bar of the feed date, or None if the symbol has no bar on that date."""
        df = self.bars(symbol)
        last = df.iloc[-1]
        if self.as_of is not None and last["date"].date() != self.as_of:
            return None
        return {k: (last[k].date().isoformat() if k == "date" else float(last[k])) for k in df.columns}

    def price(self, symbol: str) -> float:
        return float(self.bars(symbol)["close"].iloc[-1])

    def today(self, symbols) -> date:
        if self.as_of is not None:
            return self.as_of
        return max(self.dates(s)[-1] for s in symbols)

    def chain(self, symbol: str) -> Optional[pd.DataFrame]:
        """Call quotes, only for the last date of the price file (the date of the quotes)."""
        path = os.path.join(self.folder, "chains", f"{symbol.upper()}_chain.csv")
        if not os.path.exists(path):
            return None
        if self.as_of is not None and self.as_of != self.dates(symbol)[-1]:
            return None
        return pd.read_csv(path)

    def events(self, symbol: str) -> Dict:
        if self._events is None:
            path = os.path.join(self.folder, "events.json")
            self._events = {}
            if os.path.exists(path):
                with open(path, encoding="utf-8") as fh:
                    self._events = json.load(fh)
        e = dict(self._events.get(symbol.upper(), {}))
        today = self.as_of or self.dates(symbol)[-1]
        out = {}
        if e.get("earnings") and _d(e["earnings"]) >= today:
            out["earnings"] = e["earnings"]
        if e.get("ex_dividend") and _d(e["ex_dividend"]) > today and e.get("dividend"):
            out["ex_dividend"], out["dividend"] = e["ex_dividend"], float(e["dividend"])
        return out


class YahooFeed:
    """Daily prices, call quotes and events from Yahoo Finance (needs: pip install yfinance).

    Yahoo Finance data is for personal use only. During market hours the last bar is the bar of
    today, not complete: the run loop runs after the close.
    """

    def __init__(self):
        self._bars: Dict[str, pd.DataFrame] = {}
        self._full: Dict[str, tuple] = {}
        self.as_of: Optional[date] = None

    def bars(self, symbol: str) -> pd.DataFrame:
        from .covered_call import fetch_yahoo_prices
        sym = symbol.upper()
        if sym not in self._bars:
            self._bars[sym] = load_prices(fetch_yahoo_prices(sym, period="2y"))
        return self._bars[sym]

    def dates(self, symbol: str) -> List[date]:
        return [d.date() for d in self.bars(symbol)["date"]]

    def bar(self, symbol: str) -> Optional[dict]:
        last = self.bars(symbol).iloc[-1]
        if self.as_of is not None and last["date"].date() != self.as_of:
            return None
        return {k: (last[k].date().isoformat() if k == "date" else float(last[k])) for k in self.bars(symbol).columns}

    def price(self, symbol: str) -> float:
        return float(self.bars(symbol)["close"].iloc[-1])

    def today(self, symbols) -> date:
        self.as_of = max(self.dates(s)[-1] for s in symbols)
        return self.as_of

    def _fetch(self, symbol: str):
        from .covered_call import fetch_yahoo
        sym = symbol.upper()
        if sym not in self._full:
            self._full[sym] = fetch_yahoo(sym)
        return self._full[sym]

    def chain(self, symbol: str) -> Optional[pd.DataFrame]:
        return self._fetch(symbol)[1]

    def events(self, symbol: str) -> Dict:
        ev = self._fetch(symbol)[2]
        out = {}
        if ev.get("earnings"):
            out["earnings"] = _s(ev["earnings"])
        if ev.get("ex_dividend") and ev.get("dividend"):
            out["ex_dividend"], out["dividend"] = _s(ev["ex_dividend"]), float(ev["dividend"])
        return out


def make_feed(data: Dict, as_of=None):
    """The feed of a configuration: {"source": "yahoo"} or {"source": "csv", "folder": "..."}."""
    src = (data or {}).get("source", "yahoo")
    if src == "csv":
        return CsvFeed(data["folder"], as_of=as_of)
    if src == "yahoo":
        if as_of is not None:
            raise ValueError("a replay needs daily prices in files: use \"data\": {\"source\": \"csv\", \"folder\": ...}")
        return YahooFeed()
    raise ValueError(f"unknown data source {src!r}: use 'yahoo' or 'csv'")


# ----------------------------------------------------------------------------------- the account
class PaperAccount:
    """A virtual account without money. The state is one JSON file.

    Market orders of a theory fill at the open of the next bar (``fill="next_open"``) or at the
    close of the decision bar (``fill="close"``). Manual market orders fill at the last price.
    Option orders fill at the quotes of the day (bid/ask), or at Black-Scholes model prices when
    there are no quotes, with a spread. A short call that expires in the money is assigned: the
    shares go at the strike price.
    """

    def __init__(self, state: Dict, path: Optional[str] = None):
        self.state, self.path = state, path

    # ---- files
    @classmethod
    def create(cls, path: Optional[str], name: str, cash: float = 100_000.0, fee_per_share: float = 0.0,
               fee_per_contract: float = 0.65, slippage_bps: float = 2.0, option_spread: float = 0.10,
               fill: str = "next_open", start: Optional[str] = None) -> "PaperAccount":
        if cash <= 0:
            raise ValueError("the start cash must be more than 0")
        if fill not in ("next_open", "close"):
            raise ValueError("fill must be 'next_open' or 'close'")
        state = {"version": 1, "name": name, "created": start or date.today().isoformat(), "start_cash": float(cash),
                 "cash": float(cash), "settings": {"fee_per_share": fee_per_share, "fee_per_contract": fee_per_contract,
                                                   "slippage_bps": slippage_bps, "option_spread": option_spread, "fill": fill},
                 "positions": {}, "stops": {}, "pending": [], "open_orders": [], "orders": [], "fills": [],
                 "ledger": [], "equity": [], "next_id": 1, "day": {"date": None, "start_equity": float(cash), "orders": 0},
                 "last_day": None, "stopped": {}}
        acct = cls(state, path)
        if path:
            acct.save()
        return acct

    @classmethod
    def load(cls, path: str) -> "PaperAccount":
        with open(path, encoding="utf-8") as fh:
            return cls(json.load(fh), path)

    @classmethod
    def open(cls, path: str, name: str, **settings) -> "PaperAccount":
        return cls.load(path) if os.path.exists(path) else cls.create(path, name, **settings)

    def save(self) -> None:
        if not self.path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.state, fh, indent=1)
        os.replace(tmp, self.path)

    # ---- simple views
    @property
    def name(self) -> str:
        return self.state["name"]

    @property
    def cash(self) -> float:
        return self.state["cash"]

    @property
    def positions(self) -> Dict[str, Dict]:
        return self.state["positions"]

    def qty(self, symbol: str) -> float:
        return float(self.positions.get(symbol.upper(), {}).get("qty", 0.0))

    def pending_qty(self, symbol: str) -> float:
        return sum(p["order"]["qty"] * (1 if p["order"]["side"] == "buy" else -1)
                   for p in self.state["pending"] if p["order"]["symbol"].upper() == symbol.upper())

    def short_calls(self, underlying: str) -> List[str]:
        return [s for s, p in self.positions.items() if p.get("asset_class") == "option" and p.get("option_type") == "call"
                and p.get("underlying") == underlying.upper() and p["qty"] < 0]

    def _new_id(self) -> str:
        n = self.state["next_id"]
        self.state["next_id"] = n + 1
        return f"P{n:06d}"

    # ---- prices
    def option_price(self, pos: Dict, feed, today: date, spot: Optional[float] = None) -> Dict:
        """bid, ask and mid of an option: the quotes of the day, or a model price with a spread."""
        und = pos["underlying"]
        spot = feed.price(und) if spot is None else spot
        exp = _d(pos["expiration"])
        if exp <= today:
            k = pos["strike"]
            v = max(0.0, spot - k) if pos["option_type"] == "call" else max(0.0, k - spot)
            return {"bid": v, "ask": v, "mid": v, "source": "intrinsic"}
        chain = feed.chain(und) if pos["option_type"] == "call" else None
        if chain is not None and len(chain):
            c = chain[(pd.to_datetime(chain["expiration"]).dt.date == exp) & (np.isclose(chain["strike"], pos["strike"]))]
            if len(c):
                bid, ask = float(c["bid"].iloc[0] or 0.0), float(c["ask"].iloc[0] or 0.0)
                if ask >= bid > 0:
                    return {"bid": bid, "ask": ask, "mid": (bid + ask) / 2.0, "source": "quotes"}
        t = (exp - today).days / 365.0
        vol = float(pos.get("iv") or 0.3)
        if pos["option_type"] == "call":
            px = bs_call(spot, pos["strike"], t, vol)
        else:  # put-call parity (no dividends)
            px = bs_call(spot, pos["strike"], t, vol) - spot + pos["strike"]
        half = self.state["settings"]["option_spread"] / 2.0
        return {"bid": px * (1 - half), "ask": px * (1 + half), "mid": px, "source": "model"}

    def marks(self, feed, today: date) -> Dict[str, float]:
        out = {}
        for s, p in self.positions.items():
            if p.get("asset_class") == "option":
                out[s] = self.option_price(p, feed, today)["mid"]
            else:
                out[s] = feed.price(s)
        return out

    def equity(self, marks: Dict[str, float]) -> float:
        return self.cash + sum(p["qty"] * marks[s] * p.get("multiplier", 1) for s, p in self.positions.items())

    def portfolio(self, marks: Dict[str, float], today: date) -> Dict:
        """The portfolio for the pre-trade guard."""
        eq = self.equity(marks)
        day = self.state["day"]
        if day["date"] != today.isoformat():
            day.update(date=today.isoformat(), start_equity=eq, orders=0)
        return {"equity": eq, "day_pnl": eq - day["start_equity"], "orders_today": day["orders"],
                "positions": {s: {"qty": p["qty"], "price": marks[s], "multiplier": p.get("multiplier", 1)}
                              for s, p in self.positions.items()}}

    # ---- the cash and position book
    def _book(self, symbol: str, qty: float, price: float, fee: float, today: date, meta: Dict, reason: str,
              order_id: str = "") -> Dict:
        sym = symbol.upper()
        mult = float(meta.get("multiplier", 1))
        flow = -qty * price * mult - fee
        self.state["cash"] = self.cash + flow
        pos = self.positions.get(sym)
        realized = 0.0
        if pos is None:
            pos = {"qty": 0.0, "avg_price": 0.0, "opened": today.isoformat(), **meta}
            self.positions[sym] = pos
        old = pos["qty"]
        new = old + qty
        if old == 0 or (old > 0) == (qty > 0):           # open or add
            pos["avg_price"] = (abs(old) * pos["avg_price"] + abs(qty) * price) / abs(new) if new else 0.0
            if old == 0:
                pos["opened"] = today.isoformat()
        else:                                            # reduce, close or reverse
            closed = min(abs(qty), abs(old))
            realized = closed * (price - pos["avg_price"]) * (1 if old > 0 else -1) * mult
            if abs(qty) > abs(old):
                pos["avg_price"], pos["opened"] = price, today.isoformat()
        pos["qty"] = new
        if abs(new) < 1e-9:
            del self.positions[sym]
            self.state["stops"].pop(sym, None)
        fill = {"id": order_id or self._new_id(), "date": today.isoformat(), "symbol": sym, "qty": qty,
                "price": _round(price), "fee": _round(fee), "cash_flow": _round(flow), "realized": _round(realized),
                "reason": reason, "multiplier": mult}
        self.state["fills"].append(fill)
        self.state["ledger"].append({"date": today.isoformat(), "amount": _round(flow), "ref": fill["id"], "why": reason})
        return fill

    def _fee(self, qty: float, meta: Dict) -> float:
        st = self.state["settings"]
        if meta.get("asset_class") == "option":
            return abs(qty) * st["fee_per_contract"]
        return abs(qty) * st["fee_per_share"]

    # ---- orders
    def place(self, order: Dict, feed, today: date, guard: Optional[PreTradeGuard] = None, bars=None,
              immediate: bool = True, note: str = "") -> Dict:
        """Check one order with the guard, then fill it, or keep it as a pending or open order.

        order: symbol, side (buy/sell), qty, and optional stop_price and limit_price. An option
        order also has asset_class "option" (the symbol is an OCC symbol). ``immediate=False``
        keeps a market order to the next bar when the fill setting is ``next_open``.
        """
        o = dict(order)
        o["symbol"] = str(o.get("symbol", "")).upper()
        is_option = o.get("asset_class") == "option"
        meta = {"asset_class": "stock", "multiplier": 1}
        if is_option:
            parts = parse_occ(o["symbol"])
            o.setdefault("underlying", parts["underlying"])
            o.setdefault("option_type", parts["option_type"])
            meta = {"asset_class": "option", "multiplier": CONTRACT, **parts}
        # the price of the order for the guard
        if is_option:
            pos = self.positions.get(o["symbol"]) or {**meta, "iv": o.get("iv")}
            q = self.option_price({**pos, "iv": pos.get("iv") or o.get("iv")}, feed, today)
            o["price"] = q["bid"] if o.get("side") == "sell" else q["ask"]
        else:
            o["price"] = feed.price(o["symbol"])
        if o.get("limit_price") is not None:
            o["price"] = float(o["limit_price"]) if not is_option else o["price"]
        oid = self._new_id()
        marks = self.marks(feed, today)
        marks.setdefault(o["symbol"], o["price"] if is_option else feed.price(o["symbol"]))
        pf = self.portfolio(marks, today)
        decision = guard.check({k: v for k, v in o.items() if k != "limit_price"}, pf, bars=bars) if guard else None
        rec = {"id": oid, "date": today.isoformat(), "order": {k: o[k] for k in o if k != "price"},
               "price": _round(o["price"]), "decision": decision.to_dict() if decision else None, "note": note}
        self.state["orders"].append(rec)
        if decision is not None and not decision.allowed:
            rec["status"] = "rejected"
            return rec
        self.state["day"]["orders"] += 1
        qty = float(o["qty"]) * (1 if o["side"] == "buy" else -1)
        if is_option:
            q = self.option_price({**(self.positions.get(o["symbol"]) or meta), "iv": o.get("iv") or
                                   (self.positions.get(o["symbol"]) or {}).get("iv")}, feed, today)
            if q["source"] == "quotes":   # the same fill rule as the covered-call planner
                spread = q["ask"] - q["bid"]
                px = max(q["mid"] - 0.25 * spread, q["bid"]) if qty < 0 else min(q["mid"] + 0.25 * spread, q["ask"])
            else:
                px = q["bid"] if qty < 0 else q["ask"]
            lim = o.get("limit_price")
            if lim is not None and ((qty < 0 and px < lim) or (qty > 0 and px > lim)):
                rec["status"] = "canceled"          # option limit orders are day orders
                rec["why"] = f"the {q['source']} price {px:.2f} does not reach the limit {lim:.2f}"
                return rec
            fill = self._book(o["symbol"], qty, px, self._fee(qty, meta), today,
                              {**meta, "iv": o.get("iv")}, f"option {q['source']}", oid)
            rec["status"], rec["fill"] = "filled", fill
            return rec
        # stocks
        if o.get("limit_price") is not None:
            lim = float(o["limit_price"])
            px_now = feed.price(o["symbol"])
            if (qty > 0 and px_now <= lim) or (qty < 0 and px_now >= lim):
                fill = self._book(o["symbol"], qty, px_now, self._fee(qty, meta), today, meta, "limit", oid)
                self._set_stop(o, qty)
                rec["status"], rec["fill"] = "filled", fill
            else:
                self.state["open_orders"].append({"id": oid, "date": today.isoformat(), "order": o})
                rec["status"] = "open"
            return rec
        if not immediate and self.state["settings"]["fill"] == "next_open":
            self.state["pending"].append({"id": oid, "date": today.isoformat(), "order": o})
            rec["status"] = "pending"
            return rec
        slip = self.state["settings"]["slippage_bps"] / 1e4
        px = feed.price(o["symbol"]) * (1 + slip if qty > 0 else 1 - slip)
        fill = self._book(o["symbol"], qty, px, self._fee(qty, meta), today, meta, "market", oid)
        self._set_stop(o, qty)
        rec["status"], rec["fill"] = "filled", fill
        return rec

    def _set_stop(self, o: Dict, qty: float) -> None:
        sym = o["symbol"]
        if sym in self.positions and o.get("stop_price") is not None:
            self.state["stops"][sym] = float(o["stop_price"])

    def cancel(self, order_id: str) -> bool:
        for key in ("open_orders", "pending"):
            for i, x in enumerate(self.state[key]):
                if x["id"] == order_id:
                    del self.state[key][i]
                    return True
        return False

    # ---- one new bar
    def advance(self, feed, today: date) -> List[Dict]:
        """Process the bar of ``today`` one time (``on_day``); a second call on the same day does nothing."""
        if self.state.get("last_day") is not None and self.state["last_day"] >= today.isoformat():
            return []
        events = self.on_day(feed, today)
        self.state["last_day"] = today.isoformat()
        return events

    def bars_since_stop(self, symbol: str, feed, today: date) -> Optional[int]:
        """Bars from the last stop of the symbol to today, or None if it had no stop."""
        d = self.state.get("stopped", {}).get(symbol.upper())
        if d is None:
            return None
        return sum(1 for x in feed.dates(symbol) if _d(d) < x <= today)

    def on_day(self, feed, today: date) -> List[Dict]:
        """Process the bar of ``today``: pending market orders at the open, stops, limit orders,
        option expirations at the close, and short calls without shares."""
        events: List[Dict] = []
        slip = self.state["settings"]["slippage_bps"] / 1e4
        keep = []
        for p in self.state["pending"]:
            o = p["order"]
            bar = feed.bar(o["symbol"])
            if bar is None or p["date"] >= today.isoformat():
                keep.append(p)
                continue
            qty = float(o["qty"]) * (1 if o["side"] == "buy" else -1)
            px = bar["open"] * (1 + slip if qty > 0 else 1 - slip)
            meta = {"asset_class": "stock", "multiplier": 1}
            fill = self._book(o["symbol"], qty, px, self._fee(qty, meta), today, meta, "market (next open)", p["id"])
            self._set_stop(o, qty)
            events.append({"event": "fill", **fill})
        self.state["pending"] = keep
        for sym, stop in list(self.state["stops"].items()):
            pos = self.positions.get(sym)
            bar = feed.bar(sym) if pos else None
            if not pos or bar is None:
                continue
            if pos["qty"] > 0 and bar["low"] <= stop:
                px = min(bar["open"], stop)
            elif pos["qty"] < 0 and bar["high"] >= stop:
                px = max(bar["open"], stop)
            else:
                continue
            q = -pos["qty"]
            fill = self._book(sym, q, px, self._fee(q, pos), today, pos, "stop")
            self.state.setdefault("stopped", {})[sym] = today.isoformat()
            events.append({"event": "stop", **fill})
        still = []
        for x in self.state["open_orders"]:
            o = x["order"]
            bar = feed.bar(o["symbol"])
            if bar is None or x["date"] >= today.isoformat():
                still.append(x)
                continue
            lim = float(o["limit_price"])
            qty = float(o["qty"]) * (1 if o["side"] == "buy" else -1)
            if qty > 0 and bar["low"] <= lim:
                px = min(bar["open"], lim)
            elif qty < 0 and bar["high"] >= lim:
                px = max(bar["open"], lim)
            else:
                still.append(x)
                continue
            meta = {"asset_class": "stock", "multiplier": 1}
            fill = self._book(o["symbol"], qty, px, self._fee(qty, meta), today, meta, "limit", x["id"])
            self._set_stop(o, qty)
            events.append({"event": "fill", **fill})
        self.state["open_orders"] = still
        events += self._expire(feed, today)
        events += self._cover_naked_calls(feed, today)
        return events

    def _expire(self, feed, today: date) -> List[Dict]:
        events = []
        for sym, p in list(self.positions.items()):
            if p.get("asset_class") != "option" or _d(p["expiration"]) > today:
                continue
            und, k, n = p["underlying"], p["strike"], p["qty"]
            bars = feed.bars(und)
            at = bars[bars["date"].dt.date <= _d(p["expiration"])]
            close = float((at if len(at) else bars)["close"].iloc[-1])
            itm = close > k if p["option_type"] == "call" else close < k
            if p["option_type"] == "call" and n < 0 and itm and self.qty(und) >= abs(n) * CONTRACT:
                # assignment of a covered call: the shares go at the strike price
                self._book(sym, -n, 0.0, 0.0, today, p, "assigned")
                fill = self._book(und, n * CONTRACT, k, 0.0, today, {"asset_class": "stock", "multiplier": 1}, "assignment")
                events.append({"event": "assigned", "symbol": sym, "underlying": und, "strike": k, "close": close, **fill})
            else:
                value = max(0.0, close - k) if p["option_type"] == "call" else max(0.0, k - close)
                fill = self._book(sym, -n, value, 0.0, today, p, "expired" if value == 0 else "cash settlement")
                events.append({"event": "expired" if value == 0 else "settled", "symbol": sym, "close": close, **fill})
        return events

    def _cover_naked_calls(self, feed, today: date) -> List[Dict]:
        events = []
        for und in {p["underlying"] for p in self.positions.values() if p.get("asset_class") == "option"}:
            shares = max(self.qty(und), 0.0)
            for sym in self.short_calls(und):
                p = self.positions[sym]
                need = abs(p["qty"]) * CONTRACT
                if shares >= need:
                    shares -= need
                    continue
                q = self.option_price(p, feed, today)
                n = -p["qty"]
                fill = self._book(sym, n, q["ask"], self._fee(n, p), today, p, "buy back: no shares")
                events.append({"event": "covered", **fill})
        return events

    # ---- records
    def snapshot(self, feed, today: date) -> Dict:
        m = self.marks(feed, today)
        eq = self.equity(m)
        rec = {"date": today.isoformat(), "equity": _round(eq, 4), "cash": _round(self.cash, 4),
               "positions": {s: p["qty"] for s, p in self.positions.items()}}
        curve = self.state["equity"]
        if curve and curve[-1]["date"] == rec["date"]:
            curve[-1] = rec
        else:
            curve.append(rec)
        return rec

    def verify(self) -> List[str]:
        """An independent check: the cash from the ledger, and the positions from the fills."""
        problems = []
        cash = self.state["start_cash"] + sum(x["amount"] for x in self.state["ledger"])
        if abs(cash - self.cash) > 1e-4 * max(1.0, abs(self.cash)):
            problems.append(f"cash {self.cash:.4f} is not the start cash plus the ledger {cash:.4f}")
        flows = sum(f["cash_flow"] for f in self.state["fills"])
        if abs(self.state["start_cash"] + flows - self.cash) > 1e-4 * max(1.0, abs(self.cash)):
            problems.append("the cash flows of the fills do not agree with the cash")
        pos: Dict[str, float] = {}
        for f in self.state["fills"]:
            pos[f["symbol"]] = pos.get(f["symbol"], 0.0) + f["qty"]
        pos = {s: q for s, q in pos.items() if abs(q) > 1e-9}
        book = {s: p["qty"] for s, p in self.positions.items()}
        if set(pos) != set(book) or any(abs(pos[s] - book[s]) > 1e-9 for s in pos):
            problems.append(f"positions {book} are not the sum of the fills {pos}")
        for f in self.state["fills"]:
            if abs(f["cash_flow"] - (-f["qty"] * f["price"] * f["multiplier"] - f["fee"])) > 1e-3:
                problems.append(f"fill {f['id']}: the cash flow is not -qty x price x multiplier - fee")
        return problems

    def summary(self, feed=None, today: Optional[date] = None) -> Dict:
        curve = self.state["equity"]
        eq = [x["equity"] for x in curve]
        peak, mdd = -math.inf, 0.0
        for v in eq:
            peak = max(peak, v)
            mdd = max(mdd, 1 - v / peak if peak > 0 else 0.0)
        last = eq[-1] if eq else self.state["start_cash"]
        return {"name": self.name, "start": curve[0]["date"] if curve else None, "last": curve[-1]["date"] if curve else None,
                "days": len(curve), "start_cash": self.state["start_cash"], "equity": _round(last, 2),
                "return": _round(last / self.state["start_cash"] - 1, 6), "max_drawdown": _round(mdd, 6),
                "fills": len(self.state["fills"]), "orders": len(self.state["orders"]),
                "rejected": sum(1 for o in self.state["orders"] if o.get("status") == "rejected"),
                "realized": _round(sum(f["realized"] for f in self.state["fills"]), 2),
                "fees": _round(sum(f["fee"] for f in self.state["fills"]), 2),
                "positions": {s: p["qty"] for s, p in self.positions.items()}}


# ----------------------------------------------------------------------------------- the journal
class Journal:
    """Assessments (forward claims) of the theories, and their results.

    kind "direction": the price moves in ``direction`` (+1 or -1) in ``horizon`` bars.
    kind "covered_call": the call expires worthless; the claim has the chance ``p_keep``.
    kind "trade": a position of a strategy, from the entry to the exit.
    """

    def __init__(self, path: Optional[str] = None):
        self.path = path
        self.items: List[Dict] = []
        if path and os.path.exists(path):
            with open(path, encoding="utf-8") as fh:
                self.items = json.load(fh)

    def save(self) -> None:
        if not self.path:
            return
        os.makedirs(os.path.dirname(os.path.abspath(self.path)), exist_ok=True)
        tmp = self.path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.items, fh, indent=1)
        os.replace(tmp, self.path)

    def add(self, theory: str, symbol: str, kind: str, today: date, price: float, **fields) -> Dict:
        claim = ("direction", "horizon", "strike", "expiration")
        key = (theory, symbol.upper(), kind, today.isoformat(), tuple(fields.get(k) for k in claim))
        for x in self.items:   # the same claim of a theory on the same day is one assessment (a run can repeat)
            if (x["theory"], x["symbol"], x["kind"], x["date"], tuple(x.get(k) for k in claim)) == key:
                return x
        item = {"id": len(self.items) + 1, "theory": theory, "symbol": symbol.upper(), "kind": kind,
                "date": today.isoformat(), "price": _round(price), "status": "open", **fields}
        self.items.append(item)
        return item

    def open_trade(self, theory: str, symbol: str) -> Optional[Dict]:
        return next((x for x in reversed(self.items) if x["theory"] == theory and x["symbol"] == symbol.upper()
                     and x["kind"] == "trade" and x["status"] == "open"), None)

    def score(self, feed, today: date) -> int:
        """Score the assessments whose time has come. Returns the number of new results."""
        n = 0
        for x in self.items:
            if x["status"] != "open" or x["kind"] == "trade":
                continue
            try:
                bars = feed.bars(x["symbol"])
            except ValueError:
                continue
            days = [d.date() for d in bars["date"]]
            start = _d(x["date"])
            if x["kind"] == "direction":
                later = [i for i, d in enumerate(days) if d > start]
                if len(later) < x["horizon"]:
                    continue
                i = later[x["horizon"] - 1]
                px = float(bars["close"].iloc[i])
                r = px / x["price"] - 1
                x.update(status="scored", result_date=days[i].isoformat(), result_price=_round(px), result=_round(r),
                         hit=bool(r * x["direction"] > 0))
                n += 1
            elif x["kind"] == "covered_call":
                exp = _d(x["expiration"])
                if today < exp or not any(d >= exp for d in days):
                    continue
                at = [i for i, d in enumerate(days) if d <= exp]
                px = float(bars["close"].iloc[at[-1]])
                x.update(status="scored", result_date=days[at[-1]].isoformat(), result_price=_round(px),
                         kept=bool(px <= x["strike"]), hit=bool(px <= x["strike"]))
                n += 1
        return n

    def close_trade(self, theory: str, symbol: str, price: float, today: date) -> Optional[Dict]:
        x = self.open_trade(theory, symbol)
        if x is None:
            return None
        r = (price / x["price"] - 1) * x["direction"]
        x.update(status="scored", result_date=today.isoformat(), result_price=_round(price), result=_round(r), hit=bool(r > 0))
        return x

    def scorecard(self, feed=None) -> List[Dict]:
        """One row for each theory and kind: the number of results, the hit rate and more."""
        rows = []
        keys = sorted({(x["theory"], x["kind"]) for x in self.items})
        for theory, kind in keys:
            items = [x for x in self.items if x["theory"] == theory and x["kind"] == kind]
            done = [x for x in items if x["status"] == "scored"]
            row = {"theory": theory, "kind": kind, "assessments": len(items), "open": len(items) - len(done),
                   "scored": len(done), "hits": sum(1 for x in done if x["hit"]),
                   "hit_rate": _round(sum(1 for x in done if x["hit"]) / len(done), 4) if done else None}
            if kind in ("direction", "trade") and done:
                row["avg_result"] = _round(float(np.mean([x["result"] * (x["direction"] if kind == "direction" else 1)
                                                          for x in done])), 6)
            if kind == "direction" and done and feed is not None:
                row["base_rate"] = _round(self._base_rate(done, feed), 4)
            if kind == "covered_call" and done:
                row["predicted_keep"] = _round(float(np.mean([x["p_keep"] for x in done])), 4)
                row["premium"] = _round(sum(x.get("premium", 0.0) * x.get("contracts", 1) * CONTRACT for x in done), 2)
            rows.append(row)
        return rows

    @staticmethod
    def _base_rate(done: List[Dict], feed) -> float:
        """The share of all windows of the same length, symbols and period that moved in the claimed direction."""
        hits = total = 0
        for x in done:
            bars = feed.bars(x["symbol"])
            c = bars["close"].to_numpy()
            h = x["horizon"]
            if len(c) <= h:
                continue
            fwd = c[h:] / c[:-h] - 1
            hits += int(np.sum(fwd * x["direction"] > 0))
            total += len(fwd)
        return hits / total if total else float("nan")


# ----------------------------------------------------------------------------------- theories
def _guard(policy: Policy) -> PreTradeGuard:
    return PreTradeGuard(Policy.from_dict({**policy.to_dict(), "max_price_age_seconds": None}))


def _policy_qty(qty: float, price: float, held: float, policy: Policy) -> int:
    """The order size, made smaller to obey the order and position limits of the policy (sign kept)."""
    if qty == 0 or price <= 0:
        return 0
    n = abs(qty)
    n = min(n, math.floor(0.99 * policy.max_order_notional / price))
    room = math.floor(0.99 * policy.max_position_notional / price) - abs(held)
    if (held >= 0) == (qty > 0):          # a larger position: keep inside the position limit
        n = min(n, max(room, 0))
    return int(n) * (1 if qty > 0 else -1)


def _policy_stop(close: float, stop: float, direction: int, policy: Policy) -> float:
    """The stop price, moved nearer to the price when it is farther than the policy allows."""
    most = 0.98 * policy.max_stop_distance_pct * close
    dist = min(abs(close - stop), most)
    return round(close - direction * dist, 2)


def theory_candles(acct: PaperAccount, journal: Journal, feed, today: date, symbols: List[str], params: Dict,
                   policy: Policy) -> List[Dict]:
    """Buy when the candle check is bullish (and sell short when bearish, with allow_short); exit after
    ``horizon`` bars, at the stop, or when the candles turn against the position. Each bias is an assessment."""
    from .candle_check import candle_check
    name, horizon = params["name"], int(params.get("horizon", 5))
    pct, stop_atr = float(params.get("position_pct", 0.10)), float(params.get("stop_atr", 2.0))
    min_score, allow_short, trade = float(params.get("min_score", 2.0)), bool(params.get("allow_short", False)), \
        bool(params.get("trade", True))
    guard, actions = _guard(policy), []
    for sym in symbols:
        bars = feed.bars(sym)
        if feed.bar(sym) is None or len(bars) < 30:
            continue
        chk = candle_check(bars, symbol=sym, min_score=min_score)
        close = float(bars["close"].iloc[-1])
        direction = {"bullish": 1, "bearish": -1}.get(chk.bias, 0)
        if direction:
            lead = chk.lead()
            journal.add(name, sym, "direction", today, close, direction=direction, horizon=horizon, score=chk.score,
                        signal=lead.label() if lead else "")
        if not trade:
            continue
        held = acct.qty(sym) + acct.pending_qty(sym)
        if held != 0:
            opened = _d(acct.positions.get(sym, {}).get("opened")) or today
            n_bars = sum(1 for d in feed.dates(sym) if opened < d <= today)
            if n_bars >= horizon or direction == -np.sign(held):
                side = "sell" if held > 0 else "buy"
                r = acct.place({"symbol": sym, "side": side, "qty": abs(held)}, feed, today, guard, bars, immediate=False,
                               note=f"exit after {n_bars} bars" if n_bars >= horizon else "the candles turned")
                actions.append(r)
            continue
        if direction == 0 or (direction < 0 and not allow_short):
            continue
        wait = acct.bars_since_stop(sym, feed, today)
        if wait is not None and wait < int(params.get("cooldown", 5)):
            continue
        equity = acct.equity(acct.marks(feed, today))
        qty = abs(_policy_qty(math.floor(equity * pct / close) * direction, close, 0.0, policy))
        if qty <= 0:
            continue
        a = atr(bars["high"].to_numpy(), bars["low"].to_numpy(), bars["close"].to_numpy())
        stop = _policy_stop(close, close - direction * stop_atr * a, direction, policy)
        order = {"symbol": sym, "side": "buy" if direction > 0 else "sell", "qty": qty, "stop_price": stop}
        actions.append(acct.place(order, feed, today, guard, bars, immediate=False, note=f"candles {chk.bias} {chk.score:+.1f}"))
    return actions


def theory_covered_call(acct: PaperAccount, journal: Journal, feed, today: date, symbols: List[str], params: Dict,
                        policy: Policy) -> List[Dict]:
    """Own the shares (buy 100 with a stop) and sell the call that the covered-call planner chooses.
    At expiration the shares can be called away; then the theory buys them again. Each call is an assessment."""
    name, shares = params["name"], int(params.get("shares", 100))
    stop_pct, ratio = float(params.get("stop_pct", 0.08)), float(params.get("model_vol_ratio", 0.6))
    tenors = [int(t) for t in params.get("tenors", [7, 14, 21])]
    guard, actions = _guard(policy), []
    for sym in symbols:
        bars = feed.bars(sym)
        if feed.bar(sym) is None or len(bars) < 60:
            continue
        close = float(bars["close"].iloc[-1])
        held = acct.qty(sym) + acct.pending_qty(sym)
        if held < shares:
            wait = acct.bars_since_stop(sym, feed, today)
            if wait is not None and wait < int(params.get("cooldown", 5)):
                continue
            if params.get("trade", True):
                order = {"symbol": sym, "side": "buy", "qty": shares - held,
                         "stop_price": _policy_stop(close, close * (1 - stop_pct), 1, policy)}
                actions.append(acct.place(order, feed, today, guard, bars, immediate=False, note="shares for covered calls"))
            continue
        if acct.qty(sym) < CONTRACT or acct.short_calls(sym):
            continue
        chain = feed.chain(sym)
        hv = (realized_vol(bars["close"].to_numpy(), 20) + realized_vol(bars["close"].to_numpy(), 60)) / 2.0
        ev = feed.events(sym)
        plan = pick_covered_call(bars, chain, symbol=sym, as_of=today.isoformat(), tenors=tenors, shares=int(acct.qty(sym)),
                                 earnings=ev.get("earnings"), ex_dividend=ev.get("ex_dividend"),
                                 dividend=ev.get("dividend", 0.0), iv=None if chain is not None else ratio * hv,
                                 max_delta=float(params.get("max_delta", 0.5)), candles=bool(params.get("candles", True)))
        b = plan.best
        if b is None:
            continue
        order = {**plan.order(), "iv": b.iv or ratio * hv}
        r = acct.place(order, feed, today, guard, bars, note=f"{b.tenor}-day call, delta {b.delta:.2f}")
        actions.append(r)
        if r.get("status") == "filled":
            journal.add(name, sym, "covered_call", today, close, strike=b.strike, expiration=b.expiration,
                        p_keep=_round(b.p_keep, 4), premium=_round(r["fill"]["price"]), contracts=int(abs(r["fill"]["qty"])),
                        delta=_round(b.delta, 4), tenor=b.tenor, source=plan.source)
    return actions


def _load_factory(target: str):
    from .cli import load_strategy
    return load_strategy(target)


def theory_strategy(acct: PaperAccount, journal: Journal, feed, today: date, symbols: List[str], params: Dict,
                    policy: Policy) -> List[Dict]:
    """Run a stratsignoff Strategy on the history of each symbol, and follow its position. Each symbol gets
    an equal part of the account. Each position is an assessment from the entry to the exit."""
    from .engine import Engine
    from .signoff import config_for_rules
    name = params["name"]
    factory = _load_factory(params.get("strategy", "builtin:sma_cross_with_stop"))
    cfg = config_for_rules([])
    guard, actions = _guard(policy), []
    equity = acct.equity(acct.marks(feed, today))
    part = equity / max(1, len(symbols))
    for sym in symbols:
        bars = feed.bars(sym)
        if feed.bar(sym) is None or len(bars) < 30:
            continue
        data = bars[["open", "high", "low", "close", "volume"]].astype(float).reset_index(drop=True)
        data["regime"], data["event"], data["halted"] = "history", "", False
        eng = Engine(factory(), data, cfg)
        res = eng.run()
        last = res.snapshots[-1]
        close = float(data["close"].iloc[-1])
        want = last["qty"] + eng.pending_qty()
        frac = want * close / last["equity"] if last["equity"] > 0 else 0.0
        target = math.floor(abs(frac) * part / close) * (1 if frac >= 0 else -1)
        held = acct.qty(sym) + acct.pending_qty(sym)
        if held != 0 and target == 0:
            journal.close_trade(name, sym, close, today)
        diff = target - held
        if diff != 0 and abs(target) > abs(held) and (held == 0 or (held > 0) == (target > 0)):
            diff = _policy_qty(diff, close, held, policy)   # a larger position: inside the limits of the policy
        if diff == 0:
            continue
        stop = next((s for q, s in reversed(eng._pending) if s is not None), eng.stop_price)
        order = {"symbol": sym, "side": "buy" if diff > 0 else "sell", "qty": abs(diff)}
        if stop is not None and target != 0 and abs(target) > abs(held):
            order["stop_price"] = _policy_stop(close, float(stop), 1 if target > 0 else -1, policy)
        r = acct.place(order, feed, today, guard, bars, immediate=False, note=f"{getattr(factory, 'name', 'strategy')} target {target}")
        actions.append(r)
        if held == 0 and target != 0 and r.get("status") in ("pending", "filled"):
            journal.add(name, sym, "trade", today, close, direction=1 if target > 0 else -1)
    return actions


THEORIES: Dict[str, Callable] = {"candles": theory_candles, "covered_call": theory_covered_call, "strategy": theory_strategy}


# ----------------------------------------------------------------------------------- configuration and runs
class PaperConfig:
    """The configuration of a paper-trading run (a JSON file). Refer to examples/paper.json.

    "dir" (the folder of the accounts, the journal and the report) is relative to the current folder.
    "data.folder" and a "policy" file are relative to the folder of the configuration file.
    """

    def __init__(self, d: Dict, base: str = "."):
        self.raw = d
        self.base = base
        self.dir = d.get("dir", "paper")      # the state folder, from the current folder
        self.watchlist = [s.upper() for s in d.get("watchlist", [])]
        if not self.watchlist:
            raise ValueError("the configuration needs a watchlist of symbols")
        self.data = dict(d.get("data", {"source": "yahoo"}))
        if self.data.get("source") == "csv":
            self.data["folder"] = os.path.join(base, self.data["folder"])
        pol = d.get("policy")
        if isinstance(pol, str):
            self.policy = Policy.from_json(os.path.join(base, pol))
        else:
            self.policy = Policy.from_dict(pol or {})
        self.account = dict(d.get("account", {}))
        self.run_at = d.get("run_at", "16:15")
        self.theories = []
        for t in d.get("theories", []):
            if t.get("type") not in THEORY_TYPES:
                raise ValueError(f"theory {t.get('name')!r}: type must be one of {list(THEORY_TYPES)}")
            if not t.get("name"):
                raise ValueError("each theory needs a name")
            self.theories.append(t)
        if len({t["name"] for t in self.theories}) != len(self.theories):
            raise ValueError("the theory names must be different")

    @classmethod
    def from_json(cls, path: str) -> "PaperConfig":
        with open(path, encoding="utf-8") as fh:
            return cls(json.load(fh), base=os.path.dirname(os.path.abspath(path)))

    def account_path(self, name: str) -> str:
        return os.path.join(self.dir, "accounts", f"{name}.json")

    def open_account(self, name: str, today: date, cash: Optional[float] = None) -> PaperAccount:
        a = self.account
        return PaperAccount.open(self.account_path(name), name, cash=float(cash or a.get("cash", 100_000)),
                                 fee_per_share=float(a.get("fee_per_share", 0.0)),
                                 fee_per_contract=float(a.get("fee_per_contract", 0.65)),
                                 slippage_bps=float(a.get("slippage_bps", 2.0)),
                                 option_spread=float(a.get("option_spread", 0.10)),
                                 fill=a.get("fill", "next_open"), start=today.isoformat())

    def journal(self) -> Journal:
        return Journal(os.path.join(self.dir, "journal.json"))


def run_cycle(cfg: PaperConfig, feed, log: Callable[[str], None] = print, report: bool = True) -> Dict:
    """One daily cycle: the new bar in each account, the theories, the journal scores and the report."""
    today = feed.today(cfg.watchlist)
    journal = cfg.journal()
    out = {"date": today.isoformat(), "theories": {}, "accounts": {}}
    for t in cfg.theories:
        acct = cfg.open_account(t["name"], today, t.get("cash"))
        last = acct.state["equity"][-1]["date"] if acct.state["equity"] else None
        if last is not None and last >= today.isoformat():
            log(f"{today} {t['name']}: this day is already done")
            out["theories"][t["name"]] = {"skipped": "already done"}
            continue
        events = acct.advance(feed, today)
        for e in events:
            if e["event"] in ("stop",) and t["type"] == "strategy":
                journal.close_trade(t["name"], e["symbol"], e["price"], today)
        symbols = [s for s in t.get("watchlist", cfg.watchlist)]
        actions = THEORIES[t["type"]](acct, journal, feed, today, symbols, t, cfg.policy)
        snap = acct.snapshot(feed, today)
        problems = acct.verify()
        acct.save()
        out["theories"][t["name"]] = {"events": events, "actions": [_brief(a) for a in actions], "equity": snap["equity"],
                                      "problems": problems}
        log(f"{today} {t['name']:<16} equity {snap['equity']:>12,.2f}  events {len(events):>2}  orders {len(actions):>2}"
            + (f"  PROBLEMS: {problems}" if problems else ""))
    # accounts of manual orders: process the new bar too (stops, limit orders, expirations)
    names = {t["name"] for t in cfg.theories}
    folder = os.path.join(cfg.dir, "accounts")
    for f in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if not f.endswith(".json") or f[:-5] in names:
            continue
        acct = PaperAccount.load(os.path.join(folder, f))
        try:
            events = acct.advance(feed, today)
            snap = acct.snapshot(feed, today)
        except ValueError as exc:  # a symbol without prices in the feed
            log(f"{today} {acct.name}: {exc}")
            continue
        acct.save()
        out["accounts"][acct.name] = {"events": events, "equity": snap["equity"], "problems": acct.verify()}
    scored = journal.score(feed, today)
    journal.save()
    out["scored"] = scored
    if report:
        write_report(cfg, feed)
    os.makedirs(cfg.dir, exist_ok=True)
    with open(os.path.join(cfg.dir, "log.jsonl"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"date": today.isoformat(), "time": datetime.now().isoformat(timespec="seconds"),
                             "theories": {k: {kk: vv for kk, vv in v.items() if kk != "events"}
                                          for k, v in out["theories"].items()}, "scored": scored}, default=str) + "\n")
    return out


def _brief(r: Dict) -> Dict:
    o = r.get("order", {})
    d = r.get("decision") or {}
    return {"id": r.get("id"), "symbol": o.get("symbol"), "side": o.get("side"), "qty": o.get("qty"), "status": r.get("status"),
            "rules": [v["rule"] for v in d.get("violations", [])], "warnings": [w["rule"] for w in d.get("warnings", [])],
            "note": r.get("note", "")}


def replay(cfg: PaperConfig, start, end, log: Callable[[str], None] = print) -> List[Dict]:
    """Run the daily cycle on each trading day from ``start`` to ``end`` with daily prices in files."""
    if cfg.data.get("source") != "csv":
        raise ValueError("a replay needs daily prices in files: set \"data\": {\"source\": \"csv\", \"folder\": ...}")
    feed = CsvFeed(cfg.data["folder"])
    days = sorted({d for s in cfg.watchlist for d in feed.dates(s) if _d(start) <= d <= _d(end)})
    if not days:
        raise ValueError(f"no trading days with prices from {start} to {end}")
    results = []
    for i, d in enumerate(days):
        feed.as_of = d
        results.append(run_cycle(cfg, feed, log=log, report=i == len(days) - 1))
    return results


def benchmark(cfg: PaperConfig, feed, start: Optional[str]) -> Optional[float]:
    """Equal-weight buy-and-hold of the watchlist from ``start`` to the last bar."""
    if not start:
        return None
    rets = []
    for s in cfg.watchlist:
        try:
            b = feed.bars(s)
        except ValueError:
            continue
        at = b[b["date"].dt.date >= _d(start)]
        if len(at):
            rets.append(float(b["close"].iloc[-1]) / float(at["close"].iloc[0]) - 1)
    return float(np.mean(rets)) if rets else None


def write_report(cfg: PaperConfig, feed) -> str:
    """Write DIR/report.md: the accounts, their positions and the scorecard of the assessments."""
    journal = cfg.journal()
    lines = ["# Paper trading report", "",
             "Virtual accounts without money. Not investment advice.", "",
             "| Theory | Start | Last day | Days | Equity | Return | Max drawdown | Buy-and-hold | Fills | Rejected orders |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for t in cfg.theories:
        path = cfg.account_path(t["name"])
        if not os.path.exists(path):
            continue
        s = PaperAccount.load(path).summary()
        bh = benchmark(cfg, feed, s["start"])
        lines.append(f"| {t['name']} | {s['start']} | {s['last']} | {s['days']} | {s['equity']:,.2f} | {s['return']:+.2%} | "
                     f"{s['max_drawdown']:.2%} | {'' if bh is None else f'{bh:+.2%}'} | {s['fills']} | {s['rejected']} |")
    lines += ["", "## Scorecard of the assessments", "",
              "| Theory | Kind | Assessments | Scored | Hits | Hit rate | Base rate | Average result | Predicted keep |",
              "|---|---|---|---|---|---|---|---|---|"]
    for r in journal.scorecard(feed):
        hr = "" if r["hit_rate"] is None else f"{r['hit_rate']:.0%}"
        br = "" if r.get("base_rate") is None else f"{r['base_rate']:.0%}"
        ar = "" if r.get("avg_result") is None else f"{r['avg_result']:+.2%}"
        pk = "" if r.get("predicted_keep") is None else f"{r['predicted_keep']:.0%}"
        lines.append(f"| {r['theory']} | {r['kind']} | {r['assessments']} | {r['scored']} | {r['hits']} | {hr} | {br} | {ar} | {pk} |")
    lines += ["", "Hit rate: the share of scored assessments that were correct. Base rate: the share of all windows of the "
              "same length that moved in the same direction (a theory with an edge has a hit rate above the base rate). "
              "Predicted keep: the mean chance, from option prices, that the calls expire worthless; the hit rate of "
              "covered calls is the actual share."]
    for t in cfg.theories:
        path = cfg.account_path(t["name"])
        if not os.path.exists(path):
            continue
        a = PaperAccount.load(path)
        lines += ["", f"## {t['name']}: positions", ""]
        if not a.positions:
            lines.append("No positions.")
        for sym, p in sorted(a.positions.items()):
            lines.append(f"- {sym}: {p['qty']:g} at {p['avg_price']:.2f} (since {p['opened']})"
                         + (f", stop {a.state['stops'][sym]:.2f}" if sym in a.state["stops"] else ""))
    text = "\n".join(lines) + "\n"
    os.makedirs(cfg.dir, exist_ok=True)
    with open(os.path.join(cfg.dir, "report.md"), "w", encoding="utf-8") as fh:
        fh.write(text)
    return text


def _now_et() -> datetime:
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/New_York")).replace(tzinfo=None)
    except Exception:  # no time zone data: Eastern Standard Time
        from datetime import timezone
        return datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(hours=5)


def run_forever(cfg: PaperConfig, log: Callable[[str], None] = print, sleep: Callable[[float], None] = time.sleep,
                now: Callable[[], datetime] = _now_et, max_cycles: Optional[int] = None) -> int:
    """Run the daily cycle on each trading day after ``run_at`` (New York time). Stop with Ctrl+C."""
    hh, mm = (int(x) for x in cfg.run_at.split(":"))
    done, cycles = None, 0
    log(f"paper trading: {len(cfg.theories)} theories, {len(cfg.watchlist)} symbols, daily run at {cfg.run_at} New York time")
    try:
        while max_cycles is None or cycles < max_cycles:
            t = now()
            if is_trading_day(t.date()) and (t.hour, t.minute) >= (hh, mm) and done != t.date():
                try:
                    run_cycle(cfg, make_feed(cfg.data), log=log)
                except Exception as exc:  # a data problem must not stop the loop
                    log(f"{t:%Y-%m-%d %H:%M} cycle failed: {exc}")
                done = t.date()
                cycles += 1
            sleep(60)
    except KeyboardInterrupt:
        log("stopped")
    return cycles
