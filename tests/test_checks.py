import unittest

from stratsignoff.checklist import Checklist, Combination, Dimension, default_checklist
from stratsignoff.engine import Engine, EngineConfig
from stratsignoff.examples import AllInBreakout, LeakyMomentum, SmaCrossWithStop
from stratsignoff.lookahead import check_lookahead
from stratsignoff.reconcile import Reconciler
from stratsignoff.rules import Limit, Prohibit, TimeLimit, max_drawdown, stop_within
from stratsignoff.scenarios import ScenarioGenerator


def snap(t, **kw):
    base = {"t": t, "qty": 0.0, "stop": None, "drawdown": 0.0, "leverage": 0.0, "halted": False, "fills_this_bar": 0}
    base.update(kw)
    return base


class RuleTests(unittest.TestCase):
    def test_limit_and_prohibit(self):
        snaps = [snap(0), snap(1, drawdown=0.3), snap(2)]
        self.assertEqual([b.t for b in max_drawdown(0.25).check(snaps)], [1])
        self.assertEqual([b.t for b in Prohibit("p", when=lambda s: s["t"] == 2).check(snaps)], [2])
        self.assertEqual(Limit("l", ok=lambda s: True).check(snaps), [])

    def test_time_limit_window(self):
        r = TimeLimit("w", start=lambda s: s["t"] == 1, done=lambda s: s["qty"] > 0, bars=2)
        self.assertEqual(r.check([snap(0), snap(1), snap(2), snap(3, qty=1)]), [])
        self.assertEqual([b.t for b in r.check([snap(0), snap(1), snap(2), snap(3), snap(4)])], [1])

    def test_time_limit_open_at_end_is_not_a_breach(self):
        r = TimeLimit("w", start=lambda s: s["t"] == 2, done=lambda s: False, bars=5)
        self.assertEqual(r.check([snap(0), snap(1), snap(2), snap(3)]), [])

    def test_stop_within_detects_missing_stop(self):
        snaps = [snap(0), snap(1, qty=10), snap(2, qty=10), snap(3, qty=10)]
        self.assertEqual([b.t for b in stop_within(1).check(snaps)], [1])
        snaps[2]["stop"] = 95.0
        self.assertEqual(stop_within(1).check(snaps), [])

    def test_hard_by_default_soft_on_request(self):
        self.assertFalse(Limit("l").soft)
        self.assertTrue(Prohibit("p", soft=True).soft)


class ChecklistTests(unittest.TestCase):
    def test_buckets_combinations_and_untested(self):
        a = Dimension("a", lambda s: s["x"], {"lo": lambda v: v < 0, "hi": lambda v: v >= 0})
        b = Dimension("b", lambda s: s["y"], {"y0": lambda v: v == 0, "y1": lambda v: v == 1})
        cl = Checklist("c", [a, b], [Combination("axb", (a, b))])
        cl.record_run([{"x": -1, "y": 0}, {"x": 1, "y": 1}])
        self.assertEqual(len(cl.untested()), 2)  # lo x y1, hi x y0
        self.assertAlmostEqual(cl.percent_tested(), 100 * 6 / 8)

    def test_merge(self):
        c1, c2 = default_checklist(), default_checklist()
        c1.record(dict(regime="bull", qty=1, event="", stop_triggered=False, gap_through_stop=False))
        c2.record(dict(regime="bear", qty=0, event="", stop_triggered=False, gap_through_stop=False))
        c1.merge(c2)
        hits = dict(((g, b), n) for g, b, n in c1.items())
        self.assertEqual(hits[("regime", "bull")], 1)
        self.assertEqual(hits[("regime", "bear")], 1)

    def test_long_only_skips_short_conditions(self):
        names = [b for g, b, _ in default_checklist(("long",)).items()]
        self.assertFalse(any("short" in n for n in names))


class EngineAndReconciliationTests(unittest.TestCase):
    def setUp(self):
        self.data = ScenarioGenerator().generate(11, 400, event_rates={"gap_down": 0.02, "halt": 0.01})

    def test_clean_engine_reconciles(self):
        res = Engine(SmaCrossWithStop(), self.data).run()
        self.assertGreater(len(res.fills), 0)
        self.assertEqual(Reconciler().check(res), [])

    def test_reconciliation_catches_planted_error(self):
        res = Engine(SmaCrossWithStop(), self.data, EngineConfig(planted_error="drop_fees")).run()
        breaks = Reconciler().check(res)
        self.assertTrue(breaks)
        self.assertEqual(breaks[0].t, res.fills[0].t)

    def test_unknown_planted_error_is_rejected(self):
        with self.assertRaises(ValueError):
            Engine(SmaCrossWithStop(), self.data, EngineConfig(planted_error="nope"))

    def test_no_fills_during_halts(self):
        res = Engine(AllInBreakout(), self.data).run()
        halted = {s["t"] for s in res.snapshots if s["halted"]}
        self.assertFalse(any(f.t in halted for f in res.fills))

    def test_stop_fills_at_open_when_gapped_through(self):
        gen = ScenarioGenerator()
        for seed in range(40):
            res = Engine(SmaCrossWithStop(), gen.generate(seed, 500, event_rates={"gap_down": 0.05})).run()
            for s in res.snapshots:
                if s["gap_through_stop"]:
                    f = [f for f in res.fills if f.t == s["t"] and f.reason == "stop"][0]
                    self.assertAlmostEqual(f.price, float(res.data["open"].iloc[s["t"]]))
                    return
        self.skipTest("no gap-through-stop seen in 40 seeds")


class LookaheadTests(unittest.TestCase):
    def test_clean_strategy_passes(self):
        data = ScenarioGenerator().generate(0, 300)
        self.assertTrue(check_lookahead(SmaCrossWithStop(), data).ok)

    def test_leaky_strategy_caught(self):
        data = ScenarioGenerator().generate(0, 300)
        r = check_lookahead(LeakyMomentum(), data)
        self.assertFalse(r.ok)
        self.assertEqual(r.leaky_columns, ["fast"])


if __name__ == "__main__":
    unittest.main()
