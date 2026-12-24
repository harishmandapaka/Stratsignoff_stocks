"""Tests of the market calendar, the option expirations, the volatility-jump rule, the candle line of the
covered-call report, and the sign-off on the history of one stock (HistoryScenarios, run/replay --prices)."""
import contextlib
import io
import json
import os
import tempfile
import unittest
from datetime import date

import numpy as np
import pandas as pd

from stratsignoff import REGIMES, HistoryScenarios, label_history, pick_covered_call, signoff
from stratsignoff.cli import main
from stratsignoff.covered_call import bs_call, model_chain
from stratsignoff.examples import SmaCrossWithStop
from stratsignoff.market_calendar import (is_trading_day, market_holidays, trading_day_on_or_before,
                                          trading_days_between)

HERE = os.path.dirname(os.path.abspath(__file__))
PRICES = os.path.join(HERE, "..", "examples", "demo_prices.csv")


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


def walk(n=300, seed=4, end="2026-12-23", vol=0.012):
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, vol, n)))
    close *= 100 / close[-1]
    open_ = np.r_[close[0], close[:-1]] * np.exp(rng.normal(0, 0.002, n))
    return pd.DataFrame({"date": pd.bdate_range(end=end, periods=n), "open": open_,
                         "high": np.maximum(open_, close) * 1.006, "low": np.minimum(open_, close) * 0.994,
                         "close": close, "volume": 1e6})


class MarketCalendar(unittest.TestCase):
    def test_holidays(self):
        self.assertEqual(sorted(str(d) for d in market_holidays(2027)),
                         ["2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18",
                          "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"])
        self.assertIn(date(2026, 4, 3), market_holidays(2026))        # Good Friday
        self.assertIn(date(2026, 7, 3), market_holidays(2026))        # July 4 is a Saturday
        self.assertNotIn(date(2027, 12, 31), market_holidays(2027))   # no Friday holiday for a Saturday New Year
        self.assertNotIn(date(2028, 1, 1), market_holidays(2028))
        self.assertTrue(is_trading_day(date(2027, 12, 31)))

    def test_trading_days(self):
        self.assertEqual(trading_day_on_or_before(date(2027, 1, 1)), date(2026, 12, 31))
        self.assertEqual(trading_day_on_or_before(date(2026, 12, 27)), date(2026, 12, 24))
        self.assertEqual(trading_days_between(date(2026, 12, 23), date(2026, 12, 28)), 2)
        self.assertEqual(trading_days_between(date(2026, 12, 28), date(2026, 12, 30)), 2)


class Expirations(unittest.TestCase):
    def test_model_expirations_move_before_a_friday_holiday(self):
        exps = sorted(set(model_chain(100, "2026-12-23", (7, 14, 21), 0.3)["expiration"]))
        self.assertEqual(exps, [date(2026, 12, 31), date(2027, 1, 8), date(2027, 1, 15)])
        exps = sorted(set(model_chain(100, "2026-12-18", (7,), 0.3)["expiration"]))
        self.assertEqual(exps, [date(2026, 12, 24)])
        plan = pick_covered_call(walk(), None, symbol="TEST", as_of="2026-12-23")
        self.assertTrue(all(is_trading_day(date.fromisoformat(c.expiration)) for c in plan.candidates))
        self.assertEqual(plan.order()["symbol"][4:10], plan.best.expiration[2:].replace("-", ""))

    def test_volatility_jump_uses_trading_days(self):
        ivs = {"2026-12-28": 0.161, "2026-12-30": 0.207, "2027-01-08": 0.21, "2027-01-15": 0.40}
        rows = []
        for e, vol in ivs.items():
            t = (date.fromisoformat(e) - date(2026, 12, 23)).days / 365.0
            for k in range(90, 116):
                px = bs_call(100.0, k, t, vol, 0.04)
                if px > 0.06:
                    rows.append({"expiration": e, "strike": k, "bid": round(px - 0.02, 2), "ask": round(px + 0.02, 2),
                                 "open_interest": 1000})
        plan = pick_covered_call(walk(), pd.DataFrame(rows), as_of="2026-12-23", candles=False)
        flagged = {c.expiration for c in plan.candidates if "IV jump" in c.flags}
        self.assertEqual(flagged, {"2027-01-15"})        # a real jump, not the holiday week
        self.assertTrue(any("jumps at 2027-01-15" in n for n in plan.notes))
        self.assertFalse(any("2026-12-30" in n and "jumps" in n for n in plan.notes))


