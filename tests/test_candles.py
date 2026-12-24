"""Tests of the pattern book (knowledge graph), the candlestick scanner and the pattern statistics."""
import contextlib
import io
import json
import os
import sys
import tempfile
import types
import unittest
import xml.etree.ElementTree as ET

import numpy as np
import pandas as pd

from stratsignoff import Policy
from stratsignoff.candle_book import (RELATIONS, book_markdown, cheat_sheet_svg, example_prices, export_book,
                                      pattern_book, pattern_card, pattern_svg)
from stratsignoff.candles import (CandleRules, pattern_signals, pattern_stats, rule_ids, scan_candles)
from stratsignoff.cli import main
from stratsignoff.covered_call import analyze_stock
from stratsignoff.mcp_server import Server

HERE = os.path.dirname(os.path.abspath(__file__))
PRICES = os.path.join(HERE, "..", "examples", "demo_prices.csv")
BOOK = pattern_book()


def random_bars(n=400, seed=3):
    """A random walk with gaps, repeated prices and doji, so that many rules have a chance to match."""
    rng = np.random.default_rng(seed)
    close = 100 * np.exp(np.cumsum(rng.normal(0, 0.012, n)))
    open_ = np.r_[close[0], close[:-1]] * np.exp(rng.normal(0, 0.004, n))
    open_[::17] = np.r_[close[0], close[:-1]][::17]
    close[::23] = open_[::23]
    high = np.maximum(open_, close) * np.exp(np.abs(rng.normal(0, 0.006, n)))
    low = np.minimum(open_, close) * np.exp(-np.abs(rng.normal(0, 0.006, n)))
    return pd.DataFrame({"date": pd.bdate_range("2023-01-02", periods=n), "open": open_, "high": high, "low": low,
                         "close": close, "volume": 1e6})


def with_next_bar(df, close):
    last = df.iloc[-1]
    row = {"date": last["date"] + pd.offsets.BDay(1), "open": last["close"], "high": max(last["close"], close) + 0.1,
           "low": min(last["close"], close) - 0.1, "close": close, "volume": 1000.0}
    return pd.concat([df, pd.DataFrame([row])], ignore_index=True)


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main(list(args))
    return code, out.getvalue(), err.getvalue()


class PatternBookTest(unittest.TestCase):
    def test_every_pattern_has_a_rule_text_and_an_example(self):
        self.assertGreaterEqual(len(BOOK), 100)
        self.assertEqual(set(rule_ids()), set(BOOK.patterns))
        for p in BOOK:
            self.assertTrue(p.about and p.rules, p.id)
            self.assertGreaterEqual(len(p.example), p.candles, p.id)
            self.assertIn(p.family, BOOK.families)
        self.assertTrue(all(rel in RELATIONS for _, rel, _ in BOOK.links))

    def test_opposite_patterns_have_opposite_directions(self):
        pairs = [(a, b) for a, rel, b in BOOK.links if rel == "opposite"]
        self.assertGreater(len(pairs), 30)
        for a, b in pairs:  # a mirror pair: one bullish and one bearish, or two neutral shapes
            self.assertIn({BOOK[a].direction, BOOK[b].direction}, ({"bullish", "bearish"}, {"neutral"}), (a, b))

    def test_find_by_name_alias_and_close_matches(self):
        self.assertEqual(BOOK.find("piercing line").id, "piercing_pattern")
        self.assertEqual(BOOK.find("Three White Strike").id, "three_line_strike_up")
        self.assertEqual(BOOK.find("bullish three-line strike").id, "three_line_strike_down")  # the classic name
        self.assertEqual(BOOK.find("STALLED PATTERN").id, "deliberation")
        with self.assertRaises(KeyError) as ctx:
            BOOK.find("star")
        self.assertIn("Morning Star", str(ctx.exception))

    def test_graph_queries(self):
        self.assertEqual(BOOK.ancestors("bullish_abandoned_baby"), {"morning_doji_star", "morning_star"})
        self.assertIn(("same shape", BOOK["hanging_man"]), BOOK.related("hammer"))
        self.assertIn(("confirmed by", BOOK["three_inside_up"]), BOOK.related("bullish_harami"))
        self.assertIn(BOOK["hammer"], BOOK.uses("lower_shadow"))
        self.assertEqual({p.id for p in BOOK.select(feature="doji_body", direction="bullish", candles=3)},
                         {"morning_doji_star", "bullish_abandoned_baby", "bullish_tri_star"})
        g = BOOK.graph()
        ids = [n["id"] for n in g["nodes"]]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertTrue(all(e["source"] in ids and e["target"] in ids for e in g["edges"]))
        self.assertTrue(BOOK.to_mermaid("stars").startswith("flowchart LR"))
        self.assertTrue(BOOK.to_dot().startswith("digraph"))

    def test_drawings_reference_page_and_export(self):
        ET.fromstring(pattern_svg("hammer"))
        sheet = ET.fromstring(cheat_sheet_svg())
        self.assertGreater(len(sheet), 1000)
        md = book_markdown()
        for p in BOOK:
            self.assertIn(f"### {p.name}\n", md)
        self.assertIn("Confirmation", pattern_card("hammer"))
        with tempfile.TemporaryDirectory() as tmp:
            paths = export_book(tmp)
            self.assertEqual(len(os.listdir(paths["cards"])), len(BOOK) + 1)
            with open(paths["graph_json"], encoding="utf-8") as f:
                self.assertEqual(sum(1 for n in json.load(f)["nodes"] if n["type"] == "pattern"), len(BOOK))


