"""Tests of the candle check: score, verdicts, causality, the guard modes, the engine, MCP and the command."""
import contextlib
import io
import json
import os
import tempfile
import unittest

import pandas as pd

from stratsignoff import (CandleTimeline, Engine, EngineConfig, Policy, PreTradeGuard, candle_check, config_for_rules,
                          load_ohlcv_csv, no_trade_against_candles, prices_until, signoff)
from stratsignoff.cli import main
from stratsignoff.examples import SmaCrossWithStop
from stratsignoff.mcp_server import Server

HERE = os.path.dirname(os.path.abspath(__file__))
PRICES = os.path.join(HERE, "..", "examples", "demo_prices.csv")
ACTIONS = ("buy", "sell", "sell-call", "buy-call", "buy-put", "sell-put")


def dump(obj, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh)


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class CandleCheckTests(unittest.TestCase):
    def test_score_bias_and_verdicts(self):
        chk = candle_check(PRICES, as_of="2026-12-15")
        self.assertEqual((chk.score, chk.bias), (-4.0, "bearish"))
        self.assertEqual([e.status for e in chk.evidence], ["same event", "counted", "counted"])
        self.assertEqual({a: chk.verdict(a) for a in ACTIONS},
                         {"buy": "CONFLICT", "sell": "AGREE", "sell-call": "AGREE", "buy-call": "CONFLICT",
                          "buy-put": "AGREE", "sell-put": "CONFLICT"})
        self.assertEqual(chk.lead().match.name, "Northern Doji")
        quiet = candle_check(PRICES, as_of="2026-12-23")
        self.assertEqual(quiet.bias, "neutral")
        self.assertTrue(all(quiet.verdict(a) == "NEUTRAL" for a in ACTIONS))

    def test_failed_signals_do_not_count(self):
        chk = candle_check(PRICES, as_of="2026-12-17")
        failed = [e for e in chk.evidence if e.status == "failed"]
        self.assertTrue(failed)
        self.assertTrue(all(e.weight == 0 for e in failed))
        self.assertEqual(chk.score, -sum(e.weight for e in chk.counted()))

    def test_the_check_is_causal(self):
        full = CandleTimeline(prices_until(PRICES))
        n = len(full)
        for t in range(n - 40, n):
            cut = CandleTimeline(prices_until(PRICES).iloc[:t + 1])
            a, b = full.check(t), cut.check(t)
            self.assertEqual((a.score, [e.status for e in a.evidence]), (b.score, [e.status for e in b.evidence]), t)

    def test_min_score_and_too_few_bars(self):
        self.assertEqual(candle_check(PRICES, as_of="2026-12-11", min_score=1.0).bias, "bearish")
        self.assertEqual(candle_check(PRICES, as_of="2026-12-11").bias, "neutral")
        with self.assertRaises(ValueError):
            candle_check(prices_until(PRICES).iloc[:20])
        tl = CandleTimeline(prices_until(PRICES))
        empty = tl.empty_check(5)
        self.assertEqual((empty.score, empty.bias, empty.evidence), (0.0, "neutral", []))


class GuardModes(unittest.TestCase):
    def setUp(self):
        self.bars = prices_until(PRICES, "2026-12-15")
        self.pf = {"equity": 100000, "positions": {"DEMO": {"qty": 100, "price": 101.5}}}
        self.buy = {"symbol": "DEMO", "side": "buy", "qty": 10, "price": 101.5, "stop_price": 97.0}

    def guard(self, mode):
        return PreTradeGuard(Policy(candle_check=mode, max_price_age_seconds=None, max_position_notional=100000))

    def test_warn_enforce_and_off(self):
        d = self.guard("warn").check(self.buy, self.pf, bars=self.bars)
        self.assertEqual((d.decision, [w["rule"] for w in d.warnings]), ("ALLOW", ["candle_conflict"]))
        d = self.guard("enforce").check(self.buy, self.pf, bars=self.bars)
        self.assertEqual((d.decision, [v["rule"] for v in d.violations]), ("REJECT", ["candle_conflict"]))
        self.assertEqual(d.candles["verdict"], "CONFLICT")
        d = self.guard("off").check(self.buy, self.pf, bars=self.bars)
        self.assertEqual((d.decision, d.warnings, d.candles), ("ALLOW", [], None))

    def test_no_bars_file_names_and_risk_reducing_orders(self):
        d = self.guard("enforce").check(self.buy, self.pf)
        self.assertEqual([v["rule"] for v in d.violations], ["candle_data"])
        d = self.guard("warn").check(self.buy, self.pf)
        self.assertEqual((d.decision, d.warnings), ("ALLOW", []))
        d = self.guard("enforce").check(self.buy, self.pf, bars=PRICES)
        self.assertEqual([v["rule"] for v in d.violations], ["candle_data"])
        sell = {"symbol": "DEMO", "side": "sell", "qty": 10, "price": 101.5}
        d = self.guard("enforce").check(sell, self.pf, bars=self.bars)
        self.assertEqual((d.decision, d.candles), ("ALLOW", None))

    def test_a_put_is_checked_in_the_opposite_direction(self):
        put = {"symbol": "DEMO270115P00100000", "side": "buy", "qty": 1, "price": 1.5, "asset_class": "option",
               "option_type": "put", "underlying": "DEMO"}
        d = self.guard("enforce").check(put, self.pf, bars=self.bars)
        self.assertEqual(d.candles["verdict"], "AGREE")

    def test_policy_values_are_checked(self):
        with self.assertRaises(ValueError):
            Policy(candle_check="maybe")
        with self.assertRaises(ValueError):
            Policy(candle_min_score=0)
        self.assertEqual(len(Policy(candle_check="off").as_rules()), len(Policy().as_rules()) - 1)


