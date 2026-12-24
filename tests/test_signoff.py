import os
import tempfile
import unittest
import xml.etree.ElementTree as ET

from stratsignoff.examples import AllInBreakout, LeakyMomentum, SmaCrossWithStop
from stratsignoff.policy import Policy
from stratsignoff.report import write_all
from stratsignoff.rules import Prohibit
from stratsignoff.signoff import signoff

POL = Policy(max_drawdown_pct=0.25, max_gross_leverage=1.0)


class SignoffTests(unittest.TestCase):
    def test_good_strategy_passes_with_targeted_rounds(self):
        sr = signoff(SmaCrossWithStop, scenarios=12, n_bars=400, policy=POL, target=100)
        self.assertEqual(sr.verdict, "PASS", sr.reasons)
        self.assertGreaterEqual(sr.tested_history[-1], sr.tested_history[0])

    def test_leaky_strategy_fails_on_lookahead(self):
        sr = signoff(LeakyMomentum, scenarios=4, n_bars=300, policy=POL, target=0)
        self.assertEqual(sr.verdict, "FAIL")
        self.assertTrue(any("look-ahead bias" in r for r in sr.reasons))

    def test_reckless_strategy_breaches_rules(self):
        sr = signoff(AllInBreakout, scenarios=4, n_bars=300, policy=POL, target=0)
        self.assertEqual(sr.verdict, "FAIL")
        joined = " ".join(sr.reasons)
        self.assertIn("max_leverage", joined)
        self.assertIn("stop_within", joined)

    def test_soft_limit_is_reported_but_does_not_fail(self):
        soft = Prohibit("soft_alert", soft=True, when=lambda s: True)
        sr = signoff(SmaCrossWithStop, scenarios=2, n_bars=300, rules=[soft], target=0)
        self.assertEqual(sr.verdict, "PASS", sr.reasons)
        self.assertTrue(sr.runs[0].breaches["soft_alert"])

    def test_exclusions(self):
        sr = signoff(AllInBreakout, scenarios=3, n_bars=300, rules=[], target=100, targeted_rounds=0,
                     exclude=["stop_behaviour:stop_filled_at_level", "stop_behaviour:gap_through_stop"])
        self.assertFalse(any(u.startswith("stop_behaviour") for u in sr.untested()))

    def test_reports_written(self):
        sr = signoff(AllInBreakout, scenarios=3, n_bars=250, policy=POL, target=0)
        with tempfile.TemporaryDirectory() as d:
            paths = write_all(sr, d)
            for p in paths.values():
                self.assertTrue(os.path.getsize(p) > 200)
            suite = ET.parse(paths["junit"]).getroot().find("testsuite")
            self.assertGreater(int(suite.get("failures")), 0)
            with open(paths["html"], encoding="utf-8") as f:
                self.assertIn("<svg", f.read())


if __name__ == "__main__":
    unittest.main()
