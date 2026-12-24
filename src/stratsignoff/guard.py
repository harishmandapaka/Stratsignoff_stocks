"""Deterministic pre-trade guard.

Sits between a decision-maker (a human, a strategy, or an LLM agent) and the
broker. Same inputs always give the same verdict; anything malformed or stale
is rejected (fail closed). Orders that only reduce risk are always allowed
through the sizing rules, so the guard never traps you in a position.

With daily bars of the symbol, the guard also runs the candle check of the
pattern book on each risk-increasing order (policy field ``candle_check``):
``warn`` adds a warning for an order against the candles, ``enforce`` rejects
it, and also rejects a risk-increasing order that comes without bars.
"""
from __future__ import annotations

import json
import math
import os
import time
from dataclasses import dataclass, field
from typing import Callable, Dict, List, Optional

from .policy import Policy


@dataclass
class Decision:
    allowed: bool
    decision: str                      # ALLOW | REJECT | HALT
    violations: List[Dict[str, str]] = field(default_factory=list)
    risk_increasing: bool = True
    policy_fingerprint: str = ""
    warnings: List[Dict[str, str]] = field(default_factory=list)   # do not change the decision
    candles: Optional[dict] = None     # the candle check of the order, if the guard ran it

    def to_dict(self) -> dict:
        return {"allowed": self.allowed, "decision": self.decision, "violations": self.violations,
                "warnings": self.warnings, "risk_increasing": self.risk_increasing, "candles": self.candles,
                "policy_fingerprint": self.policy_fingerprint}


def _num(x) -> Optional[float]:
    try:
        v = float(x)
    except (TypeError, ValueError):
        return None
    return v if math.isfinite(v) else None