class ScannerTest(unittest.TestCase):
    def test_every_example_is_found_and_kept(self):
        for p in BOOK:
            df = example_prices(p)
            self.assertTrue(pattern_signals(df)[p.id].iloc[-1], p.id)
            scan = scan_candles(df, last=1, levels=False)
            self.assertIn(p.id, [m.pattern for m in scan.matches], p.id)

    def test_no_look_ahead(self):
        df = random_bars()
        full = pattern_signals(df)
        self.assertGreater(int((full.sum() > 0).sum()), 50)
        for cut in range(40, len(df), 45):
            part = pattern_signals(df.iloc[:cut + 1])
            np.testing.assert_array_equal(full.iloc[:cut + 1].to_numpy(), part.to_numpy())

    def test_prior_trend_sets_the_name(self):
        names = [m.name for m in scan_candles(example_prices("hammer"), last=1, levels=False).matches]
        self.assertIn("Hammer", names)
        self.assertNotIn("Hanging Man", names)
        names = [m.name for m in scan_candles(example_prices("hanging_man"), last=1, levels=False).matches]
        self.assertIn("Hanging Man", names)
        self.assertNotIn("Hammer", names)

    def test_most_specific_match_wins(self):
        names = {m.name for m in scan_candles(example_prices("bullish_harami_cross"), last=1, levels=False).matches}
        self.assertIn("Bullish Harami Cross", names)
        self.assertFalse(names & {"Bullish Harami", "Doji", "Southern Doji"})
        names = {m.name for m in scan_candles(example_prices("bullish_abandoned_baby"), last=1, levels=False).matches}
        self.assertIn("Bullish Abandoned Baby", names)
        self.assertFalse(names & {"Morning Star", "Morning Doji Star"})

    def test_confirmation_flag(self):
        df = example_prices("hammer")
        last = float(df["close"].iloc[-1])

        def flag(data):
            scan = scan_candles(data, last=3, levels=False, patterns=["hammer"])
            return scan.matches[0].confirmed

        self.assertIsNone(flag(df))
        self.assertTrue(flag(with_next_bar(df, last + 0.5)))
        self.assertFalse(flag(with_next_bar(df, last - 0.5)))

    def test_signals_at_support_and_resistance(self):
        scan = scan_candles(PRICES, symbol="DEMO", last=10)
        engulf = next(m for m in scan.matches if m.name == "Bearish Engulfing")
        self.assertEqual((engulf.date, engulf.level, round(engulf.level_price, 2)), ("2026-12-15", "resistance", 102.07))
        self.assertTrue(engulf.confirmed)
        self.assertEqual(scan.last_candle()[-1].name, "Bullish Engulfing")
        self.assertIn("Bearish Engulfing", scan.report())

    def test_thresholds_change_the_matches(self):
        df = random_bars()
        loose = int(pattern_signals(df, patterns=["doji"])["doji"].sum())
        strict = int(pattern_signals(df, patterns=["doji"], rules=CandleRules(doji_body=0.02))["doji"].sum())
        self.assertLess(strict, loose)

    def test_statistics_agree_with_a_manual_count(self):
        df = random_bars(600, seed=11)
        stats = pattern_stats(df, horizon=5, min_count=3)
        c = df["close"].to_numpy()
        fwd = np.full(len(c), np.nan)
        fwd[:-5] = c[5:] / c[:-5] - 1
        self.assertAlmostEqual(stats.base_up, float(np.mean(fwd[:-5] > 0)))
        sig = pattern_signals(df)
        row = next(r for r in stats.rows if r.direction == "bullish" and r.count >= 3)
        t = np.nonzero(sig[row.pattern].to_numpy())[0]
        t = t[t < len(c) - 5]
        self.assertEqual(row.count, len(t))
        self.assertEqual(row.hits, int((fwd[t] > 0).sum()))
        self.assertAlmostEqual(row.edge, row.hit_rate - stats.base_up)
        confirmed = pattern_stats(df, horizon=5, confirm=True)
        for a, b in zip(stats.rows, confirmed.rows):
            if a.direction != "neutral":
                self.assertLessEqual(b.count, a.matches)
        self.assertIn("Base rate", stats.report())

    def test_covered_call_uses_a_signal_at_a_strong_level(self):
        view = analyze_stock(PRICES, symbol="DEMO", as_of="2026-12-15")
        self.assertEqual(view.target_delta, 0.30)
        self.assertIn("candles bearish: Northern Doji 2026-12-14 at resistance 102.07 +0.05", view.target_reasons)
        self.assertEqual(analyze_stock(PRICES, as_of="2026-12-15", candles=False).target_delta, 0.25)
        # on 2026-12-17 the newest signal failed its confirmation, so the older confirmed one counts
        view = analyze_stock(PRICES, as_of="2026-12-17")
        self.assertEqual(view.candle_note, "candles bearish: Bearish Engulfing 2026-12-15 at resistance 102.07 +0.05")
        self.assertEqual(view.candles["signals"][0]["status"], "failed")
        # on the last date the only signal touches no strong level: the target stays at the trend value
        view = analyze_stock(PRICES, as_of="2026-12-23")
        self.assertEqual((view.target_delta, view.candle_note), (0.20, ""))


