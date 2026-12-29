"""Minimal, dependency-free MCP server (stdio, JSON-RPC 2.0) exposing the pre-trade guard.

Point an AI trading agent at this server and require it to call ``check_order``
before any order. The policy is loaded once at start-up and there is no tool to
change it, so the agent cannot talk its way past a limit. For hard enforcement,
put ``GuardedBroker`` in the execution path as well (see README).

Four read-only tools give the agent the candlestick pattern book: ``candle_check``
examines a stock decision with the candles of the daily bars that the agent sends,
``candle_patterns`` finds the patterns in the bars, ``pattern_info`` returns one
pattern with its rules and links, and ``list_patterns`` lists the book. The tools read
no files and change nothing. When the agent also sends ``bars`` to ``check_order``,
the guard runs the same candle check on the order (policy field ``candle_check``).
"""
from __future__ import annotations

import json
import sys
from typing import Optional

from . import __version__
from .guard import PreTradeGuard
from .policy import Policy

DEFAULT_PROTOCOL = "2025-06-18"

_ORDER_SCHEMA = {
    "type": "object",
    "properties": {
        "symbol": {"type": "string"}, "side": {"type": "string", "enum": ["buy", "sell"]},
        "qty": {"type": "number"}, "price": {"type": "number", "description": "limit or last price"},
        "stop_price": {"type": "number"}, "price_time": {"type": "number", "description": "epoch seconds of the quote"},
        "asset_class": {"type": "string", "enum": ["equity", "option", "crypto", "future", "fx"]},
        "option_type": {"type": "string", "enum": ["call", "put"]}, "underlying": {"type": "string"},
    },
    "required": ["symbol", "side", "qty", "price"],
}
_PORTFOLIO_SCHEMA = {
    "type": "object",
    "properties": {
        "equity": {"type": "number"}, "day_pnl": {"type": "number"}, "orders_today": {"type": "integer"},
        "positions": {"type": "object", "description": "symbol -> {qty, price, multiplier?}"},
    },
    "required": ["equity"],
}

MAX_BARS = 10000

_BARS_SCHEMA = {
    "type": "array", "maxItems": MAX_BARS,
    "description": "daily bars, oldest first",
    "items": {"type": "object",
              "properties": {"date": {"type": "string", "description": "YYYY-MM-DD"}, "open": {"type": "number"},
                             "high": {"type": "number"}, "low": {"type": "number"}, "close": {"type": "number"},
                             "volume": {"type": "number"}},
              "required": ["open", "high", "low", "close"]},
}

_ACTIONS = ["buy", "sell", "sell-call", "buy-call", "buy-put", "sell-put"]

