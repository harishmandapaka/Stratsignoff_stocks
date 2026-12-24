import contextlib
import io
import json
import math
import os
import sys
import tempfile
import types
import unittest
from collections import namedtuple
from datetime import date, timedelta

import numpy as np
import pandas as pd

from stratsignoff import Policy, PreTradeGuard
from stratsignoff.cli import main
from stratsignoff.market_calendar import market_holidays, trading_day_on_or_before
from stratsignoff.covered_call import (analyze_stock, bs_call, fetch_yahoo, implied_vol, load_option_chain,
                                       pick_covered_call, prob_above, rsi)

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)

PRICES = os.path.join(HERE, "..", "examples", "demo_prices.csv")
CHAIN = os.path.join(HERE, "..", "examples", "demo_chain.csv")
EVENTS = dict(earnings="2027-01-13", ex_dividend="2027-01-07", dividend=0.25)


def frame(close, spread=0.01, end="2026-12-23"):
    close = np.asarray(close, dtype=float)
    open_ = np.concatenate([[close[0]], close[:-1]])
    return pd.DataFrame({"date": pd.bdate_range(end=end, periods=len(close)), "open": open_,
                         "high": np.maximum(open_, close) * (1 + spread), "low": np.minimum(open_, close) * (1 - spread),
                         "close": close, "volume": 1e6})


class OptionMath(unittest.TestCase):
    def test_black_scholes_known_value(self):
        self.assertAlmostEqual(bs_call(100, 100, 1.0, 0.2, 0.05), 10.4506, places=3)

    def test_implied_vol_round_trip(self):
        for k in (90, 100, 110):
            for vol in (0.15, 0.4, 0.9):
                px = bs_call(100, k, 30 / 365, vol, 0.04)
                if px > 0.01:
                    self.assertAlmostEqual(implied_vol(px, 100, k, 30 / 365, 0.04), vol, places=4)
        self.assertIsNone(implied_vol(5.0, 100, 90, 30 / 365))  # below the intrinsic value

    def test_probability_and_rsi(self):
        self.assertAlmostEqual(prob_above(100, 100, 1e-9, 0.2), 0.5, places=3)
        self.assertLess(prob_above(100, 110, 1e-6, 0.2), 1e-6)
        self.assertGreater(prob_above(100, 90, 0.1, 0.2), 0.9)
        self.assertEqual(rsi(np.arange(1, 40, dtype=float)), 100.0)


class StockView(unittest.TestCase):
    def test_range_finds_support_and_resistance(self):
        t = np.arange(250)
        view = analyze_stock(frame(100 + 9 * np.sin(2 * np.pi * t / 25)))
        r, s = view.nearest_resistance(), view.nearest_support()
        self.assertLess(abs(r.price / 110.1 - 1), 0.015)
        self.assertLess(abs(s.price / 90.1 - 1), 0.015)
        self.assertGreaterEqual(r.touches, 5)
        self.assertEqual(view.trend, "sideways")

    def test_trend_moves_the_target_delta(self):
        t = np.arange(260)
        wave = 1 + 0.01 * np.sin(2 * np.pi * t / 7)
        up = analyze_stock(frame(50 * np.exp(0.004 * t) * wave))
        down = analyze_stock(frame(150 * np.exp(-0.004 * t) * wave))
        self.assertIn("uptrend", up.trend)
        self.assertIn("downtrend", down.trend)
        self.assertGreater(down.target_delta, up.target_delta)
        best_up = pick_covered_call(frame(50 * np.exp(0.004 * t) * wave)).best
        best_down = pick_covered_call(frame(150 * np.exp(-0.004 * t) * wave)).best
        self.assertGreater(best_down.delta, best_up.delta)  # nearer strike when the trend is down

    def test_as_of_drops_later_prices(self):
        view = analyze_stock(PRICES, as_of="2026-11-30")
        rows = pd.read_csv(PRICES)
        self.assertEqual(view.as_of, "2026-11-30")
        self.assertAlmostEqual(view.spot, float(rows.loc[rows["date"] == "2026-11-30", "close"].iloc[0]))

    def test_too_few_bars(self):
        with self.assertRaises(ValueError):
            analyze_stock(frame(np.linspace(10, 11, 30)))


