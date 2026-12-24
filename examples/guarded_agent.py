"""Hard enforcement: give your agent a GuardedBroker instead of the real broker.

Run:  python examples/guarded_agent.py
"""
import os

from stratsignoff import GuardedBroker, Policy, PreTradeGuard

HERE = os.path.dirname(os.path.abspath(__file__))

portfolio = {"equity": 100_000, "day_pnl": 0, "orders_today": 0, "positions": {}}


def real_broker_submit(order):  # replace with your broker SDK call (paper account first!)
    print("  -> sent to broker:", order)
    return {"status": "accepted"}


broker = GuardedBroker(PreTradeGuard(Policy.from_json(os.path.join(HERE, "policy.json"))),
                       submit=real_broker_submit, portfolio=lambda: portfolio, audit_path="audit.jsonl")

# Imagine these came from an LLM agent
proposals = [
    {"symbol": "AAPL", "side": "buy", "qty": 50, "price": 200.0, "stop_price": 190.0},
    {"symbol": "AAPL", "side": "buy", "qty": 500, "price": 200.0},          # too big, no stop
    {"symbol": "TSLA", "side": "buy", "qty": 10, "price": 400.0, "stop_price": 380.0},  # not allowed
]
for p in proposals:
    r = broker.submit(p)
    print(r["decision"], [v["rule"] for v in r["violations"]])