TOOLS = [
    {"name": "check_order",
     "description": "Deterministically check a proposed order against the risk policy BEFORE placing it. "
                    "Returns ALLOW, REJECT or HALT with the rules violated, warnings, and the candle check of the "
                    "pattern book when you give the daily bars of the symbol (or of the underlying of an option). "
                    "Do not place orders that are not ALLOWed.",
     "inputSchema": {"type": "object", "properties": {"order": _ORDER_SCHEMA, "portfolio": _PORTFOLIO_SCHEMA,
                                                      "bars": _BARS_SCHEMA},
                     "required": ["order", "portfolio"]},
     "annotations": {"readOnlyHint": True, "idempotentHint": True}},
    {"name": "get_policy",
     "description": "Return the active (read-only) risk policy and its fingerprint.",
     "inputSchema": {"type": "object", "properties": {}},
     "annotations": {"readOnlyHint": True, "idempotentHint": True}},
    {"name": "candle_check",
     "description": "Examine a stock decision with the candlestick pattern book (a knowledge graph of 108 patterns). "
                    "Give the daily bars of the stock. Returns the signals of the last 3 bars with what the pattern "
                    "book says about them, an evidence score, a bias, and the verdict AGREE, CONFLICT or NEUTRAL for "
                    "each action (buy, sell, sell-call, buy-call, buy-put, sell-put). Call it before each stock "
                    "decision. Candles are context, not forecasts.",
     "inputSchema": {"type": "object",
                     "properties": {"bars": _BARS_SCHEMA, "symbol": {"type": "string"},
                                    "action": {"type": "string", "enum": _ACTIONS,
                                               "description": "the decision to examine (default: all)"}},
                     "required": ["bars"]},
     "annotations": {"readOnlyHint": True, "idempotentHint": True}},
    {"name": "candle_patterns",
     "description": "Find candlestick and price-action patterns in daily bars. Returns the matches of the last bars, "
                    "newest first, with the signal, prior trend, confirmation and the support or resistance level that "
                    "each signal touches. Patterns are context, not forecasts.",
     "inputSchema": {"type": "object",
                     "properties": {"bars": _BARS_SCHEMA, "symbol": {"type": "string"},
                                    "last": {"type": "integer", "minimum": 1, "description": "bars to report (default 30)"},
                                    "patterns": {"type": "array", "items": {"type": "string"},
                                                 "description": "only these pattern ids or names"}},
                     "required": ["bars"]},
     "annotations": {"readOnlyHint": True, "idempotentHint": True}},
    {"name": "pattern_info",
     "description": "Look up one pattern in the candlestick pattern book (a knowledge graph): signal, prior trend, "
                    "rules, confirmation, notes and links to related patterns.",
     "inputSchema": {"type": "object", "properties": {"name": {"type": "string", "description": "id, name or other name"}},
                     "required": ["name"]},
     "annotations": {"readOnlyHint": True, "idempotentHint": True}},
    {"name": "list_patterns",
     "description": "List the patterns of the candlestick pattern book, with optional filters.",
     "inputSchema": {"type": "object",
                     "properties": {"family": {"type": "string"},
                                    "direction": {"type": "string", "enum": ["bullish", "bearish", "neutral"]},
                                    "kind": {"type": "string",
                                             "enum": ["reversal", "continuation", "breakout", "momentum", "indecision"]},
                                    "feature": {"type": "string"}}},
     "annotations": {"readOnlyHint": True, "idempotentHint": True}},
    {"name": "covered_call_check",
     "description": "Check a covered call that was already sold: the chance that the stock ends at or below the strike "
                    "(keep the shares and the whole premium) from the option price, the history of the stock and a "
                    "bounded view (trend, momentum, candles, levels, headline tone); the expected value of holding "
                    "against buying the call back now; and the verdict HOLD, HOLD, WATCH, TAKE PROFIT, CLOSE or "
                    "HOLD, ASSIGNMENT OK. Estimates, not promises.",
     "inputSchema": {"type": "object",
                     "properties": {"bars": _BARS_SCHEMA, "symbol": {"type": "string"},
                                    "strike": {"type": "number"}, "expiration": {"type": "string", "description": "YYYY-MM-DD"},
                                    "as_of": {"type": "string",
                                              "description": "analysis date YYYY-MM-DD (needed when the bars have no date)"},
                                    "bid": {"type": "number"}, "ask": {"type": "number"},
                                    "premium": {"type": "number", "description": "premium received for each share"},
                                    "contracts": {"type": "integer", "minimum": 1},
                                    "assignment_ok": {"type": "boolean"},
                                    "headlines": {"type": "array", "items": {"type": "string"}},
                                    "earnings": {"type": "string"}, "ex_dividend": {"type": "string"},
                                    "dividend": {"type": "number"}, "iv": {"type": "number"}},
                     "required": ["bars", "strike", "expiration"]},
     "annotations": {"readOnlyHint": True, "idempotentHint": True}},
    {"name": "spy_guide",
     "description": "Entry and exit guide for SPY or SPYX only. The trend rule (the 200-day average with a 1% band), "
                    "the regime and the timing (a dip is RSI(2) of 10 or less; extended); the entry action BUY, BUY ON "
                    "PULLBACK, BUY HALF or WAIT and the exit action HOLD, HOLD, WATCH, TRIM or SELL, with their price "
                    "levels; what happened 5, 20 and 60 trading days later on similar past days; the chance of a "
                    "higher close (with a bounded view: momentum, candles, levels, headline tone); and a test of the "
                    "trend rule against buy and hold. Estimates, not promises.",
     "inputSchema": {"type": "object",
                     "properties": {"bars": _BARS_SCHEMA, "symbol": {"type": "string", "enum": ["SPY", "SPYX"]},
                                    "as_of": {"type": "string", "description": "analysis date YYYY-MM-DD"},
                                    "reference_bars": {**_BARS_SCHEMA, "description": "SPY bars, the reference of SPYX"},
                                    "shares": {"type": "number"}, "entry_price": {"type": "number"},
                                    "entry_date": {"type": "string"}, "stop": {"type": "number"},
                                    "account": {"type": "number"}, "risk": {"type": "number"},
                                    "horizon": {"type": "integer", "minimum": 1, "maximum": 250},
                                    "headlines": {"type": "array", "items": {"type": "string"}}},
                     "required": ["bars", "symbol"]},
     "annotations": {"readOnlyHint": True, "idempotentHint": True}},
]


