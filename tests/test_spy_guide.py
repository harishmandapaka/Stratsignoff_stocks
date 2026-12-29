"""Unit tests of the SPY and SPYX guide (when to buy, when to sell). Synthetic data only."""
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import unittest
from statistics import NormalDist
from unittest import mock

import numpy as np
import pandas as pd

from stratsignoff.call_check import headline_tone
from stratsignoff.mcp_server import Server
from stratsignoff.policy import Policy
from stratsignoff.spy_guide import (MIN_SAME, TILT_SIGMA, TRIM_SHARE, _backtest, _trend_state, check_symbol,
                                   fetch_spy_data, spy_guide)

N = NormalDist()
SRC = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")


def bars(close, end="2026-12-28", spread=0.002, adj=None):
    """Daily bars from closes: the open is the last close; the high and the low are a little outside."""
    close = np.asarray(close, dtype=float)
    openp = np.concatenate([[close[0]], close[:-1]])
    high = np.maximum(openp, close) * (1 + spread)
    low = np.minimum(openp, close) * (1 - spread)
    df = pd.DataFrame({"date": pd.bdate_range(end=end, periods=len(close)), "open": openp, "high": high, "low": low,
                       "close": close, "volume": 2_000_000})
    if adj is not None:
        df["adj_close"] = adj
    return df


def uptrend(n=420):
    t = np.arange(n)
    return 100 * np.exp(0.0006 * t + 0.012 * np.sin(t / 6.0))


def crash(n=420):
    up = uptrend(n - 60)
    return np.concatenate([up, up[-1] * np.linspace(1.0, 0.65, 61)[1:]])


def band_series(last, mid=None):
    """About 100 for 200 days, 101.5 for 60 days (IN), then the middle part, then the last close."""
    t = np.arange(200)
    base = 100 + 0.3 * np.sin(t / 3.0)
    if mid is None:  # a close below the band (OUT), then 99.5
        mid = np.concatenate([[98.5], np.full(38, 99.5)])
    return np.concatenate([base, np.full(60, 101.5), mid, [last]])


def run_cli(*args, cwd=None):
    env = dict(os.environ, PYTHONPATH=SRC)
    return subprocess.run([sys.executable, "-m", "stratsignoff", "spy-guide", *map(str, args)], capture_output=True,
                          text=True, env=env, cwd=cwd, timeout=300)


class TrendRuleTest(unittest.TestCase):
    def test_state_changes_only_past_the_band(self):
        close = np.array([102.0, 99.5, 98.9, 100.5, 100.9, 101.2, 99.2])
        st = _trend_state(close, np.full(len(close), 100.0), 0.01)
        self.assertEqual(st.tolist(), [1, 1, 0, 0, 0, 1, 1])

    def test_no_state_before_the_200_day_average(self):
        st = _trend_state(np.array([1.0, 2.0, 3.0]), np.array([np.nan, np.nan, 2.0]), 0.01)
        self.assertTrue(np.isnan(st[:2]).all())
        self.assertEqual(st[2], 1.0)

    def test_backtest_against_a_plain_loop(self):
        rng = np.random.default_rng(3)
        a = 100 * np.exp(np.cumsum(rng.normal(0.0003, 0.012, 900)))
        sma = pd.Series(a).rolling(200).mean().to_numpy()
        st = _trend_state(a, sma, 0.01)
        dates = [str(d.date()) for d in pd.bdate_range("2020-01-01", periods=900)]
        b = _backtest(a, st, dates, cost=0.001, cash_rate=0.02)
        eq, peak, dd, pos_prev, trades, days = 1.0, 1.0, 0.0, 0.0, 0, 0
        cash = 1.02 ** (1 / 252) - 1
        for i in range(199, 899):
            pos = st[i]
            r = a[i + 1] / a[i] - 1
            eq *= 1 + (r if pos else cash) - 0.001 * abs(pos - pos_prev)
            trades += int(pos == 1 and pos_prev == 0)
            pos_prev, days = pos, days + 1
            peak = max(peak, eq)
            dd = min(dd, eq / peak - 1)
        self.assertAlmostEqual(b["rule"]["total_return"], eq - 1, places=9)
        self.assertAlmostEqual(b["rule"]["yearly_return"], eq ** (252 / days) - 1, places=9)
        self.assertAlmostEqual(b["rule"]["max_drawdown"], dd, places=9)
        self.assertEqual(b["rule"]["trades"], trades)
        self.assertAlmostEqual(b["buy_hold"]["total_return"], a[-1] / a[199] - 1, places=9)
        self.assertEqual(b["start"], dates[199])


