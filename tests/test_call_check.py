"""Unit tests of the call check (hold or close a covered call). Synthetic data only."""
import json
import math
import os
import subprocess
import sys
import tempfile
import unittest
from statistics import NormalDist

import numpy as np
import pandas as pd

from stratsignoff.call_check import (TILT_SIGMA, check_covered_call, company_words, headline_tone)
from stratsignoff.mcp_server import Server
from stratsignoff.policy import Policy

N = NormalDist()
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")


def prices(n=320, seed=7, drift=0.0, vol=0.02, end="2026-12-28", last=100.0):
    rng = np.random.default_rng(seed)
    r = rng.normal(drift, vol, n)
    close = last * np.exp(np.cumsum(r) - np.sum(r))
    openp = close * np.exp(rng.normal(0, 0.003, n))
    high = np.maximum(openp, close) * (1 + np.abs(rng.normal(0, 0.004, n)))
    low = np.minimum(openp, close) * (1 - np.abs(rng.normal(0, 0.004, n)))
    dates = pd.bdate_range(end=end, periods=n)
    return pd.DataFrame({"date": dates, "open": openp, "high": high, "low": low, "close": close,
                         "volume": rng.integers(1_000_000, 2_000_000, n)})


def chain(rows):
    return pd.DataFrame(rows, columns=["expiration", "strike", "bid", "ask"])


class CallCheckTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.px = prices()

    def check(self, **kw):
        base = dict(strike=100.0, expiration="2026-12-31", symbol="TEST")
        base.update(kw)
        return check_covered_call(self.px, **base)

    def test_chances_add_up_and_the_view_is_bounded(self):
        for k in (90, 98, 100, 102, 110):
            c = self.check(strike=k, headlines=["TEST soars on record profit"] * 5)
            self.assertAlmostEqual(c.prob_keep + c.prob_above, 1.0)
            zb = N.inv_cdf(min(max(c.prob_blend, 1e-4), 1 - 1e-4))
            self.assertLessEqual(abs(N.inv_cdf(c.prob_above) - zb), TILT_SIGMA + 1e-9)
            self.assertAlmostEqual(c.hold_edge, c.close_cost - c.expected_payoff)

    def test_market_chance_is_n_d2_of_the_quote(self):
        c = self.check(bid=1.40, ask=1.50, candles=False)
        t = 3 / 365
        sd = c.vol * math.sqrt(t)
        d2 = (math.log(c.spot / 100) + (0.04 - 0.5 * c.vol ** 2) * t) / sd
        self.assertEqual(c.vol_source, "implied from the mid")
        self.assertAlmostEqual(c.prob_market, N.cdf(d2), places=6)

    def test_verdicts(self):
        deep = self.check(strike=90)
        self.assertEqual(deep.verdict, "CLOSE")
        self.assertEqual(self.check(strike=90, keep_shares=False).verdict, "HOLD, ASSIGNMENT OK")
        far = self.check(strike=130)
        self.assertEqual(far.verdict, "HOLD")
        self.assertEqual(self.check(strike=130, premium=far.close_cost * 10).verdict, "TAKE PROFIT")
        c = self.check(strike=101.5)
        if c.params["watch_prob"] <= c.prob_above < c.params["close_prob"]:
            self.assertEqual(c.verdict, "HOLD, WATCH")

    def test_no_later_prices(self):
        c = self.check(as_of="2026-12-01", expiration="2026-12-18")
        self.assertEqual(c.as_of, "2026-12-01")
        self.assertAlmostEqual(c.spot, float(self.px[self.px["date"] <= "2026-12-01"]["close"].iloc[-1]))

    def test_errors(self):
        for bad in ({"strike": 0}, {"expiration": "2026-12-01"}, {"close_prob": 0.2, "watch_prob": 0.3},
                    {"take_profit": 0}, {"market_weight": 2}, {"view_weights": {"foo": 1}},
                    {"bid": 5, "ask": 4}, {"contracts": 0}):
            with self.assertRaises(ValueError, msg=str(bad)):
                self.check(**bad)

    # regression: the close trigger was printed as a price to wait for, also when the price was above it
    def test_trigger_text_when_the_price_is_above_it(self):
        c = self.check(strike=90)
        self.assertGreaterEqual(c.spot, c.trigger_price)
        self.assertIn("already at or above the close trigger", c.report())
        far = self.check(strike=130)
        self.assertIn("or more (+", far.trigger_text())

    def test_trigger_gives_the_close_chance(self):
        c = self.check(strike=103)
        t1 = max(3 / 365 - 1 / 365, 0.25 / 365)
        sd1 = c.vol * math.sqrt(t1)
        z = (math.log(c.trigger_price / 103) - 0.5 * sd1 * sd1) / sd1 + TILT_SIGMA * c.tilt
        self.assertAlmostEqual(N.cdf(z), c.params["close_prob"], places=6)

    # regression: roll ideas used expirations after the earnings date
    def test_rolls_skip_earnings(self):
        rows = [("2026-12-31", 95, 5.6, 5.8)]
        for e in ("2027-01-08", "2027-01-15", "2027-01-22"):
            rows += [(e, k, 7.0, 7.4) for k in (105, 110, 115)]
        c = self.check(strike=95, chain=chain(rows), earnings="2027-01-12")
        self.assertEqual(c.verdict, "CLOSE")
        self.assertTrue(c.rolls)
        self.assertTrue(all(r.expiration < "2027-01-12" for r in c.rolls))
        self.assertTrue(any("earnings date 2027-01-12" in n for n in c.notes))
        none = self.check(strike=95, chain=chain(rows), earnings="2027-01-05")
        self.assertEqual(none.rolls, [])

    # regression: a wide quote of a deep in-the-money call gave a too-high volatility and a too-low chance
    def test_wide_quote_uses_the_at_the_money_volatility(self):
        spot = float(self.px["close"].iloc[-1])
        atm = round(spot)
        rows = [("2026-12-31", 88, 10.0, 14.5), ("2026-12-31", atm, 1.20, 1.30)]
        c = self.check(strike=88, chain=chain(rows))
        self.assertEqual(c.vol_source, "at-the-money call of this expiration")
        self.assertGreater(c.prob_market, 0.97)
        self.assertTrue(any("wide" in n for n in c.notes))

    def test_ex_dividend_warning(self):
        c = self.check(strike=90, expiration="2027-01-15", ex_dividend="2027-01-05", dividend=12.0)
        self.assertTrue(any("early assignment" in w for w in c.warnings))
        c = self.check(strike=90, expiration="2027-01-15", ex_dividend="2027-01-05", dividend=0.01)
        self.assertFalse(c.warnings)

    def test_model_quote_without_chain(self):
        c = self.check()
        self.assertEqual(c.quote_source, "model")
        self.assertTrue(any("Black-Scholes" in n for n in c.notes))

    def test_order_is_buy_to_close(self):
        o = self.check(contracts=3).order()
        self.assertEqual(o["symbol"], "TEST261231C00100000")
        self.assertEqual((o["side"], o["qty"]), ("buy", 3))
        json.dumps(self.check().to_dict())


