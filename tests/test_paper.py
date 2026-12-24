"""Tests of paper trading: the virtual account, the orders, the theories, the journal and the run loop."""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest
from datetime import date, datetime

import pandas as pd

from stratsignoff import Policy
from stratsignoff.cli import main
from stratsignoff.paper import (CsvFeed, Journal, PaperAccount, PaperConfig, _guard, occ_symbol, parse_occ, replay,
                                run_cycle, run_forever)

HERE = os.path.dirname(os.path.abspath(__file__))
EXAMPLES = os.path.join(HERE, "..", "examples")
DEMO_CONFIG = os.path.join(EXAMPLES, "paper_demo.json")


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def run_cli(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


def write_prices(folder, symbol, rows, start="2026-11-02"):
    """rows: (open, high, low, close) for each business day from ``start``."""
    days = pd.bdate_range(start=start, periods=len(rows))
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    df.insert(0, "date", days.strftime("%Y-%m-%d"))
    df["volume"] = 1e6
    df.to_csv(os.path.join(folder, f"{symbol}.csv"), index=False)
    return list(days.date)


def flat(n, px=100.0):
    return [(px, px * 1.01, px * 0.99, px)] * n


class Symbols(unittest.TestCase):
    def test_occ_round_trip(self):
        s = occ_symbol("MSFT", "2027-01-15", "call", 485)
        self.assertEqual(s, "MSFT270115C00485000")
        self.assertEqual(parse_occ(s), {"underlying": "MSFT", "expiration": "2027-01-15", "option_type": "call",
                                        "strike": 485.0})
        self.assertEqual(parse_occ("CRDO261231P00097500")["strike"], 97.5)
        with self.assertRaises(ValueError):
            parse_occ("MSFT")


class Account(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)

    def feed(self, rows, as_of=None, symbol="TEST"):
        days = write_prices(self.tmp, symbol, rows)
        return CsvFeed(self.tmp, as_of=as_of), days

    def test_market_orders_fees_and_check(self):
        feed, days = self.feed(flat(40))
        feed.as_of = days[-1]
        acct = PaperAccount.create(None, "t", cash=10_000, fee_per_share=0.01, slippage_bps=10)
        r = acct.place({"symbol": "TEST", "side": "buy", "qty": 10}, feed, days[-1])
        self.assertEqual(r["status"], "filled")
        self.assertAlmostEqual(r["fill"]["price"], 100.0 * 1.001)
        self.assertAlmostEqual(acct.cash, 10_000 - 10 * 100.1 - 0.10)
        r = acct.place({"symbol": "TEST", "side": "sell", "qty": 10}, feed, days[-1])
        self.assertAlmostEqual(r["fill"]["realized"], 10 * (99.9 - 100.1), places=4)
        self.assertEqual(acct.positions, {})
        self.assertEqual(acct.verify(), [])

    def test_stop_and_gap_through_stop(self):
        rows = flat(40) + [(99.0, 100.0, 94.0, 96.0), (90.0, 91.0, 88.0, 89.0)]
        feed, days = self.feed(rows)
        acct = PaperAccount.create(None, "t", cash=100_000, slippage_bps=0)
        for stop, day, want in ((95.0, days[40], 95.0), (92.0, days[41], 90.0)):
            feed.as_of = days[39]
            acct.place({"symbol": "TEST", "side": "buy", "qty": 10, "stop_price": stop}, feed, days[39])
            feed.as_of = day
            ev = acct.on_day(feed, day)
            self.assertEqual([(e["event"], e["price"]) for e in ev], [("stop", want)])  # at the stop, or at a gap open
        self.assertEqual(acct.positions, {})
        self.assertEqual(acct.verify(), [])

    def test_limit_and_next_open_orders(self):
        rows = flat(40) + [(101.0, 103.0, 100.5, 102.0), (102.0, 102.5, 97.0, 98.0)]
        feed, days = self.feed(rows)
        acct = PaperAccount.create(None, "t", cash=100_000, slippage_bps=10)
        feed.as_of = days[39]
        r = acct.place({"symbol": "TEST", "side": "buy", "qty": 5, "limit_price": 98.0}, feed, days[39])
        self.assertEqual(r["status"], "open")
        p = acct.place({"symbol": "TEST", "side": "buy", "qty": 5}, feed, days[39], immediate=False)
        self.assertEqual(p["status"], "pending")
        feed.as_of = days[40]
        ev = acct.on_day(feed, days[40])
        self.assertEqual([(e["event"], round(e["price"], 4)) for e in ev], [("fill", round(101.0 * 1.001, 4))])
        feed.as_of = days[41]
        ev = acct.on_day(feed, days[41])
        self.assertEqual([(e["event"], e["price"]) for e in ev], [("fill", 98.0)])   # the limit order, at its limit
        self.assertEqual(acct.qty("TEST"), 10)
        self.assertEqual(acct.verify(), [])
        self.assertFalse(acct.cancel("P999999"))

    def test_covered_call_expires_or_is_assigned(self):
        for last_close, event in ((99.0, "expired"), (110.0, "assigned")):
            rows = flat(40) + [(100.0, 101.0, 99.0, 100.0)] * 6 + [(last_close, last_close + 1, last_close - 1, last_close)]
            feed, days = self.feed(rows)
            exp = days[-1]
            acct = PaperAccount.create(None, "t", cash=100_000, slippage_bps=0, fee_per_contract=0.65)
            feed.as_of = days[39]
            acct.place({"symbol": "TEST", "side": "buy", "qty": 100}, feed, days[39])
            call = occ_symbol("TEST", exp, "call", 105)
            r = acct.place({"symbol": call, "side": "sell", "qty": 1, "asset_class": "option", "iv": 0.3}, feed, days[39])
            self.assertEqual((r["status"], r["fill"]["reason"]), ("filled", "option model"))
            premium = r["fill"]["price"]
            for d in days[40:]:
                feed.as_of = d
                ev = acct.on_day(feed, d)
            self.assertIn(event, [e["event"] for e in ev])
            self.assertNotIn(call, acct.positions)
            if event == "assigned":
                self.assertEqual(acct.qty("TEST"), 0)
                self.assertAlmostEqual(acct.cash, 100_000 - 100 * 100 + premium * 100 - 0.65 + 105 * 100, places=4)
            else:
                self.assertEqual(acct.qty("TEST"), 100)
            self.assertEqual(acct.verify(), [])

    def test_short_call_without_shares_is_bought_back(self):
        rows = flat(40) + [(99.0, 100.0, 90.0, 92.0)]
        feed, days = self.feed(rows)
        acct = PaperAccount.create(None, "t", cash=100_000, slippage_bps=0)
        feed.as_of = days[39]
        acct.place({"symbol": "TEST", "side": "buy", "qty": 100, "stop_price": 95.0}, feed, days[39])
        call = occ_symbol("TEST", "2027-01-15", "call", 110)
        acct.place({"symbol": call, "side": "sell", "qty": 1, "asset_class": "option", "iv": 0.3}, feed, days[39])
        feed.as_of = days[40]
        ev = acct.on_day(feed, days[40])
        self.assertEqual([e["event"] for e in ev], ["stop", "covered"])
        self.assertEqual(acct.positions, {})
        self.assertEqual(acct.verify(), [])

    def test_the_guard_rejects_and_nothing_fills(self):
        feed, days = self.feed(flat(40))
        feed.as_of = days[-1]
        acct = PaperAccount.create(None, "t", cash=100_000)
        guard = _guard(Policy(candle_check="off"))
        r = acct.place({"symbol": "TEST", "side": "buy", "qty": 1500}, feed, days[-1], guard, feed.bars("TEST"))
        self.assertEqual(r["status"], "rejected")
        self.assertEqual({v["rule"] for v in r["decision"]["violations"]},
                         {"max_order_notional", "max_position_notional", "max_gross_leverage", "require_stop"})
        call = occ_symbol("TEST", "2027-01-15", "call", 110)
        r = acct.place({"symbol": call, "side": "sell", "qty": 1, "asset_class": "option", "iv": 0.3}, feed, days[-1], guard)
        self.assertEqual([v["rule"] for v in r["decision"]["violations"]], ["naked_short_call"])
        self.assertEqual((acct.cash, acct.positions, acct.state["fills"]), (100_000, {}, []))

    def test_saved_and_loaded(self):
        feed, days = self.feed(flat(40))
        feed.as_of = days[-1]
        path = os.path.join(self.tmp, "acct", "a.json")
        acct = PaperAccount.create(path, "a", cash=5_000)
        acct.place({"symbol": "TEST", "side": "buy", "qty": 3}, feed, days[-1])
        acct.save()
        again = PaperAccount.load(path)
        self.assertEqual(again.state, acct.state)
        self.assertEqual(again.verify(), [])


class JournalTests(unittest.TestCase):
    def test_direction_and_covered_call_results(self):
        tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, tmp)
        rows = flat(40) + [(100.0, 103.0, 99.5, 102.0), (102.0, 104.0, 101.0, 103.0), (103.0, 104.0, 95.0, 96.0)]
        days = write_prices(tmp, "TEST", rows)
        feed = CsvFeed(tmp, as_of=days[39])
        j = Journal()
        j.add("th", "TEST", "direction", days[39], 100.0, direction=1, horizon=2)
        j.add("th", "TEST", "direction", days[39], 100.0, direction=1, horizon=2)    # the same day: one assessment
        j.add("th", "TEST", "direction", days[39], 100.0, direction=-1, horizon=3)
        j.add("cc", "TEST", "covered_call", days[39], 100.0, strike=101.0, expiration=days[41].isoformat(), p_keep=0.7,
              premium=1.2, contracts=1)
        self.assertEqual(len(j.items), 3)
        self.assertEqual(j.score(feed, days[39]), 0)
        feed.as_of = days[41]
        self.assertEqual(j.score(feed, days[41]), 2)      # the 2-bar claim and the covered call
        d2, d3, cc = j.items
        self.assertEqual((d2["status"], d2["hit"], d2["result_price"]), ("scored", True, 103.0))
        self.assertEqual(d3["status"], "open")
        self.assertEqual((cc["kept"], cc["result_price"]), (False, 103.0))
        feed.as_of = days[42]
        j.score(feed, days[42])
        self.assertEqual((d3["hit"], d3["result"]), (True, -0.04))
        rows = {(r["theory"], r["kind"]): r for r in j.scorecard(feed)}
        self.assertEqual((rows[("th", "direction")]["hits"], rows[("th", "direction")]["scored"]), (2, 2))
        self.assertEqual((rows[("cc", "covered_call")]["hit_rate"], rows[("cc", "covered_call")]["predicted_keep"]), (0.0, 0.7))
        j.add("st", "TEST", "trade", days[40], 102.0, direction=1)
        self.assertEqual(j.close_trade("st", "TEST", 96.9, days[42])["hit"], False)