class GuideTest(unittest.TestCase):
    def test_only_spy_and_spyx(self):
        self.assertEqual(check_symbol(" spyx "), "SPYX")
        for bad in ("QQQ", "", "SPY500"):
            with self.assertRaises(ValueError):
                check_symbol(bad)
        with self.assertRaises(ValueError):
            spy_guide(bars(uptrend()), symbol="QQQ")

    def test_errors(self):
        df = bars(uptrend())
        for kw in ({"horizon": 0}, {"band": 0.5}, {"trail_atr": 0}, {"risk": 0}, {"risk": 1.5}, {"account": -1},
                   {"shares": -1}, {"entry_price": 0}, {"stop": -2}, {"reference": df},
                   {"entry_date": "2027-01-05"}, {"view_weights": {"trend": 1}}, {"cost": -0.1}):
            with self.assertRaises(ValueError, msg=str(kw)):
                spy_guide(df, symbol="SPY", **kw)
        with self.assertRaises(ValueError):
            spy_guide(bars(uptrend(200)), symbol="SPY")  # fewer than 260 bars
        with self.assertRaises(ValueError):
            spy_guide(df.drop(columns=["date"]), symbol="SPY")

    def test_uptrend(self):
        g = spy_guide(bars(uptrend()), symbol="SPY")
        self.assertEqual((g.trend_state, g.regime), ("IN", "uptrend"))
        self.assertIn(g.entry_action, ("BUY", "BUY ON PULLBACK"))
        self.assertIn(g.exit_action, ("HOLD", "HOLD, WATCH", "TRIM"))
        self.assertLess(g.exit_below, g.sma200)
        self.assertGreater(g.enter_above, g.sma200)
        self.assertTrue(0 <= g.prob_up <= 1 and 0 <= g.prob_exit <= 1 and 0 <= g.prob_stop <= 1)
        self.assertIsNone(g.prob_reentry)
        json.dumps(g.to_dict())
        for text in (g.headline(), "If you have no position", "If you hold it", "Test of the trend rule"):
            self.assertIn(text, g.report())

    def test_crash_says_wait_and_sell(self):
        g = spy_guide(bars(crash()), symbol="SPY", shares=50, entry_price=120)
        self.assertEqual((g.trend_state, g.entry_action, g.exit_action), ("OUT", "WAIT", "SELL"))
        self.assertLess(g.close, g.sma200)
        self.assertIsNotNone(g.prob_reentry)
        self.assertIsNone(g.prob_exit)
        self.assertEqual(g.order(), {"symbol": "SPY", "side": "sell", "qty": 50, "price": round(g.close, 2),
                                     "asset_class": "equity"})
        self.assertIsInstance(g.order()["qty"], int)  # regression: the quantity was 50.0

    def test_out_but_back_above_the_average_is_hold_watch(self):
        # regression: on 2026-12-28 SPY was OUT since 2026-11-19, with the close 0.2% above the 200-day average;
        # the guide said SELL, but such days behave like IN days (the re-entry line was 0.8% away).
        g = spy_guide(bars(band_series(100.8)), symbol="SPY")
        self.assertEqual(g.trend_state, "OUT")
        self.assertTrue(g.sma200 <= g.close < g.enter_above, (g.sma200, g.close, g.enter_above))
        self.assertEqual((g.entry_action, g.exit_action), ("WAIT", "HOLD, WATCH"))
        self.assertIn("back above the 200-day average", g.exit_reasons[0])
        g = spy_guide(bars(band_series(99.9)), symbol="SPY")
        self.assertTrue(g.exit_below <= g.close < g.sma200)
        self.assertEqual((g.trend_state, g.exit_action), ("OUT", "SELL"))
        g = spy_guide(bars(band_series(100.8)), symbol="SPY", shares=10, stop=101)  # your stop comes first
        self.assertEqual(g.exit_action, "SELL")
        self.assertIn("your stop", g.exit_reasons[0])

    def test_in_but_below_the_average_is_buy_half(self):
        # regression: on 2019-06-03 SPY was IN, but below its 200-day average, near the trend exit (a close below
        # it came within 20 days on 77% of similar days); the guide said BUY.
        g = spy_guide(bars(band_series(99.8, mid=np.full(39, 100.8))), symbol="SPY", account=100_000)
        self.assertEqual(g.trend_state, "IN")
        self.assertTrue(g.exit_below < g.close < g.sma200)
        self.assertEqual(g.entry_action, "BUY HALF")
        self.assertTrue(g.size["half"])
        self.assertEqual(g.exit_action, "HOLD, WATCH")

    def test_extended_gives_a_buy_zone_and_trim(self):
        up = uptrend(400)
        close = np.concatenate([up, up[-1] * 1.01 ** np.arange(1, 21)])
        g = spy_guide(bars(close), symbol="SPY", shares=100)
        self.assertEqual((g.timing, g.entry_action), ("extended", "BUY ON PULLBACK"))
        lo, hi = g.buy_zone
        self.assertTrue(lo < hi < g.close, g.buy_zone)
        self.assertTrue(0 <= g.prob_zone <= 1)
        self.assertEqual(g.exit_action, "TRIM")
        self.assertEqual(g.order()["qty"], int(100 * TRIM_SHARE))
        self.assertIsNone(g.buy_limit)

    def test_your_stop_and_the_size(self):
        df = bars(uptrend())
        last = float(df["close"].iloc[-1])
        g = spy_guide(df, symbol="SPY", shares=10, entry_price=90, stop=last + 1)
        self.assertEqual(g.exit_action, "SELL")
        self.assertIn("your stop", g.exit_reasons[0])
        self.assertAlmostEqual(g.position["gain"], 10 * (last - 90))
        g = spy_guide(df, symbol="SPY", account=50_000, risk=0.01)
        z = g.size
        self.assertLessEqual(z["max_loss"], 500 + 1e-6)
        self.assertLessEqual(z["cost"], 50_000 + 1e-6)
        self.assertGreater(z["shares"], 0)
        o = g.order()
        self.assertEqual((o["side"], o["qty"]), ("buy", z["shares"]))
        self.assertLess(o["stop_price"], o["price"])
        self.assertGreaterEqual(z["stop"], g.exit_below)

    def test_entry_date_sets_the_highest_close(self):
        df = bars(uptrend())
        d = str(df["date"].iloc[-30].date())
        g = spy_guide(df, symbol="SPY", shares=5, entry_date=d)
        self.assertAlmostEqual(g.highest_close, float(df["close"].iloc[-30:].max()))
        self.assertEqual(g.position["entry_date"], d)

    def test_no_later_prices(self):
        df = bars(crash())
        d = str(df["date"].iloc[-70].date())
        a = spy_guide(df, symbol="SPY", as_of=d).to_dict()
        b = spy_guide(df[df["date"] <= d], symbol="SPY").to_dict()
        for k in ("as_of", "close", "entry_action", "exit_action", "prob_up_history", "outcomes", "backtest",
                  "protective_stop", "buy_zone"):
            self.assertEqual(a[k], b[k], k)

    def test_statistics_and_the_report_agree(self):
        # regression: the report showed the number of days of the 5-day results beside the 20-day chance
        rng = np.random.default_rng(11)
        g = spy_guide(bars(100 * np.exp(np.cumsum(rng.normal(0.0004, 0.011, 1500)))), symbol="SPY")
        days = g.outcomes["20"]["same"]["days"]
        self.assertEqual(g.basis, "regime and timing")
        self.assertGreaterEqual(days, MIN_SAME)
        self.assertEqual(g.history_days, days)
        self.assertIn(f"(regime and timing, {days:,} days)", g.report())
        self.assertRegex(g.report(), re.escape(f"same regime and timing ({days:,})"))
        self.assertNotEqual(days, g.outcomes["5"]["same"]["days"])  # the 5-day group has more days
        self.assertGreaterEqual(g.outcomes["20"]["all"]["days"], days)

    def test_view_is_bounded(self):
        df = bars(uptrend())
        good = ["Stocks rally to a record high", "S&P 500 surges as Wall Street gains", "Stocks rise on strong growth"]
        a = spy_guide(df, symbol="SPY", headlines=good, candles=False)
        b = spy_guide(df, symbol="SPY", candles=False)
        self.assertGreater(a.view["news"]["value"], 0)
        self.assertGreater(a.prob_up, b.prob_up)
        zh = N.inv_cdf(a.prob_up_history)
        self.assertLessEqual(abs(N.inv_cdf(a.prob_up) - zh), TILT_SIGMA + 1e-9)

    def test_adjusted_close(self):
        close = uptrend()
        adj = close * 1.0001 ** np.arange(len(close))  # dividends
        a = spy_guide(bars(close, adj=adj), symbol="SPY")
        b = spy_guide(bars(close), symbol="SPY")
        self.assertTrue(a.adjusted)
        self.assertFalse(b.adjusted)
        self.assertGreater(a.backtest["buy_hold"]["total_return"], b.backtest["buy_hold"]["total_return"])
        self.assertTrue(any("adjusted close" in n for n in b.notes))
        bad = bars(close, adj=np.where(np.arange(len(close)) == 5, np.nan, adj))
        self.assertFalse(spy_guide(bad, symbol="SPY").adjusted)

    def test_spyx_with_the_spy_history(self):
        spy = bars(uptrend(900))
        rng = np.random.default_rng(5)
        part = spy.tail(500).reset_index(drop=True)
        noise = np.exp(np.cumsum(rng.normal(0, 0.0005, len(part))))
        spyx = bars(part["close"].to_numpy() * 0.08 * noise)
        g = spy_guide(spyx, symbol="SPYX", reference=spy)
        own = g.outcomes["20"]["same"]["days"]
        ref = g.reference["outcomes"]["20"]["same"]["days"]
        self.assertGreater(ref, 0)
        self.assertEqual(g.history_days, own + ref)
        self.assertGreater(g.reference["tracking"]["correlation"], 0.9)
        self.assertIn("SPY before", g.report())
        # SPY falls at the end, SPYX does not: the guide warns
        spy2 = bars(np.concatenate([uptrend(860), uptrend(860)[-1] * np.linspace(1, 0.7, 41)[1:]]))
        g2 = spy_guide(spyx, symbol="SPYX", reference=spy2)
        self.assertTrue(any("SPY does not agree" in w for w in g2.warnings), g2.warnings)

    def test_spyx_chances_use_the_spy_history_too(self):
        # regression: early in the SPYX history (2016-12-12, 2018-10-12), no SPYX day had the regime and timing of
        # that date, but the SPY days did; the chance to touch the trend exit (or the re-entry line) was None.
        t = np.arange(262)
        spyx = 100 * np.exp(0.001 * t)
        spyx = np.concatenate([spyx, spyx[-1] * np.array([0.985, 0.97])])  # a dip at the end, never before
        g = spy_guide(bars(spyx), symbol="SPYX", reference=bars(uptrend(900)))
        self.assertEqual((g.trend_state, g.regime, g.timing), ("IN", "uptrend", "dip"))
        self.assertEqual(g.basis, "regime and timing")
        self.assertEqual(g.outcomes["20"]["same"]["days"], 0)
        self.assertGreater(g.history_days, 0)
        self.assertIsNotNone(g.prob_exit)
        self.assertIsNotNone(g.prob_stop)

    def test_low_volume_warning(self):
        df = bars(uptrend())
        df["volume"] = 10_000
        g = spy_guide(df, symbol="SPYX")
        self.assertTrue(any("limit orders" in w for w in g.warnings))
        self.assertFalse(spy_guide(bars(uptrend()), symbol="SPYX").warnings)


