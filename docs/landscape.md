# Landscape survey (December 2026)

This survey covers 16 open-source trading projects. For each one it records what the project does well, the idea stratsignoff borrows, and whether reusing its code would be licence-safe for an MIT project. Star counts are approximate and were checked on 22 December 2026 from repository pages. **No code from these projects is included in stratsignoff.**

## Charting

| Project | Licence | What it does well | Idea borrowed | Code reuse in an MIT project |
|---|---|---|---|---|
| openchart (KhairallahA) | unknown | Design demo; prices are randomly generated | – | Could not find the repository |
| DegenView (~650★) | GPL-3.0 | Rust desktop app: Pine v6 engine, bar replay, permissioned MCP server | MCP access off by default and requiring approval | Avoid (copyleft) |
| OpenCharts (~500★) | MIT | React terminal; one adapter contract plus a conformance test suite | Adapter conformance tests | Allowed with the notice |
| TradeCanvas (~170★) | MIT | 138 indicators, `DataFeed` interface, MCP server for coding agents | Simple feed interface; agent-ready docs | Allowed with the notice |
| Lightweight Charts (~18.4k★) | Apache-2.0 | Fast canvas charts (v5.4) | Planned interactive report view | Dependency only; the TradingView NOTICE and a link must be shown |
| lightweight-charts-python (~2.2k★) | MIT | Pythonic wrapper | – | Inactive since 2024 |

## Engines

| Project | Licence | What it does well | Idea borrowed | Code reuse in an MIT project |
|---|---|---|---|---|
| NautilusTrader (~32.5k★) | LGPL-3.0 | Same code for backtest and live; risk engine with ACTIVE / REDUCING / HALTED states | "Only risk-reducing orders after a halt" | Optional adapter only |
| QuantConnect LEAN (~23.1k★) | Apache-2.0 | Separate alpha, portfolio, risk and execution modules | Risk testable apart from signal logic | Allowed with the notice (C#) |
| Lumibot (~2.3k★) | GPL-3.0 | Point-in-time fundamentals | – | Avoid |
| freqtrade (~58.2k★) | GPL-3.0 | Lookahead and recursive analysis | Slice-and-compare look-ahead bias test (reimplemented independently) | Avoid copying; idea only |
| Qlib (~51.3k★) | MIT | ML research workflow, data health checks | Data sanity checks on every scenario | Allowed with the notice |

## AI analysis

| Project | Licence | What it does well | Risk control today | Idea borrowed |
|---|---|---|---|---|
| maverick-mcp (~750★) | MIT | Large MCP toolset for analysis | Advisory position-risk check; no execution | "Unavailable, not invented" error style |
| TradingAgents (~127k★) | Apache-2.0 | Now a research terminal; v1 does not trade | Risk is judged by an LLM | Point-in-time discipline |
| QuantDinger (~14.6k★) | Apache-2.0 | Self-hosted platform, paper and live trading, MCP | Paper-first tokens; the AI filter fails *open* | Fail-closed validation |
| Vibe-Trading (~42.4k★) | MIT | 76 MCP tools, mandates, kill switch | Built into the platform | Mandate and kill-switch semantics |
| OpenBB (~76.5k★) | Apache-2.0 (V5) | Data platform; Yahoo and similar providers removed in V5 | – | Provider plug-in pattern |

## The gap

| Capability | Already exists | Where |
|---|---|---|
| Lookahead detection | Yes | freqtrade |
| Kill switch / pre-trade risk in live trading | Yes, inside each platform | NautilusTrader, Vibe-Trading, QuantDinger |
| Synthetic scenarios, reconciliation, MCP guards | Small single-purpose projects | Various |
| **A checklist of tested market conditions (regimes, events, positions), with targeted scenarios to complete it** | **No project found** | – |
| **Bar-by-bar risk rules with time limits on strategy and portfolio state** | **No project found** | – |
| **P&L reconciliation, condition checklist and risk rules combined in one go-live decision** | **No project found** | – |
| **One policy enforced both in backtests and as an agent guard** | **No project found** | – |

stratsignoff is built for the rows in bold.

Corrections to the original shortlist:

- OpenBB V5 is Apache-2.0, not a custom licence.
- TradingAgents v1 no longer runs the analyst/trader/risk-manager debate.
- TradeCanvas includes exchange adapters as well as accepting your own data.
- The openchart repository could not be found.