class Runs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.cwd = os.getcwd()
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, self.cwd)

    def test_replay_of_the_demo_is_repeatable_and_checked(self):
        cfg = PaperConfig.from_json(DEMO_CONFIG)
        replay(cfg, "2026-12-01", "2026-12-23", log=lambda m: None)
        first = read(os.path.join("paper-demo", "report.md"))
        for t in cfg.theories:
            acct = PaperAccount.load(cfg.account_path(t["name"]))
            self.assertEqual(acct.verify(), [], t["name"])
            self.assertEqual(acct.state["equity"][-1]["date"], "2026-12-23")
        self.assertIn("| covered-calls | covered_call |", first)
        shutil.rmtree("paper-demo")
        replay(cfg, "2026-12-01", "2026-12-23", log=lambda m: None)
        self.assertEqual(read(os.path.join("paper-demo", "report.md")), first)
        out = run_cycle(cfg, CsvFeed(cfg.data["folder"], as_of="2026-12-23"), log=lambda m: None)
        self.assertTrue(all(v.get("skipped") == "already done" for v in out["theories"].values()))

    def test_no_look_ahead_in_a_replay(self):
        cfg = PaperConfig.from_json(DEMO_CONFIG)
        replay(cfg, "2026-12-01", "2026-12-10", log=lambda m: None)
        part = {t["name"]: PaperAccount.load(cfg.account_path(t["name"])).state["fills"] for t in cfg.theories}
        shutil.rmtree("paper-demo")
        replay(cfg, "2026-12-01", "2026-12-23", log=lambda m: None)
        for t in cfg.theories:
            full = [f for f in PaperAccount.load(cfg.account_path(t["name"])).state["fills"] if f["date"] <= "2026-12-10"]
            self.assertEqual(full, part[t["name"]], t["name"])   # later prices do not change earlier fills

    def test_the_loop_runs_once_each_trading_day_after_the_close(self):
        cfg = PaperConfig.from_json(DEMO_CONFIG)
        times = iter([datetime(2026, 12, 26, 17, 0), datetime(2026, 12, 23, 15, 0), datetime(2026, 12, 23, 16, 20),
                      datetime(2026, 12, 23, 16, 21)])
        logs = []
        n = run_forever(cfg, log=logs.append, sleep=lambda s: None, now=lambda: next(times), max_cycles=1)
        self.assertEqual(n, 1)                   # not on Saturday, not before 16:15, one time on the trading day
        self.assertTrue(os.path.exists(os.path.join("paper-demo", "report.md")))

    def test_config_errors(self):
        with self.assertRaises(ValueError):
            PaperConfig({"theories": []})
        with self.assertRaises(ValueError):
            PaperConfig({"watchlist": ["A"], "theories": [{"name": "x", "type": "magic"}]})
        with self.assertRaises(ValueError):
            PaperConfig({"watchlist": ["A"], "theories": [{"name": "x", "type": "candles"}, {"name": "x", "type": "strategy"}]})


