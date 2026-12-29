"""stratsignoff: a go-live sign-off for trading strategies and AI trading agents.

It runs a strategy on many stress scenarios, checks risk rules on every bar,
tracks which market conditions were tested, reconciles the P&L independently,
tests for look-ahead bias, and gives one PASS/FAIL decision. The same risk
policy also runs as a pre-trade guard for paper or live trading. A covered-call
planner chooses the call to sell for 7, 14 or 21 days from the trend, support
and resistance levels, volatility, events and the option quotes. A pattern book
(a knowledge graph of more than 100 candlestick and price-action patterns) drives
a pattern scanner and a statistics test of each pattern on your own prices. The
candle check uses the pattern book in each decision: the pre-trade guard, the MCP
server, backtests and strategies (``ctx.candles``) and the covered-call planner. Paper trading
(``stratsignoff paper``) runs your theories each trading day in virtual accounts without money,
and a scorecard shows if their assessments were correct. The call check (``stratsignoff call-check``) gives the
chance to keep the shares of a covered call that you sold, and says hold or close. The SPY guide
(``stratsignoff spy-guide``) says when to buy and when to sell SPY or SPYX, with the evidence of their history.
"""
from .scenarios import (ScenarioGenerator, REGIMES, EVENTS, block_bootstrap, load_ohlcv_csv, HistoryScenarios,
                        label_history)
from .strategy import Strategy, Context
from .engine import Engine, EngineConfig, RunResult
from .rules import Rule, Limit, Prohibit, TimeLimit, Breach, max_drawdown, max_leverage, stop_within, no_fill_during_halt
from .checklist import Dimension, Combination, Checklist, default_checklist
from .reconcile import Reconciler, Break
from .lookahead import check_lookahead, LookaheadResult
from .policy import Policy
from .guard import PreTradeGuard, GuardedBroker, Decision
from .signoff import signoff, SignoffResult, RunRecord
from .covered_call import (pick_covered_call, CoveredCallPlan, CallCandidate, StockView, PriceLevel, analyze_stock,
                           find_levels, load_prices, load_option_chain, model_chain, fetch_yahoo, fetch_yahoo_prices)
from .candle_book import (Pattern, PatternBook, pattern_book, pattern_card, example_prices, pattern_svg, cheat_sheet_svg,
                          book_markdown, export_book)
from .candles import (CandleRules, PatternMatch, CandleScan, PatternStat, PatternStats, scan_candles, pattern_stats,
                      pattern_signals, prices_until)
from .candle_check import (ACTIONS, CandleCheck, CandleTimeline, Evidence, candle_check, action_direction,
                           order_direction)
from .rules import CandleRule, no_trade_against_candles
from .signoff import config_for_rules
from .call_check import CallCheck, RollIdea, check_covered_call, headline_tone, fetch_yahoo_news
from .spy_guide import SpyGuide, spy_guide, fetch_spy_data
from .paper import (PaperAccount, PaperConfig, Journal, CsvFeed, YahooFeed, run_cycle, replay, run_forever,
                    parse_occ, occ_symbol)

__version__ = "0.1.0"
__all__ = [
    "ScenarioGenerator", "REGIMES", "EVENTS", "block_bootstrap", "load_ohlcv_csv", "HistoryScenarios",
    "label_history",
    "Strategy", "Context", "Engine", "EngineConfig", "RunResult",
    "Rule", "Limit", "Prohibit", "TimeLimit", "Breach",
    "max_drawdown", "max_leverage", "stop_within", "no_fill_during_halt",
    "Dimension", "Combination", "Checklist", "default_checklist",
    "Reconciler", "Break", "check_lookahead", "LookaheadResult",
    "Policy", "PreTradeGuard", "GuardedBroker", "Decision",
    "signoff", "SignoffResult", "RunRecord",
    "pick_covered_call", "CoveredCallPlan", "CallCandidate", "StockView", "PriceLevel", "analyze_stock",
    "find_levels", "load_prices", "load_option_chain", "model_chain", "fetch_yahoo", "fetch_yahoo_prices",
    "Pattern", "PatternBook", "pattern_book", "pattern_card", "example_prices", "pattern_svg", "cheat_sheet_svg",
    "book_markdown", "export_book", "CandleRules", "PatternMatch", "CandleScan", "PatternStat", "PatternStats",
    "scan_candles", "pattern_stats", "pattern_signals", "prices_until",
    "ACTIONS", "CandleCheck", "CandleTimeline", "Evidence", "candle_check", "action_direction", "order_direction",
    "CandleRule", "no_trade_against_candles", "config_for_rules",
    "PaperAccount", "PaperConfig", "Journal", "CsvFeed", "YahooFeed", "run_cycle", "replay", "run_forever",
    "parse_occ", "occ_symbol", "CallCheck", "RollIdea", "check_covered_call", "headline_tone", "fetch_yahoo_news",
    "SpyGuide", "spy_guide", "fetch_spy_data",
    "__version__",
]