class CandleLine(unittest.TestCase):
    def test_counted_signals_come_first(self):
        plan = pick_covered_call(PRICES, None, symbol="DEMO", as_of="2026-12-16")
        line = next(ln for ln in plan.report().splitlines() if ln.startswith("  Candles"))
        self.assertIn(": Bearish Engulfing 2026-12-15 (confirmed, at resistance 102.07);", line)
        self.assertLess(line.index("Bearish Engulfing"), line.index("Three Outside Down"))


class History(unittest.TestCase):
    def test_labels(self):
        df = walk(260, seed=9)
        df.loc[100, "open"] = df.loc[99, "close"] * 1.05
        df.loc[100, "high"] = max(df.loc[100, "high"], df.loc[100, "open"])
        df.loc[200:204, "close"] = df.loc[199, "close"] * np.array([0.95, 0.9, 0.86, 0.82, 0.8])
        df.loc[200:204, "open"] = df.loc[199:203, "close"].to_numpy()
        df.loc[200:204, "high"] = df.loc[200:204, ["open", "close"]].max(axis=1) * 1.002
        df.loc[200:204, "low"] = df.loc[200:204, ["open", "close"]].min(axis=1) * 0.998
        lab = label_history(df)
        self.assertEqual(lab.loc[100, "event"], "gap_up")
        self.assertIn("crash", set(lab.loc[200:206, "regime"]))
        self.assertTrue(set(lab["regime"]) <= set(REGIMES))
        self.assertFalse(lab["halted"].any())

    def test_scenarios(self):
        hs = HistoryScenarios.from_csv(PRICES, block=10)
        a, b = hs.generate(1, 300), hs.generate(1, 300)
        self.assertTrue(a.equals(b))
        self.assertEqual(len(a), 300)
        self.assertEqual(set(a["event"]) - {"", "gap_up", "gap_down", "flash_crash"}, set())
        mix = {"regime_weights": {r: (1.0 if r == "bear" else 0.05) for r in REGIMES},
               "event_rates": {"gap_up": 0.004, "gap_down": 0.004, "halt": 0.03, "flash_crash": 0.004}}
        t = hs.generate(2, 400, **mix)
        self.assertGreater((t["regime"] == "bear").mean(), (hs.history["regime"] == "bear").mean())
        self.assertTrue(((t["event"] == "halt") == t["halted"]).all() and t["halted"].any())
        self.assertIn("DEMO_PRICES daily history", hs.describe())
        self.assertEqual(hs.replay_args(), f"--prices {PRICES} --block 10")
        with self.assertRaises(ValueError):
            HistoryScenarios(walk(15), block=20)

    def test_signoff_on_history(self):
        sr = signoff(SmaCrossWithStop, scenarios=3, n_bars=250, targeted_rounds=1,
                     generator=HistoryScenarios.from_csv(PRICES))
        self.assertIn("block bootstrap of the DEMO_PRICES daily history", sr.source)
        self.assertEqual(len(sr.runs), 3 + 5 * (len([x for x in sr.runs if x.phase == "targeted"]) > 0))
        self.assertTrue(all(not r.breaks for r in sr.runs))

    def test_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            code, out, err = run_cli("run", "builtin:sma_cross_with_stop", "--prices", PRICES, "--scenarios", "2",
                                     "--bars", "250", "--targeted-rounds", "0", "--target", "10", "--out", tmp)
            self.assertIn("scenarios: block bootstrap of the DEMO_PRICES daily history", out)
            with open(os.path.join(tmp, "sma_cross_with_stop.json"), encoding="utf-8") as fh:
                rep = json.load(fh)
            self.assertEqual(code, 0 if rep["verdict"] == "PASS" else 1)
            self.assertEqual(rep["replay_args"], f"--prices {PRICES} --block 20")
            with open(os.path.join(tmp, "sma_cross_with_stop.html"), encoding="utf-8") as fh:
                self.assertIn(f"--prices {PRICES} --block 20", fh.read())
        code, out, err = run_cli("replay", "builtin:all_in_breakout", "--seed", "1", "--bars", "250", "--prices", PRICES)
        self.assertEqual(code, 1)
        self.assertIn("failure(s) for seed 1", out)
        code, out, err = run_cli("run", "builtin:sma_cross_with_stop", "--prices", "no_such_file.csv")
        self.assertEqual(code, 1)
        self.assertIn("error:", err)


if __name__ == "__main__":
    unittest.main()