class InterfaceTest(unittest.TestCase):
    def test_cli(self):
        code, out, _ = run_cli("candles", "info", "morning", "star")
        self.assertEqual(code, 0)
        self.assertIn("Morning Star", out)
        self.assertEqual(run_cli("candles", "info", "nothing", "here")[0], 1)
        code, out, _ = run_cli("candles", "list", "--family", "doji")
        self.assertEqual((code, out.split("\n")[0]), (0, f"9 of {len(BOOK)} patterns"))
        code, out, _ = run_cli("candles", "scan", "--prices", PRICES, "--last", "10")
        self.assertEqual(code, 0)
        self.assertIn("resistance 102.07", out)
        self.assertEqual(run_cli("candles", "stats", "--prices", PRICES, "--horizon", "3")[0], 0)
        self.assertEqual(run_cli("candles", "scan")[0], 1)
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(run_cli("candles", "export", "--out", tmp)[0], 0)
            self.assertTrue(os.path.exists(os.path.join(tmp, "candlestick-patterns.md")))

    def test_ticker_with_a_fake_yahoo_module(self):
        idx = pd.date_range(end="2026-12-23", periods=150, freq="B", tz="America/New_York")
        df = random_bars(150)
        hist = pd.DataFrame({"Open": df["open"].to_numpy(), "High": df["high"].to_numpy(), "Low": df["low"].to_numpy(),
                             "Close": df["close"].to_numpy(), "Volume": 1e6}, index=idx)

        class Ticker:
            def __init__(self, symbol):
                self.symbol = symbol

            def history(self, period, auto_adjust):
                return hist

        sys.modules["yfinance"] = types.SimpleNamespace(Ticker=Ticker)
        try:
            code, out, _ = run_cli("candles", "scan", "--ticker", "xyz", "--last", "5")
        finally:
            del sys.modules["yfinance"]
        self.assertEqual(code, 0)
        self.assertIn("Candlestick scan of XYZ: 150 bars to 2026-12-23", out)

    def test_mcp_pattern_tools(self):
        srv = Server(Policy())
        names = [t["name"] for t in srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/list"})["result"]["tools"]]
        self.assertTrue({"candle_patterns", "pattern_info", "list_patterns"} <= set(names))

        def call(name, args):
            msg = {"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": name, "arguments": args}}
            return srv.handle(msg)["result"]

        res = call("pattern_info", {"name": "hammer"})
        self.assertFalse(res["isError"])
        self.assertEqual(res["structuredContent"]["prior_trend"], "down")
        bars = pd.read_csv(PRICES).to_dict("records")
        res = call("candle_patterns", {"bars": bars, "last": 10})
        self.assertIn("Bearish Engulfing", [m["name"] for m in res["structuredContent"]["matches"]])
        self.assertTrue(call("pattern_info", {"name": "no such pattern"})["isError"])
        self.assertTrue(call("candle_patterns", {"bars": [{"open": 1}]})["isError"])
        self.assertEqual(call("list_patterns", {"family": "stars"})["structuredContent"]["count"], 10)


if __name__ == "__main__":
    unittest.main()
