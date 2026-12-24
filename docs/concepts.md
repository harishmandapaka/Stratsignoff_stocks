# Concepts

stratsignoff reviews a trading strategy the way a model risk team reviews a trading model before it goes live: test it in many market conditions, check every risk limit, reconcile the P&L independently, look for look-ahead bias, and record one go-live decision.

| Concept | What it means for a trader | Module |
|---|---|---|
| Strategy under test | Your strategy, plus the backtest engine that runs it | `strategy.py`, `engine.py` |
| Bar | One step of the backtest clock, for example one day | `engine.py` |
| Stress scenarios | Seeded synthetic markets: bull, bear, sideways, high-volatility, crash and rally regimes, with gaps, trading halts and flash crashes. Any scenario can be rebuilt from its seed | `scenarios.py` |
| Market mix | The regime weights and event rates of a scenario, for example `regime_weights={"crash": 1}` for a crash-only market | `scenarios.py` |
| Risk rules | Limits checked on every bar: `Limit` (must always hold), `Prohibit` (must never happen) and `TimeLimit` (an action must follow within N bars) | `rules.py` |
| Hard and soft limits | A breach of a hard limit fails the sign-off. A breach of a soft limit is only reported | `rules.py` |
| Market-condition checklist | Which conditions the runs went through: regime × position, event × position and stop-loss fills | `checklist.py` |
| Exclusions | Conditions you leave out of the target on purpose, with a written reason. Short-side conditions are left out automatically for a long-only strategy | `checklist.py`, `signoff.py` |
| Targeted rounds | Extra scenarios aimed at the untested conditions, until the target is met or the round budget is used | `signoff.py` |
| P&L reconciliation | A shadow ledger rebuilt from the fills alone. Any bar where it disagrees with the engine is a break | `reconcile.py` |
| Look-ahead bias test | Indicators recomputed on truncated history must not change | `lookahead.py` |
| Control test | A known accounting error (`EngineConfig(planted_error="drop_fees")`) shows that the reconciliation catches it | `engine.py`, tests |
| Sign-off | One PASS/FAIL decision with HTML, JUnit XML and JSON reports, ready for a CI gate | `signoff.py`, `report.py` |
| Pre-trade guard | The same risk policy checked on each paper or live order, also for AI agents over MCP | `guard.py`, `mcp_server.py` |
| Covered-call planner | Chooses the call to sell for 7, 14 or 21 days from the trend, support and resistance levels, volatility, events and option quotes, with the reasons and the risks. The best call becomes an order for the pre-trade guard, which rejects it if you do not own the shares | `covered_call.py` |
| Candlestick pattern book | A knowledge graph of 108 candlestick and price-action patterns: rules, signal, prior trend, features, an example and typed links between patterns (opposite, same shape, variant of, contains, confirms, builds on, similar to). The reference page is `docs/candlestick-patterns.md` | `candle_book.py`, `data/candle_patterns.json` |
| Pattern scan | Finds every pattern of the book in daily prices without look-ahead, keeps the most specific match on each bar, flags confirmation and the support or resistance level that each signal touches. A reversal at a strong level also moves the covered-call target delta | `candles.py` |
| Pattern statistics | How often each pattern came before a move in its direction on your prices, against the base rate of all bars (hit rate, edge, z value) | `candles.py` |
| Candle check | One check of a decision with the pattern book: the signals of the last 3 bars get weights (confirmation, strong level), signals that share a candle count once, and the score gives a bias and a verdict (AGREE, CONFLICT, NEUTRAL) for buy, sell, sell-call, buy-call, buy-put and sell-put. The same check runs in the pre-trade guard (`candle_check` off, warn or enforce), the MCP server, backtests (`ctx.candles`, the `candle_conflict` rule) and the covered-call planner | `candle_check.py` |
| Sign-off on stock history | Block bootstrap of the daily history of one stock, with regime and event labels relative to the volatility of the stock. A market mix selects the blocks and adds gaps, halts and flash crashes, so the targeted rounds also work (`run --prices`) | `scenarios.py` (`HistoryScenarios`, `label_history`) |
| Market calendar | The full-day NYSE holidays: model expirations move to the trading day before a Friday holiday, and the volatility-jump test compares the variance for each trading day | `market_calendar.py` |
| Paper trading | Virtual accounts without money: the theories (candle check, covered calls, a strategy) put orders each trading day through the pre-trade guard, and a journal scores each assessment forward in time (hit rate against the base rate; predicted against actual chance to keep the shares) | `paper.py` |
| Stock tests | Acceptance tests of every command, option and function on the prices and option quotes of real stocks, with result checks (for example: expirations are trading days, a candle check on cut prices equals the check with `--as-of`, a replay gives the failures of the sign-off) | A separate private repository, cloned into `stock_tests/` |

## The bar timing model (no hidden look-ahead in the engine)

1. When bar *t* opens, orders submitted at *t-1* fill at the open, with adverse slippage and fees.
2. A protective stop is checked against bar *t*'s high and low. If the bar **opened beyond** the stop, the fill is at the open, not the stop price. Gap-through-stop is a checklist condition for exactly this reason.
3. `on_bar` runs on the closed bar *t*. Any orders it places go to *t+1*.
4. During a halt nothing fills. Orders wait for the reopening bar, which usually opens with a gap.

## What a PASS means, and what it does not

A PASS means that, across the scenarios generated:

- no hard risk limit was breached on any bar;
- the P&L reconciled with the shadow ledger;
- no look-ahead bias was found;
- the target for market conditions tested was met.

It does **not** mean the strategy will be profitable, and it does not mean real markets will behave like the generator. A PASS is evidence of robustness, not a forecast.