class Plan(unittest.TestCase):
    def test_demo_plan(self):
        plan = pick_covered_call(PRICES, CHAIN, symbol="DEMO", **EVENTS)
        self.assertEqual((plan.best.expiration, plan.best.strike), ("2026-12-31", 103.0))
        self.assertEqual(sorted(plan.best_by_tenor), [7, 14, 21])
        self.assertEqual({c.expiration for c in plan.candidates},
                         {"2026-12-31", "2027-01-08", "2027-01-15"})
        for c in plan.candidates:
            self.assertEqual("earnings" in c.flags, c.expiration == "2027-01-15")
            self.assertEqual("ex-div" in c.flags, c.expiration >= "2027-01-07")
            self.assertTrue(0.05 <= c.delta <= 0.50)
            self.assertTrue(0 <= c.score <= 1)
        self.assertEqual(plan.order(), {"symbol": "DEMO261231C00103000", "side": "sell", "qty": 1, "price": 0.4,
                                        "asset_class": "option", "option_type": "call", "underlying": "DEMO"})
        self.assertIn("Why", plan.report())
        json.dumps(plan.to_dict())  # the plan is valid JSON

    def test_volatility_jump_flags_a_hidden_event(self):
        plan = pick_covered_call(PRICES, CHAIN, symbol="DEMO")
        jan15 = [c for c in plan.candidates if c.expiration == "2027-01-15"]
        self.assertTrue(jan15 and all("IV jump" in c.flags for c in jan15))
        self.assertTrue(any("jumps" in n for n in plan.notes))

    def test_cost_basis(self):
        plan = pick_covered_call(PRICES, CHAIN, symbol="DEMO", cost_basis=104, **EVENTS)
        self.assertTrue(all(c.strike >= 104 for c in plan.candidates))
        none = pick_covered_call(PRICES, CHAIN, symbol="DEMO", cost_basis=130)
        self.assertIsNone(none.best)
        self.assertIn("NO CALL PASSES", none.report())

    def test_model_prices_without_quotes(self):
        plan = pick_covered_call(PRICES, symbol="DEMO", iv=0.30)
        self.assertEqual(plan.source, "model")
        self.assertTrue(all(c.iv_source == "model" and c.iv == 0.30 for c in plan.candidates))
        for c in plan.candidates:  # a Friday, or the trading day before a Friday market holiday
            d = date.fromisoformat(c.expiration)
            friday = d + timedelta(days=(4 - d.weekday()) % 7)
            self.assertTrue(d.weekday() == 4 or (friday in market_holidays(friday.year)
                                                 and d == trading_day_on_or_before(friday)), c.expiration)
        self.assertIn("2026-12-31", {c.expiration for c in plan.candidates})  # Friday 2027-01-01 is a holiday
        self.assertTrue(any("these prices are too high" in n for n in plan.notes))
        self.assertIsNotNone(plan.best)

    def test_tenor_needs_a_near_expiration(self):
        chain = load_option_chain(CHAIN)
        monthly = chain[chain["expiration"].isin([date(2027, 1, 15), date(2027, 2, 19)])]
        plan = pick_covered_call(PRICES, monthly, symbol="DEMO")
        self.assertEqual(sorted(plan.best_by_tenor), [21])
        self.assertEqual(sum("is not used" in n for n in plan.notes), 2)

    def test_chain_loader_accepts_broker_names(self):
        raw = pd.DataFrame({"Expiration Date": ["2026-12-31"] * 2, "Call/Put": ["Call", "Put"], "Strike": [103, 103],
                            "Bid": [0.39, 2.5], "Ask": [0.43, 2.6], "Implied Volatility": [21.0, 23.0],
                            "Open Interest": [500, 400]})
        chain = load_option_chain(raw)
        self.assertEqual(len(chain), 1)
        self.assertAlmostEqual(chain["iv"].iloc[0], 0.21)
        self.assertEqual(chain["expiration"].iloc[0], date(2026, 12, 31))

    def test_order_passes_the_guard_only_with_shares(self):
        order = pick_covered_call(PRICES, CHAIN, symbol="DEMO", **EVENTS).order()
        guard = PreTradeGuard(Policy())
        ok = guard.check(order, {"equity": 50000, "positions": {"DEMO": {"qty": 100, "price": 100.54}}})
        bad = guard.check(order, {"equity": 50000, "positions": {}})
        self.assertTrue(ok.allowed)
        self.assertEqual(bad.violations[0]["rule"], "naked_short_call")