class Server:
    def __init__(self, policy: Policy):
        self.guard = PreTradeGuard(policy)

    def handle(self, msg: dict) -> Optional[dict]:
        mid, method, params = msg.get("id"), msg.get("method"), msg.get("params") or {}
        if mid is None:  # notification: never answered
            return None
        try:
            if method == "initialize":
                result = {"protocolVersion": params.get("protocolVersion", DEFAULT_PROTOCOL),
                          "capabilities": {"tools": {"listChanged": False}},
                          "serverInfo": {"name": "stratsignoff-guard", "version": __version__}}
            elif method == "ping":
                result = {}
            elif method == "tools/list":
                result = {"tools": TOOLS}
            elif method == "tools/call":
                result = self._call(params.get("name"), params.get("arguments") or {})
            else:
                return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"method not found: {method}"}}
        except Exception as exc:  # fail closed, but keep the server alive
            return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32603, "message": str(exc)}}
        return {"jsonrpc": "2.0", "id": mid, "result": result}

    def _call(self, name: str, args: dict) -> dict:
        if name == "check_order":
            bars = args.get("bars")
            if bars is not None:
                try:
                    bars = _bars_frame(bars)
                except ValueError as exc:
                    return {"content": [{"type": "text", "text": f"error: {exc}"}], "isError": True}
            out = self.guard.check(args.get("order") or {}, args.get("portfolio") or {}, bars=bars).to_dict()
        elif name == "get_policy":
            out = {"policy": self.guard.policy.to_dict(), "fingerprint": self.guard.policy.fingerprint()}
        elif name == "covered_call_check":
            try:
                out = _call_check_tool(args)
            except (KeyError, ValueError, TypeError) as exc:
                return {"content": [{"type": "text", "text": f"error: {exc}"}], "isError": True}
        elif name == "spy_guide":
            try:
                out = _spy_guide_tool(args)
            except (KeyError, ValueError, TypeError) as exc:
                return {"content": [{"type": "text", "text": f"error: {exc}"}], "isError": True}
        elif name in ("candle_check", "candle_patterns", "pattern_info", "list_patterns"):
            try:
                out = _pattern_tool(name, args, self.guard.policy)
            except (KeyError, ValueError, TypeError) as exc:
                msg = exc.args[0] if isinstance(exc, KeyError) and exc.args else str(exc)
                return {"content": [{"type": "text", "text": f"error: {msg}"}], "isError": True}
        else:
            return {"content": [{"type": "text", "text": f"unknown tool: {name}"}], "isError": True}
        return {"content": [{"type": "text", "text": json.dumps(out)}], "structuredContent": out, "isError": False}