class PreTradeGuard:
    def __init__(self, policy: Policy, clock: Callable[[], float] = time.time):
        self.policy = policy
        self.clock = clock

    def check(self, order: dict, portfolio: dict, bars=None) -> Decision:
        """Check one order. ``bars``: daily bars of the symbol (or the underlying) for the candle check."""
        p, v, warnings = self.policy, [], []
        candles = None

        def bad(rule, msg):
            v.append({"rule": rule, "message": msg})

        sym = str(order.get("symbol", "")).upper()
        side = str(order.get("side", "")).lower()
        qty, price, equity = _num(order.get("qty")), _num(order.get("price")), _num(portfolio.get("equity"))

        # ---- input validation (fail closed) ----
        if not sym:
            bad("valid_order", "order has no symbol")
        if side not in ("buy", "sell"):
            bad("valid_order", "side must be 'buy' or 'sell'")
        if qty is None or qty <= 0:
            bad("valid_order", "qty must be a positive finite number")
        if price is None or price <= 0:
            bad("valid_order", "price must be a positive finite number")
        if equity is None or equity <= 0:
            bad("valid_portfolio", "portfolio equity must be a positive finite number")
        if v:
            return Decision(False, "REJECT", v, True, p.fingerprint(), warnings)

        positions: Dict[str, dict] = portfolio.get("positions", {}) or {}
        mult = 100.0 if order.get("asset_class") == "option" else 1.0
        cur = _num(positions.get(sym, {}).get("qty", 0)) or 0.0
        signed = qty if side == "buy" else -qty
        new = cur + signed
        risk_increasing = abs(new) > abs(cur) + 1e-12 or (cur != 0 and new * cur < 0)

        # ---- freshness ----
        if p.max_price_age_seconds is not None and order.get("price_time") is not None:
            age = self.clock() - float(order["price_time"])
            if age > p.max_price_age_seconds:
                bad("stale_price", f"price is {age:.0f}s old (limit {p.max_price_age_seconds:.0f}s)")

        if risk_increasing:
            # ---- kill switches ----
            day_pnl = _num(portfolio.get("day_pnl", 0)) or 0.0
            if p.kill_switch:
                bad("kill_switch", "operator kill switch is on: only risk-reducing orders are allowed")
            if day_pnl <= -p.max_daily_loss_pct * equity:
                bad("daily_loss_limit", f"day P&L {day_pnl:,.0f} breaches the {p.max_daily_loss_pct:.0%} daily loss limit")
            # ---- universe and rate ----
            if p.allowed_symbols and sym not in p.allowed_symbols and str(order.get("underlying", "")).upper() not in p.allowed_symbols:
                bad("symbol_not_allowed", f"{sym} is not in the allowed list")
            if int(portfolio.get("orders_today", 0)) >= p.max_orders_per_day:
                bad("order_rate", f"already {portfolio.get('orders_today')} orders today (limit {p.max_orders_per_day})")
            # ---- sizing ----
            notional = qty * price * mult
            if notional > p.max_order_notional:
                bad("max_order_notional", f"order notional {notional:,.0f} exceeds {p.max_order_notional:,.0f}")
            if abs(new) * price * mult > p.max_position_notional:
                bad("max_position_notional", f"resulting position {abs(new) * price * mult:,.0f} exceeds {p.max_position_notional:,.0f}")
            gross = sum(abs(_num(x.get("qty", 0)) or 0) * (_num(x.get("price", 0)) or 0) * (_num(x.get("multiplier", 1)) or 1)
                        for k, x in positions.items() if k.upper() != sym) + abs(new) * price * mult
            if gross / equity > p.max_gross_leverage + 1e-9:
                bad("max_gross_leverage", f"resulting gross leverage {gross / equity:.2f}x exceeds {p.max_gross_leverage:g}x")
            # ---- protective stop ----
            if p.require_stop and order.get("asset_class") != "option":
                stop = _num(order.get("stop_price"))
                if stop is None:
                    bad("require_stop", "a stop_price is required for risk-increasing orders")
                else:
                    wrong_side = (new > 0 and stop >= price) or (new < 0 and stop <= price)
                    if wrong_side:
                        bad("require_stop", "stop_price is on the wrong side of the entry price")
                    elif abs(price - stop) / price > p.max_stop_distance_pct:
                        bad("max_stop_distance", f"stop is {abs(price - stop) / price:.1%} away (limit {p.max_stop_distance_pct:.0%})")
            # ---- options ----
            if p.forbid_naked_short_calls and order.get("asset_class") == "option" and \
                    str(order.get("option_type", "")).lower() == "call" and new < 0:
                und = str(order.get("underlying", "")).upper()
                shares = _num(positions.get(und, {}).get("qty", 0)) or 0.0
                if shares < abs(new) * 100:
                    bad("naked_short_call", f"short {abs(new):g} call(s) need {abs(new) * 100:g} shares of {und or 'the underlying'}; have {shares:g}")
            # ---- candles (the pattern book) ----
            if p.candle_check != "off":
                candles = self._candles(order, bars, bad, warnings)

        if not v:
            return Decision(True, "ALLOW", [], risk_increasing, p.fingerprint(), warnings, candles)
        halted = any(x["rule"] in ("kill_switch", "daily_loss_limit") for x in v)
        return Decision(False, "HALT" if halted else "REJECT", v, risk_increasing, p.fingerprint(), warnings, candles)

    def _candles(self, order: dict, bars, bad, warnings) -> dict:
        """The candle check of a risk-increasing order: a warning (warn) or a violation (enforce)."""
        p = self.policy

        def problem(rule, msg):
            if p.candle_check == "enforce":
                bad(rule, msg)
            else:
                warnings.append({"rule": rule, "message": msg})

        if isinstance(bars, (str, bytes, os.PathLike)):  # the guard never reads files
            problem("candle_data", "bars must be a table or a list of daily bars, not a file name")
            return {"checked": False, "reason": "bars must be data, not a file name"}
        if bars is None or (hasattr(bars, "__len__") and len(bars) == 0):
            if p.candle_check == "enforce":
                bad("candle_data", "the policy needs daily bars of the symbol for the candle check; none were given")
            return {"checked": False, "reason": "no bars were given"}
        from .candle_check import candle_check, order_direction
        direction = order_direction(order)
        try:
            chk = candle_check(bars, min_score=p.candle_min_score, detail=False)
        except (ValueError, KeyError, TypeError, IndexError) as exc:
            problem("candle_data", f"the candle check cannot use the bars: {exc}")
            return {"checked": False, "reason": str(exc)}
        out = {"checked": True, **chk.summary(direction)}
        if out["verdict"] == "CONFLICT":
            side = "bullish" if direction > 0 else "bearish"
            lead = chk.lead()
            problem("candle_conflict", f"the {side} order goes against {chk.bias} candles (score {chk.score:+.1f})"
                                       + (f": {lead.label()}" if lead else ""))
        return out


class GuardedBroker:
    """Wrap any ``submit(order) -> result`` callable so only allowed orders reach it.

    This is the enforcement point: an agent that only holds a GuardedBroker
    cannot place an order the policy forbids, whatever its prompt says.
    """

    def __init__(self, guard: PreTradeGuard, submit: Callable[[dict], object],
                 portfolio: Callable[[], dict], audit_path: Optional[str] = None,
                 bars: Optional[Callable[[str], object]] = None):
        """``bars(symbol)`` gives the daily bars of a symbol for the candle check (optional)."""
        self.guard, self._submit, self._portfolio, self.audit_path = guard, submit, portfolio, audit_path
        self._bars = bars

    def submit(self, order: dict) -> dict:
        bars = None
        if self._bars is not None:
            bars = self._bars(str(order.get("underlying") or order.get("symbol", "")).upper())
        d = self.guard.check(order, self._portfolio(), bars=bars)
        result = self._submit(order) if d.allowed else None
        rec = {"ts": time.time(), "order": order, **d.to_dict(), "forwarded": d.allowed}
        if self.audit_path:
            with open(self.audit_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, default=str) + "\n")
        return {**d.to_dict(), "broker_result": result}
