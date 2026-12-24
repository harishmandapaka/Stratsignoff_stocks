"""Strategy sign-off: many stress scenarios, a market-condition checklist, one decision.

1. Random phase: N seeded scenarios with the default market mix.
2. Targeted phase: read the untested conditions, shift the market mix toward
   the missing regimes and events, and run more scenarios. Repeat until the
   target is met or the round budget is used.
3. Decision: PASS only if every hard risk rule held, the P&L reconciles, no
   look-ahead bias is found, and the percent of market conditions tested meets
   the target (excluded conditions are not counted).
"""
from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Callable, Dict, List, Optional, Sequence

from .checklist import Checklist, default_checklist
from .engine import Engine, EngineConfig, RunResult
from .lookahead import LookaheadResult, check_lookahead
from .policy import Policy
from .reconcile import Reconciler
from .rules import Rule
from .scenarios import DEFAULT_EVENT_RATES, EVENTS, REGIMES, ScenarioGenerator
from .strategy import Strategy


@dataclass
class RunRecord:
    seed: int
    phase: str                          # "random" | "targeted"
    mix: Dict                           # market mix: regime_weights and event_rates
    total_return: float
    max_drawdown: float
    trades: int                         # number of fills
    breaches: Dict[str, List]           # rule name -> [Breach]
    breaks: List                        # reconciliation breaks
    result: Optional[RunResult] = None  # kept only for the run shown in the report
    candle_orders: int = 0              # risk-increasing orders with a candle check
    candle_conflicts: int = 0           # of these, orders against the candles (verdict CONFLICT)

    @property
    def n_breaches(self) -> int:
        return sum(len(v) for v in self.breaches.values())


@dataclass
class SignoffResult:
    strategy: str
    verdict: str
    reasons: List[str]
    runs: List[RunRecord]
    checklist: Checklist
    target: float
    tested_history: List[float]
    lookahead: LookaheadResult
    rules: List[Rule]
    exclusions: List[str]
    n_bars: int
    policy_fingerprint: str = ""
    featured: Optional[RunRecord] = None
    source: str = "synthetic stress scenarios"   # where the scenarios come from
    replay_args: str = ""                         # extra options for ``stratsignoff replay`` (history scenarios)

    @property
    def passed(self) -> bool:
        return self.verdict == "PASS"

    def percent_tested(self) -> float:
        rows = [r for r in self.checklist.items() if f"{r[0]}:{r[1]}" not in self.exclusions]
        return 100.0 * sum(1 for *_, n in rows if n > 0) / len(rows) if rows else 100.0

    def untested(self) -> List[str]:
        return [f"{g}:{b}" for g, b in self.checklist.untested() if f"{g}:{b}" not in self.exclusions]

    @property
    def candle_rule(self) -> Optional[Rule]:
        return next((r for r in self.rules if getattr(r, "needs_candles", False)), None)

    def candle_summary(self) -> Optional[Dict]:
        """The candle check of all runs: orders, orders against the candles, and the runs with such an order."""
        rule = self.candle_rule
        if rule is None:
            return None
        return {"rule": rule.name, "soft": rule.soft, "min_score": getattr(rule, "min_score", None),
                "orders": sum(r.candle_orders for r in self.runs),
                "conflicts": sum(r.candle_conflicts for r in self.runs),
                "runs_with_conflict": sum(1 for r in self.runs if r.candle_conflicts)}


def config_for_rules(rules: Sequence[Rule], config: Optional[EngineConfig] = None) -> EngineConfig:
    """The engine configuration for these rules: a candle rule makes the engine record the candle check."""
    cfg = config or EngineConfig()
    rule = next((r for r in rules if getattr(r, "needs_candles", False)), None)
    if rule is not None and not cfg.candle_check:
        cfg = replace(cfg, candle_check=True, candle_min_score=rule.min_score, candle_recent=rule.recent)
    return cfg


def _targeted_mix(untested: Sequence[str]) -> Dict:
    """Turn untested conditions into a market mix that aims at them."""
    regimes, events = set(), set()
    for name in untested:
        _, bucket = name.split(":", 1)
        for part in bucket.split(" x "):
            if part in REGIMES:
                regimes.add(part)
            if part in EVENTS:
                events.add(part)
            if part == "gap_through_stop":
                events.update(("gap_down", "gap_up"))
            if part == "stop_filled_at_level":
                regimes.update(("crash", "high_vol"))
    mix: Dict = {}
    if regimes:
        mix["regime_weights"] = {r: (1.0 if r in regimes else 0.05) for r in REGIMES}
    if events:
        mix["event_rates"] = {e: (0.03 if e in events else DEFAULT_EVENT_RATES[e]) for e in EVENTS}
    return mix