class Commands(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp)
        self.cwd = os.getcwd()
        os.chdir(self.tmp)
        self.addCleanup(os.chdir, self.cwd)

    def test_manual_orders(self):
        c = DEMO_CONFIG
        code, out, _ = run_cli("paper", "order", "--config", c, "--symbol", "DEMO", "--side", "buy", "--qty", "100",
                               "--stop", "95")
        self.assertEqual(code, 0)
        self.assertIn("FILLED  buy 100 DEMO at 100.56", out)
        code, out, _ = run_cli("paper", "order", "--config", c, "--symbol", "DEMO", "--side", "buy", "--qty", "300")
        self.assertEqual(code, 2)
        self.assertIn("violation require_stop", out)
        code, out, _ = run_cli("paper", "sell-call", "--config", c, "--symbol", "DEMO")
        self.assertEqual(code, 0)
        self.assertIn("FILLED  sell 1 DEMO261231C00103000", out)
        code, out, _ = run_cli("paper", "order", "--config", c, "--symbol", "DEMO", "--side", "sell", "--qty", "10",
                               "--limit", "105")
        self.assertIn("OPEN", out)
        oid = out.split()[0]
        self.assertEqual(run_cli("paper", "cancel", "--config", c, "--id", oid)[0], 0)
        code, out, _ = run_cli("paper", "status", "--config", c, "--account", "manual")
        self.assertEqual(code, 0)
        self.assertIn("check: OK", out)
        code, out, _ = run_cli("paper", "close", "--config", c, "--symbol", "DEMO261231C00103000")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(read(os.path.join("paper-demo", "accounts", "manual.json")))["positions"]["DEMO"]["qty"],
                         100)

    def test_errors(self):
        code, _, err = run_cli("paper", "status", "--config", "no_such.json")
        self.assertEqual(code, 1)
        self.assertIn("error:", err)
        with open("yahoo.json", "w", encoding="utf-8") as fh:
            json.dump({"watchlist": ["MSFT"], "data": {"source": "yahoo"},
                       "theories": [{"name": "c", "type": "candles"}]}, fh)
        code, _, err = run_cli("paper", "run", "--config", "yahoo.json", "--replay", "2026-12-01", "2026-12-23")
        self.assertEqual(code, 1)
        self.assertIn("prices in files", err)


if __name__ == "__main__":
    unittest.main()