class HeadlineTest(unittest.TestCase):
    def test_tone_counts_only_the_stock_and_the_window(self):
        items = [{"title": "Acme shares surge on record demand", "time": "2026-12-28T15:00:00Z"},
                 {"title": "Acme faces antitrust probe", "time": "2026-12-27T15:00:00Z"},
                 {"title": "Other Corp plunges", "time": "2026-12-28T15:00:00Z"},
                 {"title": "Acme beats estimates", "time": "2026-11-01T15:00:00Z"}]
        t = headline_tone(items, ["Acme"], "2026-12-28", days=7)
        self.assertEqual((t["counted"], t["positive"], t["negative"]), (2, 1, 1))
        self.assertEqual(t["score"], 0.0)
        self.assertEqual(headline_tone([], ["Acme"])["score"], 0.0)

    def test_tone_from_a_text_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", delete=False) as f:
            f.write("Acme soars\nAcme jumps on upgrade\nAcme rallies\n")
        try:
            self.assertEqual(headline_tone(f.name, ["acme"])["score"], 1.0)
        finally:
            os.unlink(f.name)

    # regression: 'Arm Holdings plc American Depositary Shares' gave the name 'Arm American'
    def test_company_words(self):
        self.assertEqual(company_words("Arm Holdings plc American Depositary Shares"), ["Arm"])
        self.assertEqual(company_words("Microsoft Corporation"), ["Microsoft"])
        self.assertEqual(company_words("Advanced Micro Devices, Inc."), ["Advanced Micro"])
        self.assertEqual(company_words(""), [])


class CommandAndMcpTest(unittest.TestCase):
    def test_command(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "TEST.csv")
            prices().to_csv(p, index=False)
            env = {**os.environ, "PYTHONPATH": SRC}
            def run(*a):
                return subprocess.run([sys.executable, "-m", "stratsignoff", "call-check", "--prices", p, *a],
                                      capture_output=True, text=True, env=env)
            r = run("--strike", "90", "--expiration", "2026-12-31", "--order-out", os.path.join(d, "o.json"),
                    "--json", os.path.join(d, "c.json"))
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("CLOSE", r.stdout)
            with open(os.path.join(d, "o.json"), encoding="utf-8") as f:
                self.assertEqual(json.load(f)["side"], "buy")
            r = run("--strike", "130", "--expiration", "2026-12-31", "--no-news", "--no-candles")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(run("--strike", "100", "--expiration", "2026-12-31", "--bid", "1").returncode, 1)

    def test_mcp_tool(self):
        px = prices(n=120)
        bars = [{"date": str(d.date()), "open": o, "high": h, "low": lo, "close": c}
                for d, o, h, lo, c in px[["date", "open", "high", "low", "close"]].itertuples(index=False)]
        srv = Server(Policy())
        names = [t["name"] for t in srv.handle({"id": 1, "method": "tools/list"})["result"]["tools"]]
        self.assertIn("covered_call_check", names)
        r = srv.handle({"id": 2, "method": "tools/call", "params": {"name": "covered_call_check", "arguments":
                        {"bars": bars, "symbol": "TEST", "strike": 100, "expiration": "2026-12-31"}}})["result"]
        self.assertFalse(r["isError"])
        self.assertIn(r["structuredContent"]["verdict"], ("HOLD", "HOLD, WATCH", "CLOSE", "TAKE PROFIT"))
        r = srv.handle({"id": 3, "method": "tools/call", "params": {"name": "covered_call_check", "arguments":
                        {"bars": bars, "strike": 100, "expiration": "2026-12-31", "bid": 1}}})["result"]
        self.assertTrue(r["isError"])


if __name__ == "__main__":
    unittest.main()