def signoff(
    strategy_factory: Callable[[], Strategy],
    scenarios: int = 20,
    n_bars: int = 500,
    rules: Optional[Sequence[Rule]] = None,
    policy: Optional[Policy] = None,
    checklist_factory: Optional[Callable[[], Checklist]] = None,
    target: float = 90.0,
    targeted_rounds: int = 3,
    scenarios_per_round: int = 5,
    first_seed: int = 0,
    config: Optional[EngineConfig] = None,
    exclude: Sequence[str] = (),
    generator: Optional[ScenarioGenerator] = None,
) -> SignoffResult:
    gen = generator or ScenarioGenerator()
    if checklist_factory is None:
        sides = tuple(getattr(strategy_factory(), "sides", ("long", "short")))
        checklist_factory = lambda: default_checklist(sides)  # noqa: E731
    if rules is None:
        rules = (policy or Policy()).as_rules()
    rules = list(rules)
    cfg = config_for_rules(rules, config)
    recon = Reconciler()
    merged = checklist_factory()
    runs: List[RunRecord] = []
    history: List[float] = []
    exclusions = list(exclude)

    def one(seed: int, phase: str, mix: Dict) -> RunRecord:
        data = gen.generate(seed, n_bars, **mix)
        res = Engine(strategy_factory(), data, cfg).run()
        merged.merge(checklist_factory().record_run(res.snapshots))
        breaches = {r.name: r.check(res.snapshots) for r in rules}
        eq = res.equity
        verdicts = [s.get("candle_verdict", "") for s in res.snapshots]
        return RunRecord(seed, phase, mix, float(eq.iloc[-1] / cfg.cash - 1),
                         float(max(s["drawdown"] for s in res.snapshots)), len(res.fills), breaches,
                         recon.check(res), res, candle_orders=sum(1 for v in verdicts if v),
                         candle_conflicts=sum(1 for v in verdicts if v == "CONFLICT"))

    def pct() -> float:
        rows = [r for r in merged.items() if f"{r[0]}:{r[1]}" not in exclusions]
        return 100.0 * sum(1 for *_, n in rows if n > 0) / len(rows) if rows else 100.0

    for i in range(scenarios):
        runs.append(one(first_seed + i, "random", {}))
    history.append(pct())

    next_seed = first_seed + 10_000
    for _ in range(targeted_rounds):
        untested = [f"{g}:{b}" for g, b in merged.untested() if f"{g}:{b}" not in exclusions]
        if pct() >= target or not untested:
            break
        mix = _targeted_mix(untested)
        if not mix:
            break
        for _ in range(scenarios_per_round):
            runs.append(one(next_seed, "targeted", mix))
            next_seed += 1
        history.append(pct())

    probe = gen.generate(first_seed, n_bars)
    lookahead = check_lookahead(strategy_factory(), probe)

    reasons = []
    hard_breached = sorted({k for r in runs for k, v in r.breaches.items() if v and
                            not next(x for x in rules if x.name == k).soft})
    for k in hard_breached:
        n = sum(1 for r in runs if r.breaches.get(k))
        reasons.append(f"rule {k} breached in {n} of {len(runs)} runs")
    n_break = sum(1 for r in runs if r.breaks)
    if n_break:
        reasons.append(f"reconciliation: P&L breaks in {n_break} runs")
    if not lookahead.ok:
        reasons.append(lookahead.summary())
    if pct() < target:
        reasons.append(f"only {pct():.1f}% of market conditions tested (target {target:.0f}%)")

    featured = next((r for r in runs if r.n_breaches or r.breaks), runs[0])
    for r in runs:  # free memory; keep the featured run for the chart
        if r is not featured:
            r.result = None

    return SignoffResult(
        strategy=getattr(strategy_factory(), "name", "strategy"),
        verdict="PASS" if not reasons else "FAIL",
        reasons=reasons, runs=runs, checklist=merged, target=target,
        tested_history=history, lookahead=lookahead, rules=rules, exclusions=exclusions,
        n_bars=n_bars, policy_fingerprint=policy.fingerprint() if policy else "", featured=featured,
        source=gen.describe() if hasattr(gen, "describe") else type(gen).__name__,
        replay_args=gen.replay_args() if hasattr(gen, "replay_args") else "")