class HeadlineTest(unittest.TestCase):
    def test_html_entities(self):
        # regression: titles of web pages have "S&amp;P", and no headline matched the name "S&P"
        t = headline_tone([{"title": "S&amp;P 500 rallies to a record", "time": None}], ["S&P"])
        self.assertEqual((t["counted"], t["positive"]), (1, 1))
        self.assertEqual(t["items"][0]["title"], "S&P 500 rallies to a record")
        self.assertEqual(headline_tone(["AT&amp;T falls"], ["AT&T"])["counted"], 1)


class FetchTest(unittest.TestCase):
    def test_fetch_with_a_stand_in(self):
        calls = []

        class Ticker:
            def __init__(self, symbol):
                self.symbol = symbol
                calls.append(symbol)

            def history(self, period="1mo", auto_adjust=True, **kw):
                assert period == "max" and auto_adjust is False
                df = bars(uptrend(300))
                idx = pd.DatetimeIndex(df["date"]).tz_localize("America/New_York")
                return pd.DataFrame({"Open": df["open"].to_numpy(), "High": df["high"].to_numpy(),
                                     "Low": df["low"].to_numpy(), "Close": df["close"].to_numpy(),
                                     "Adj Close": df["close"].to_numpy() * 0.99, "Volume": 1e6}, index=idx)

            @property
            def news(self):
                return [{"content": {"title": f"{self.symbol} stocks rally", "pubDate": "2026-12-28T15:00:00Z"}}]

        with mock.patch("stratsignoff.covered_call._yahoo_ticker", Ticker):
            p, ref, heads = fetch_spy_data("spyx")
            self.assertIsNotNone(ref)
            self.assertIn("adj_close", p.columns)
            self.assertEqual(len(heads), 2)
            p, ref, heads = fetch_spy_data("SPY", news=False)
            self.assertIsNone(ref)
            self.assertEqual(heads, [])
            with self.assertRaises(ValueError):
                fetch_spy_data("QQQ")
        self.assertEqual(calls[:2], ["SPYX", "SPY"])


