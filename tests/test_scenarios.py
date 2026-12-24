import unittest

import pandas as pd

from stratsignoff.scenarios import REGIMES, ScenarioGenerator, block_bootstrap, validate_ohlcv


class ScenarioTests(unittest.TestCase):
    def setUp(self):
        self.gen = ScenarioGenerator()

    def test_same_seed_same_market(self):
        self.assertTrue(self.gen.generate(42, 400).equals(self.gen.generate(42, 400)))

    def test_different_seed_different_market(self):
        self.assertFalse(self.gen.generate(1, 400).equals(self.gen.generate(2, 400)))

    def test_ohlc_constraints_hold(self):
        for seed in range(20):
            validate_ohlcv(self.gen.generate(seed, 300, event_rates={"halt": 0.02, "flash_crash": 0.02}))

    def test_market_mix_steers_regimes_and_events(self):
        df = self.gen.generate(5, 600, regime_weights={"crash": 1.0}, event_rates={"halt": 0.05})
        self.assertEqual(set(df["regime"]), {"crash"})
        self.assertGreater((df["event"] == "halt").sum(), 0)

    def test_halt_bars_are_flat_and_flagged(self):
        df = self.gen.generate(9, 800, event_rates={"halt": 0.03})
        h = df[df["halted"]]
        self.assertGreater(len(h), 0)
        self.assertTrue((h["open"] == h["close"]).all())
        self.assertTrue((h["volume"] == 0).all())

    def test_all_regimes_known(self):
        self.assertTrue(set(self.gen.generate(3, 1000)["regime"]) <= set(REGIMES))

    def test_block_bootstrap(self):
        base = self.gen.generate(0, 300)
        a, b = block_bootstrap(base, seed=1), block_bootstrap(base, seed=1)
        self.assertTrue(a.equals(b))
        self.assertEqual(len(a), len(base))
        self.assertIsInstance(a, pd.DataFrame)


if __name__ == "__main__":
    unittest.main()
