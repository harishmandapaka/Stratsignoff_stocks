import json
import os
import subprocess
import sys
import tempfile
import unittest

from stratsignoff.guard import GuardedBroker, PreTradeGuard
from stratsignoff.policy import Policy

POL = Policy(allowed_symbols=["AAPL", "MSFT"], max_order_notional=20_000, max_position_notional=30_000,
             max_gross_leverage=1.0, max_daily_loss_pct=0.03, max_price_age_seconds=60)
PF = {"equity": 100_000, "day_pnl": 0, "orders_today": 0, "positions": {}}


def order(**kw):
    o = {"symbol": "AAPL", "side": "buy", "qty": 50, "price": 200.0, "stop_price": 190.0}
    o.update(kw)
    return o


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.g = PreTradeGuard(POL, clock=lambda: 1_000_000.0)

    def rules(self, o, pf=PF):
        return {v["rule"] for v in self.g.check(o, pf).violations}

    def test_good_order_allowed(self):
        d = self.g.check(order(), PF)
        self.assertTrue(d.allowed)
        self.assertEqual(d.decision, "ALLOW")

    def test_deterministic(self):
        self.assertEqual(self.g.check(order(qty=500), PF).to_dict(), self.g.check(order(qty=500), PF).to_dict())

    def test_fail_closed_on_garbage(self):
        for bad in (order(qty=float("nan")), order(qty=-1), order(price="abc"), order(side="hold"), order(symbol="")):
            self.assertFalse(self.g.check(bad, PF).allowed)
        self.assertFalse(self.g.check(order(), {"equity": 0}).allowed)

    def test_size_limits(self):
        self.assertIn("max_order_notional", self.rules(order(qty=150)))
        pf = {**PF, "positions": {"AAPL": {"qty": 100, "price": 200}}}
        self.assertIn("max_position_notional", self.rules(order(qty=60), pf))

    def test_leverage_counts_other_positions(self):
        pf = {**PF, "positions": {"MSFT": {"qty": 200, "price": 450}}}  # 90k gross already
        self.assertIn("max_gross_leverage", self.rules(order(qty=60), pf))

    def test_stop_rules(self):
        self.assertIn("require_stop", self.rules(order(stop_price=None)))
        self.assertIn("require_stop", self.rules(order(stop_price=210)))
        self.assertIn("max_stop_distance", self.rules(order(stop_price=150)))

    def test_symbol_and_rate(self):
        self.assertIn("symbol_not_allowed", self.rules(order(symbol="GME")))
        self.assertIn("order_rate", self.rules(order(), {**PF, "orders_today": 50}))

    def test_daily_loss_halts_but_allows_exits(self):
        pf = {**PF, "day_pnl": -5_000, "positions": {"AAPL": {"qty": 50, "price": 200}}}
        self.assertEqual(self.g.check(order(), pf).decision, "HALT")
        exit_order = order(side="sell", qty=50, stop_price=None)
        self.assertTrue(self.g.check(exit_order, pf).allowed)

    def test_kill_switch(self):
        g = PreTradeGuard(Policy(kill_switch=True))
        self.assertEqual(g.check(order(), PF).decision, "HALT")

    def test_stale_price(self):
        self.assertIn("stale_price", self.rules(order(price_time=1_000_000.0 - 120)))
        self.assertNotIn("stale_price", self.rules(order(price_time=1_000_000.0 - 5)))

    def test_naked_short_call(self):
        o = {"symbol": "AAPL 270115C200", "underlying": "AAPL", "side": "sell", "qty": 2, "price": 5.0,
             "asset_class": "option", "option_type": "call"}
        self.assertIn("naked_short_call", self.rules(o))
        covered = {**PF, "positions": {"AAPL": {"qty": 200, "price": 200}}}
        self.assertNotIn("naked_short_call", self.rules(o, {**covered, "equity": 1_000_000}))

    def test_unknown_policy_field_rejected(self):
        with self.assertRaises(ValueError):
            Policy.from_dict({"max_leverage": 2})

    def test_guarded_broker_blocks_and_audits(self):
        sent = []
        with tempfile.TemporaryDirectory() as d:
            log = os.path.join(d, "audit.jsonl")
            b = GuardedBroker(self.g, submit=lambda o: sent.append(o) or "ok", portfolio=lambda: PF, audit_path=log)
            self.assertEqual(b.submit(order())["broker_result"], "ok")
            self.assertIsNone(b.submit(order(qty=1000))["broker_result"])
            self.assertEqual(len(sent), 1)
            with open(log) as f:
                self.assertEqual(len(f.readlines()), 2)


class McpTests(unittest.TestCase):
    def test_stdio_roundtrip(self):
        src = os.path.join(os.path.dirname(__file__), "..", "src")
        env = {**os.environ, "PYTHONPATH": os.path.abspath(src)}
        msgs = [
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t", "version": "0"}}},
            {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
            {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "check_order", "arguments": {"order": order(qty=1000), "portfolio": PF}}},
            {"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "get_policy", "arguments": {}}},
            {"jsonrpc": "2.0", "id": 5, "method": "nope"},
        ]
        p = subprocess.run([sys.executable, "-m", "stratsignoff", "mcp"], input="\n".join(json.dumps(m) for m in msgs) + "\n",
                           capture_output=True, text=True, env=env, timeout=60)
        out = [json.loads(line) for line in p.stdout.splitlines() if line.strip()]
        self.assertEqual([o["id"] for o in out], [1, 2, 3, 4, 5])  # notification not answered
        self.assertEqual(out[0]["result"]["protocolVersion"], "2025-06-18")
        self.assertEqual({t["name"] for t in out[1]["result"]["tools"]},
                         {"check_order", "get_policy", "candle_check", "candle_patterns", "pattern_info", "list_patterns",
                          "covered_call_check", "spy_guide"})
        self.assertFalse(out[2]["result"]["structuredContent"]["allowed"])
        self.assertIn("fingerprint", out[3]["result"]["structuredContent"])
        self.assertEqual(out[4]["error"]["code"], -32601)


if __name__ == "__main__":
    unittest.main()