class EngineAndSignoff(unittest.TestCase):
    def test_engine_records_the_check_on_entries(self):
        hist = load_ohlcv_csv(PRICES)
        rules = [no_trade_against_candles(soft=True)]
        res = Engine(SmaCrossWithStop(), hist, config_for_rules(rules)).run()
        entries = [s for s in res.snapshots if s["candle_verdict"]]
        self.assertTrue(entries)
        self.assertEqual(len(rules[0].check(res.snapshots)), sum(1 for s in entries if s["candle_verdict"] == "CONFLICT"))
        plain = Engine(SmaCrossWithStop(), hist, EngineConfig()).run()
        self.assertFalse(any(s["candle_verdict"] for s in plain.snapshots))

    def test_strategy_can_read_the_check_from_the_first_bar(self):
        seen = []

        class Reader(SmaCrossWithStop):
            def on_bar(self, ctx):
                seen.append(ctx.candles.verdict("buy"))
                super().on_bar(ctx)

        hist = load_ohlcv_csv(PRICES)
        Engine(Reader(), hist, EngineConfig()).run()
        self.assertEqual(len(seen), len(hist))
        self.assertEqual(set(seen[:29]), {"NEUTRAL"})

    def test_signoff_counts_the_candle_orders(self):
        sr = signoff(SmaCrossWithStop, scenarios=2, n_bars=300, targeted_rounds=0)
        cs = sr.candle_summary()
        self.assertEqual(cs["orders"], sum(r.candle_orders for r in sr.runs))
        self.assertTrue(cs["soft"])
        self.assertIsNone(signoff(SmaCrossWithStop, scenarios=1, n_bars=200, targeted_rounds=0,
                                  policy=Policy(candle_check="off")).candle_summary())


class ToolsAndCommand(unittest.TestCase):
    def test_mcp_candle_check(self):
        bars = pd.read_csv(PRICES)
        bars = bars[bars["date"] <= "2026-12-15"].to_dict("records")
        srv = Server(Policy(candle_check="enforce", max_price_age_seconds=None))
        r = srv.handle({"jsonrpc": "2.0", "id": 1, "method": "tools/call",
                        "params": {"name": "candle_check", "arguments": {"bars": bars, "action": "buy"}}})["result"]
        self.assertEqual((r["structuredContent"]["verdict"], r["structuredContent"]["score"]), ("CONFLICT", -4.0))
        order = {"symbol": "DEMO", "side": "buy", "qty": 10, "price": 101.5, "stop_price": 97.0}
        r = srv.handle({"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "check_order", "arguments":
                        {"order": order, "portfolio": {"equity": 100000}, "bars": bars}}})["result"]
        self.assertEqual(r["structuredContent"]["decision"], "REJECT")

    def test_command_exit_codes(self):
        code, out, _ = run_cli("candles", "check", "--prices", PRICES, "--as-of", "2026-12-15", "--action", "buy")
        self.assertEqual(code, 2)
        self.assertIn("Decision: Buy shares -> CONFLICT", out)
        code, out, _ = run_cli("candles", "check", "--prices", PRICES, "--as-of", "2026-12-15", "--action", "sell-call")
        self.assertEqual(code, 0)
        with tempfile.TemporaryDirectory() as tmp:
            js = os.path.join(tmp, "c.json")
            code, out, _ = run_cli("candles", "check", "--prices", PRICES, "--as-of", "2026-12-15", "--json", js)
            self.assertEqual(code, 0)
            self.assertEqual(load(js)["verdicts"]["sell-put"], "CONFLICT")
            pol = os.path.join(tmp, "p.json")
            dump({"candle_check": "enforce", "max_price_age_seconds": None}, pol)
            order = os.path.join(tmp, "o.json")
            dump({"symbol": "DEMO", "side": "buy", "qty": 10, "price": 101.5, "stop_price": 97.0}, order)
            pf = os.path.join(tmp, "pf.json")
            dump({"equity": 100000}, pf)
            code, out, _ = run_cli("check-order", "--policy", pol, "--order", order, "--portfolio", pf, "--prices", PRICES,
                                   "--as-of", "2026-12-15")
            self.assertEqual((code, json.loads(out)["violations"][0]["rule"]), (2, "candle_conflict"))


if __name__ == "__main__":
    unittest.main()