class LiveData(unittest.TestCase):
    def test_fetch_yahoo_with_a_fake_module(self):
        idx = pd.date_range(end="2026-12-23", periods=120, freq="B", tz="America/New_York")
        close = 100 * np.exp(0.002 * np.arange(120))
        hist = pd.DataFrame({"Open": close, "High": close * 1.01, "Low": close * 0.99, "Close": close,
                             "Volume": 1e6, "Dividends": 0.0, "Stock Splits": 0.0}, index=idx)
        options = namedtuple("Options", ["calls", "puts", "underlying"])

        class Ticker:
            options = ("2026-12-31", "2027-01-08", "2027-01-15", "2027-03-19")
            calendar = {"Earnings Date": [date(2027, 1, 28), date(2027, 2, 1)], "Ex-Dividend Date": date(2026, 11, 10)}
            dividends = pd.Series([0.24, 0.25])

            def __init__(self, symbol):
                self.symbol = symbol

            def history(self, period, auto_adjust):
                return hist

            def option_chain(self, exp):
                k = np.arange(120.0, 140.0)
                t = (date.fromisoformat(exp) - date(2026, 12, 23)).days / 365
                mid = np.array([bs_call(close[-1], x, t, 0.3, 0.04) for x in k])
                calls = pd.DataFrame({"contractSymbol": "X", "strike": k, "lastPrice": mid, "bid": mid - 0.02,
                                      "ask": mid + 0.02, "volume": 50, "openInterest": 900, "impliedVolatility": 0.3})
                return options(calls, calls.iloc[0:0], {})

        sys.modules["yfinance"] = types.SimpleNamespace(Ticker=Ticker)
        try:
            prices, chain, events = fetch_yahoo("XYZ")
        finally:
            del sys.modules["yfinance"]
        self.assertEqual(len(prices), 120)
        self.assertEqual(str(prices["date"].iloc[-1].date()), "2026-12-23")
        self.assertEqual(sorted(set(chain["expiration"].astype(str))), ["2026-12-31", "2027-01-08", "2027-01-15"])
        self.assertEqual(events, {"earnings": date(2027, 1, 28), "ex_dividend": None, "dividend": 0.25})
        plan = pick_covered_call(prices, chain, symbol="XYZ", **{k: v for k, v in events.items() if k != "dividend"})
        self.assertIsNotNone(plan.best)
        self.assertTrue(all(math.isclose(c.iv, 0.3, abs_tol=0.02) for c in plan.candidates))


class Command(unittest.TestCase):
    def test_cli(self):
        with tempfile.TemporaryDirectory() as tmp:
            js, order = os.path.join(tmp, "plan.json"), os.path.join(tmp, "order.json")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = main(["covered-call", "--prices", PRICES, "--chain", CHAIN, "--symbol", "DEMO", "--earnings",
                           "2027-01-13", "--ex-dividend", "2027-01-07", "--dividend", "0.25", "--json", js,
                           "--order-out", order])
            self.assertEqual(rc, 0)
            self.assertIn("BEST: sell 1 DEMO 2026-12-31 103 call", out.getvalue())
            self.assertEqual(_load(order)["qty"], 1)
            self.assertEqual(_load(js)["best"]["strike"], 103.0)
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(main(["covered-call", "--prices", PRICES, "--chain", CHAIN, "--cost-basis", "130"]), 2)
            with contextlib.redirect_stderr(io.StringIO()):
                self.assertEqual(main(["covered-call", "--prices", PRICES, "--shares", "50"]), 1)


if __name__ == "__main__":
    unittest.main()