class CommandAndToolTest(unittest.TestCase):
    def test_command(self):
        with tempfile.TemporaryDirectory() as d:
            spy, crashed = os.path.join(d, "spy.csv"), os.path.join(d, "prices.csv")
            bars(uptrend()).to_csv(spy, index=False)
            bars(crash()).to_csv(crashed, index=False)
            out, order = os.path.join(d, "g.json"), os.path.join(d, "o.json")
            p = run_cli("--prices", spy, "--json", out, "--account", 100000, "--order-out", order)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("SPY guide on", p.stdout)
            with open(out, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["symbol"], "SPY")
            with open(order, encoding="utf-8") as f:
                self.assertEqual(json.load(f)["side"], "buy")
            p = run_cli("--prices", crashed, "--symbol", "spy", "--shares", 10, "--entry-price", 100,
                        "--entry-date", "2026-06-01", "--stop", 50, "--risk", 0.02, "--horizon", 10, "--band", 0.02,
                        "--trail-atr", 2.5, "--cost", 0.001, "--cash-rate", 0.03, "--no-news", "--news-days", 3,
                        "--names", "S&P", "--no-candles", "--as-of", "2026-12-24")
            self.assertEqual(p.returncode, 2, p.stderr)  # SELL
            self.assertIn("If you hold it: SELL", p.stdout)
            self.assertEqual(run_cli("--prices", crashed).returncode, 1)          # no symbol in the file name
            self.assertEqual(run_cli("--prices", spy, "--symbol", "QQQ").returncode, 1)
            p = run_cli("--prices", spy, "--symbol", "SPYX", "--reference", spy)
            self.assertEqual(p.returncode, 0, p.stderr)
            self.assertIn("SPY on the same date", p.stdout)

    def test_mcp_tool(self):
        df = bars(uptrend())
        rows = [{"date": str(r.date.date()), "open": r.open, "high": r.high, "low": r.low, "close": r.close}
                for r in df.itertuples()]
        srv = Server(Policy())
        out = srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                          "params": {"name": "spy_guide", "arguments": {"bars": rows, "symbol": "SPY", "shares": 5}}})
        res = out["result"]
        self.assertFalse(res["isError"])
        self.assertIn(res["structuredContent"]["entry_action"], ("BUY", "BUY ON PULLBACK"))
        out = srv.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call",
                          "params": {"name": "spy_guide", "arguments": {"bars": rows, "symbol": "QQQ"}}})
        self.assertTrue(out["result"]["isError"])
        self.assertTrue(math.isfinite(res["structuredContent"]["prob_up"]))


if __name__ == "__main__":
    unittest.main()