def _bars_frame(bars):
    import pandas as pd
    if not isinstance(bars, list) or not bars:
        raise ValueError("bars must be a non-empty list of objects with open, high, low and close")
    if len(bars) > MAX_BARS:
        raise ValueError(f"at most {MAX_BARS} bars")
    return pd.DataFrame(bars)


def _call_check_tool(args: dict) -> dict:
    from .call_check import check_covered_call
    if (args.get("bid") is None) != (args.get("ask") is None):
        raise ValueError("give both bid and ask, or neither")
    if "strike" not in args or "expiration" not in args:
        raise ValueError("strike and expiration are required")
    sym = str(args.get("symbol", ""))
    chk = check_covered_call(_bars_frame(args.get("bars")), strike=float(args["strike"]), expiration=args["expiration"],
                             symbol=sym, as_of=args.get("as_of"), bid=args.get("bid"), ask=args.get("ask"),
                             premium=args.get("premium"),
                             contracts=int(args.get("contracts") or 1), keep_shares=not args.get("assignment_ok"),
                             headlines=args.get("headlines"), names=[sym] if sym else None,
                             earnings=args.get("earnings"), ex_dividend=args.get("ex_dividend"),
                             dividend=args.get("dividend") or 0.0, iv=args.get("iv"))
    return chk.to_dict()


def _spy_guide_tool(args: dict) -> dict:
    from .spy_guide import spy_guide
    if "symbol" not in args:
        raise ValueError("symbol is required: SPY or SPYX")
    ref = args.get("reference_bars")
    g = spy_guide(_bars_frame(args.get("bars")), symbol=str(args["symbol"]), as_of=args.get("as_of"),
                  reference=_bars_frame(ref) if ref else None, shares=float(args.get("shares") or 0),
                  entry_price=args.get("entry_price"), entry_date=args.get("entry_date"), stop=args.get("stop"),
                  account=args.get("account"), risk=float(args.get("risk") or 0.01),
                  horizon=int(args.get("horizon") or 20), headlines=args.get("headlines"))
    return g.to_dict()

def _pattern_tool(name: str, args: dict, policy: Policy) -> dict:
    from .candle_book import pattern_book
    book = pattern_book()
    if name == "candle_check":
        from .candle_check import candle_check
        action = args.get("action") or None
        chk = candle_check(_bars_frame(args.get("bars")), symbol=str(args.get("symbol", "")),
                           min_score=policy.candle_min_score, book=book)
        return chk.to_dict(action)
    if name == "pattern_info":
        p = book.find(str(args.get("name", "")))
        return {**p.to_dict(), "links": [{"link": label, "id": q.id, "name": q.name} for label, q in book.related(p.id)]}
    if name == "list_patterns":
        pats = book.select(family=args.get("family"), direction=args.get("direction"), kind=args.get("kind"),
                           feature=args.get("feature"))
        return {"count": len(pats), "patterns": [{"id": p.id, "name": p.name, "signal": p.signal, "family": p.family,
                                                   "candles": p.candles, "prior_trend": p.prior_trend} for p in pats]}
    from .candles import scan_candles
    last = int(args.get("last") or 30)
    scan = scan_candles(_bars_frame(args.get("bars")), symbol=str(args.get("symbol", "")), last=max(1, last),
                        patterns=args.get("patterns") or None, book=book)
    return scan.to_dict()


def serve(policy: Policy, stdin=sys.stdin, stdout=sys.stdout) -> None:
    srv = Server(policy)
    print(f"stratsignoff guard ready (policy {policy.fingerprint()})", file=sys.stderr)
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            msg = json.loads(line)
        except json.JSONDecodeError:
            resp = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "parse error"}}
        else:
            resp = srv.handle(msg)
        if resp is not None:
            stdout.write(json.dumps(resp) + "\n")
            stdout.flush()
