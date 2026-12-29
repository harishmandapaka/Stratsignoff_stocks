# stratsignoff

**A go-live sign-off for trading strategies and AI trading agents: stress scenarios, risk rules, P&L reconciliation, a pre-trade guard, a covered-call planner and candlestick patterns.**

[![CI](https://github.com/harishmandapaka/Stratsignoff_stocks/actions/workflows/ci.yml/badge.svg)](https://github.com/harishmandapaka/Stratsignoff_stocks/actions/workflows/ci.yml)
![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue)
![License: MIT](https://img.shields.io/badge/license-MIT-green)
![Status: alpha](https://img.shields.io/badge/status-alpha-orange)

A backtest shows the profit of a strategy on one price history. It does not show which market conditions you tested. It does not show if the strategy obeyed your risk rules on each bar, or if the accounting is correct.

stratsignoff tests a trading strategy before you use it with actual money. It runs the strategy on many stress scenarios and examines your risk rules on each bar. Then it gives one verdict, PASS or FAIL, and an HTML report that shows the reasons. It also gives AI trading agents a pre-trade guard that uses the same risk policy. A covered-call planner chooses the call to sell for 7, 14 or 21 days. A pattern book of 108 candlestick patterns finds patterns in your prices and measures them. Paper trading runs your theories each trading day in virtual accounts without money, and a scorecard shows if they were correct. The call check tells you to hold or close a covered call that you sold. The SPY guide tells you when to buy and when to sell SPY and SPYX, with the evidence of their history.

```text
$ stratsignoff demo
sma_cross_with_stop      PASS  conditions tested  96.7%  runs 20
    candles: 26 of 217 orders against the candle check (soft limit)
    report: signoff-report/sma_cross_with_stop.html
leaky_momentum           FAIL  conditions tested  96.7%  runs 20
    - look-ahead bias in fast (first at bar 30)
    candles: 27 of 259 orders against the candle check (soft limit)
    report: signoff-report/leaky_momentum.html
all_in_breakout          FAIL  conditions tested  93.3%  runs 20
    - rule max_drawdown<=25% breached in 17 of 20 runs
    - rule max_leverage<=1x breached in 20 of 20 runs
    - rule stop_within_1_bars breached in 20 of 20 runs
    candles: 2 of 140 orders against the candle check (soft limit)
    report: signoff-report/all_in_breakout.html
```

> **CAUTION:** This software is for research and education only. It does not give investment advice. Synthetic markets are not predictions. Use a paper-trading account before you use actual money.

## Contents

1. [About this README](#1-about-this-readme)
2. [What stratsignoff does](#2-what-stratsignoff-does)
3. [Terms](#3-terms)
4. [Requirements](#4-requirements)
5. [Install](#5-install)
6. [First steps](#6-first-steps)
7. [Features](#7-features)
   - [7.1 Do a sign-off of a strategy](#71-do-a-sign-off-of-a-strategy)
   - [7.2 Write a strategy](#72-write-a-strategy)
   - [7.3 Make stress scenarios](#73-make-stress-scenarios)
   - [7.4 Add risk rules](#74-add-risk-rules)
   - [7.5 Use the market-condition checklist](#75-use-the-market-condition-checklist)
   - [7.6 Test the untested conditions automatically](#76-test-the-untested-conditions-automatically)
   - [7.7 Find accounting errors with the P&L reconciliation](#77-find-accounting-errors-with-the-pl-reconciliation)
   - [7.8 Find look-ahead bias](#78-find-look-ahead-bias)
   - [7.9 Do a control test of the checks](#79-do-a-control-test-of-the-checks)
   - [7.10 Read the reports](#710-read-the-reports)
   - [7.11 Replay one run](#711-replay-one-run)
   - [7.12 Write a risk policy](#712-write-a-risk-policy)
   - [7.13 Examine one order before you send it](#713-examine-one-order-before-you-send-it)
   - [7.14 Connect the guard to your broker](#714-connect-the-guard-to-your-broker)
   - [7.15 Connect an AI agent with MCP](#715-connect-an-ai-agent-with-mcp)
   - [7.16 Add the sign-off to CI](#716-add-the-sign-off-to-ci)
   - [7.17 Use actual price history](#717-use-actual-price-history)
   - [7.18 Choose a covered call for 7, 14 or 21 days](#718-choose-a-covered-call-for-7-14-or-21-days)
   - [7.19 Find candlestick patterns](#719-find-candlestick-patterns)
   - [7.20 Use the candle check in each decision](#720-use-the-candle-check-in-each-decision)
   - [7.21 Test every feature on the prices of your stocks](#721-test-every-feature-on-the-prices-of-your-stocks)
   - [7.22 Test your theories with paper trading](#722-test-your-theories-with-paper-trading)
   - [7.23 Check a covered call that you sold: hold or close](#723-check-a-covered-call-that-you-sold-hold-or-close)
   - [7.24 Know when to buy and when to sell SPY and SPYX](#724-know-when-to-buy-and-when-to-sell-spy-and-spyx)
8. [Worked example: from FAIL to PASS](#8-worked-example-from-fail-to-pass)
9. [Reference](#9-reference)
10. [Troubleshooting](#10-troubleshooting)
11. [Limits](#11-limits)
12. [Directory structure](#12-directory-structure)
13. [Roadmap](#13-roadmap)
14. [Related projects](#14-related-projects)
15. [Contribute, security and license](#15-contribute-security-and-license)

## 1. About this README

This README tells you how to install stratsignoff and how to use each feature. Each feature section gives the steps, the commands or the Python code, and the output. The outputs come from the examples, with the files in the folder `examples/`. The demo data in that folder ends on 2026-12-23.

Code, commands and program output show the exact text that you type or that the software shows.

## 2. What stratsignoff does

Before a bank uses a trading model, a model risk team examines it. The team tests the model in many market conditions. It makes sure that the model obeys the risk limits, and it does a reconciliation of the P&L. Then it gives a sign-off. stratsignoff does these steps for your strategy, on your computer.

| Feature | What it does | Risk that it finds | Section |
|---|---|---|---|
| Stress scenarios | Synthetic markets with 6 regimes, gaps, halts and flash crashes. Block bootstrap of actual price history. | A strategy that gives good results on only one price path | [7.3](#73-make-stress-scenarios), [7.17](#717-use-actual-price-history) |
| Risk rules | Limits that the tool examines on each bar: drawdown, leverage, stop-loss, halts and your own rules | A risk limit that the strategy does not obey on a small number of bars | [7.4](#74-add-risk-rules) |
| Market-condition checklist | A count of the bars in each market condition, for example "long position during a crash" | A strategy that you never tested in a crash | [7.5](#75-use-the-market-condition-checklist) |
| Targeted scenarios | The untested conditions change the market mix of the next scenarios automatically | Market conditions that stay untested | [7.6](#76-test-the-untested-conditions-automatically) |
| P&L reconciliation | A shadow ledger calculates cash, position and equity again from the fills | Errors in fees, fills and cash | [7.7](#77-find-accounting-errors-with-the-pl-reconciliation) |
| Look-ahead bias test | The tool calculates the indicators again on truncated history | Results that use prices that were not known at that time | [7.8](#78-find-look-ahead-bias) |
| Control test | A known accounting error in the engine shows that the reconciliation finds errors | A check that cannot find an error | [7.9](#79-do-a-control-test-of-the-checks) |
| Sign-off report | One verdict, PASS or FAIL, with HTML, JUnit XML and JSON reports | A strategy change that goes live without a review | [7.10](#710-read-the-reports), [7.16](#716-add-the-sign-off-to-ci) |
| Pre-trade guard | The same risk policy examines each order before the order goes to the broker | An order that does not obey the risk policy | [7.13](#713-examine-one-order-before-you-send-it) |
| Covered-call planner | Chooses the call to sell for 7, 14 or 21 days from the trend, support levels, resistance levels, candlestick signals, volatility, events and quotes | A strike that limits a strong uptrend, a strike lower than resistance, or an earnings gap | [7.18](#718-choose-a-covered-call-for-7-14-or-21-days) |
| Candlestick pattern book | A knowledge graph of 108 candlestick patterns, a pattern scan at support levels and resistance levels, and statistics of each pattern on your prices | A pattern that you trust, but that did not work on your stock | [7.19](#719-find-candlestick-patterns) |
| Candle check | Uses the pattern book in each stock decision: the guard, the MCP server, backtests, strategies and the covered-call planner | An order against the candles of the last 3 bars | [7.20](#720-use-the-candle-check-in-each-decision) |
| Sign-off on stock history | Makes the stress scenarios from the daily history of your stock, with regime labels and stress events | A strategy that passes on synthetic prices, but not on the prices of your stock | [7.17](#717-use-actual-price-history) |
| Paper trading | Virtual accounts without money. Your theories put orders each trading day, and a journal records their assessments and results | A theory that looks good in a backtest, but is not correct forward in time | [7.22](#722-test-your-theories-with-paper-trading) |
| Call check | The chance to keep the shares of a covered call that you sold, from the option price, the history of the stock and a bounded view. Hold or close | A sold call that you hold too long, or close too soon | [7.23](#723-check-a-covered-call-that-you-sold-hold-or-close) |
| SPY guide | Only for SPY and SPYX: when to buy and when to sell, from a trend rule, the regime and the timing, with the evidence of the history of the fund | A buy at the top of a move, or a long fall that you hold through | [7.24](#724-know-when-to-buy-and-when-to-sell-spy-and-spyx) |
| Stock tests | Runs every feature on the prices and option quotes of real stocks, and checks each result. The tests are in a separate private repository | A defect that only real market data shows, for example an expiration on a market holiday | [7.21](#721-test-every-feature-on-the-prices-of-your-stocks) |

**One policy, two uses.** You write your risk limits one time, in one policy file. stratsignoff uses this policy in two places:

- In a backtest, the policy becomes a set of risk rules. Refer to [7.12](#712-write-a-risk-policy).
- In paper trading or live trading, the policy is the rule set of a pre-trade guard. Refer to [7.13](#713-examine-one-order-before-you-send-it), [7.14](#714-connect-the-guard-to-your-broker) and [7.15](#715-connect-an-ai-agent-with-mcp).

stratsignoff does not connect to a broker. It reads only the files and data that you give it. Only the optional `--ticker` options of the `covered-call`, `call-check`, `spy-guide` and `candles` commands, and the Yahoo Finance feed of paper trading, connect to the internet, to get data from Yahoo Finance.

## 3. Terms

| Term | Description |
|---|---|
| ADX | Average directional index: the strength of a trend, from 0 to 100. A value of 25 or more shows a strong trend. |
| Assignment | The buyer exercises the call, and you sell your shares at the strike. |
| ATR | Average true range: the mean range of a bar, with the gap from the previous close. ATR(14) uses 14 bars. |
| Bar | One time period of market data, with open, high, low and close prices. For example, one day. |
| Base rate | The percentage of all bars with a move in one direction over a period. The pattern statistics compare each pattern with it. |
| Bid-ask spread | The ask price minus the bid price. |
| Breach | A bar on which a risk rule is not true. |
| Break | A difference between the engine and the P&L reconciliation on one bar. |
| Bucket | One group of values in a dimension, for example the regime `crash` or the position `long`. |
| Candle check | The stratsignoff function that examines one stock decision with the pattern book. It gives the verdict AGREE, CONFLICT or NEUTRAL. |
| Candlestick | The chart symbol of one bar. The body shows the open and the close. The shadows show the high and the low. |
| Candlestick pattern | A group of one or more candles that traders read as a signal, for example a hammer. |
| Checklist | The list of market conditions that stratsignoff counts in each run. |
| Combination | Two dimensions together, for example regime and position. Each pair of buckets is one condition, for example `crash x long`. |
| Condition | One bucket of a dimension, or one pair of buckets of a combination. |
| Confirmation | The next close after a pattern moves in the direction of the signal of the pattern. |
| Control test | A test that puts a known error into the engine, to show that the checks find it. |
| Cost basis | The price that you paid for each share. |
| Covered call | A call option that you sell on shares that you own. One contract is for 100 shares. |
| Delta | The change of the option price for a change of 1 in the stock price. Traders also use it as an approximate chance of assignment. |
| Dimension | One way to sort the bars of a run, for example by regime or by position. |
| Doji | A candle with an open and a close at the same price, or almost. |
| Edge | The hit rate of a pattern minus the base rate. |
| Ex-dividend date | The first day on which a buyer of the shares does not get the next dividend. |
| Expiration | The last day on which the buyer can exercise the option. |
| Fill | The execution of an order at a price. |
| Fingerprint | A 12-character code that the tool calculates from the policy. Two policies with the same values have the same fingerprint. |
| Gap | No overlap between the ranges or the bodies of two candles. Candlestick books also use the word window. |
| Guard | The part of stratsignoff that examines an order against the policy before the order goes to the broker. |
| Hard limit | A risk rule that changes the verdict to FAIL when a breach occurs. |
| Hit rate | The percentage of the matches of a pattern after which the close moved in the signal direction. |
| Implied volatility (IV) | The volatility that gives the market price of an option in the Black-Scholes model. |
| Knowledge graph | Data about things and the links between them. The pattern book is a knowledge graph of patterns. |
| Look-ahead bias | A defect in which an indicator at bar t uses data from a bar after t. |
| Market mix | The regime weights and the event rates of a scenario. |
| Open interest | The number of option contracts that are open. |
| Pattern book | The knowledge graph of stratsignoff, with 108 candlestick and price-action patterns. |
| Policy | A JSON file that contains your risk limits. |
| Premium | The price of an option. The seller of the option gets the premium. |
| Prior trend | The trend at the bar before the first candle of a pattern. Up: the close is higher than its 10-bar mean and the close 5 bars before. |
| Real body | The part of a candle between the open and the close. |
| Realized volatility | The annual standard deviation of the daily returns of the stock. |
| Regime | A market condition with its own drift and volatility, for example `bull` or `crash`. |
| Resistance level | A price zone higher than the last close. The price stopped and decreased there before. |
| Risk rule | A rule that must be true on each bar of a run. |
| Risk-increasing order | An order that makes the absolute position larger, or changes the position from long to short or from short to long. |
| RSI | Relative strength index, from 0 to 100. A value of 70 or more is overbought. A value of 30 or less is oversold. |
| Run | One backtest of one strategy on one scenario. |
| Scenario | One synthetic price path. A seed and a market mix make a scenario. |
| Seed | The number of a scenario. The same seed and the same market mix always give the same bars. |
| Shadow | The line of a candle from the body to the high (upper shadow) or to the low (lower shadow). |
| Shape | A pattern of one candle without a trend rule, for example a doji. |
| Sign-off | The full process: many runs, the checklist, the checks and one verdict. |
| SMA20, SMA50, SMA200 | The mean close of the last 20, 50 or 200 bars. |
| Snapshot | The account values of a run on one bar: position, cash, equity, drawdown and more. |
| Soft limit | A risk rule that the report shows, but that does not change the verdict. |
| Stop price | The price at which a stop-loss order closes a position. |
| Strike | The price at which the buyer of the call can buy your shares. |
| Support level | A price zone lower than the last close. The price stopped and increased there before. |
| Target | The percentage of conditions that the runs must test. |
| Tenor | The number of days from the analysis date to the expiration. |
| Untested condition | A condition that no run tested. |
| Verdict | The result of a sign-off: PASS or FAIL. |
| Volume node | A price at which a large volume traded in the last year. |
| z value | A measure of the distance of a result from chance. A value less than 2 is weak evidence. |

## 4. Requirements

- Python 3.10 or later. The CI workflow tests Python 3.10, 3.11, 3.12 and 3.13 on Linux.
- The Python packages `numpy` (1.23 or later) and `pandas` (1.5 or later). pip installs these packages automatically.
- Git, if you install from GitHub.
- For development only: `pytest` and `ruff`. Refer to [5.3](#53-install-the-development-tools).
- For the `--ticker` options of the covered-call planner and of the `candles` command only: the package `yfinance`. Refer to [7.18](#718-choose-a-covered-call-for-7-14-or-21-days).

The MCP server uses only the Python standard library.

## 5. Install

> **NOTE:** stratsignoff is not on PyPI at this time. Install it from the source code.

### 5.1 Install from GitHub

1. Open a terminal.
2. Clone the repository:

   ```bash
   git clone https://github.com/harishmandapaka/Stratsignoff_stocks.git
   ```

3. Go into the project folder:

   ```bash
   cd Stratsignoff_stocks
   ```

4. Make a virtual environment:

   ```bash
   python -m venv .venv
   ```

   > **NOTE:** On some Linux and macOS systems, the command is `python3`, not `python`.

5. Activate the virtual environment with the command for your system:

   | System | Command |
   |---|---|
   | Linux or macOS | `source .venv/bin/activate` |
   | Windows PowerShell | `.venv\Scripts\Activate.ps1` |
   | Windows Command Prompt | `.venv\Scripts\activate.bat` |

   The prompt then starts with `(.venv)`.

6. Install stratsignoff and its dependencies:

   ```bash
   pip install -e .
   ```

   The `-e` option installs the package in editable mode. Python then uses the source files in this folder. When you change the code, you do not install it again.

7. Run the demo to make sure that the installation is correct:

   ```bash
   stratsignoff demo
   ```

   Result: The command shows the three verdicts in [6. First steps](#6-first-steps). It also writes 9 report files to the `signoff-report` folder.

### 5.2 Install from a ZIP file

1. On the page https://github.com/harishmandapaka/Stratsignoff_stocks, click **Code**, then click **Download ZIP**.
2. Extract the ZIP file. The result is a folder with the name `Stratsignoff_stocks-main`.
3. Open a terminal in the `Stratsignoff_stocks-main` folder.
4. Do steps 4 to 7 of [5.1](#51-install-from-github).

### 5.3 Install the development tools

1. Activate the virtual environment.
2. Install the package with the `dev` extra:

   ```bash
   pip install -e ".[dev]"
   ```

3. Run the unit tests:

   ```bash
   pytest -q
   ```

   Result: All tests pass.

4. Run the linter:

   ```bash
   ruff check src tests examples
   ```

### 5.4 Remove stratsignoff

1. Uninstall the package:

   ```bash
   pip uninstall stratsignoff
   ```

2. Deactivate the virtual environment:

   ```bash
   deactivate
   ```

3. Delete the project folder.

## 6. First steps

The demo does a sign-off of three built-in strategies. One strategy is correct. Two strategies have defects. The demo shows how stratsignoff finds the defects.

| Strategy | Rules | Expected verdict | Reason |
|---|---|---|---|
| `sma_cross_with_stop` | Moving-average crossover. Stop-loss at 3 × ATR, which moves up with the price. 50% of the equity for each position. After a 12% drawdown, a circuit breaker closes the position and stops new entries. | PASS | It obeys all rules. |
| `leaky_momentum` | The same rules, but the fast average uses the close of the next bar. | FAIL | Look-ahead bias in the column `fast`. |
| `all_in_breakout` | Breakout entries with 2 × leverage and no stop-loss. | FAIL | It does not obey the drawdown, leverage and stop-loss rules. |

To run the demo:

1. Run the `demo` command:

   ```bash
   stratsignoff demo
   ```

   Result:

   ```text
   sma_cross_with_stop      PASS  conditions tested  96.7%  runs 20
       candles: 26 of 217 orders against the candle check (soft limit)
       report: signoff-report/sma_cross_with_stop.html
   leaky_momentum           FAIL  conditions tested  96.7%  runs 20
       - look-ahead bias in fast (first at bar 30)
       candles: 27 of 259 orders against the candle check (soft limit)
       report: signoff-report/leaky_momentum.html
   all_in_breakout          FAIL  conditions tested  93.3%  runs 20
       - rule max_drawdown<=25% breached in 17 of 20 runs
       - rule max_leverage<=1x breached in 20 of 20 runs
       - rule stop_within_1_bars breached in 20 of 20 runs
       candles: 2 of 140 orders against the candle check (soft limit)
       report: signoff-report/all_in_breakout.html
   ```

2. Open `signoff-report/sma_cross_with_stop.html` in a web browser. The verdict is PASS.
3. Open `signoff-report/leaky_momentum.html`. The Look-ahead bias box shows `FOUND`.
4. Open `signoff-report/all_in_breakout.html`. In the chart, each red line shows a bar with a rule breach.

You can use the demo as a self-test of the installation. The demo exits with code 0 only when the three verdicts agree with the table.

## 7. Features

Each section gives a short description, the procedure and the result. Run all commands in the project folder.

### 7.1 Do a sign-off of a strategy

The `run` command does a full sign-off of one strategy. A sign-off has these phases:

1. Random phase: the tool runs the strategy on 20 scenarios, with the seeds 0 to 19.
2. Targeted phase: the tool does a maximum of 3 rounds of 5 runs that aim at the untested conditions. Refer to [7.6](#76-test-the-untested-conditions-automatically).
3. Look-ahead bias test: the tool examines the indicators on the scenario of the first seed. Refer to [7.8](#78-find-look-ahead-bias).
4. Verdict: the verdict is PASS only if all these statements are true:
   - No hard limit has a breach on a bar of a run.
   - The P&L reconciliation finds no break.
   - The tool finds no look-ahead bias.
   - The percentage of tested conditions is equal to or more than the target.

To do a sign-off from the command line:

1. Run the `run` command with the strategy file, a colon and the class name:

   ```bash
   stratsignoff run examples/my_strategy.py:MyStrategy --policy examples/policy.json
   ```

   Result:

   ```text
   my_strategy              PASS  conditions tested  90.0%  runs 20
       candles: 1 of 64 orders against the candle check (soft limit)
       report: signoff-report/my_strategy.html
   ```

2. Examine the exit code. The code 0 is PASS. The code 1 is FAIL.

   ```bash
   echo $?
   ```

   > **NOTE:** In PowerShell, use `$LASTEXITCODE`.

The `run` command and the `demo` command have these options:

| Option | Default | Description |
|---|---|---|
| `--scenarios N` | 20 | The number of random scenarios. |
| `--bars N` | 500 | The number of bars in each scenario. |
| `--target P` | 90 | The target percentage of conditions to test. |
| `--targeted-rounds N` | 3 | The maximum number of targeted rounds. Each round has 5 runs. |
| `--first-seed N` | 0 | The seed of the first scenario. Random runs use the seeds N to N + scenarios − 1. Targeted runs start at N + 10000. |
| `--policy FILE` | Default policy | The policy file. Refer to [7.12](#712-write-a-risk-policy). |
| `--exclude CONDITION` | None | A condition to remove from the target. You can use this option more than one time. Refer to [7.5](#75-use-the-market-condition-checklist). |
| `--out DIR` | `signoff-report` | The folder for the reports. |
| `--prices FILE` | None | A CSV file of daily prices of a stock. The scenarios are block-bootstrap paths of this history. Refer to [7.17](#717-use-actual-price-history). |
| `--block N` | 20 | The number of bars in each block of the history. Use it with `--prices`. |

The strategy argument has one of these forms:

| Form | Example |
|---|---|
| `file.py:ClassName` | `examples/my_strategy.py:MyStrategy` |
| `package.module:ClassName` | `mypackage.strategies:TrendFollower` |
| `builtin:name` or `name` | `builtin:all_in_breakout` |

To do a sign-off in Python, use the `signoff()` function:

```python
from stratsignoff import Policy, signoff
from stratsignoff.examples import SmaCrossWithStop
from stratsignoff.report import write_all

result = signoff(
    SmaCrossWithStop,
    scenarios=20,
    policy=Policy.from_json("examples/policy.json"),
    target=90,
)
paths = write_all(result, "signoff-report")

print(result.verdict)
print(result.reasons)
print(f"conditions tested {result.percent_tested():.1f}%")
print(result.untested())
print(paths["html"])
```

Result:

```text
PASS
[]
conditions tested 96.7%
['event_x_position:flash_crash x long']
signoff-report/sma_cross_with_stop.html
```

The first argument of `signoff()` is a factory. A factory is a class or a function that returns a new strategy object. The tool makes a new object for each run. To set the parameters of a strategy, give a `lambda`:

```python
from stratsignoff import signoff
from stratsignoff.examples import SmaCrossWithStop

result = signoff(lambda: SmaCrossWithStop(fast=5, slow=20), scenarios=20)
print(result.verdict, f"{result.percent_tested():.1f}%")
```

Result:

```text
PASS 93.3%
```

The `signoff()` function has these parameters:

| Parameter | Default | Description |
|---|---|---|
| `strategy_factory` | (necessary) | A class or a function that returns a new `Strategy`. |
| `scenarios` | 20 | The number of random scenarios. |
| `n_bars` | 500 | The number of bars in each scenario. |
| `rules` | `None` | A list of risk rules. If `None`, the tool uses the rules of the policy, or the four built-in rules. |
| `policy` | `None` | A `Policy` object. |
| `checklist_factory` | `None` | A function that returns a new `Checklist`. If `None`, the tool uses `default_checklist()` with the sides of the strategy. |
| `target` | 90.0 | The target percentage of conditions to test. |
| `targeted_rounds` | 3 | The maximum number of targeted rounds. |
| `scenarios_per_round` | 5 | The number of runs in each targeted round. |
| `first_seed` | 0 | The seed of the first scenario. |
| `config` | `None` | An `EngineConfig` object. Refer to [7.9](#79-do-a-control-test-of-the-checks). |
| `exclude` | `()` | The conditions to remove from the target. |
| `generator` | `None` | A `ScenarioGenerator` object. |

For the members of the result, refer to [9.7](#97-python-api).

### 7.2 Write a strategy

A strategy is a subclass of `Strategy`. It has two methods:

- `prepare(data)` calculates the indicators for all bars at one time. It returns a `DataFrame` with one row for each bar. The value in row t must use only the rows 0 to t. Refer to [7.8](#78-find-look-ahead-bias).
- `on_bar(ctx)` makes the trading decisions. The engine runs it one time for each bar, after the bar closes.

A strategy also has two class attributes:

- `name` is the name in the reports and in the report file names.
- `sides` contains the sides that the strategy can hold: `"long"`, `"short"` or both. For a long-only strategy, use `("long",)`. The checklist then does not count the conditions for short positions.

To write a strategy:

1. In the project folder, make the file `my_first.py`.
2. Copy this code into the file:

   ```python
   import pandas as pd

   from stratsignoff import Strategy


   class MyFirst(Strategy):
       name = "my_first"
       sides = ("long",)

       def prepare(self, d):
           return pd.DataFrame({"sma": d["close"].rolling(20).mean()})

       def on_bar(self, ctx):
           bar, ind = ctx.bar, ctx.ind
           if bar["halted"] or pd.isna(ind["sma"]):
               return
           if ctx.position == 0 and bar["close"] > ind["sma"]:
               ctx.buy(100, stop=bar["close"] * 0.95)
           elif ctx.position > 0 and bar["close"] < ind["sma"]:
               ctx.close()
   ```

3. Change the indicators in `prepare()` and the rules in `on_bar()`.
4. Do a sign-off of the strategy:

   ```bash
   stratsignoff run my_first.py:MyFirst --policy examples/policy.json
   ```

   Result:

   ```text
   my_first                 PASS  conditions tested 100.0%  runs 20
       candles: 20 of 531 orders against the candle check (soft limit)
       report: signoff-report/my_first.html
   ```

The file `examples/my_strategy.py` is a larger template. It uses an RSI, a 50-bar trend and a stop-loss from the average bar range.

The `ctx` object gives the strategy these data and actions:

| Member | Type | Description |
|---|---|---|
| `ctx.t` | `int` | The bar number, from 0. |
| `ctx.bar` | `Series` | The closed bar: `open`, `high`, `low`, `close`, `volume`, `regime`, `event`, `halted`. |
| `ctx.ind` | `Series` | The indicator row of this bar, from `prepare()`. |
| `ctx.history(n)` | `DataFrame` | The last n bars, to this bar. With no n, all bars to this bar. |
| `ctx.position` | `float` | The quantity that the strategy holds. A positive value is long. A negative value is short. |
| `ctx.equity` | `float` | The cash plus the position value at the close of this bar. |
| `ctx.stop` | `float` or `None` | The active stop price. |
| `ctx.buy(qty, stop=None)` | Action | Buy `qty` at the next open, with an optional stop price. |
| `ctx.sell(qty, stop=None)` | Action | Sell `qty` at the next open, with an optional stop price. |
| `ctx.target(qty, stop=None)` | Action | Buy or sell the difference, to get a position of `qty`. |
| `ctx.close()` | Action | Buy or sell to get a position of 0. |
| `ctx.set_stop(price)` | Action | Set or move the stop price. The value `None` removes the stop price. |

These rules control the fills in the engine:

1. An order from `on_bar()` at bar t fills at the open of the next bar that is not halted.
2. A market order pays 2 bps of slippage and a 1 bps fee. To change these values, refer to [7.9](#79-do-a-control-test-of-the-checks).
3. When an order with a stop price fills, the engine sets that stop price.
4. For a long position, the stop fills when the low of the bar is equal to or less than the stop price. For a short position, the stop fills when the high is equal to or more than the stop price.
5. A stop fills at the stop price. If the bar opens past the stop price, the stop fills at the open price. This is a gap through the stop.
6. A stop fill pays the fee, but no slippage.
7. During a halt, no order fills. Orders wait for the first bar after the halt.
8. The engine calls `on_bar()` for bar t after the fills of bar t.

> **NOTE:** If `prepare()` does not return one row for each bar, the engine stops with the error `prepare() must return one row per bar`.

### 7.3 Make stress scenarios

`ScenarioGenerator` makes synthetic OHLCV price paths. Each path is a sequence of market regimes with random market events. The same seed and the same market mix always give the same bars.

The generator has 6 regimes. The drift and the volatility are for each bar, in log-return units.

| Regime | Drift | Volatility | Default weight |
|---|---|---|---|
| `bull` | +0.0008 | 0.010 | 0.25 |
| `bear` | −0.0008 | 0.012 | 0.20 |
| `sideways` | 0 | 0.006 | 0.25 |
| `high_vol` | 0 | 0.030 | 0.15 |
| `crash` | −0.0120 | 0.035 | 0.075 |
| `rally` | +0.0100 | 0.025 | 0.075 |

A regime segment has 20 to 80 bars. A crash segment or a rally segment has 5 to 20 bars.

The generator has 4 market events:

| Event | Default rate for each bar | Effect |
|---|---|---|
| `gap_up` | 0.004 | The bar opens approximately 3% to 8% higher than the last close. |
| `gap_down` | 0.004 | The bar opens approximately 3% to 8% lower than the last close. |
| `halt` | 0.002 | For 2 to 5 bars, the price does not change and `halted` is `True`. The first bar after the halt opens with a random jump. The standard deviation of the jump is approximately 4%. |
| `flash_crash` | 0.002 | The low of the bar is 8% to 15% lower than min(open, close). |

The generator examines each path before it returns the path. A price that is not positive, or a high or low on the wrong side of the open and the close, causes an `AssertionError`.

To make scenarios:

1. Make a scenario with the seed 7 and 300 bars:

   ```python
   from stratsignoff import ScenarioGenerator

   gen = ScenarioGenerator()
   bars = gen.generate(seed=7, n_bars=300)
   print(bars[["open", "close", "regime", "event", "halted"]].head(3).round(2))
   print(bars["regime"].value_counts().to_dict())
   ```

   Result:

   ```text
        open   close    regime event  halted
   0  100.04  100.12  sideways         False
   1   99.97  100.09  sideways         False
   2   99.98   99.69  sideways         False
   {'high_vol': 144, 'sideways': 74, 'bull': 73, 'crash': 9}
   ```

2. Make a targeted scenario with a market mix:

   ```python
   from stratsignoff import ScenarioGenerator

   gen = ScenarioGenerator()
   crash = gen.generate(seed=7, n_bars=300, regime_weights={"crash": 1.0}, event_rates={"halt": 0.05})
   print(crash["regime"].unique().tolist(), int(crash["halted"].sum()))
   ```

   Result:

   ```text
   ['crash'] 62
   ```

A regime with no weight, or with the weight 0, does not occur. An event that you do not set keeps its default rate.

To change the start price or the segment length, set the fields of the generator. For example: `ScenarioGenerator(start_price=50.0, min_segment=10, max_segment=40)`.

### 7.4 Add risk rules

A risk rule is a rule that the tool examines on each bar of each run. Each breach records the bar number. You can then replay the run and find the cause. Refer to [7.11](#711-replay-one-run).

stratsignoff has three types of risk rule:

| Class | The rule has a breach when |
|---|---|
| `Limit(name, description, ok=f)` | `f(snapshot)` is false on a bar. |
| `Prohibit(name, description, when=f)` | `f(snapshot)` is true on a bar. |
| `TimeLimit(name, description, start=a, done=b, bars=N)` | `a(snapshot)` is true at bar t, and `b(snapshot)` is false on all bars from t to t + N. |

A `TimeLimit` that is still open at the end of the run is not a breach. The `snapshot` is a dictionary with the account values of one bar. Refer to [9.3](#93-snapshot-fields).

Each risk rule is a hard limit or a soft limit:

- Hard limit (default): a breach changes the verdict to FAIL.
- Soft limit (`soft=True`): the report shows the breach, but the verdict does not change.

stratsignoff has four built-in risk rules:

| Function | Name in the reports | Rule |
|---|---|---|
| `max_drawdown(0.25)` | `max_drawdown<=25%` | The drawdown from the equity peak is equal to or less than 25%. |
| `max_leverage(1.0)` | `max_leverage<=1x` | The gross exposure divided by the equity is equal to or less than 1. |
| `stop_within(1)` | `stop_within_1_bars` | Each new position has a stop price in 1 bar or less. |
| `no_fill_during_halt()` | `no_fill_during_halt` | No fill occurs on a halted bar. |

If you give no policy and no `rules`, the tool uses these four rules with the limits in the table.

To add your own risk rules:

1. Get the risk rules of the policy.
2. Add your rules to the list.
3. Give the list to `signoff()` as `rules`.

```python
from stratsignoff import Limit, Policy, Prohibit, TimeLimit, signoff
from stratsignoff.examples import SmaCrossWithStop

rules = Policy.from_json("examples/policy.json").as_rules() + [
    Limit("max_5000_shares", "the position is 5000 shares or less",
          ok=lambda s: abs(s["qty"]) <= 5000),
    Prohibit("no_entry_in_crash", "do not open a position in a crash", soft=True,
             when=lambda s: s["regime"] == "crash" and s["bars_in_position"] == 1),
    TimeLimit("exit_within_40_bars", "close each position in 40 bars or less",
              start=lambda s: s["bars_in_position"] == 1,
              done=lambda s: s["qty"] == 0, bars=40),
]
result = signoff(SmaCrossWithStop, scenarios=10, rules=rules)

print(result.verdict)
for reason in result.reasons:
    print("-", reason)
print("runs with a soft-limit breach:", sum(1 for r in result.runs if r.breaches.get("no_entry_in_crash")))
```

Result:

```text
FAIL
- rule exit_within_40_bars breached in 5 of 10 runs
runs with a soft-limit breach: 3
```

The verdict is FAIL because of the hard limit `exit_within_40_bars`. The soft limit `no_entry_in_crash` shows in the report, but it does not change the verdict.

### 7.5 Use the market-condition checklist

The checklist shows which market conditions the runs tested. The default checklist contains these dimensions and combinations:

| Item | Type | Buckets |
|---|---|---|
| `regime` | Dimension | `bull`, `bear`, `sideways`, `high_vol`, `crash`, `rally` |
| `position` | Dimension | `flat`, and `long` or `short` from `Strategy.sides` |
| `event` | Dimension | `gap_up`, `gap_down`, `halt`, `flash_crash` |
| `stop_behaviour` | Dimension | `stop_filled_at_level`, `gap_through_stop` |
| `regime_x_position` | Combination | Each regime with each position bucket |
| `event_x_position` | Combination | Each event with `long` or `short`, but not with `flat` |

A long-only strategy has 30 conditions. A strategy that can be long and short has 41 conditions.

A condition name has the form `dimension:bucket`. A combination joins its buckets with ` x `, for example `event_x_position:halt x long`. The tested percentage is the number of conditions with one or more bars, divided by the number of conditions in the target.

To find the untested conditions, use one of these:

- The section "Market conditions tested" of the HTML report. It shows each condition and its number of bars.
- The `untested` list in the JSON report.
- The `result.untested()` method in Python.

To remove a condition from the target:

1. Find the name of the untested condition in the report.
2. Make sure that the condition is not important for your strategy.
3. Add one `--exclude` option for each condition, with the condition name in quotes:

   ```bash
   stratsignoff run examples/my_strategy.py:MyStrategy --policy examples/policy.json --exclude "event_x_position:flash_crash x long" --exclude "event_x_position:halt x long"
   ```

   Result:

   ```text
   my_strategy              PASS  conditions tested  96.4%  runs 20
       candles: 1 of 64 orders against the candle check (soft limit)
       report: signoff-report/my_strategy.html
   ```

The quotes are necessary because the name of a combination condition contains spaces. The HTML report shows the removed conditions in grey. In Python, give the conditions in the `exclude` parameter of `signoff()`.

> **CAUTION:** A condition that you remove from the target is a condition that you did not test. Write the reason for each removal in your pull request.

To add your own dimension, make a checklist factory. This example adds a dimension for the drawdown:

```python
from stratsignoff import Checklist, Dimension, default_checklist, signoff
from stratsignoff.examples import SmaCrossWithStop


def my_checklist():
    base = default_checklist(sides=("long",))
    drawdown = Dimension("drawdown", lambda s: s["drawdown"], {
        "below_5pct": lambda v: v < 0.05,
        "5_to_10pct": lambda v: 0.05 <= v < 0.10,
        "10pct_or_more": lambda v: v >= 0.10,
    })
    return Checklist("my_checklist", base.dimensions + [drawdown], base.combinations)


result = signoff(SmaCrossWithStop, scenarios=20, checklist_factory=my_checklist)
print(f"{result.percent_tested():.1f}%", result.untested())
```

Result:

```text
97.0% ['event_x_position:flash_crash x long']
```

The factory must return a new checklist each time. The tool runs it one time for each run, and then adds the bars of all runs. To remove some pairs from a combination, give a `skip` function to `Combination`. For example, the default checklist uses `skip=lambda combo: combo[1] == "flat"`.

### 7.6 Test the untested conditions automatically

If the tested percentage is less than the target after the random phase, the tool starts targeted rounds. Before each round, it reads the untested conditions and changes the market mix:

- A regime in an untested condition gets the weight 1.0. All other regimes get the weight 0.05.
- An event in an untested condition gets the rate 0.03. All other events keep their default rates.
- An untested `gap_through_stop` condition increases the rates of `gap_up` and `gap_down`.
- An untested `stop_filled_at_level` condition increases the weights of `crash` and `high_vol`.

Each round has 5 runs. The first targeted seed is the first seed plus 10000.

The targeted phase stops when one of these statements is true:

- The tested percentage is equal to or more than the target.
- No condition is untested.
- The untested conditions contain no regime and no event, for example `position:short`. The market mix cannot change these conditions.
- The tool did the maximum number of rounds.

To see the targeted phase, set a target of 100%:

1. Run the sign-off with the target 100:

   ```bash
   stratsignoff run examples/my_strategy.py:MyStrategy --policy examples/policy.json --target 100
   ```

   Result:

   ```text
   my_strategy              FAIL  conditions tested  96.7%  runs 35
       - only 96.7% of market conditions tested (target 100%)
       candles: 2 of 109 orders against the candle check (soft limit)
       report: signoff-report/my_strategy.html
   ```

2. Show the tested percentage after each phase, and the conditions that stay untested:

   ```bash
   python -c "import json; r = json.load(open('signoff-report/my_strategy.json')); print(r['tested_history']); print(r['untested'])"
   ```

   Result:

   ```text
   [90.0, 96.67, 96.67, 96.67]
   ['event_x_position:flash_crash x long']
   ```

The first targeted round tested two more conditions: `gap_down x long` and `halt x long`. The condition `flash_crash x long` stays untested after three rounds. To test it, increase `--targeted-rounds`, or remove it from the target. Refer to [7.5](#75-use-the-market-condition-checklist).

The JSON report gives the market mix of each targeted run. Use this market mix to replay a targeted run. Refer to [7.11](#711-replay-one-run).

### 7.7 Find accounting errors with the P&L reconciliation

The P&L reconciliation is an independent shadow ledger. It uses the fills and the close prices to calculate the cash, the position and the equity again. It does not use the engine code. It calculates each fee again from the fee rate.

On each bar, the reconciliation compares its values with the values of the engine. A difference larger than 1e-6 × max(1, |reference value|) is a break. A break shows an accounting error, not a strategy result.

The `signoff()` function does the reconciliation on each run. A break in one or more runs changes the verdict to FAIL.

To do the reconciliation on one run:

```python
from stratsignoff import Engine, Reconciler, ScenarioGenerator
from stratsignoff.examples import SmaCrossWithStop

bars = ScenarioGenerator().generate(seed=3)
run = Engine(SmaCrossWithStop(), bars).run()
print(len(Reconciler().check(run)), "breaks")
```

Result:

```text
0 breaks
```

Each `Break` object has the attributes `t`, `field`, `engine` and `reference`.

### 7.8 Find look-ahead bias

Look-ahead bias occurs when an indicator at bar t uses data from a bar after t. A backtest with look-ahead bias gives results that are too good. Common causes are `shift(-1)`, centered windows and normalization with the full data set.

The look-ahead bias test calculates `prepare()` again on truncated data that stops at bar t. Then it compares row t with row t of the full calculation. If a value is different, that column has look-ahead bias. By default, the test examines 25 bars after a warm-up of 30 bars, with a relative tolerance of 1e-9.

The `signoff()` function does this test one time, on the scenario of the first seed.

To do the test in Python:

```python
from stratsignoff import ScenarioGenerator, check_lookahead
from stratsignoff.examples import LeakyMomentum, SmaCrossWithStop

bars = ScenarioGenerator().generate(seed=0)
print(check_lookahead(SmaCrossWithStop(), bars).summary())
print(check_lookahead(LeakyMomentum(), bars).summary())
```

Result:

```text
no look-ahead bias found in 25 checkpoints
look-ahead bias in fast (first at bar 30)
```

`LeakyMomentum` has this defect in `prepare()`. The fast average uses the close of the next bar:

```python
ind["fast"] = d["close"].shift(-1).rolling(self.fast).mean()  # defect: the next close
```

> **CAUTION:** The test examines only the indicators from `prepare()`. In `on_bar()`, use only the members of `ctx`. These members give data for the bars 0 to t only.

### 7.9 Do a control test of the checks

A check that never fails can have a defect. A control test puts a known error into the engine. Correct checks find the error.

At this time, stratsignoff has one known error: `EngineConfig(planted_error="drop_fees")`. With this error, the engine does not subtract the fees from the cash. The P&L reconciliation must find the difference.

1. Do a sign-off with the known error:

   ```python
   from stratsignoff import EngineConfig, signoff
   from stratsignoff.examples import SmaCrossWithStop

   result = signoff(SmaCrossWithStop, scenarios=5, targeted_rounds=0,
                    config=EngineConfig(planted_error="drop_fees"))
   print(result.verdict, result.reasons)
   ```

   Result:

   ```text
   FAIL ['reconciliation: P&L breaks in 5 runs']
   ```

2. Examine one run with the known error:

   ```python
   from stratsignoff import Engine, EngineConfig, Reconciler, ScenarioGenerator
   from stratsignoff.examples import SmaCrossWithStop

   bars = ScenarioGenerator().generate(seed=3)
   run = Engine(SmaCrossWithStop(), bars, EngineConfig(planted_error="drop_fees")).run()
   breaks = Reconciler().check(run)
   print(len(breaks), "breaks, first at bar", breaks[0].t, "in", breaks[0].field)
   ```

   Result:

   ```text
   940 breaks, first at bar 30 in cash
   ```

`EngineConfig` has these fields:

| Field | Default | Description |
|---|---|---|
| `cash` | 100000.0 | The start cash. |
| `fee_bps` | 1.0 | The fee, in basis points of the notional value. |
| `slippage_bps` | 2.0 | The adverse slippage of a market order, in basis points. |
| `planted_error` | `None` | A known accounting error for a control test. The only value is `"drop_fees"`. Other values cause a `ValueError`. |

The unit tests in the `tests` folder also use control tests and defective strategies. These tests show that each check can find an error, and that it gives no failure on correct input.

### 7.10 Read the reports

Each sign-off writes three files to the output folder. Each file name starts with the strategy name.

| File | Contents | Use |
|---|---|---|
| `NAME.html` | One HTML file with an inline SVG chart. It does not use external JavaScript. | Review by a person |
| `NAME.junit.xml` | One test case for each risk rule, and the test cases `reconciliation`, `look-ahead bias` and `market conditions tested`. | Test results in CI |
| `NAME.json` | The verdict, the reasons, the tested percentage, the untested conditions, the look-ahead result, the policy fingerprint and the data of each run. | Scripts and replay |

The HTML report has these sections:

1. KPIs: the number of runs, the tested percentage, the rule breaches, the reconciliation breaks and the look-ahead result.
2. Verdict: the reasons for a FAIL.
3. Featured run: a chart of the first failed run. If all runs passed, the chart shows the first run. Red areas are crash regimes, green areas are rally regimes, yellow areas are high volatility and grey areas are halts. Red lines show rule breaches.
4. Risk rules: each rule, its description and the number of runs without a breach. A soft limit has the label "(soft limit)".
5. Market conditions tested: each condition and its number of bars. An untested condition has a red mark at the left side of its row. A removed condition has grey text.
6. Runs: a maximum of 60 runs, with the failed runs first. Each row gives the seed, the phase, the return, the maximum drawdown, the number of fills, the breaches, the breaks and the first breach.

In the JUnit file, a soft limit always passes. The JSON report gives the market mix of each run, for the `replay` command.

The folder `docs/sample-report` contains the reports of the demo.

### 7.11 Replay one run

Each run uses a seed. The same seed and the same market mix give the same bars. Because of this, you can replay a run and get the same breaches.

The `replay` command replays one run. It shows each rule breach and each reconciliation break, with the bar number.

To replay a run:

1. In the HTML report or in the JSON report, find the seed of a failed run.
2. Run the `replay` command with the strategy and the seed:

   ```bash
   stratsignoff replay builtin:all_in_breakout --seed 0
   ```

   Result (the first lines and the last line):

   ```text
   bar  477  max_drawdown<=25%        drawdown 29.8% exceeds 25%  [regime=sideways event=gap_down qty=2012]
   bar  478  max_drawdown<=25%        drawdown 29.9% exceeds 25%  [regime=sideways event=- qty=0]
   bar  479  max_drawdown<=25%        drawdown 29.9% exceeds 25%  [regime=sideways event=- qty=0]
   ...
   143 failure(s) for seed 0
   ```

3. For a targeted run, also give the market mix of the run. Copy the `mix` value of the run from the JSON report:

   ```bash
   stratsignoff replay examples/my_strategy.py:MyStrategy --policy examples/policy.json --seed 10000 --mix '{"event_rates": {"gap_up": 0.004, "gap_down": 0.03, "halt": 0.03, "flash_crash": 0.03}}'
   ```

   Result:

   ```text
   0 failure(s) for seed 10000
   ```

The `replay` command has these options:

| Option | Default | Description |
|---|---|---|
| `--seed N` | (necessary) | The seed of the run. |
| `--bars N` | 500 | The number of bars. Use the same value as in the sign-off. |
| `--policy FILE` | Default policy | The policy file. Use the same file as in the sign-off. |
| `--mix JSON` | None | The market mix of a targeted run, from the JSON report. |
| `--prices FILE` | None | The price history of a sign-off with `--prices`. Use the same file. |
| `--block N` | 20 | The block size of a sign-off with `--prices`. Use the same value. |

For a sign-off on stock history, the HTML report shows the full `replay` command, with `--prices` and `--block`.

The `replay` command examines the rules of the policy and the P&L reconciliation. A breach of a soft limit shows `(soft)`. Soft breaches are not failures. It does not examine the rules that you added in Python. To replay a run with your own rules, use Python:

```python
from stratsignoff import Engine, Policy, ScenarioGenerator
from stratsignoff.examples import AllInBreakout

mix = {}  # for a targeted run, copy the market mix from the JSON report
bars = ScenarioGenerator().generate(seed=0, n_bars=500, **mix)
run = Engine(AllInBreakout(), bars).run()
for rule in Policy.from_json("examples/policy.json").as_rules():
    breaches = rule.check(run.snapshots)
    if breaches:
        print(f"{rule.name}: {len(breaches)} breaches, first at bar {breaches[0].t}")
```

Result:

```text
max_drawdown<=25%: 23 breaches, first at bar 477
max_leverage<=1x: 113 breaches, first at bar 52
stop_within_1_bars: 7 breaches, first at bar 52
```

You can also put a breakpoint in `on_bar()` and examine the strategy bar by bar.

> **NOTE:** On Windows, some shells change the quotes in the `--mix` value. If this occurs, use the Python replay.

### 7.12 Write a risk policy

A policy is a JSON file that contains your risk limits. stratsignoff uses the same policy in backtests and in the pre-trade guard. This is the file `examples/policy.json`:

```json
{
  "allowed_symbols": ["AAPL", "MSFT", "SPY", "QQQ"],
  "max_order_notional": 25000,
  "max_position_notional": 50000,
  "max_gross_leverage": 1.0,
  "max_drawdown_pct": 0.25,
  "max_daily_loss_pct": 0.03,
  "require_stop": true,
  "max_stop_distance_pct": 0.10,
  "max_orders_per_day": 50,
  "forbid_naked_short_calls": true,
  "max_price_age_seconds": 60,
  "kill_switch": false
}
```

The policy has these fields:

| Field | Default | Backtest rule | Guard rule |
|---|---|---|---|
| `allowed_symbols` | `[]` (all symbols) | None | `symbol_not_allowed` |
| `max_order_notional` | 25000 | None | `max_order_notional` |
| `max_position_notional` | 50000 | None | `max_position_notional` |
| `max_gross_leverage` | 1.0 | `max_leverage<=1x` | `max_gross_leverage` |
| `max_drawdown_pct` | 0.25 | `max_drawdown<=25%` | None |
| `max_daily_loss_pct` | 0.03 | None | `daily_loss_limit` (HALT) |
| `require_stop` | `true` | `stop_within_1_bars` | `require_stop` |
| `max_stop_distance_pct` | 0.10 | None | `max_stop_distance` |
| `max_orders_per_day` | 50 | None | `order_rate` |
| `forbid_naked_short_calls` | `true` | None | `naked_short_call` |
| `max_price_age_seconds` | 60 | None | `stale_price`. With `null`, the guard does not use this rule. |
| `kill_switch` | `false` | None | `kill_switch` (HALT) |
| `candle_check` | `"warn"` | `candle_conflict`: a soft limit with `warn`, a hard limit with `enforce`, no rule with `off` | `candle_conflict`, `candle_data`. Refer to [7.20](#720-use-the-candle-check-in-each-decision). |
| `candle_min_score` | 2.0 | The score that sets a bias | The score that sets a bias |

The tool always adds the rule `no_fill_during_halt` to the backtest rules.

The policy fails closed:

- An unknown field causes the error `unknown policy fields: [...]`. Because of this, an incorrect field name cannot remove a limit.
- A `candle_check` value that is not `off`, `warn` or `enforce` causes an error. A `candle_min_score` of 0 or less also causes an error.
- The tool changes the symbols in `allowed_symbols` to uppercase.

Each policy has a fingerprint: the first 12 hexadecimal characters of the SHA-256 hash of the policy. The reports, the guard decisions and the MCP server show the fingerprint. Use it to show which policy was active.

To use a policy in Python:

```python
from stratsignoff import Policy

policy = Policy.from_json("examples/policy.json")
print(policy.fingerprint())
print([rule.name for rule in policy.as_rules()])

strict = Policy.from_dict({**policy.to_dict(), "max_drawdown_pct": 0.10})
print(strict.fingerprint() != policy.fingerprint())
```

Result:

```text
a739f781e93b
['max_drawdown<=25%', 'max_leverage<=1x', 'no_fill_during_halt', 'stop_within_1_bars', 'candle_conflict']
True
```

A `Policy` object cannot change after you make it. To change a value, make a new policy with `Policy.from_dict()`.

### 7.13 Examine one order before you send it

The pre-trade guard examines one order against the policy. It gives one of three decisions:

| Decision | Description |
|---|---|
| ALLOW | The order obeys all rules. |
| REJECT | The order does not obey one or more rules. |
| HALT | A kill switch is active: `kill_switch` or `daily_loss_limit`. Only orders that decrease risk can get ALLOW. |

The same order, portfolio and policy always give the same decision. The `stale_price` rule is different, because it uses the clock.

The guard fails closed. If the order or the portfolio has an incorrect value, or no value for a necessary field, the decision is REJECT.

An order is risk-increasing if the absolute position becomes larger, or if the position changes from long to short or from short to long. The guard uses the size, stop-loss, symbol, order-rate and kill-switch rules only for risk-increasing orders. Because of this, you can always close a position.

To examine an order from the command line:

1. Write the order to a JSON file. This is the file `examples/order_ok.json`:

   ```json
   {"symbol": "AAPL", "side": "buy", "qty": 50, "price": 200.0, "stop_price": 190.0}
   ```

2. Write the portfolio to a JSON file. This is the file `examples/portfolio.json`:

   ```json
   {"equity": 100000, "day_pnl": -500, "orders_today": 3, "positions": {"MSFT": {"qty": 40, "price": 450}}}
   ```

3. Run the `check-order` command:

   ```bash
   stratsignoff check-order --policy examples/policy.json --order examples/order_ok.json --portfolio examples/portfolio.json
   ```

   Result (exit code 0):

   ```text
   {
     "allowed": true,
     "decision": "ALLOW",
     "violations": [],
     "warnings": [],
     "risk_increasing": true,
     "candles": {
       "checked": false,
       "reason": "no bars were given"
     },
     "policy_fingerprint": "a739f781e93b"
   }
   ```

4. Run the `check-order` command with the file `examples/order_bad.json`. This order buys 400 shares at 200.0 and has no stop price:

   ```bash
   stratsignoff check-order --policy examples/policy.json --order examples/order_bad.json --portfolio examples/portfolio.json
   ```

   Result (exit code 2):

   ```text
   {
     "allowed": false,
     "decision": "REJECT",
     "violations": [
       {
         "rule": "max_order_notional",
         "message": "order notional 80,000 exceeds 25,000"
       },
       {
         "rule": "max_position_notional",
         "message": "resulting position 80,000 exceeds 50,000"
       },
       {
         "rule": "require_stop",
         "message": "a stop_price is required for risk-increasing orders"
       }
     ],
     "warnings": [],
     "risk_increasing": true,
     "candles": {
       "checked": false,
       "reason": "no bars were given"
     },
     "policy_fingerprint": "a739f781e93b"
   }
   ```

To examine orders in Python, use `PreTradeGuard`. In this example, the kill switch is on. A buy order gets HALT, but a sell order that closes the position gets ALLOW:

```python
from stratsignoff import Policy, PreTradeGuard

base = Policy.from_json("examples/policy.json")
guard = PreTradeGuard(Policy.from_dict({**base.to_dict(), "kill_switch": True}))
portfolio = {"equity": 100_000, "positions": {"AAPL": {"qty": 100, "price": 200.0}}}

for order in (
    {"symbol": "AAPL", "side": "buy", "qty": 10, "price": 200.0, "stop_price": 190.0},
    {"symbol": "AAPL", "side": "sell", "qty": 100, "price": 200.0},
):
    decision = guard.check(order, portfolio)
    print(decision.decision, [v["rule"] for v in decision.violations])
```

Result:

```text
HALT ['kill_switch']
ALLOW []
```

To also examine the candles of the stock, give its daily prices with `--prices FILE`. The option `--as-of DATE` sets the last day of the prices. Refer to [7.20](#720-use-the-candle-check-in-each-decision).

For all order fields, portfolio fields and guard rules, refer to [9.4](#94-order-fields), [9.5](#95-portfolio-fields) and [9.6](#96-guard-rules).

### 7.14 Connect the guard to your broker

An AI agent does not always obey advice. To make sure that the agent obeys the policy, do not give the agent your broker client. Give it a `GuardedBroker`. The `GuardedBroker` sends an order to the broker only when the guard gives ALLOW. It also writes each decision to an audit file in JSON Lines format.

To use a `GuardedBroker`:

1. Write a function that sends one order to your broker. The function gets the order as a dictionary.
2. Write a function that returns the portfolio at the time of the call.
3. Make a `GuardedBroker` with a guard, the two functions and the path of the audit file.
4. Give only the `GuardedBroker` to the agent.

```python
from stratsignoff import GuardedBroker, Policy, PreTradeGuard

portfolio = {"equity": 100_000, "day_pnl": 0, "orders_today": 0, "positions": {}}


def send_to_broker(order):  # replace this with the order call of your broker SDK
    print("sent to broker:", order)
    return {"status": "accepted"}


broker = GuardedBroker(
    PreTradeGuard(Policy.from_json("examples/policy.json")),
    submit=send_to_broker,
    portfolio=lambda: portfolio,
    audit_path="audit.jsonl",
)

result = broker.submit({"symbol": "AAPL", "side": "buy", "qty": 500, "price": 200.0})
print(result["decision"], [v["rule"] for v in result["violations"]])
print(result["broker_result"])
```

Result:

```text
REJECT ['max_order_notional', 'max_position_notional', 'require_stop']
None
```

The `submit()` method returns the decision and the field `broker_result`. If the order does not go to the broker, `broker_result` is `None`. Each line of the audit file has the fields `ts`, `order`, `allowed`, `decision`, `violations`, `risk_increasing`, `policy_fingerprint` and `forwarded`.

The file `examples/guarded_agent.py` sends three orders through a `GuardedBroker`:

```bash
python examples/guarded_agent.py
```

Result:

```text
  -> sent to broker: {'symbol': 'AAPL', 'side': 'buy', 'qty': 50, 'price': 200.0, 'stop_price': 190.0}
ALLOW []
REJECT ['max_order_notional', 'max_position_notional', 'require_stop']
REJECT ['symbol_not_allowed']
```

> **CAUTION:** The guard calculates the limits from the portfolio that you give it. Make sure that your portfolio function returns correct and recent values.

> **CAUTION:** The guard does not replace the risk controls of your broker. Use both.

### 7.15 Connect an AI agent with MCP

The `mcp` command starts a Model Context Protocol (MCP) server. The server uses JSON-RPC 2.0 on standard input and standard output (stdio). It uses only the Python standard library.

The server has eight tools:

| Tool | Input | Output |
|---|---|---|
| `check_order` | `order` and `portfolio`, and optional `bars` (the daily bars of the symbol or of the underlying) | The decision (ALLOW, REJECT or HALT), the violations, the warnings, the candle check and the policy fingerprint. |
| `get_policy` | None | The active policy and its fingerprint. |
| `candle_check` | `bars`, and optional `symbol` and `action` | The signals of the last 3 bars, the score, the bias and the verdict for each decision. Refer to [7.20](#720-use-the-candle-check-in-each-decision). |
| `candle_patterns` | `bars` (a list of daily bars), and optional `symbol`, `last` and `patterns` | The pattern matches of the last bars, with the signals, the confirmation and the levels. Refer to [7.19](#719-find-candlestick-patterns). |
| `pattern_info` | `name` | One pattern of the pattern book, with its rules and links. |
| `list_patterns` | Optional `family`, `direction`, `kind` and `feature` | The patterns of the pattern book. |
| `covered_call_check` | `bars`, `strike` and `expiration`, and optional `symbol`, `as_of`, `bid`, `ask`, `premium`, `contracts`, `assignment_ok`, `headlines`, `earnings`, `ex_dividend`, `dividend` and `iv` | The chance to keep the shares, the edge of holding, the verdict and the buy-to-close order. Refer to [7.23](#723-check-a-covered-call-that-you-sold-hold-or-close). |
| `spy_guide` | `bars` and `symbol` (`SPY` or `SPYX`), and optional `as_of`, `reference_bars` (the SPY bars for SPYX), `shares`, `entry_price`, `entry_date`, `stop`, `account`, `risk`, `horizon` and `headlines` | The trend rule, the regime, the timing, the entry and exit actions with their prices, what happened next on similar days, the chances, the test of the trend rule and the order. Refer to [7.24](#724-know-when-to-buy-and-when-to-sell-spy-and-spyx). |

All tools are read-only. The pattern tools read no files: the agent sends the bars in the request. No tool can change the policy. The server reads the policy one time, when it starts. Because of this, an agent cannot change a limit through the server.

To test the server without an MCP client (Linux or macOS):

1. Send two JSON-RPC messages to the server:

   ```bash
   printf '%s\n' \
     '{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-06-18"}}' \
     '{"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"check_order","arguments":{"order":{"symbol":"TSLA","side":"buy","qty":10,"price":400,"stop_price":380},"portfolio":{"equity":100000}}}}' \
     | stratsignoff mcp --policy examples/policy.json
   ```

   Result:

   ```text
   stratsignoff guard ready (policy a739f781e93b)
   {"jsonrpc": "2.0", "id": 1, "result": {"protocolVersion": "2025-06-18", "capabilities": {"tools": {"listChanged": false}}, "serverInfo": {"name": "stratsignoff-guard", "version": "0.1.0"}}}
   {"jsonrpc": "2.0", "id": 2, "result": {"content": [{"type": "text", "text": "{\"allowed\": false, \"decision\": \"REJECT\", \"violations\": [{\"rule\": \"symbol_not_allowed\", \"message\": \"TSLA is not in the allowed list\"}], \"warnings\": [], \"risk_increasing\": true, \"candles\": {\"checked\": false, \"reason\": \"no bars were given\"}, \"policy_fingerprint\": \"a739f781e93b\"}"}], "structuredContent": {"allowed": false, "decision": "REJECT", "violations": [{"rule": "symbol_not_allowed", "message": "TSLA is not in the allowed list"}], "warnings": [], "risk_increasing": true, "candles": {"checked": false, "reason": "no bars were given"}, "policy_fingerprint": "a739f781e93b"}, "isError": false}}
   ```

The first line comes from the standard error stream. Then the server gives one response line for each message. The TSLA order gets REJECT, because TSLA is not in `allowed_symbols`.

To connect an MCP client:

1. Install stratsignoff. Refer to [5.1](#51-install-from-github).
2. Find the full path of the `stratsignoff` command in your virtual environment:
   - Linux or macOS: `.venv/bin/stratsignoff`
   - Windows: `.venv\Scripts\stratsignoff.exe`
3. Add the server to the configuration file of your client, with full paths for the command and the policy file.
4. Start the server in your client.
5. Add this text to the instructions of the agent:

   ```text
   Before you place an order, call the check_order tool with the order and the portfolio.
   Place the order only if the decision is ALLOW.
   If the decision is REJECT or HALT, do not place the order. Tell the user the violations.
   ```

MCP clients use two formats for the configuration file. Use the format that your client reads. For the file name and the location, refer to the documentation of your client.

This format has an `mcpServers` object:

```json
{
  "mcpServers": {
    "stratsignoff-guard": {
      "type": "stdio",
      "command": "/full/path/to/.venv/bin/stratsignoff",
      "args": ["mcp", "--policy", "/full/path/to/policy.json"]
    }
  }
}
```

This format has a `servers` object, for example in the VS Code file `.vscode/mcp.json`. The file `examples/mcp.json` uses this format:

```json
{
  "servers": {
    "stratsignoff-guard": {
      "type": "stdio",
      "command": "/full/path/to/.venv/bin/stratsignoff",
      "args": ["mcp", "--policy", "/full/path/to/policy.json"]
    }
  }
}
```

> **CAUTION:** An MCP tool only gives advice to the agent. The agent does not always obey the advice. To make sure that the agent obeys the policy, also put a `GuardedBroker` between the agent and the broker. Refer to [7.14](#714-connect-the-guard-to-your-broker).

### 7.16 Add the sign-off to CI

The `run` command exits with code 1 when the verdict is FAIL. It also writes a JUnit XML file. Because of this, a CI job can stop a merge when a strategy does not get a PASS.

To add the sign-off to GitHub Actions:

1. Make the file `.github/workflows/signoff.yml` with this content:

   ```yaml
   name: signoff

   on:
     pull_request:

   jobs:
     signoff:
       runs-on: ubuntu-latest
       steps:
         - uses: actions/checkout@v4
         - uses: actions/setup-python@v5
           with:
             python-version: "3.12"
         - run: pip install -e .
         - name: Sign off the strategy
           run: stratsignoff run examples/my_strategy.py:MyStrategy --scenarios 20 --policy examples/policy.json --out signoff-report
         - uses: actions/upload-artifact@v4
           if: always()
           with:
             name: signoff-report
             path: signoff-report/
   ```

2. Change the strategy argument and the policy path to your values.
3. Commit the file.
4. Push the commit to GitHub.
5. In the branch protection rules, add the `signoff` job to the status checks that must pass.

The line `if: always()` uploads the reports also when the sign-off fails. The file `.github/workflows/ci.yml` of this project contains the same job, with the name `signoff-demo`.

### 7.17 Use actual price history

You can do a sign-off of a strategy on the daily history of one stock. The `run`, `demo` and `replay` commands have the option `--prices FILE`. With this option, each scenario is a block bootstrap of the history. The tool puts random 20-bar blocks of the actual bars one after the other. The same seed gives the same path.

The checklist uses a regime and an event for each bar. The tool labels each bar of the history with the function `label_history()`. The labels are relative to the volatility of the stock. σ is the median 20-bar volatility of the daily returns of the stock. Each label uses only the bar and the bars before it.

| Label | The bar gets the label when |
|---|---|
| `crash` | The 5-bar return is −2 × σ × √5 or less. |
| `rally` | The 5-bar return is +2 × σ × √5 or more. |
| `high_vol` | The 20-bar volatility is 1.5 × σ or more. |
| `bull` | The 20-bar return is +σ × √20 or more. |
| `bear` | The 20-bar return is −σ × √20 or less. |
| `sideways` | No other regime label applies. |
| `gap_up`, `gap_down` | The open is 3% or more higher, or lower, than the last close. |
| `flash_crash` | The low is 8% or more lower than the lower end of the body. |

If a bar agrees with more than one regime rule, the order of priority is `crash`, `rally`, `high_vol`, `bear`, `bull`. Daily bars cannot show a trading halt.

The targeted rounds of [7.6](#76-test-the-untested-conditions-automatically) also work on history. The regime weights of a market mix select the blocks. The event rates add gaps, halts and flash crashes to the path. The random runs use only the events of the history.

To do a sign-off on the history of a stock:

1. Get a CSV file with the daily prices of the stock. The file must have the columns `open`, `high`, `low` and `close`. The columns `date` and `volume` are optional. For a test, use the file `examples/demo_prices.csv`.
2. Run the `run` command with the option `--prices`:

   ```bash
   stratsignoff run builtin:sma_cross_with_stop --prices examples/demo_prices.csv
   ```

   Result:

   ```text
   scenarios: block bootstrap of the DEMO_PRICES daily history (300 bars, 2025-10-30 to 2026-12-23), 20-bar blocks; targeted runs add gaps, halts and flash crashes
   sma_cross_with_stop      FAIL  conditions tested  86.7%  runs 35
       - only 86.7% of market conditions tested (target 90%)
       candles: 73 of 579 orders against the candle check (soft limit)
       report: signoff-report/sma_cross_with_stop.html
   ```

   In this example, the verdict is FAIL. The demo history has no period of high volatility, so its paths cannot test the regime `high_vol`. The conditions tested are 86.7%, less than the target of 90%. The targeted rounds can select the blocks of a regime, but they cannot make a regime that is not in the history. Use a longer history, or remove these conditions from the target with `--exclude`, for example `--exclude regime:high_vol`.

3. To replay a run, use the same `--prices` and `--block` values. The HTML report shows the full `replay` command.

To do the same sign-off in Python, give a `HistoryScenarios` object to `signoff()`:

```python
from stratsignoff import HistoryScenarios, signoff
from stratsignoff.examples import SmaCrossWithStop

history = HistoryScenarios.from_csv("examples/demo_prices.csv", block=20)
print(history.regime_counts())
result = signoff(SmaCrossWithStop, generator=history)
print(result.verdict, f"{result.percent_tested():.1f}%")
print(result.source)
```

Result:

```text
{'bull': 37, 'bear': 3, 'sideways': 249, 'high_vol': 0, 'crash': 4, 'rally': 7}
FAIL 86.7%
block bootstrap of the DEMO_PRICES daily history (300 bars, 2025-10-30 to 2026-12-23), 20-bar blocks; targeted runs add gaps, halts and flash crashes
```

stratsignoff also has two functions to test a strategy on history without the checklist:

- `load_ohlcv_csv(path)` reads a CSV file with the columns `open`, `high`, `low`, `close` and an optional `volume` column. The column names can be in uppercase or lowercase. If the file has no `volume` column, the volume is 1.0.
- `block_bootstrap(history, seed, block=20, n_bars=None)` makes a new price path from random 20-bar blocks of the history. Each seed gives a different path. The path keeps the short-term structure of the history.

These paths have no regime labels and no events. Use them with the risk rules, the P&L reconciliation and the look-ahead bias test. For the checklist, use `HistoryScenarios`.

To test a strategy on bootstrap paths:

1. Get a CSV file with daily prices. For a test, make a file from the generator:

   ```bash
   python -c "from stratsignoff import ScenarioGenerator; ScenarioGenerator().generate(seed=1, n_bars=800)[['open','high','low','close','volume']].to_csv('prices.csv', index=False)"
   ```

2. Run the strategy on 5 bootstrap paths, and do the look-ahead bias test on the history:

   ```python
   from stratsignoff import (Engine, Policy, Reconciler, block_bootstrap,
                             check_lookahead, load_ohlcv_csv)
   from stratsignoff.examples import SmaCrossWithStop

   history = load_ohlcv_csv("prices.csv")
   rules = Policy.from_json("examples/policy.json").as_rules()

   for seed in range(5):
       path = block_bootstrap(history, seed, block=20, n_bars=500)
       run = Engine(SmaCrossWithStop(), path).run()
       breaches = sum(len(rule.check(run.snapshots)) for rule in rules)
       breaks = len(Reconciler().check(run))
       print(f"seed {seed}: {breaches} rule breaches, {breaks} reconciliation breaks")

   print(check_lookahead(SmaCrossWithStop(), history).summary())
   ```

   Result:

   ```text
   seed 0: 0 rule breaches, 0 reconciliation breaks
   seed 1: 0 rule breaches, 0 reconciliation breaks
   seed 2: 0 rule breaches, 0 reconciliation breaks
   seed 3: 0 rule breaches, 0 reconciliation breaks
   seed 4: 0 rule breaches, 0 reconciliation breaks
   no look-ahead bias found in 25 checkpoints
   ```

> **CAUTION:** Use only price data that you have the right to use. Do not put licensed market data in a public repository.

### 7.18 Choose a covered call for 7, 14 or 21 days

A covered call is a call option that you sell on shares that you own. One contract is for 100 shares. You get the premium immediately. If the price is higher than the strike at expiration, you sell the shares at the strike. This is assignment.

The `covered-call` command examines the stock and the option chain. It gives the best call for each tenor (7, 14 and 21 days) and the best call of all. For each choice, it gives the reasons and the risks to monitor.

The planner uses this data:

| Data | What the planner calculates | How the planner uses it |
|---|---|---|
| Daily prices | The trend from SMA20, SMA50 and SMA200. ADX for the strength of the trend. | The trend sets the target delta. |
| Daily prices | RSI(14). The performance for 1 week, 1 month, 3 months, 6 months and 1 year. | An overbought or oversold RSI changes the target delta. |
| Daily prices | The realized volatility for 20 and 60 days, and ATR(14). | The planner compares the premium with the value at the realized volatility. |
| Daily highs, lows and volume | Support levels and resistance levels. | A strike at or higher than the nearest resistance level gets a better score. |
| Daily candles | Candlestick patterns of the last 3 bars at support levels and resistance levels. | A reversal pattern at a strong level changes the target delta. |
| Option chain | Bid, ask, implied volatility, delta and open interest. | Income, chance to keep the shares, and liquidity. |
| Events | The next earnings date, the next ex-dividend date and the dividend. | A lower score for earnings in the period. A warning for early assignment. |
| Your position | The number of shares and the cost basis. | The number of contracts. The planner does not use strikes lower than the cost basis. |

#### Support levels and resistance levels

The planner uses the last 252 daily bars (one year) to find the levels:

- A swing high is a bar with the highest high of 11 bars: the bar and 5 bars on each side. A swing low is a bar with the lowest low of 11 bars.
- The planner puts the swing highs and swing lows that are near each other into one zone. The width of a zone is one ATR(14), with a minimum of 0.8% of the price.
- Each swing high or swing low in a zone is one touch. The 52-week high, the 52-week low and each volume node add one confirmation.
- A zone with a strength of 2 or more (touches plus confirmations) is a level. A level higher than the last close is a resistance level. A level lower than the last close is a support level.

#### Target delta

The planner sets a target delta from the trend. It uses 4 signals. Each signal is up (+1), down (-1) or flat (0). A difference of less than 0.05% of the price is flat.

- The price is higher than SMA20.
- SMA20 is higher than SMA50.
- SMA50 increased in the last 10 days.
- SMA50 is higher than SMA200. With less than 200 bars, the planner uses the 3-month return for this signal.

| Trend | Condition | Target delta |
|---|---|---|
| Strong uptrend | The sum of the signals is 4, and ADX is 25 or more. | 0.15 |
| Uptrend | The sum is 2 or more, and SMA50 increased. | 0.20 |
| Sideways | All other conditions. | 0.30 |
| Downtrend | The sum is -2 or less, and SMA50 decreased. | 0.35 |
| Strong downtrend | The sum is -4, and ADX is 25 or more. | 0.35 |

In a strong uptrend, a call far from the price keeps more of the increase for you. In a flat trend or a downtrend, a call nearer to the price gives more premium.

Then the planner adjusts the target delta:

- RSI 70 or more (overbought): +0.05. RSI 30 or less (oversold): -0.05.
- The price is in the top 20% of the range from the nearest support level to the nearest resistance level: +0.05. In the bottom 20%: -0.05.
- The candle check of the last 3 bars: a bearish bias +0.05, a bullish bias -0.05. Refer to [7.20](#720-use-the-candle-check-in-each-decision).
- The target delta stays between 0.10 and 0.45.

#### Score

The planner removes a call if one of these conditions is true:

- The bid is 0. You cannot sell the call.
- The delta is more than 0.50 or less than 0.05.
- The premium is less than 0.05.
- The strike is lower than your cost basis.
- The bid-ask spread is more than 50% of the mid price.
- The open interest is less than 10.

Then the planner gives each call a score from 0 to 1. The score is the weighted mean of six parts:

| Part | Weight | Description |
|---|---|---|
| `income` | 30% | The premium after fees for one year, divided by the highest value of all calls. |
| `keep` | 25% | The chance that the call expires worthless. This value comes from the option prices. |
| `trend_fit` | 20% | 1 at the target delta. 0 at a distance of 0.15 or more from the target delta. |
| `levels` | 15% | 1 if the strike is at or higher than the nearest resistance level. Less for a strike nearer to the price. 0.5 if no resistance level exists. |
| `value` | 5% | The premium compared with the Black-Scholes value at the realized volatility. |
| `liquidity` | 5% | The bid-ask spread and the open interest. |

If the earnings date is in the period of the call, the planner multiplies the score by 0.75. It does the same if the implied volatility jumps at the expiration. The planner compares the variance for each trading day from the expiration before to this expiration with the variance for each trading day before. A jump is a forward volatility of more than 1.2 × the volatility before. Weekends and market holidays have no trading, so this comparison is correct for short expirations near a holiday. A jump shows that the market expects an event, for example earnings.

For each tenor, the planner uses the nearest expiration. The difference between the expiration and the tenor has a limit. The limit is 3 days for 7 days, 4 days for 14 days and 6 days for 21 days. If no expiration is in this limit, the plan does not show that tenor.

#### Choose a covered call for the demo stock

The files `examples/demo_prices.csv` and `examples/demo_chain.csv` contain a synthetic stock, `DEMO`, on 2026-12-23. The script `examples/make_covered_call_demo.py` makes these files. The stock is not a real stock, and the quotes are not real quotes.

1. Run the `covered-call` command with the demo files and the event dates:

   ```bash
   stratsignoff covered-call --prices examples/demo_prices.csv --chain examples/demo_chain.csv --symbol DEMO --earnings 2027-01-13 --ex-dividend 2027-01-07 --dividend 0.25
   ```

   Result (exit code 0):

   ```text
   Covered call plan for DEMO on 2026-12-23
   Price 100.54 | 1 contract (100 shares) | quotes from examples/demo_chain.csv

   STOCK VIEW
     Trend          uptrend: 4 of 4 signals up, ADX 14.6
     Momentum       RSI(14) 52.0
     Performance    1W +0.5%   1M +0.1%   3M +4.6%   6M +6.3%   1Y +30.1%
     Volatility     realized 20d 14.3%, 60d 17.8% | ATR(14) 1.30 (1.3%)
     52-week range  75.55 - 102.21 (price is -1.6% from the high)
     Averages       SMA20 100.27 | SMA50 99.82 | SMA200 93.77
     Resistance     102.07 (5 touches, 52-week high)
     Support        96.00 (5 touches) | 94.66 (2 touches) | 90.50 (4 touches)
     Candles        neutral, score +0.5: Bullish Engulfing 2026-12-23 (not confirmed yet)
     Target delta   0.20 (uptrend 0.20)

   CALLS (best 3 for each tenor; * = best for the tenor, >> = best overall)
      Tenor Expiration   DTE   Strike    Bid    Ask   Fill  Delta  Keep  Yield/yr  If called  Score  Flags
   >> 7d    2026-12-31     8   103.00   0.39   0.43   0.40   0.23   78%     17.9%      +2.8%  0.695
      7d    2026-12-31     8   104.00   0.20   0.24   0.21   0.14   86%      9.2%      +3.6%  0.621  wide spread
      7d    2026-12-31     8   102.00   0.66   0.71   0.67   0.34   67%     30.1%      +2.1%  0.597
   *  14d   2027-01-08    16   104.00   0.58   0.63   0.59   0.23   78%     13.2%      +4.0%  0.668  ex-div
      14d   2027-01-08    16   105.00   0.39   0.43   0.40   0.17   84%      8.9%      +4.8%  0.660  ex-div
      14d   2027-01-08    16   103.00   0.83   0.89   0.84   0.30   71%     18.9%      +3.3%  0.593  ex-div
   *  21d   2027-01-15    23   107.00   0.71   0.76   0.72   0.20   82%     11.3%      +7.1%  0.533  earnings, ex-div
      21d   2027-01-15    23   106.00   0.91   0.97   0.92   0.24   78%     14.4%      +6.3%  0.509  earnings, ex-div
      21d   2027-01-15    23   108.00   0.54   0.59   0.55   0.16   86%      8.6%      +8.0%  0.490  earnings, ex-div

   BEST: sell 1 DEMO 2026-12-31 103 call, limit 0.40 (income about $39.35 after fees)
     Why
       - strike 103 is at or above resistance 102.07 (5 touches, 52-week high)
       - delta 0.23 is close to the target 0.20 for this uptrend
       - 78% chance (from option prices) that the call expires worthless and you keep the shares
       - premium 0.40 is 0.39% of the price in 8 days (17.9% a year after fees)
       - if the shares are called away: +2.84% (premium plus the gain to the strike)
       - implied volatility 20.9% against realized 16.1%: the premium is rich
       - bid-ask spread 9.8% of the mid price, open interest 1,928
     Watch
       - breakeven 100.15, nearest support level 96.00 (5 touches)
       - a close above 102.07 breaks the resistance: assignment becomes more likely
       - the call expires before the ex-dividend date 2027-01-07 and the earnings 2027-01-13

   NOTES
     - Filters removed 68 calls: 48 delta above the maximum, 14 no bid (you cannot sell), 6 delta below the minimum.

   Keep = chance from option prices that the call expires worthless. It is not a forecast.
   This is a research tool, not investment advice.
   ```

2. Read the parts of the plan:

   | Part | Description |
   |---|---|
   | STOCK VIEW | The trend, momentum, performance, volatility, levels, candle signals and target delta. |
   | CALLS | The best 3 calls for each tenor. `*` shows the best call for the tenor. `>>` shows the best call of all. |
   | `Fill` | The expected sale price: the mid price less 25% of the bid-ask spread. It is not less than the bid. |
   | `Keep` | The chance that the call expires worthless. This value comes from the option prices. It is not a forecast. |
   | `Yield/yr` | The premium after fees, as a percentage of the price, for one year. |
   | `If called` | Your return if assignment occurs: the premium plus the gain to the strike. |
   | `Flags` | `earnings`, `ex-div` (ex-dividend date in the period), `IV jump`, `wide spread` (more than 15% of the mid price) and `low OI` (open interest less than 100). |
   | BEST | The best call, the limit price and the income. `Why` gives the reasons. `Watch` gives the risks to monitor. |
   | NOTES | Messages about the data, and the number of calls that the filters removed. |

3. Compare the plan with your own analysis. In this example, the 52-week high is a resistance level with 5 touches. The planner chooses the 103 call for 2026-12-31. Its strike is higher than the resistance level, and its delta is near the target 0.20. The 21-day calls have the earnings date in their period. Their scores are 25% lower because of the earnings.

> **NOTE:** The 7-day tenor often has the highest yield for one year. But you must sell a new call each week, and each sale has a fee and a spread.

#### Use your cost basis

If you paid more than the price for your shares, give your cost basis. The planner then removes the strikes that are lower than your cost basis. An assignment then cannot give a loss on the shares.

1. Run the planner with a cost basis of 104:

   ```python
   from stratsignoff import pick_covered_call

   plan = pick_covered_call("examples/demo_prices.csv", "examples/demo_chain.csv", symbol="DEMO",
                            cost_basis=104, earnings="2027-01-13", ex_dividend="2027-01-07", dividend=0.25)
   for tenor, call in plan.best_by_tenor.items():
       print(f"{tenor:>2} days: {call.expiration} {call.strike:g} call at {call.fill:.2f}, "
             f"score {call.score:.3f} {call.flags}")
   print("best:", plan.best.expiration, plan.best.strike)
   ```

   Result:

   ```text
    7 days: 2026-12-31 104 call at 0.21, score 0.683 ['wide spread']
   14 days: 2027-01-08 104 call at 0.59, score 0.757 ['ex-div']
   21 days: 2027-01-15 107 call at 0.72, score 0.590 ['earnings', 'ex-div']
   best: 2027-01-08 104.0
   ```

2. Examine the result. All strikes are 104 or more. The best call is now the 104 call for 2027-01-08 (14 days). The 7-day 104 call gives a small premium.

#### Examine the order with the pre-trade guard

The planner can write the best call as an order file. Then the pre-trade guard makes sure that you own 100 shares for each call. The policy field `forbid_naked_short_calls` sets this rule. Refer to [7.13](#713-examine-one-order-before-you-send-it).

1. Run the planner with the option `--order-out`:

   ```bash
   stratsignoff covered-call --prices examples/demo_prices.csv --chain examples/demo_chain.csv --symbol DEMO --earnings 2027-01-13 --ex-dividend 2027-01-07 --dividend 0.25 --order-out cc_order.json
   ```

   The command writes this order to the file `cc_order.json`. The symbol is the OCC option symbol:

   ```json
   {"symbol": "DEMO261231C00103000", "side": "sell", "qty": 1, "price": 0.4, "asset_class": "option", "option_type": "call", "underlying": "DEMO"}
   ```

2. Write a portfolio that contains 100 shares of DEMO. This is the file `examples/portfolio_covered.json`:

   ```json
   {"equity": 50000, "day_pnl": 0, "orders_today": 0, "positions": {"DEMO": {"qty": 100, "price": 100.54}}}
   ```

3. Examine the order with this portfolio:

   ```bash
   stratsignoff check-order --order cc_order.json --portfolio examples/portfolio_covered.json
   ```

   Result (exit code 0):

   ```text
   {
     "allowed": true,
     "decision": "ALLOW",
     "violations": [],
     "warnings": [],
     "risk_increasing": true,
     "candles": {
       "checked": false,
       "reason": "no bars were given"
     },
     "policy_fingerprint": "1cfc6901b562"
   }
   ```

4. Examine the same order with the file `examples/portfolio.json`. This portfolio has no DEMO shares:

   ```bash
   stratsignoff check-order --order cc_order.json --portfolio examples/portfolio.json
   ```

   Result (exit code 2):

   ```text
   {
     "allowed": false,
     "decision": "REJECT",
     "violations": [
       {
         "rule": "naked_short_call",
         "message": "short 1 call(s) need 100 shares of DEMO; have 0"
       }
     ],
     "warnings": [],
     "risk_increasing": true,
     "candles": {
       "checked": false,
       "reason": "no bars were given"
     },
     "policy_fingerprint": "1cfc6901b562"
   }
   ```

#### Use your own data

The prices file is a CSV file with the columns `date`, `open`, `high`, `low`, `close` and an optional `volume` column. The file must have a minimum of 60 daily bars. For the 52-week levels and SMA200, use 252 bars or more.

The option chain file is a CSV file with one row for each option. Many broker exports have these columns. The column names can be in uppercase or lowercase, and can contain spaces:

| Column | Other names | Necessary |
|---|---|---|
| `expiration` | `expiry`, `expiration_date`, `exp` | Yes |
| `strike` | `strike_price` | Yes |
| `bid` and `ask` | `bid_price`, `ask_price`, `offer` | Yes. If the file has no bid and ask, the planner uses `last`. |
| `type` | `option_type`, `right`, `cp`, `call_put` | No. The planner uses only the rows that start with `C` (call). |
| `iv` | `implied_volatility` | No. A value more than 3 is a percentage. |
| `open_interest` | `openInterest`, `oi` | No |
| `volume` | | No |
| `last` | `last_price`, `mark` | No |

If you do not give an option chain, the planner uses Black-Scholes model prices. The volatility is the mean of the 20-day and 60-day realized volatility, or the value of `--iv`. The expirations are the Fridays nearest to each tenor.

When the Friday is a market holiday, the expiration is the trading day before it, for example Thursday 2026-12-31 for Friday 2027-01-01. The market calendar has the full-day holidays of the New York Stock Exchange. Model prices are estimates. Get real quotes from your broker before you trade.

> **NOTE:** After a large move of the stock, the realized volatility can be much higher than the implied volatility of the market. Then the model prices are too high. In a test on 2026-12-23, the model prices of the 7-day calls of six large stocks were 2 to 6 times the market prices.

```bash
stratsignoff covered-call --prices examples/demo_prices.csv --symbol DEMO --iv 0.22
```

#### Get live data from Yahoo Finance

The option `--ticker` gets the data from Yahoo Finance. It gets 2 years of daily prices and the call quotes for the next 45 days. It also gets the next earnings date, the next ex-dividend date and the last dividend. It uses the optional package `yfinance`.

1. Install the package `yfinance`:

   ```bash
   pip install yfinance
   ```

2. Run the planner with a ticker and your cost basis:

   ```bash
   stratsignoff covered-call --ticker AAPL --cost-basis 180
   ```

> **CAUTION:** Yahoo Finance data is for personal use only. Outside market hours, many quotes have a bid of 0, and the planner removes those calls. Run the planner when the market is open.

#### Use the Python API

`pick_covered_call` takes the same data as the command. It returns a `CoveredCallPlan`:

```python
from stratsignoff import pick_covered_call

plan = pick_covered_call("examples/demo_prices.csv", "examples/demo_chain.csv", symbol="DEMO",
                         earnings="2027-01-13", ex_dividend="2027-01-07", dividend=0.25)
print(plan.view.trend, plan.view.target_delta)
print("resistance:", [round(level.price, 2) for level in plan.view.resistance()])
print("support:", [round(level.price, 2) for level in plan.view.support()])
print("best:", plan.best.expiration, plan.best.strike, plan.best.fill)
for part, value in plan.best.components.items():
    print(f"  {part:<10} {value:.3f}")
```

Result:

```text
uptrend 0.2
resistance: [102.07]
support: [96.0, 94.66, 90.5, 89.13, 87.22, 84.16, 81.32]
best: 2026-12-31 103.0 0.4
  income     0.373
  keep       0.779
  trend_fit  0.798
  levels     1.000
  value      0.738
  liquidity  0.837
```

| Member of `CoveredCallPlan` | Description |
|---|---|
| `best` | The best call of all, as a `CallCandidate`, or `None`. |
| `best_by_tenor` | A dictionary with the best call for each tenor. |
| `candidates` | All calls that the filters did not remove, with their scores and parts. |
| `view` | The `StockView`: trend, signals, returns, volatility, levels and target delta. |
| `why()`, `watch()` | The reasons and the risks, as lists of text. |
| `report()` | The text plan that the command shows. |
| `to_dict()` | The full plan as a dictionary for JSON. |
| `order()` | The best call as an order for the pre-trade guard. |

To change the weights of the score, give `weights`, for example `weights={"keep": 0.40, "income": 0.15}`. The planner divides the score by the sum of the weights.

#### Options of the covered-call command

| Option | Default | Description |
|---|---|---|
| `--prices FILE` | | The CSV file with daily prices. You must give this option or `--ticker`. |
| `--chain FILE` | | The CSV file with option quotes. Without this option, the planner uses model prices. |
| `--ticker SYMBOL` | | Get prices, quotes and events from Yahoo Finance. |
| `--symbol SYMBOL` | The file name | The stock symbol for the plan and the order. |
| `--as-of DATE` | The last date in the prices | The date of the analysis. The planner does not use prices after this date. |
| `--tenors N [N ...]` | `7 14 21` | The days to expiration to examine. |
| `--shares N` | `100` | The number of shares that you own. The plan has one contract for each 100 shares. |
| `--cost-basis PRICE` | | Your cost for each share. The planner removes strikes lower than this price. |
| `--earnings DATE` | | The next earnings date, YYYY-MM-DD. |
| `--ex-dividend DATE` | | The next ex-dividend date, YYYY-MM-DD. |
| `--dividend AMOUNT` | `0` | The dividend for each share. |
| `--rate RATE` | `0.04` | The risk-free rate, as a decimal. |
| `--iv VOLATILITY` | Realized volatility | The volatility for model prices, as a decimal. |
| `--fee AMOUNT` | `0.65` | The commission for each contract. |
| `--max-delta DELTA` | `0.50` | The highest delta that the planner uses. |
| `--min-open-interest N` | `10` | The lowest open interest that the planner uses. |
| `--top N` | `3` | The number of calls to show for each tenor. |
| `--json FILE` | | Write the full plan, with all calls and scores, to a JSON file. |
| `--order-out FILE` | | Write the best call as an order file for `check-order`. |
| `--no-candles` | | Do not use candlestick patterns for the target delta. |

> **CAUTION:** The planner does not give investment advice. A covered call does not protect you from a large decrease of the price. The premium is your only protection. Examine the quotes with your broker before you send an order.

### 7.19 Find candlestick patterns

A candlestick shows the open, the high, the low and the close of one bar. A candlestick pattern is a group of one or more candles that traders read as a signal. Examples are the hammer, the bullish engulfing pattern and the morning star.

stratsignoff has a pattern book. The pattern book is a knowledge graph of 108 candlestick and price-action patterns in 16 families. Each pattern has its rules, its signal, its prior trend, an example, an image and links to related patterns. The `candles` command uses the pattern book:

| Command | What it does |
|---|---|
| `stratsignoff candles info NAME` | Shows one pattern: the signal, the rules, the confirmation and the links. |
| `stratsignoff candles list` | Lists the patterns. Filters select a family, a direction, a kind, a role or a feature. |
| `stratsignoff candles scan` | Finds the patterns in the last bars of your prices. |
| `stratsignoff candles stats` | Measures how each pattern worked on your prices. |
| `stratsignoff candles export` | Writes a reference page, an image of each pattern and the graph files. |

The `candles` command does not change a strategy, a policy or an order. A pattern is context, not a forecast.

![The 108 patterns of the pattern book](docs/patterns/cheat-sheet.svg)

#### The pattern book

The pattern book is the file `src/stratsignoff/data/candle_patterns.json`. It contains the classic patterns of candlestick charts and newer price-action setups, for example the hikkake and the J-hook. For 59 of the 61 pattern functions of the TA-Lib library, the book has a pattern with the same idea. The rules of stratsignoff are independent, so the matches can be different from TA-Lib.

Each pattern has these fields:

| Field | Description |
|---|---|
| `id`, `name`, `aliases` | The identifier, the name and other names. A search accepts all three. |
| `family` | One of 16 families, for example `doji`, `stars` or `price_action`. |
| `candles` | The number of candles. For some patterns, the number changes from match to match. |
| `direction`, `kind` | The signal: `bullish`, `bearish` or `neutral`, and `reversal`, `continuation`, `breakout`, `momentum` or `indecision`. |
| `role` | `signal`, or `shape` for one candle without a trend rule. |
| `prior_trend` | `up`, `down` or `any`. Refer to "Prior trend" in [3](#3-terms). |
| `rules`, `confirm` | The rules in plain words, and a confirmation rule if it is not the default. |
| `features` | The parts of a candle that the rules use, for example `long_lower_shadow` or `gap`. |
| `example` | Candles that show the pattern. The tests find each pattern in its example. |
| `talib`, `note`, `contested` | The TA-Lib function with the same idea, a note, and a flag for a disputed signal. |

Links between the patterns make the graph:

| Link | Description | Example |
|---|---|---|
| `opposite` | The mirror pattern, with the opposite signal. | Hammer and Shooting Star |
| `same_shape` | The same candles. The prior trend sets the signal. | Hammer and Hanging Man |
| `variant_of` | A stricter form of the linked pattern. | Takuri Line is a variant of Hammer. |
| `contains` | The pattern ends with the linked pattern. | Bullish Harami Cross contains a Doji. |
| `confirms` | The linked pattern plus one candle that confirms it. | Three Inside Up confirms Bullish Harami. |
| `builds_on` | The pattern starts from the linked pattern. | Bullish Hikkake builds on Inside Bar. |
| `similar_to` | A related shape or signal. | Piercing Pattern and Above the Stomach |

The graph also connects each pattern to its family, to its signal and to the parts of a candle. The parts are the open, the high, the low, the close, the real body, the two shadows and the range. This graph shows the Harami family and its links:

```mermaid
flowchart LR
  doji["Doji"]
  bullish_harami["Bullish Harami"]
  bearish_harami["Bearish Harami"]
  bullish_harami_cross["Bullish Harami Cross"]
  bearish_harami_cross["Bearish Harami Cross"]
  homing_pigeon["Homing Pigeon"]
  three_inside_up["Three Inside Up"]
  three_inside_down["Three Inside Down"]
  matching_low["Matching Low"]
  inside_bar["Inside Bar"]
  bullish_harami <-->|opposite| bearish_harami
  bullish_harami_cross <-->|opposite| bearish_harami_cross
  three_inside_up <-->|opposite| three_inside_down
  bullish_harami_cross -->|variant of| bullish_harami
  bearish_harami_cross -->|variant of| bearish_harami
  homing_pigeon -->|variant of| bullish_harami
  bullish_harami_cross -->|contains| doji
  bearish_harami_cross -->|contains| doji
  three_inside_up ==>|confirms| bullish_harami
  three_inside_down ==>|confirms| bearish_harami
  inside_bar -. similar .- bullish_harami
  inside_bar -. similar .- bearish_harami
  matching_low -. similar .- homing_pigeon
  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d
  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827
  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151
  class bullish_harami,bullish_harami_cross,homing_pigeon,three_inside_up bull
  class bearish_harami,bearish_harami_cross,three_inside_down bear
  class doji,matching_low,inside_bar other
```

For 4 patterns, tests disagree with the classic signal. Examples are the three-line strike and the last engulfing bottom. The book marks these patterns as contested and gives a note with the source. The covered-call planner does not use contested patterns.

The reference page [`docs/candlestick-patterns.md`](docs/candlestick-patterns.md) shows an image, the rules and the links of each pattern.

#### Show one pattern

1. Run `candles info` with the id, the name or another name of the pattern:

   ```bash
   stratsignoff candles info morning star
   ```

   Result (exit code 0):

   ```text
   Morning Star
     Signal        bullish reversal (3 candles, role: signal)
     Family        Stars
     Prior trend   down
     TA-Lib        CDLMORNINGSTAR
     Features      long body, star, midpoint

   A long red candle, a small body that gaps lower, then a green candle that closes higher than the middle of the first body. A three-session bottom.

   Rules
     1. The prior trend is down.
     2. Candle 1 is red with a long body.
     3. Candle 2 has a short body, and its body is at or lower than the close of candle 1.
     4. Candle 3 is green and closes higher than the middle of the body of candle 1.

   Confirmation: The next close is higher than the last close of the pattern.

   Links
     opposite       Evening Star
     stricter form  Morning Doji Star
     similar to     Unique Three River
   ```

2. To list the patterns of one family, run `candles list` with a filter:

   ```bash
   stratsignoff candles list --family stars
   ```

   Result (exit code 0):

   ```text
   10 of 108 patterns
     Pattern                           Signal                  Candles  Trend Family
     Morning Star                      bullish reversal              3  down  Stars
     Evening Star                      bearish reversal              3  up    Stars
     Morning Doji Star                 bullish reversal              3  down  Stars
     Evening Doji Star                 bearish reversal              3  up    Stars
     Bullish Doji Star                 bullish reversal              2  down  Stars
     Bearish Doji Star                 bearish reversal              2  up    Stars
     Bullish Abandoned Baby            bullish reversal              3  down  Stars
     Bearish Abandoned Baby            bearish reversal              3  up    Stars
     Bullish Tri-Star                  bullish reversal              3  down  Stars
     Bearish Tri-Star                  bearish reversal              3  up    Stars
   ```

Upper case and lower case do not change the search. If no pattern has the name, the command shows the nearest names and gives the exit code 1. The other filters of `candles list` are `--direction`, `--kind`, `--role` and `--feature`, for example `--feature long_lower_shadow`.

#### Find patterns in your prices

1. Run the scan on the demo stock of [7.18](#choose-a-covered-call-for-the-demo-stock):

   ```bash
   stratsignoff candles scan --prices examples/demo_prices.csv --symbol DEMO --last 10
   ```

   Result (exit code 0):

   ```text
   Candlestick scan of DEMO: 300 bars to 2026-12-23
   Short-term trend at the last bar: flat (close against its 10-bar average and the close 5 bars before)
   Last candle: Bullish Closing Marubozu, Bullish Engulfing

   Signals in the last 10 bars (newest first):
     Date        Pattern                           Signal                  Bars  Confirmed At level
     2026-12-23  Bullish Engulfing                 bullish reversal           2  -
     2026-12-18  Southern Doji                     bullish reversal           1  yes
     2026-12-18  Hammer                            bullish reversal           1  yes
     2026-12-16  Three Outside Down                bearish reversal           3  no        resistance 102.07
     2026-12-15  Bearish Engulfing                 bearish reversal           2  yes       resistance 102.07
     2026-12-14  Northern Doji                     bearish reversal           1  yes       resistance 102.07
     2026-12-11  Bearish Harami Cross              bearish reversal           2  yes       resistance 102.07

   Summary: 3 bullish and 4 bearish signals. Latest: Bullish Engulfing on 2026-12-23.
   Confirmed = the next close moved in the signal direction. '-' = no next bar yet.
   A pattern is context, not a forecast. Measure it on this stock: stratsignoff candles stats
   ```

2. Read the columns of the table:

   | Column | Description |
   |---|---|
   | `Date` | The date of the last candle of the match. |
   | `Pattern` | The name of the pattern. A `*` shows a contested pattern. |
   | `Signal` | The direction and the kind of the pattern. |
   | `Bars` | The number of candles in the match. |
   | `Confirmed` | `yes` if the next close moved in the signal direction, `no` if not. `-` if there is no next bar yet. |
   | `At level` | The strong support level or resistance level that the pattern touches. |

3. Compare the signals with the chart. In this example, four bearish signals touch the resistance level 102.07 from 2026-12-11 to 2026-12-16. On 2026-12-23, a bullish engulfing pattern is the last signal. It has no confirmation yet.

The scan obeys these rules:

- A match uses only the bars up to its last candle. The prior trend comes from the bar before the first candle. A test cuts the prices at many bars and compares the matches.
- When two matches end on the same bar, the scan keeps the more specific match. For example, a bullish harami cross hides the bullish harami and the doji of the same bar.
- For each signal, the scan finds the levels from the prices up to its last candle. The method is the same as in [7.18](#support-levels-and-resistance-levels).
- A bearish pattern touches a resistance level when its high is in the zone of the level. A bullish pattern touches a support level when its low is in the zone.
- The table shows signals only. To also show shapes, add `--all`. The line `Last candle` always shows all the matches of the last bar.

#### Measure the patterns on your prices

A pattern that worked on one stock does not always work on a different stock. The `stats` command measures each pattern on your prices.

1. Run the statistics on the demo stock:

   ```bash
   stratsignoff candles stats --prices examples/demo_prices.csv --symbol DEMO --top 8
   ```

   Result (exit code 0):

   ```text
   Pattern statistics of DEMO: 300 bars to 2026-12-23
   Move measured over 5 bars from the close of the last candle.
   Base rate (all bars): up 59.7%, down 40.3%, average size 1.76%.

   Pattern                           Signal                   Count  Hits  Hit rate    Base    Edge  Avg move      z
   Southern Doji                     bullish reversal             6     6    100.0%   59.7%  +40.3%    +2.14%   2.01
   Bullish Key Reversal              bullish reversal             9     8     88.9%   59.7%  +29.2%    +1.90%   1.79
   Bearish Engulfing                 bearish reversal             7     5     71.4%   40.3%  +31.1%    -1.30%   1.68
   Bullish Belt Hold                 bullish reversal             6     5     83.3%   59.7%  +23.7%    +1.78%   1.18
   Tweezer Top                       bearish reversal             5     3     60.0%   40.3%  +19.7%    -0.45%   0.90
   Bullish Engulfing                 bullish reversal             8     6     75.0%   59.7%  +15.3%    +1.19%   0.88
   Bearish Harami                    bearish reversal             6     3     50.0%   40.3%   +9.7%    -0.14%   0.48
   Last Engulfing Top                bearish reversal            11     5     45.5%   40.3%   +5.1%    +0.33%   0.35
   ... 13 more patterns in the JSON output.

   Neutral patterns (size of the next move against the base size):
     Outside Bar                        58 matches  average size 1.82% (base 1.76%)
     Spinning Top                       26 matches  average size 1.68% (base 1.76%)
     Doji                               23 matches  average size 1.66% (base 1.76%)
     Inside Bar                         47 matches  average size 1.65% (base 1.76%)
     Short Green Candle                  7 matches  average size 1.62% (base 1.76%)

   Patterns with 1 to 4 usable matches: 23. Patterns with no match: 51.
   Edge = hit rate minus base rate. A z value under 2 is weak evidence, and many patterns tested
   together make some high values by chance. Past behavior does not promise future behavior.
   ```

2. Read the columns of the table:

   | Column | Description |
   |---|---|
   | `Count` | The number of matches with a full measurement period. |
   | `Hits` | The number of matches after which the close moved in the signal direction. |
   | `Hit rate` | The hits divided by the count. |
   | `Base` | The percentage of all bars with a move in the same direction over the same period. |
   | `Edge` | The hit rate minus the base rate, in percentage points. |
   | `Avg move` | The mean change of the close over the period. |
   | `z` | The binomial z value of the edge. A value less than 2 is weak evidence. |

The period starts at the close of the last candle and has `--horizon` bars (default 5). With `--confirm`, the period starts at the close of the next candle, and only for the matches that the next candle confirmed.

The base rate prevents a false result in a trend. For example, in an uptrend, most bullish patterns have a high hit rate, because most bars increase. The edge shows if the pattern did better than a random bar.

> **CAUTION:** A small number of matches gives an unstable result. When you test 108 patterns together, some patterns get a high z value by chance. Matches that are near each other share bars, so the z value is too high. Use the statistics as a first filter only.

#### Export the reference page, the images and the graph

1. Run the `export` command:

   ```bash
   stratsignoff candles export --out pattern-book
   ```

   Result (exit code 0):

   ```text
   wrote 108 pattern cards to pattern-book/patterns
   wrote pattern-book/patterns/cheat-sheet.svg
   wrote pattern-book/candlestick-patterns.md
   wrote pattern-book/candle-knowledge-graph.json
   wrote pattern-book/candle-knowledge-graph.mmd
   wrote pattern-book/candle-knowledge-graph.dot
   ```

2. Open the files:

   | File | Content |
   |---|---|
   | `candlestick-patterns.md` | The reference page: an image, the rules, the confirmation and the links of each pattern. GitHub shows its Mermaid graphs. |
   | `patterns/ID.svg` | An image of each pattern, made from its example. |
   | `patterns/cheat-sheet.svg` | All the images on one sheet. |
   | `candle-knowledge-graph.json` | The graph as nodes and edges, for graph tools and AI agents. |
   | `candle-knowledge-graph.mmd` | The graph in Mermaid format. |
   | `candle-knowledge-graph.dot` | The graph in Graphviz DOT format, with one cluster for each family. |

The files in the folder `docs/` come from the command `stratsignoff candles export --out docs`.

To add or change a pattern:

1. Edit the pattern in `src/stratsignoff/data/candle_patterns.json`. Give it an example.
2. Add a rule with the same id to the `_RULES` table in `src/stratsignoff/candles.py`.
3. Run the tests. One test finds each pattern in its example. One test compares the matches on cut prices.
4. Run `stratsignoff candles export --out docs` to make the reference page and the images again.

#### Get prices from Yahoo Finance

The option `--ticker` of `scan` and `stats` gets 2 years of daily prices from Yahoo Finance. It uses the optional package `yfinance`:

```bash
stratsignoff candles scan --ticker MSFT
```

> **CAUTION:** Yahoo Finance data is for personal use only.

#### Use candle signals in the covered-call planner

The covered-call planner of [7.18](#718-choose-a-covered-call-for-7-14-or-21-days) uses the candle check of [7.20](#720-use-the-candle-check-in-each-decision). The bias of the candle check changes the target delta:

- A bearish bias gives +0.05. A decrease is more probable, so a strike nearer to the price gives more premium.
- A bullish bias gives -0.05. A strike farther from the price keeps more of a rise for you.
- No bias: no change. The candle check does not count contested patterns, or signals that the next close did not confirm.
- The `Candles` line of the report shows the counted signals first, with the signal of the highest weight at the start.
- The option `--no-candles` removes this step.

This example shows the target delta of the demo stock on two dates:

```python
from stratsignoff import analyze_stock

for day in ("2026-12-15", "2026-12-23"):
    view = analyze_stock("examples/demo_prices.csv", symbol="DEMO", as_of=day)
    print(day, view.target_delta, view.target_reasons)
```

Result:

```text
2026-12-15 0.3 ['uptrend 0.20', 'price near resistance +0.05', 'candles bearish: Northern Doji 2026-12-14 at resistance 102.07 +0.05']
2026-12-23 0.2 ['uptrend 0.20']
```

On 2026-12-15, a northern doji and a bearish harami cross touch the resistance level 102.07. The bias is bearish, and the target delta increases by 0.05. On 2026-12-23, the bullish engulfing pattern touches no strong level. The score is less than 2, so the target delta does not change.

#### Use the pattern API

```python
from stratsignoff import pattern_book, pattern_signals, pattern_stats, scan_candles

book = pattern_book()
print(len(book), "patterns,", len(book.links), "links")
print([(link, p.name) for link, p in book.related("hammer")])
print([p.name for p in book.select(feature="gap", direction="bullish", kind="continuation")])

scan = scan_candles("examples/demo_prices.csv", symbol="DEMO", last=10)
signal = scan.latest("bearish")
print(signal.name, signal.date, signal.at_level, signal.confirmed)

table = pattern_signals("examples/demo_prices.csv")
print(table.shape, int(table["bullish_engulfing"].sum()))
stats = pattern_stats("examples/demo_prices.csv", horizon=10)
print(stats.ranked()[0].name)
```

Result:

```text
108 patterns, 142 links
[('opposite', 'Shooting Star'), ('same shape', 'Hanging Man'), ('stricter form', 'Takuri Line'), ('similar to', 'Dragonfly Doji')]
['Mat Hold', 'Rising Window', 'Upside Tasuki Gap', 'Upside Gap Three Methods', 'Bullish Side-by-Side White Lines']
Three Outside Down 2026-12-16 resistance 102.07 False
(300, 108) 9
Bearish Harami
```

| Name | Description |
|---|---|
| `pattern_book()` | The pattern book. `find()`, `select()`, `related()`, `ancestors()` and `uses()` query the graph. `graph()`, `to_mermaid()` and `to_dot()` export it. |
| `scan_candles()` | The matches of the last bars, as a `CandleScan` with `matches`, `signals()`, `latest()`, `report()` and `to_dict()`. |
| `pattern_stats()` | The statistics of each pattern, as a `PatternStats` with `rows`, `ranked()`, `to_frame()` and `report()`. |
| `pattern_signals()` | A `DataFrame` with one True/False column for each pattern, for your own research. |
| `CandleRules` | The thresholds of the rules, for example `CandleRules(doji_body=0.05)`. |
| `example_prices()`, `pattern_svg()`, `export_book()` | The example of a pattern, its image, and all the files of the export. |

#### Options of the candles command

| Option | Commands | Default | Description |
|---|---|---|---|
| `--prices FILE` | `scan`, `stats` | | The CSV file with daily prices. You must give this option or `--ticker`. |
| `--ticker SYMBOL` | `scan`, `stats` | | Get 2 years of daily prices from Yahoo Finance. |
| `--symbol SYMBOL` | `scan`, `stats` | The file name | The stock symbol for the report. |
| `--as-of DATE` | `scan`, `stats` | The last date in the prices | The last date to use, YYYY-MM-DD. |
| `--pattern NAME [NAME ...]` | `scan`, `stats` | All patterns | Find only these patterns. |
| `--json FILE` | `scan`, `stats` | | Also write the full result to a JSON file. |
| `--last N` | `scan` | `30` | The number of bars in the table. The value 0 shows all bars. |
| `--all` | `scan` | | Also show shapes in the table. |
| `--no-levels` | `scan` | | Do not find support levels and resistance levels. |
| `--horizon N` | `stats` | `5` | The number of bars from the signal to the measured close. |
| `--confirm` | `stats` | | Start the period at the close of the confirmation candle. |
| `--min-count N` | `stats` | `5` | The minimum number of matches for a pattern in the table. |
| `--top N` | `stats` | `20` | The number of patterns in the table. |
| `--json` | `info`, `list` | | Show JSON. |
| `--family`, `--direction`, `--kind`, `--role`, `--feature` | `list` | | Show only the patterns that agree with the filter. |
| `--out DIR` | `export` | `pattern-book` | The output folder. |

> **CAUTION:** Candlestick patterns do not predict prices. Books and tests often disagree about a pattern. Measure a pattern on your own prices before you use it in a strategy.

### 7.20 Use the candle check in each decision

The candle check uses the pattern book in each stock decision. It reads the signals of the last 3 bars. It gives a verdict for the decision: AGREE, CONFLICT or NEUTRAL. stratsignoff uses the same candle check in these places:

| Place | What the candle check does | Refer to |
|---|---|---|
| `stratsignoff candles check` | Shows the signals, the score, the bias and the verdict for each decision. | This section |
| Pre-trade guard | Adds a warning to an order against the candles, or rejects the order. | [Use the candle check in the pre-trade guard](#use-the-candle-check-in-the-pre-trade-guard) |
| MCP server | The tool `candle_check`, and the optional `bars` of the tool `check_order`. | [7.15](#715-connect-an-ai-agent-with-mcp) |
| Backtests and sign-offs | Records the candle check on each order that increases the risk. A rule counts the orders against the candles. | [Use the candle check in a strategy and in a sign-off](#use-the-candle-check-in-a-strategy-and-in-a-sign-off) |
| Strategies | `ctx.candles` gives the candle check on the current bar. | [Use the candle check in a strategy and in a sign-off](#use-the-candle-check-in-a-strategy-and-in-a-sign-off) |
| Covered-call planner | A bias changes the target delta by 0.05. | [7.19](#use-candle-signals-in-the-covered-call-planner) |

#### How the check works

1. The candle check finds the signals of the last 3 bars: the decision bar and the 2 bars before it. It does not use shapes or neutral signals.
2. The candle check gives each signal a weight:
   - A confirmed signal: 1.
   - A signal on the decision bar, without a confirmation bar: 0.5.
   - A signal at a strong support level or a strong resistance level: the weight × 2.
   - A contested pattern, or a signal that the next close did not confirm: 0.
3. Signals of one direction that share a candle are one event. Only the highest weight of the event counts.
4. The score is the bullish weight minus the bearish weight. A score of +2 or more gives a bullish bias. A score of −2 or less gives a bearish bias.
5. The verdict compares the bias with the direction of the decision:

| Decision | Direction | AGREE | CONFLICT |
|---|---|---|---|
| `buy` (shares) | Bullish | Bullish bias | Bearish bias |
| `sell` (shares) | Bearish | Bearish bias | Bullish bias |
| `sell-call` | Bearish | Bearish bias | Bullish bias |
| `buy-call` | Bullish | Bullish bias | Bearish bias |
| `buy-put` | Bearish | Bearish bias | Bullish bias |
| `sell-put` | Bullish | Bullish bias | Bearish bias |

With no bias, the verdict is NEUTRAL. The candle check uses only the bars up to the decision bar. It uses at least 30 daily bars. With fewer bars, it gives an error.

#### Examine a decision from the command line

1. Run `candles check` with the prices, the date and the decision:

   ```bash
   stratsignoff candles check --prices examples/demo_prices.csv --symbol DEMO --as-of 2026-12-15 --action buy
   ```

   Result (exit code 2):

   ```text
   Candle check of DEMO on 2026-12-15 (close 101.51)
   Short-term trend: up. Nearest strong levels: support 96.00, resistance 102.07.

   Signals of the last 3 bars (newest first):
     Date        Pattern                         Signal                Confirmed  At level            Weight  Status
     2026-12-15  Bearish Engulfing               bearish reversal      -          resistance 102.07        1  same event
     2026-12-14  Northern Doji                   bearish reversal      yes        resistance 102.07        2  counted
     2026-12-11  Bearish Harami Cross            bearish reversal      yes        resistance 102.07        2  counted

   Score -4.0 (bullish 0, bearish 4): BEARISH. A bias needs 2 or more.

   Decision: Buy shares -> CONFLICT
     - the candles are bearish (score -4.0), so the bullish action goes against them
     - Northern Doji 2026-12-14 at resistance 102.07: bearish reversal, weight 2 (confirmed, at resistance 102.07)
     - Bearish Harami Cross 2026-12-11 at resistance 102.07: bearish reversal, weight 2 (confirmed, at resistance 102.07)

   What the pattern book says:
     Bearish Engulfing: After a rise, a red body covers the full body of the green candle before it. Sellers took control from buyers.
       On these prices before this signal: 6 matches, 4 closed lower 5 bars later (67%, base 39%).
     Northern Doji: A doji after a rise. It warns that the rise can stop.
       On these prices before this signal: 12 matches, 2 closed lower 5 bars later (17%, base 40%).
     Bearish Harami Cross: A bearish harami with a doji as candle 2. It shows more indecision than a plain harami.
       On these prices before this signal: 2 matches, 0 closed lower 5 bars later (0%, base 40%).
   Weight: 1 for a confirmed signal, 0.5 before its confirmation bar, x2 at a strong level.
   Signals that share a candle and a direction count as one event.
   The candle check is context, not a forecast. It is not investment advice.
   ```

2. Examine the exit code. The code 2 is CONFLICT. The code 0 is AGREE or NEUTRAL. Without `--action`, the report shows the verdict of each decision, and the code is 0.

The `candles check` command has these options:

| Option | Default | Description |
|---|---|---|
| `--prices FILE` or `--ticker SYMBOL` | (necessary) | The daily prices. For `--ticker`, install the package `yfinance`. |
| `--symbol SYMBOL` | The file name | The symbol in the report. |
| `--as-of DATE` | The last date | The decision date. The candle check uses only the bars up to this date. |
| `--action ACTION` | All decisions | `buy`, `sell`, `sell-call`, `buy-call`, `buy-put` or `sell-put`. |
| `--min-score N` | 2.0 | The score that sets a bias. |
| `--recent N` | 3 | The number of bars of signals, with the decision bar. |
| `--json FILE` | None | Also write the full result to a JSON file. |

#### Use the candle check in Python

```python
from stratsignoff import candle_check

check = candle_check("examples/demo_prices.csv", symbol="DEMO", as_of="2026-12-15")
print(check.score, check.bias)
print({action: check.verdict(action) for action in ("buy", "sell-call", "sell-put")})
print(check.lead().label())
```

Result:

```text
-4.0 bearish
{'buy': 'CONFLICT', 'sell-call': 'AGREE', 'sell-put': 'CONFLICT'}
Northern Doji 2026-12-14 at resistance 102.07
```

`candle_check()` returns a `CandleCheck` object. It has `score`, `bias`, `evidence` (the signals and their weights), `verdict(action)`, `reasons(action)`, `lead()`, `report()` and `to_dict()`. For many dates of one stock, use `CandleTimeline`. It finds the patterns one time, and `check(t)` gives the candle check on bar `t`.

#### Use the candle check in the pre-trade guard

The policy field `candle_check` sets the mode of the guard:

| Mode | Order against the candles | No bars given |
|---|---|---|
| `off` | The guard does not use the candle check. | The guard does not use the candle check. |
| `warn` (default) | ALLOW, with the warning `candle_conflict`. | The guard does not use the candle check. |
| `enforce` | REJECT, with the violation `candle_conflict`. | REJECT, with the violation `candle_data`. |

The guard examines only orders that increase the risk. Give the daily bars of the symbol, or of the underlying of an option. A put has the opposite direction of a call. The guard does not read files: give the bars as a table or as a list.

```python
from stratsignoff import Policy, PreTradeGuard, prices_until

bars = prices_until("examples/demo_prices.csv", "2026-12-15")
order = {"symbol": "DEMO", "side": "buy", "qty": 10, "price": 101.5, "stop_price": 97.0}
portfolio = {"equity": 100000}

for mode in ("warn", "enforce"):
    guard = PreTradeGuard(Policy(candle_check=mode, max_price_age_seconds=None))
    decision = guard.check(order, portfolio, bars=bars)
    print(mode, decision.decision, [v["rule"] for v in decision.violations],
          [w["rule"] for w in decision.warnings])
```

Result:

```text
warn ALLOW [] ['candle_conflict']
enforce REJECT ['candle_conflict'] []
```

From the command line, add `--prices FILE` to `check-order`. For `GuardedBroker`, give a function that returns the bars of a symbol: `GuardedBroker(guard, submit, portfolio, bars=lambda symbol: my_bars[symbol])`.

#### Use the candle check in a strategy and in a sign-off

A strategy can read the candle check of the current bar with `ctx.candles`. Before bar 30, the candle check is NEUTRAL and has no signals. This strategy opens no long position against the candles:

```python
from stratsignoff import signoff
from stratsignoff.examples import SmaCrossWithStop


class CandleFilter(SmaCrossWithStop):
    name = "sma_cross_candle_filter"

    def on_bar(self, ctx):
        if ctx.position == 0 and ctx.candles.verdict("buy") == "CONFLICT":
            return  # no new long position against the candles
        super().on_bar(ctx)


result = signoff(CandleFilter, scenarios=5, targeted_rounds=0)
print(result.verdict, result.candle_summary())
```

Result:

```text
PASS {'rule': 'candle_conflict', 'soft': True, 'min_score': 2.0, 'orders': 47, 'conflicts': 0, 'runs_with_conflict': 0}
```

The policy adds the rule `candle_conflict`. With `candle_check` `warn`, the rule is a soft limit: the report counts the orders against the candles, but they do not cause a FAIL. With `enforce`, the rule is a hard limit. The engine records the candle check on each order that increases the risk, in the snapshot fields `candle_verdict`, `candle_score` and `candle_signal`.

> **CAUTION:** The candle check is context, not a forecast. Before you use it to block orders, measure the patterns on the prices of your stock with `candles stats`.

### 7.21 Test every feature on the prices of your stocks

The stock tests are an acceptance test of stratsignoff. They run every command, every option and the Python functions on the daily prices and the option quotes of real stocks. Then they check each result. Examples of checks:

- Each option expiration is a trading day.
- Each fill is between the bid price and the mid price.
- The candle check on prices that stop at a date gives the same result as the candle check with `--as-of` at that date.
- A replay gives the same failures as the sign-off.
- The `--ticker` options give the same result as the same data in files.

The tests are in eight groups:

| Group | Features |
|---|---|
| `g1` | Prices, stock view, support levels, resistance levels, and the covered-call planner with all its options |
| `g2` | The candle check and the `candles` commands |
| `g3` | The pre-trade guard with all its rules, `GuardedBroker` and the MCP server |
| `g4` | Sign-off, demo and replay on the history of each stock, the backtest engine and the checks |
| `g5` | The pattern book |
| `g6` | Paper trading: replays of the theories with result checks, and the `paper` commands |
| `g7` | The call check of a sold covered call with all its options, its events and the test of its chances on past dates |
| `g8` | The SPY guide on the whole history of SPY and SPYX: the rule table on many past dates, all options, the command, the order, the MCP tool, an independent test of the trend rule and the test of its chances on past dates |

The stock tests are not in this repository. They are in a separate private repository. If you have access to it, clone it into the folder `stock_tests/` of this repository:

```bash
git clone https://github.com/harishmandapaka/Stratsignoff_stock_tests.git stock_tests
```

Then do the steps in `stock_tests/README.md`. The file `.gitignore` of this repository includes the folder `stock_tests/`. Thus Git does not add the private tests to this public repository.

The run on 2026-12-23 had 164 feature runs and 2,730 checks for MSFT, AMD, GOOGL, AVGO, CRDO and ARM. That run found 5 defects. The [CHANGELOG](CHANGELOG.md) lists the corrections.

#### The contract of the stock tests

The CI of this repository cannot run the private stock tests. To make sure that a change of this repository does not break them, the file `tests/stock_test_contract.json` lists what the stock tests use from the package:

| Part | Examples |
|---|---|
| Imported names | `check_covered_call`, `pick_covered_call`, `PaperAccount` |
| Keyword arguments | `pick_covered_call(tenors=...)`, `check_covered_call(premium=...)` |
| Command options | `call-check --premium`, `candles stats --horizon` |
| Attributes of the results, each with its class | `CallCheck.prob_above` |
| Fields of the JSON output | `best_by_tenor`, `decision` |
| Texts of the output | `already at or above`, `at least 100 shares` |

The unit test `tests/test_stock_test_contract.py` checks the package against this list. When a pull request removes or renames an item of the list, the test fails, and the message names the item. Then `CI passed` is red, and the pull request cannot merge. To change such an item:

1. Change the stock tests in the private repository.
2. In the root folder of this repository, run `python stock_tests/make_contract.py`. It writes `tests/stock_test_contract.json` again.
3. Commit the new contract with your change, in one pull request.

The contract holds names only, never market data.

> **CAUTION:** The data of the stock tests comes from Yahoo Finance. It is for personal use only. Do not put it in a public repository.

### 7.22 Test your theories with paper trading

Paper trading uses virtual accounts with no money. You put orders into an account, and the account fills them at market prices. stratsignoff can also run your theories each trading day. Each theory puts its orders into its own account, and a journal records its assessments. After some weeks, the scorecard shows if each theory was correct.

No order goes to a broker. The accounts are JSON files on your computer.

| Part | What it does |
|---|---|
| Virtual account | Cash, stock and option positions, market and limit orders, protective stops, option expiration and assignment, fees and slippage. An independent check compares the cash and the positions with the fills. |
| Pre-trade guard | Each order goes through the guard of the risk policy, with the candle check. The account keeps the rejected orders and their reasons. |
| Theories | `candles` (the candle check), `covered_call` (the covered-call planner) and `strategy` (a stratsignoff strategy). Each theory has its own account. |
| Journal | Each assessment and its result: a direction for a number of bars, a covered call that expires worthless, or a trade from the entry to the exit. |
| Scorecard | For each theory: the hit rate against the base rate, the average result, and the predicted chance that a call expires worthless against the actual share. |

#### The theories

| Type | Assessment | Orders |
|---|---|---|
| `candles` | Each day with a candle bias: the price moves in the bias direction in `horizon` bars. | Buys when the candle check is bullish. Sells after `horizon` bars, at the stop, or when the candles become bearish. With `allow_short`, it also sells short. |
| `covered_call` | Each call that it sells: the call expires worthless. The chance comes from the option prices. | Buys 100 shares with a stop, then sells the best call of the planner. At expiration, the shares can be called away. Then the theory buys them again. |
| `strategy` | Each position, from the entry to the exit. | Runs the strategy on the history of each symbol, and follows its position. Each symbol gets an equal part of the account. |

The orders of the theories stay inside the limits of the policy. When it is necessary, a theory makes the order smaller, or moves the stop nearer to the price. After a stop, a theory waits `cooldown` bars (default 5) before it buys the same symbol again.

#### Replay past days

A replay runs the daily cycle on each trading day of a period. It uses daily prices in files, and it uses only the bars up to each day. Use a replay to try a configuration before you start the daily run.

1. Run the replay of the demo configuration. The demo data is in the folder `examples/paper_data/`:

   ```bash
   stratsignoff paper run --config examples/paper_demo.json --replay 2026-12-01 2026-12-23 > replay.log
   ```

2. Show the report:

   ```bash
   stratsignoff paper status --config examples/paper_demo.json
   ```

   Result:

   ```text
   # Paper trading report

   Virtual accounts without money. Not investment advice.

   | Theory | Start | Last day | Days | Equity | Return | Max drawdown | Buy-and-hold | Fills | Rejected orders |
   |---|---|---|---|---|---|---|---|---|---|
   | candle-swing | 2026-12-01 | 2026-12-23 | 17 | 100,000.00 | +0.00% | 0.00% | +0.71% | 0 | 0 |
   | covered-calls | 2026-12-01 | 2026-12-23 | 17 | 100,044.97 | +0.04% | 0.16% | +0.71% | 4 | 0 |
   | sma-trend | 2026-12-01 | 2026-12-23 | 17 | 98,988.79 | -1.01% | 1.26% | +0.71% | 7 | 0 |

   ## Scorecard of the assessments

   | Theory | Kind | Assessments | Scored | Hits | Hit rate | Base rate | Average result | Predicted keep |
   |---|---|---|---|---|---|---|---|---|
   | candle-swing | direction | 4 | 3 | 2 | 67% | 40% | +0.56% |  |
   | covered-calls | covered_call | 2 | 1 | 1 | 100% |  |  | 78% |
   | sma-trend | trade | 2 | 1 | 0 | 0% |  | -1.18% |  |

   Hit rate: the share of scored assessments that were correct. Base rate: the share of all windows of the same length that moved in the same direction (a theory with an edge has a hit rate above the base rate). Predicted keep: the mean chance, from option prices, that the calls expire worthless; the hit rate of covered calls is the actual share.

   ## candle-swing: positions

   No positions.

   ## covered-calls: positions

   - DEMO: 100 at 99.83 (since 2026-12-02), stop 91.84
   - DEMO261231C00102000: -1 at 0.19 (since 2026-12-18)

   ## sma-trend: positions

   - DEMO: 488 at 101.59 (since 2026-12-11), stop 97.79
   ```

The hit rate is the share of the scored assessments that were correct. The base rate is the share of all periods of the same length that moved in the same direction. A theory with an edge has a hit rate that is higher than the base rate. A short period proves little: wait for many assessments before you trust a theory.

#### Put orders into an account

The `paper` commands put one order into an account. The default account is `manual`. A market order fills at the last price. Each order goes through the pre-trade guard.

1. Buy 100 shares with a stop:

   ```bash
   stratsignoff paper order --config examples/paper_demo.json --symbol DEMO --side buy --qty 100 --stop 95
   ```

   Result:

   ```text
   P000001  FILLED  buy 100 DEMO at 100.56
   account manual: cash 89,943.99, equity 99,997.99
   ```

2. Sell the best covered call of the planner:

   ```bash
   stratsignoff paper sell-call --config examples/paper_demo.json --symbol DEMO
   ```

   Result:

   ```text
   best call: 2026-12-31 103 (7-day, delta 0.23, keep 78%)
   P000002  FILLED  sell 1 DEMO261231C00103000 at 0.40
   account manual: cash 89,983.34, equity 99,996.34
   ```

3. Show the account, its last fills and the result of the check:

   ```bash
   stratsignoff paper status --config examples/paper_demo.json --account manual
   ```

   Result:

   ```text
   {
     "name": "manual",
     "start": "2026-12-23",
     "last": "2026-12-23",
     "days": 1,
     "start_cash": 100000.0,
     "equity": 99996.34,
     "return": -3.7e-05,
     "max_drawdown": 0.0,
     "fills": 2,
     "orders": 2,
     "rejected": 0,
     "realized": 0.0,
     "fees": 0.65,
     "positions": {
       "DEMO": 100.0,
       "DEMO261231C00103000": -1.0
     }
   }
     2026-12-23  DEMO                        100 at     100.56  market
     2026-12-23  DEMO261231C00103000          -1 at       0.40  option quotes
   check: OK
   ```

An order that the guard rejects does not fill. The command shows the violations, and gives the exit code 2.

The `paper` command has these commands:

| Command | Description |
|---|---|
| `paper run` | Runs the theories. With `--once`: one cycle now. With `--replay FROM TO`: each trading day of the period. With no option: each trading day after `run_at`, until you push Ctrl+C. |
| `paper status` | Shows the report: the accounts, the scorecard and the positions. With `--account NAME`: one account, its last fills, its open orders and the check. |
| `paper order` | Puts a stock order: `--symbol`, `--side buy` or `sell`, `--qty`, and optional `--stop` and `--limit`. |
| `paper sell-call` | Sells a covered call: the best call of the planner, or the call of `--strike` and `--expiration`. |
| `paper close` | Closes one position (a stock or an OCC option symbol) at the last price. |
| `paper cancel` | Cancels an open limit order or a pending order: `--id`. |

All `paper` commands have the option `--config FILE`. The order commands also have `--account NAME` (default `manual`) and `--as-of DATE` (for prices in files).

#### Run it each trading day

1. Install the package `yfinance`:

   ```bash
   pip install yfinance
   ```

2. Copy the file `examples/paper.json` to `paper.json`. Edit the watchlist, the policy and the theories.
3. Start the daily run. The run does one cycle each trading day at `run_at` (16:15 New York time), after the market close:

   ```bash
   stratsignoff paper run --config paper.json
   ```

4. Keep the command running. To stop it, push Ctrl+C.
5. Each day, read the file `paper/report.md`, or run `stratsignoff paper status --config paper.json`.

You can also use a scheduler in place of the loop. Run `stratsignoff paper run --config paper.json --once` each weekday after 16:15 New York time. For example, use this crontab line on Linux or macOS:

```text
20 16 * * 1-5 cd /path/to/your/folder && stratsignoff paper run --config paper.json --once
```

A second run on the same day does nothing. The cycle also processes the accounts of manual orders: their stops, limit orders and expirations.

#### Configuration

This is the file `examples/paper.json`:

```json
{
  "dir": "paper",
  "watchlist": ["MSFT", "AMD", "GOOGL", "AVGO", "CRDO", "ARM"],
  "data": {"source": "yahoo"},
  "policy": {"max_order_notional": 60000, "max_position_notional": 60000, "max_gross_leverage": 1.0,
             "require_stop": true, "max_stop_distance_pct": 0.10, "candle_check": "warn"},
  "account": {"cash": 100000, "fee_per_share": 0.0, "fee_per_contract": 0.65, "slippage_bps": 2.0,
              "option_spread": 0.10, "fill": "next_open"},
  "run_at": "16:15",
  "theories": [
    {"name": "candle-swing", "type": "candles", "horizon": 5, "position_pct": 0.10, "stop_atr": 2.0, "cooldown": 5},
    {"name": "covered-calls", "type": "covered_call", "cash": 300000, "tenors": [7, 14, 21], "stop_pct": 0.08,
     "cooldown": 5, "model_vol_ratio": 0.6},
    {"name": "sma-trend", "type": "strategy", "strategy": "builtin:sma_cross_with_stop"}
  ]
}
```

| Field | Description |
|---|---|
| `dir` | The folder of the accounts, the journal, the report and the log. The path is relative to the current folder. |
| `watchlist` | The symbols of the theories. A theory can have its own `watchlist`. |
| `data` | `{"source": "yahoo"}` for daily prices, quotes and events from Yahoo Finance. `{"source": "csv", "folder": "..."}` for files: `SYMBOL.csv`, and optional `chains/SYMBOL_chain.csv` and `events.json`. The folder is relative to the configuration file. |
| `policy` | The risk policy: the fields of [7.12](#712-write-a-risk-policy), or the name of a policy file. |
| `account` | The start cash, the fees, the slippage, the spread of model option prices and the fill rule of the theories (`next_open` or `close`). A theory can have its own `cash`. |
| `run_at` | The time of the daily run, New York time. |
| `theories` | The theories: `name`, `type` and the parameters of the type. |

The theories have these parameters:

| Type | Parameter | Default | Description |
|---|---|---|---|
| `candles` | `horizon` | 5 | The bars of the assessment and of the position. |
| `candles` | `position_pct` | 0.10 | The part of the equity for each position. |
| `candles` | `stop_atr` | 2.0 | The stop distance in ATR. |
| `candles` | `min_score` | 2.0 | The score that sets a bias. |
| `candles` | `allow_short` | `false` | Also sell short when the candles are bearish. |
| `covered_call` | `tenors` | `[7, 14, 21]` | The tenors of the planner. |
| `covered_call` | `shares` | 100 | The shares to own for each symbol. |
| `covered_call` | `stop_pct` | 0.08 | The stop of the shares, below the price. |
| `covered_call` | `model_vol_ratio` | 0.6 | Without quotes: the volatility of the model prices is this ratio × the realized volatility. |
| `strategy` | `strategy` | `builtin:sma_cross_with_stop` | The strategy: `builtin:name`, `file.py:ClassName` or `package.module:ClassName`. |
| All | `cooldown` | 5 | The bars to wait after a stop before a new position in the same symbol. |
| All | `trade` | `true` | With `false`, the theory records its assessments, but puts no orders. |

#### How orders fill

| Order | Fill |
|---|---|
| Market order of a theory | At the open of the next bar, with the slippage (`"fill": "next_open"`). With `"fill": "close"`: at the close of the decision bar. |
| Manual market order | At the last price, with the slippage. |
| Limit order (stock) | At once if the price is at the limit or better. If not, the order stays open until a bar reaches the limit. The fill is at the limit, or at the open if the bar opens past the limit. |
| Stop | When a bar reaches the stop: at the stop, or at the open if the bar opens past the stop. |
| Option | At the quotes of the day: to sell, the mid price minus 0.25 × the spread. Without quotes: a Black-Scholes price, with the spread `option_spread`. |
| Expiration | At the close of the expiration day. A short call in the money is assigned: the shares go at the strike price. Other options settle at their intrinsic value. |
| Short call without shares | The account buys back the call at the ask price, on the same day. |

> **CAUTION:** Paper results are not actual results. The fills, the quotes and the model prices are estimates. The data of Yahoo Finance is for personal use only.

### 7.23 Check a covered call that you sold: hold or close

You sold a covered call, and the expiration is near. The call check answers three questions for any stock. You give the stock, the strike and the expiration:

1. What is the chance that the price ends at or below the strike? Then you keep the shares and the whole premium. What is the chance of assignment?
2. On average, is it better to hold the call to expiration, or to buy it back (close it) now?
3. At which stock price does the answer change?

```bash
stratsignoff call-check --ticker MSFT --strike 460 --expiration 2026-12-31
```

`--ticker` reads the prices, the option quotes, the earnings date, the dividend and the recent headlines from Yahoo Finance. It needs the package `yfinance` (`pip install yfinance`). You can also give your own files: refer to [Use your own data](#use-your-own-data-1).

#### How the check works

The chance of assignment comes from three sources:

| Source | What it uses | Chance in the example |
|---|---|---|
| Market | The implied volatility of your call, from the mid of its bid and ask. The chance is N(d2) of the Black-Scholes model. A wide quote (more than 20% of the mid), for example of a call deep in the money, gives no usable volatility. Then the check uses the at-the-money call of the same expiration. | 61.8% |
| History | The moves of the stock over the same number of trading days in the last 500 days. The average drift is removed: the history gives the size of the moves, not their direction. | 63.8% |
| Blend | 60% market and 40% history (`--market-weight`). | 62.6% |
| View | Five parts, each from -1 to +1: trend (35%), momentum of 5 days (15%), candle check of the pattern book (20%), a strong support or resistance level between the price and the strike (15%), and the tone of the headlines (15%). The view moves the blend by at most 0.25 standard deviations of the move to expiration. | 63.2% |

The check then compares two values for each share:

- **Cost to close now**: the ask of the call plus the fee.
- **Expected value of the call at expiration**: the average of max(price - strike, 0), with the final chance.

When the cost to close is more than the expected value, holding is better on average (the edge of holding is positive).

The verdict:

| Verdict | When |
|---|---|
| `CLOSE` | The chance of assignment is 50% or more (`--close-prob`), and you want to keep the shares. Buy the call back, or roll it. |
| `HOLD, ASSIGNMENT OK` | The chance of assignment is 50% or more, but you accept to sell the shares at the strike (`--assignment-ok`). You keep the whole premium in both cases. |
| `TAKE PROFIT` | Closing now keeps 80% or more of the premium (`--take-profit`). The rest is small for the risk. |
| `HOLD, WATCH` | The chance of assignment is 35% (`--watch-prob`) to 50%. The report gives the close trigger: the price at which the chance reaches 50% one day later. |
| `HOLD` | The chance of assignment is less than 35%. |

For `CLOSE` and `TAKE PROFIT` with quotes, the check also gives up to three roll ideas: later calls (up to 35 days after your expiration) with the same or a higher strike, a net credit, and a chance of assignment of 35% or less. It never uses an expiration on or after the next earnings date.

The check also warns you about events before the expiration:

- an earnings date;
- an ex-dividend date with a dividend that is more than the time value of the call. Then early assignment on the day before the ex-dividend date is likely.

#### Example: the MSFT 460 call of 2026-12-31

On 2026-12-28, MSFT closed at 463.73. You sold the 460 call of 2026-12-31 for 9.50. You want to keep the shares:

```bash
stratsignoff call-check --ticker MSFT --strike 460 --expiration 2026-12-31 --premium 9.50 --names MSFT Microsoft
```

Result (on 2026-12-28; the values change with each quote):

```text
Call check for MSFT 2026-12-31 460 call on 2026-12-28
Price 463.73 | 3 calendar days (3 trading days) left | 1 contract | call 6.90 bid / 7.35 ask (quotes)

CLOSE: 37% chance to keep the shares and the whole premium, 63% chance of assignment at 460

Chance that the price ends above the strike (assignment):
  market (implied volatility 29.6%, implied from the mid)   61.8%
  history (500 past 3-day moves)                            63.8%
  blend                                                     62.6%
  with the view (tilt +0.07)                                63.2%

View (each part from -1 to +1; + favours a higher price):
  trend     +0.00 x 0.35  sideways (mixed signals (2 up, 2 down), ADX 22)
  momentum  +0.25 x 0.15  5-day return +2.6% (+0.5 standard deviations), RSI 48
  candles   +0.00 x 0.20  candles neutral
  levels    +0.00 x 0.15  no strong level between the price and the strike
  news      +0.20 x 0.15  5 headlines in 7 days: 3 positive, 2 negative

Hold or close (for each share; x100 for your position):
  cost to close now (ask + fee)              7.36
  expected value of the call at expiration   7.43
  edge of holding                           -0.07  (-7 for the position)
  premium received 9.50: closing now keeps +2.14 (23% of the premium)
  time value left 3.39 | intrinsic value 3.73 | delta 0.63
  close trigger: the price 463.73 is already at or above the close trigger 459.94

Verdict: CLOSE
  - the chance of assignment is 63%, at or above your limit 50%, and you want to keep the shares: buy the call back, or roll it
  - holding is worth -0.07 a share on average against closing now (the expected value of the call is more than the cost to close)

Headlines (5 counted, tone +0.20):
  - 2026-12-29 Microsoft CEO pours cold water on Wall Street’s biggest bet
  + 2026-12-28 Microsoft Corp. (MSFT) Surged as Azure Acceleration Calms AI Spending Fears
  + 2026-12-28 Better-Than-Expected Earnings Reaffirm Growth Prospects in Microsoft Corp. (MSFT)
  + 2026-12-28 Microsoft Corporation (MSFT): Accelerating Backlog and Enterprise Demand Reaffirm AI Monetization Th
  - 2026-12-28 Microsoft’s Satya Nadella warns AI era could mirror the Renaissance: Genius amid plagues and bloody 

Notes:
  - No later call (up to 35 days, before earnings) gives a credit with at most 35% chance of assignment: a roll costs money, so compare it with a plain close.
  - Roll ideas leave out the expirations on or after the earnings date 2027-01-27.
  - The view moves the chance by at most 0.25 standard deviations of the move to expiration; the blend is 60% market and 40% history.

A research tool, not investment advice. The chances are estimates, not promises.
```

How to read the result:

- The chance to keep the shares and the whole premium is 37%. The chance of assignment is 63%. Each source gives approximately the same chance.
- The cost to close (7.36 for each share, 736 for the contract) is approximately the expected value of the call (7.43). On average, holding and closing give the same result. Thus the decision depends on the shares: if you want to keep them, close the call (`CLOSE`). If you accept to sell them at 460, add `--assignment-ok`. Then the verdict is `HOLD, ASSIGNMENT OK`.
- The 470 call of the same date gives `HOLD`: 71% chance to keep the shares.
- No roll before the earnings date of 2027-01-27 gives a credit with a chance of assignment of 35% or less. A roll would cost money.

The command writes the buy-to-close order for the pre-trade guard:

```bash
stratsignoff call-check --ticker MSFT --strike 460 --expiration 2026-12-31 --order-out close.json
stratsignoff check-order --order close.json --portfolio examples/portfolio.json
```

#### Use your own data

```bash
stratsignoff call-check --prices msft.csv --chain msft_chain.csv --symbol MSFT \
    --strike 460 --expiration 2026-12-31 --news msft_news.json --earnings 2027-01-27
```

- `--prices`: daily prices, as for the covered-call planner.
- `--chain`: call quotes with the columns `expiration`, `strike`, `bid` and `ask`. Without a chain, give the quote of your call with `--bid` and `--ask`. Without both, the check uses a Black-Scholes estimate.
- `--news`: a JSON file (a list of objects with `title` and `time`) or a text file with one headline on each line. A headline counts when its title has one of the `--names` (default: the symbol, and with `--ticker` also the company name) and its date is in the last 7 days (`--news-days`).

#### Use the call check in Python

```python
from stratsignoff import check_covered_call

c = check_covered_call("msft.csv", chain="msft_chain.csv", symbol="MSFT", strike=460, expiration="2026-12-31",
                       premium=9.50, headlines=["Microsoft surges as Azure accelerates"], names=["MSFT", "Microsoft"])
print(c.verdict, round(c.prob_keep, 3), round(c.hold_edge, 2))
print(c.report())
order = c.order()            # buy-to-close order for check-order
data = c.to_dict()           # all values, for JSON
```

AI agents can use the same check with the MCP tool `covered_call_check` ([7.15](#715-connect-an-ai-agent-with-mcp)).

#### Options of the call-check command

| Option | Default | Description |
|---|---|---|
| `--strike` | required | The strike of the call that you sold. |
| `--expiration` | required | The expiration of the call, `YYYY-MM-DD`. |
| `--ticker` | none | Read the prices, the quotes, the events and the headlines from Yahoo Finance. |
| `--prices`, `--chain`, `--symbol` | none | Your own data, and the symbol for the report and the order. |
| `--as-of` | last date of the prices | The date of the check. Later prices are not used. |
| `--bid`, `--ask` | from the chain | The quote of your call now. Give both or neither. |
| `--premium` | none | The premium that you received for each share. The report shows the share of the premium that closing keeps. |
| `--contracts` | 1 | The contracts that you sold. |
| `--assignment-ok` | off | You accept to sell the shares at the strike. |
| `--news`, `--no-news`, `--names`, `--news-days` | headlines of Yahoo Finance, 7 days | The headlines for the tone. |
| `--earnings`, `--ex-dividend`, `--dividend` | from Yahoo Finance | The events before the expiration. |
| `--rate`, `--iv`, `--fee` | 0.04, none, 0.65 | The risk-free rate, the volatility when the quote gives none, and the fee for each contract. |
| `--close-prob`, `--watch-prob`, `--take-profit` | 0.50, 0.35, 0.80 | The limits of the verdicts. |
| `--market-weight` | 0.6 | The weight of the market chance in the blend. |
| `--no-candles` | off | Do not use the candle check in the view. |
| `--json`, `--order-out` | none | Write the full check, or the buy-to-close order, to a JSON file. |

Exit code: 0 for a hold verdict, 2 for `CLOSE` or `TAKE PROFIT`, and 1 for an error.

#### How good are the chances?

A test on 756 past cases (MSFT, AMD, GOOGL, AVGO, CRDO and ARM; 42 dates of 2026; strikes at the price, 3% and 6% above it; about one week to expiration; model prices from the realized volatility) compared the chance with the result:

| Chance of assignment | Cases | Average chance | Share assigned |
|---|---|---|---|
| 0% to 10% | 39 | 7% | 15% |
| 10% to 20% | 84 | 15% | 17% |
| 20% to 30% | 160 | 26% | 26% |
| 30% to 40% | 189 | 35% | 32% |
| 40% to 50% | 188 | 46% | 43% |
| 50% to 60% | 96 | 52% | 47% |

The chances agree with the results within approximately 5 points, except below 10%: large moves are more frequent than the model expects. In this test, the view did not make the chances better than the blend, so its effect is small by design. Past headlines were not available for the test.

> **CAUTION:** The chances are estimates, not promises. The tone of headlines comes from words in titles; it is a weak signal. The model uses European options; an early assignment before an ex-dividend date is possible. This is not investment advice.

### 7.24 Know when to buy and when to sell SPY and SPYX

The SPY guide is only for two funds that follow the S&P 500:

| Symbol | Fund | Prices since |
|---|---|---|
| `SPY` | SPDR S&P 500 ETF Trust | 1993 |
| `SPYX` | SPDR S&P 500 Fossil Fuel Reserves Free ETF: the S&P 500 without the companies that own fossil fuel reserves | 2015 |

For one date, the guide answers three questions:

1. You have no position. Do you buy now, buy on a pullback, buy half, or wait? At which price?
2. You hold the fund. Do you hold, hold and watch, sell a part (trim), or sell? Which prices change the answer?
3. What happened next in the history of the fund, on the days that were like this day?

```bash
stratsignoff spy-guide --ticker SPY
stratsignoff spy-guide --ticker SPYX
```

`--ticker` reads the whole daily history of the fund and recent market headlines from Yahoo Finance. The history has the adjusted close, so the returns include the dividends. For SPYX, the guide also reads SPY. `--ticker` needs the package `yfinance` (`pip install yfinance`). You can also give your own files: refer to [Use your own data](#use-your-own-data-2).

The guide does not accept other symbols. A different symbol gives an error.

#### The rules

The guide uses three rules that are well known for the S&P 500. It tests them on the history of the fund.

| Rule | Definition |
|---|---|
| Trend rule | The rule goes IN after a close more than 1% above the 200-day average (`--band`). It goes OUT after a close more than 1% below the 200-day average. Between the two lines, the state does not change. Thus a price near the 200-day average does not cause many trades. |
| Regime | `uptrend`: the rule is IN, and the 50-day average is at or above the 200-day average. `turning up`: IN, and the 50-day average is below. `turning down`: OUT, and the 50-day average is at or above. `downtrend`: OUT, and the 50-day average is below. |
| Timing | `dip`: an RSI(2) of 10 or less. `extended`: an RSI(14) of 70 or more, or a close 3 ATR or more above the 50-day average. `normal`: all other days. |

The entry action, if you have no position:

| Action | When | What to do |
|---|---|---|
| `BUY` | Uptrend, timing `dip` or `normal`, and the close is at or above the 200-day average. | Buy. Pay at most the close + 0.25 ATR. |
| `BUY ON PULLBACK` | Uptrend, timing `extended`. | Buy in the zone near the 20-day average. The guide gives the share of similar past days on which the price came down to the zone within 10 trading days. |
| `BUY HALF` | The rule is IN, but the 50-day average is below the 200-day average, or the close is below the 200-day average. | Buy half now, and the other half later. |
| `WAIT` | The rule is OUT. | Do not buy. Buy after a close above the 200-day average + 1%. |

The exit action, if you hold the fund:

| Action | When |
|---|---|
| `SELL` | A close is at or below your stop (`--stop`). Or the rule is OUT, and the close is below the 200-day average. |
| `TRIM` | An RSI(14) of 75 or more, and a close 3.5 ATR or more above the 50-day average. Sell about 25%, and keep the rest. |
| `HOLD, WATCH` | The rule is OUT, but the close is again above the 200-day average (inside the band). Or the rule is IN, and the close is below the 50-day average, or at or below the protective stop. The protective stop is 3 ATR below the highest close (`--trail-atr`), and not lower than the trend exit. |
| `HOLD` | All other days. |

#### The evidence

Each guide gives the evidence of the history of the fund. It uses only the prices up to the date of the guide:

- **What happened next**: the share of days with a higher close, and the median return, 5, 20 and 60 trading days later. The guide shows all days and the days with the same regime and timing. If fewer than 30 past days have the same regime and timing, it uses the days with the same regime, or all days.
- **Chance of a higher close** in 20 trading days (`--horizon`): the share of the similar past days. A bounded view moves this chance by at most 0.10 standard deviations. The view has four parts, each from -1 to +1: the 3-month momentum (30%), the candle check of the pattern book (25%), a strong support or resistance level within 1 ATR (20%), and the tone of the headlines (25%).
- **Chances to touch a level**: a close below the trend exit, a close above the re-entry line, a low at the protective stop, and a low in the buy zone. The guide measures the distance in ATR, and counts the similar past days on which the price went that far.
- **Test of the trend rule**: the yearly return, the maximum drawdown, the time in the market and the trades of the trend rule, against buy and hold. Each trade costs 0.05% (`--cost`). Cash earns nothing (`--cash-rate`).

For SPYX, the history is short. Thus the guide also uses the SPY history before the first SPYX price (2015-12-01). The chances pool the SPYX days and the SPY days by their number of days. The guide also shows the trend rule of SPY on the same date, and the correlation and the beta of SPYX against SPY. If SPY and SPYX are in a different state, the guide gives a warning.

#### Example: SPY on 2026-12-28

```bash
stratsignoff spy-guide --ticker SPY --account 100000
```

Result (on 2026-12-28; the headlines are not shown):

```text
SPY guide on 2026-12-28: close 738.58
SPDR S&P 500 ETF Trust | 8,532 days of prices from 1993-01-29 | returns with dividends (adjusted close)

SPY on 2026-12-28: entry WAIT, exit HOLD, WATCH; 65% chance of a higher close in 20 trading days

Trend and timing:
  trend rule  OUT since 2026-11-19: the close is 0.2% above the 200-day average 737.40
  regime      turning down (50-day average 737.95 at or above the 200-day average)
  timing      normal: RSI(2) 72, RSI(14) 56, close +0.1 ATR from the 50-day average (ATR 11.42)
  high        -5.2% from the highest close of 52 weeks 779.09

If you have no position: WAIT
  - the trend rule is OUT since 2026-11-19: buy again after a close above 744.77 (the 200-day average + 1%)
  - the 50-day average is still at or above the 200-day average: the break can be short
  - a close above 744.77 within 20 trading days: 88% of the similar past days

If you hold it: HOLD, WATCH
  - the trend rule is OUT since 2026-11-19, but the close is back above the 200-day average 737.40, inside the band: if you still hold, sell after a close below 737.40; the rule is IN again after a close above 744.77

What happened next (SPY history from 1993-01-29; share of days up, median return; days of the 20-day results):
                                              5 days         20 days         60 days
  all days (8,313)                      59% up +0.4%    65% up +1.4%    71% up +3.6%
  same regime and timing (351)          60% up +0.7%    65% up +1.9%    75% up +6.1%
  worst 10% of the 20-day results: all days -4.5%, same -5.6%

Chance of a higher close in 20 trading days:
  history (regime and timing, 351 days)   65.2%
  with the view (tilt +0.06)              65.5%

View (each part from -1 to +1; + favours a higher price):
  momentum  -0.16 x 0.30  3-month return -3.5% (-0.3 standard deviations)
  candles   +0.00 x 0.25  candles neutral
  levels    +0.00 x 0.20  strong support and strong resistance within 1 ATR
  news      +0.42 x 0.25  12 headlines in 7 days: 5 positive, 0 negative

Test of the trend rule on SPY (1993-11-11 to 2026-12-28, cost 0.05% a trade, cash earns 0.0% a year):
                 yearly return  max drawdown  in market  trades  winning
  trend rule              8.4%        -22.5%        74%      49      45%
  buy and hold           10.7%        -55.2%       100%       1        -

Notes:
  - The results of the days overlap (each day starts a new window), so the days are not independent results.
  - The trend rule protects against long falls (refer to the test of the trend rule); it is not a forecast of the next days.
  - No size: the entry action is WAIT.

Settings: band 1.0%, protective stop 3 ATR, horizon 20 days. A research tool, not investment advice. The chances are estimates, not promises.
```

How to read the result:

- On 2026-11-19, a close went more than 1% below the 200-day average. Since then, the trend rule is OUT. Thus the entry action is `WAIT`: buy after a close above 744.77.
- The close (738.58) is again above the 200-day average (737.40). Thus, if you still hold SPY, the exit action is `HOLD, WATCH`, not `SELL`. Sell after a close below 737.40.
- On 88% of the similar past days, a close above the re-entry line came within 20 trading days.
- Days like this day had a higher close 20 trading days later in 65% of cases. That is the same as all days. The trend rule does not forecast the next weeks. It protects against long falls: since 1993, its maximum drawdown was -22.5%, against -55.2% for buy and hold. Its yearly return was lower: 8.4% against 10.7%.

For SPYX on the same date, the guide gives the same actions (`WAIT`, `HOLD, WATCH`), a chance of 67% from 343 past days (100 SPYX days and 243 SPY days before 2015-12-01), and the correlation 0.997 against SPY. SPYX trades about 110,000 shares a day. Thus the guide tells you to use limit orders.

With `--account`, the guide gives the size of a new position for `BUY`, `BUY HALF` and `BUY ON PULLBACK`. The size loses at most 1% of the account (`--risk`) at the stop. The stop is 3 ATR below the buy price, but not lower than the trend exit. `--order-out` writes the order (the buy, or the sell of your shares for `SELL` and `TRIM`) for the pre-trade guard:

```bash
stratsignoff spy-guide --ticker SPY --account 100000 --order-out buy.json
stratsignoff check-order --order buy.json --portfolio examples/portfolio.json
```

#### Use your own data

```bash
stratsignoff spy-guide --prices spy.csv
stratsignoff spy-guide --prices spyx.csv --reference spy.csv --news news.json
stratsignoff spy-guide --prices spy.csv --shares 100 --entry-price 650 --entry-date 2026-06-01 --stop 700
```

- `--prices`: daily prices with the columns `date`, `open`, `high`, `low`, `close`, and optional `adj_close` and `volume`. Without `adj_close`, the returns do not include the dividends. The guide needs at least 260 days. The longer the history, the better the evidence.
- The symbol comes from `--symbol`, or from the file name (`spy.csv` or `spyx.csv`).
- `--reference`: the SPY prices, for SPYX.
- `--news`: headlines, as for the call check. A headline counts when its title has a market word, for example "S&P", "stocks" or "Wall Street" (`--names`).
- `--shares`, `--entry-price`, `--entry-date` and `--stop` describe your position. The protective stop uses the highest close since `--entry-date` (default: the last 63 days).

#### Use the SPY guide in Python

```python
from stratsignoff import spy_guide, fetch_spy_data

prices, reference, headlines = fetch_spy_data("SPYX")     # needs yfinance; reference: the SPY prices
g = spy_guide(prices, symbol="SPYX", reference=reference, headlines=headlines, account=100_000)
print(g.entry_action, g.exit_action, round(g.prob_up, 3))
print(g.buy_zone, g.exit_below, g.enter_above, g.protective_stop)
print(g.report())
order = g.order()            # the buy, or the sell of your shares, for check-order
data = g.to_dict()           # all values, for JSON
```

AI agents can use the same guide with the MCP tool `spy_guide` ([7.15](#715-connect-an-ai-agent-with-mcp)).

#### Options of the spy-guide command

| Option | Default | Description |
|---|---|---|
| `--ticker` | none | `SPY` or `SPYX`: read the whole history and the headlines from Yahoo Finance. For SPYX, also SPY. |
| `--prices`, `--symbol`, `--reference` | none | Your own data, the symbol (`SPY` or `SPYX`) and the SPY prices for SPYX. |
| `--as-of` | last date of the prices | The date of the guide. Later prices are not used. |
| `--shares`, `--entry-price`, `--entry-date`, `--stop` | none | Your position. A close at or below `--stop` gives `SELL`. |
| `--account`, `--risk` | none, 0.01 | The size of a new position: at most this share of the account lost at the stop. |
| `--horizon` | 20 | The trading days of the chances. |
| `--band` | 0.01 | The band around the 200-day average. |
| `--trail-atr` | 3.0 | The protective stop: ATRs below the highest close. |
| `--cost`, `--cash-rate` | 0.0005, 0.0 | The cost of each trade, and the yearly interest on cash, in the test of the trend rule. |
| `--news`, `--no-news`, `--names`, `--news-days` | headlines of Yahoo Finance, market words, 7 days | The headlines for the tone. |
| `--no-candles` | off | Do not use the candle check in the view. |
| `--json`, `--order-out` | none | Write the full guide, or the order, to a JSON file. |

Exit code: 2 when the exit action is `SELL`, 0 for the other actions, and 1 for an error.

#### How good is the guide?

A walk-forward test used only the prices up to each date:

| Fund | Dates | Average chance of a higher close in 20 days | Share of higher closes | Brier score (base rate) |
|---|---|---|---|---|
| SPY | 752 dates, 1997-01-17 to 2026-11-25 | 64.2% | 65.0% | 0.232 (0.227) |
| SPYX | 433 dates, 2018-04-20 to 2026-11-25 | 72.3% | 67.9% | 0.235 (0.218) |

The chance agrees with the results within 1 point for SPY and 4 points for SPYX. But it does not forecast the next 20 days better than the base rate (the share of all higher closes). The days with `WAIT` had a higher close less often (SPY: 60%, against 67% for `BUY`), and their worst results were worse. Thus the value of the guide is the trend rule: it keeps you out of most long falls. It costs some return in strong markets.

> **CAUTION:** The guide gives estimates from the past. Past prices do not promise future prices. The trend rule sells after a fall, not before it, and it can sell and buy again near the line. A gap can go past a stop. The tone of headlines is a weak signal. This is not investment advice.

## 8. Worked example: from FAIL to PASS

This example shows the full workflow with a new strategy. The strategy buys a dip in an up-trend. The first version has a defect. The sign-off finds the defect, the replay shows the bars, and a change of one line corrects the defect.

### 8.1 Write the strategy

1. In the project folder, make the file `dip_buyer.py` with this code:

   ```python
   import math

   import pandas as pd

   from stratsignoff import Strategy


   class DipBuyer(Strategy):
       """Buy a dip in an up-trend. Sell when the trend stops."""

       name = "dip_buyer"
       sides = ("long",)  # this strategy never holds a short position

       def prepare(self, d):
           return pd.DataFrame({
               "trend": d["close"].rolling(50).mean(),
               "low_5": d["low"].rolling(5).min(),
           })

       def on_bar(self, ctx):
           i, bar = ctx.ind, ctx.bar
           if bar["halted"] or pd.isna(i["trend"]):
               return
           if ctx.position == 0 and bar["close"] > i["trend"] and bar["close"] < i["low_5"] * 1.01:
               qty = math.floor(ctx.equity * 0.4 / bar["close"])
               ctx.buy(qty)
           elif ctx.position > 0 and bar["close"] < i["trend"]:
               ctx.close()
   ```

The strategy has these rules:

- The trend is the 50-bar average of the close.
- The strategy buys when the close is higher than the trend, and less than 1% higher than the lowest low of the last 5 bars.
- Each position uses 40% of the equity.
- The strategy sells when the close becomes lower than the trend.

### 8.2 Do the sign-off

1. Run the sign-off:

   ```bash
   stratsignoff run dip_buyer.py:DipBuyer --policy examples/policy.json
   ```

   Result (exit code 1):

   ```text
   dip_buyer                FAIL  conditions tested  93.3%  runs 20
       - rule stop_within_1_bars breached in 20 of 20 runs
       candles: 20 of 136 orders against the candle check (soft limit)
       report: signoff-report/dip_buyer.html
   ```

### 8.3 Read the report

1. Open `signoff-report/dip_buyer.html` in a web browser.
2. In the Verdict section, find the reason: `rule stop_within_1_bars breached in 20 of 20 runs`.
3. In the Risk rules section, find the description of the rule: `a stop must be in place within 1 bar(s) of opening a position`.
4. In the Market conditions tested section, find the two untested conditions: `stop_behaviour:stop_filled_at_level` and `stop_behaviour:gap_through_stop`.

The untested conditions agree with the breach. The strategy never sets a stop price, so a stop never fills.

### 8.4 Replay one failed run

1. Replay the seed 0:

   ```bash
   stratsignoff replay dip_buyer.py:DipBuyer --seed 0 --policy examples/policy.json
   ```

   Result (exit code 1):

   ```text
   bar  204  stop_within_1_bars       a stop must be in place within 1 bar(s) of opening a position  [regime=sideways event=- qty=475]
   bar  254  stop_within_1_bars       a stop must be in place within 1 bar(s) of opening a position  [regime=sideways event=- qty=474]
   bar  296  stop_within_1_bars       a stop must be in place within 1 bar(s) of opening a position  [regime=bull event=- qty=432]
   bar  445  stop_within_1_bars       a stop must be in place within 1 bar(s) of opening a position  [regime=sideways event=- qty=509]
   bar  476  stop_within_1_bars       a stop must be in place within 1 bar(s) of opening a position  [regime=sideways event=- qty=503]
   bar  203  candle_conflict (soft)   order against the candles: Northern Doji bar 202 (score -2.0)  [regime=sideways event=- qty=0]
   bar  295  candle_conflict (soft)   order against the candles: Bearish Spinning Top bar 293 at resistance 94.21 (score -2.0)  [regime=bull event=- qty=0]
   5 failure(s) for seed 0
   ```

Each line shows a bar where the strategy opened a position without a stop price.

### 8.5 Correct the defect

1. In the file `dip_buyer.py`, find this line:

   ```python
   ctx.buy(qty)
   ```

2. Replace the line with this line:

   ```python
   ctx.buy(qty, stop=bar["close"] * 0.95)
   ```

The stop price is 5% lower than the close of the entry bar. This distance also obeys the guard limit `max_stop_distance_pct` (10%).

### 8.6 Do the sign-off again

1. Run the sign-off again:

   ```bash
   stratsignoff run dip_buyer.py:DipBuyer --policy examples/policy.json
   ```

   Result (exit code 0):

   ```text
   dip_buyer                PASS  conditions tested 100.0%  runs 20
       candles: 22 of 147 orders against the candle check (soft limit)
       report: signoff-report/dip_buyer.html
   ```

2. Replay the seed 0 again:

   ```bash
   stratsignoff replay dip_buyer.py:DipBuyer --seed 0 --policy examples/policy.json
   ```

   Result (exit code 0):

   ```text
   bar  203  candle_conflict (soft)   order against the candles: Northern Doji bar 202 (score -2.0)  [regime=sideways event=- qty=0]
   bar  295  candle_conflict (soft)   order against the candles: Bearish Spinning Top bar 293 at resistance 94.21 (score -2.0)  [regime=bull event=- qty=0]
   0 failure(s) for seed 0
   ```

The verdict is PASS. The `stop_behaviour` conditions now have bars, and the tested percentage is 100%. To keep this result, add the sign-off to CI. Refer to [7.16](#716-add-the-sign-off-to-ci).

## 9. Reference

### 9.1 Commands

| Command | Purpose | Options |
|---|---|---|
| `stratsignoff demo` | Do a sign-off of the three built-in strategies. | The options of `run` |
| `stratsignoff run STRATEGY` | Do a sign-off of one strategy. | `--scenarios`, `--bars`, `--target`, `--targeted-rounds`, `--first-seed`, `--policy`, `--exclude`, `--out`, `--prices`, `--block` |
| `stratsignoff replay STRATEGY --seed N` | Replay one run. | `--bars`, `--policy`, `--mix`, `--prices`, `--block` |
| `stratsignoff check-order --order FILE --portfolio FILE` | Examine one order. | `--policy`, `--prices`, `--as-of` |
| `stratsignoff covered-call --prices FILE` | Choose a covered call for 7, 14 or 21 days. | Refer to [7.18](#options-of-the-covered-call-command). |
| `stratsignoff call-check --strike K --expiration DATE` | Check a covered call that you sold: chance to keep the shares, hold or close. | Refer to [7.23](#options-of-the-call-check-command). |
| `stratsignoff spy-guide --ticker SPY` | Only for SPY and SPYX: when to buy and when to sell, with the evidence of the history. | Refer to [7.24](#options-of-the-spy-guide-command). |
| `stratsignoff candles COMMAND` | Use the pattern book. The commands are `check`, `scan`, `stats`, `info`, `list` and `export`. | Refer to [7.19](#options-of-the-candles-command) and [7.20](#720-use-the-candle-check-in-each-decision). |
| `stratsignoff paper COMMAND` | Paper trading. The commands are `run`, `status`, `order`, `sell-call`, `close` and `cancel`. | Refer to [7.22](#722-test-your-theories-with-paper-trading). |
| `stratsignoff mcp` | Start the MCP server. | `--policy` |

To show the options of a command, add `--help`, for example `stratsignoff run --help`. You can also use `python -m stratsignoff` in place of `stratsignoff`.

### 9.2 Exit codes

| Command | Code 0 | Code 1 | Code 2 |
|---|---|---|---|
| `demo` | The verdicts agree with the expected verdicts. | The verdicts do not agree, or an error occurred. | Incorrect command line |
| `run` | PASS | FAIL, or an error occurred. | Incorrect command line |
| `replay` | No failures | One or more failures, or an error occurred. | Incorrect command line |
| `check-order` | ALLOW | An error occurred. | REJECT, HALT or an incorrect command line |
| `covered-call` | The plan has a best call. | An error occurred. | No call passes the filters, or an incorrect command line |
| `call-check` | HOLD, HOLD, WATCH or HOLD, ASSIGNMENT OK | An error occurred. | CLOSE or TAKE PROFIT. Also an incorrect command line. |
| `spy-guide` | The exit action is HOLD, HOLD, WATCH or TRIM. | An error occurred, or the symbol is not SPY or SPYX. | The exit action is SELL. Also an incorrect command line. |
| `candles` | The command completed. For `candles check --action`: AGREE or NEUTRAL. | An error occurred, or no pattern has the name. | `candles check --action`: CONFLICT. Also an incorrect command line. |
| `paper` | The command completed. For an order: FILLED, OPEN or PENDING. | An error occurred, or the account check found a problem. | For an order: REJECTED or CANCELED. Also an incorrect command line. |
| `mcp` | The input stream closed. | An error occurred. | Incorrect command line |

### 9.3 Snapshot fields

Each snapshot has these fields. Risk rules and checklist dimensions read these fields.

| Field | Type | Description |
|---|---|---|
| `t` | `int` | The bar number, from 0. |
| `close` | `float` | The close price. |
| `qty` | `float` | The position after this bar. A positive value is long. A negative value is short. |
| `cash` | `float` | The cash after this bar. |
| `equity` | `float` | cash + qty × close. |
| `exposure` | `float` | The absolute value of qty × close. |
| `leverage` | `float` | exposure ÷ equity. If the equity is 0 or less, the value is infinite. |
| `drawdown` | `float` | 1 − equity ÷ peak equity. |
| `stop` | `float` or `None` | The active stop price. |
| `regime` | `str` | The regime of the bar. |
| `event` | `str` | The event of the bar, or an empty string. |
| `halted` | `bool` | `True` during a halt. |
| `fills_this_bar` | `int` | The number of fills on this bar. |
| `stop_triggered` | `bool` | `True` if the stop filled on this bar. |
| `gap_through_stop` | `bool` | `True` if the bar opened past the stop price. |
| `bars_in_position` | `int` | The number of bars with a position. The value is 1 on the first bar of a position, and 0 when there is no position. |
| `pending` | `int` | The number of orders that wait for the next bar. |
| `candle_verdict` | `str` | The verdict of the candle check on an order that increases the risk on this bar: `AGREE`, `NEUTRAL` or `CONFLICT`. An empty string if there is no such order, or if the engine does not record the candle check. |
| `candle_score` | `float` or `None` | The score of the candle check of that order. |
| `candle_signal` | `str` | The signal with the highest weight in the bias direction, or an empty string. |

### 9.4 Order fields

| Field | Necessary | Description |
|---|---|---|
| `symbol` | Yes | The ticker symbol. The guard changes it to uppercase. |
| `side` | Yes | `"buy"` or `"sell"`. |
| `qty` | Yes | A positive number. For options, the number of contracts. |
| `price` | Yes | The limit price or the last price. A positive number. |
| `stop_price` | For risk-increasing orders, if `require_stop` is `true` | The stop price. |
| `price_time` | No | The time of the price, in Unix epoch seconds. The `stale_price` rule uses it. |
| `asset_class` | No | `"equity"`, `"option"`, `"crypto"`, `"future"` or `"fx"`. Only `"option"` changes the rules: the multiplier is 100, and the guard does not use the stop-loss rules. |
| `option_type` | No | `"call"` or `"put"`. |
| `underlying` | No | The underlying symbol of an option. If it is in `allowed_symbols`, the option obeys the symbol rule. |

### 9.5 Portfolio fields

| Field | Necessary | Description |
|---|---|---|
| `equity` | Yes | The account equity. A positive number. |
| `day_pnl` | No | The profit or loss of the day. A loss is a negative value. The default is 0. |
| `orders_today` | No | The number of orders of the day. The default is 0. |
| `positions` | No | A dictionary from symbol to `{"qty": ..., "price": ..., "multiplier": ...}`. The default `multiplier` is 1. |

### 9.6 Guard rules

| Rule | Orders | Violation when |
|---|---|---|
| `valid_order` | All | The symbol is empty, the side is not `buy` or `sell`, or `qty` or `price` is not a positive finite number. |
| `valid_portfolio` | All | The equity is not a positive finite number. |
| `stale_price` | All orders with `price_time` | The price is older than `max_price_age_seconds`. |
| `kill_switch` | Risk-increasing | `kill_switch` is `true`. The decision is HALT. |
| `daily_loss_limit` | Risk-increasing | `day_pnl` is equal to or less than −`max_daily_loss_pct` × equity. The decision is HALT. |
| `symbol_not_allowed` | Risk-increasing | `allowed_symbols` is not empty, and the symbol and the underlying are not in it. |
| `order_rate` | Risk-increasing | `orders_today` is equal to or more than `max_orders_per_day`. |
| `max_order_notional` | Risk-increasing | qty × price × multiplier is more than `max_order_notional`. |
| `max_position_notional` | Risk-increasing | The position value after the order is more than `max_position_notional`. |
| `max_gross_leverage` | Risk-increasing | The gross value of all positions after the order, divided by the equity, is more than `max_gross_leverage`. |
| `require_stop` | Risk-increasing, not options | There is no `stop_price`, or the stop price is on the wrong side of the price. |
| `max_stop_distance` | Risk-increasing, not options | The distance from the price to the stop price is more than `max_stop_distance_pct`. |
| `naked_short_call` | Risk-increasing short calls | The portfolio has less than 100 shares of the underlying for each short call. |
| `candle_conflict` | Risk-increasing, with bars | The candle check gives CONFLICT. With `candle_check` `warn`, this is a warning, not a violation. |
| `candle_data` | Risk-increasing | With `candle_check` `enforce`: no bars, a file name in place of bars, or bars that the candle check cannot use. With `warn`, a problem with the bars is a warning. |

If `valid_order` or `valid_portfolio` finds a violation, the guard gives REJECT immediately. It does not examine the other rules.

### 9.7 Python API

The package `stratsignoff` exports these names:

| Names | Purpose | Section |
|---|---|---|
| `signoff`, `SignoffResult`, `RunRecord` | Do a full sign-off and get the result. | [7.1](#71-do-a-sign-off-of-a-strategy) |
| `Strategy`, `Context` | The strategy base class and the bar context. | [7.2](#72-write-a-strategy) |
| `Engine`, `EngineConfig`, `RunResult` | The backtest engine, its parameters and its result. | [7.2](#72-write-a-strategy), [7.9](#79-do-a-control-test-of-the-checks) |
| `ScenarioGenerator`, `REGIMES`, `EVENTS` | The stress scenario generator. | [7.3](#73-make-stress-scenarios) |
| `Rule`, `Limit`, `Prohibit`, `TimeLimit`, `Breach` | The types of risk rule, and a breach. | [7.4](#74-add-risk-rules) |
| `max_drawdown`, `max_leverage`, `stop_within`, `no_fill_during_halt` | The built-in risk rules. | [7.4](#74-add-risk-rules) |
| `Dimension`, `Combination`, `Checklist`, `default_checklist` | The market-condition checklist. | [7.5](#75-use-the-market-condition-checklist) |
| `Reconciler`, `Break` | The P&L reconciliation, and a break. | [7.7](#77-find-accounting-errors-with-the-pl-reconciliation) |
| `check_lookahead`, `LookaheadResult` | The look-ahead bias test. | [7.8](#78-find-look-ahead-bias) |
| `Policy` | The risk policy. | [7.12](#712-write-a-risk-policy) |
| `PreTradeGuard`, `GuardedBroker`, `Decision` | The pre-trade guard, its decision, and the wrapper that sends only ALLOW orders to the broker. | [7.13](#713-examine-one-order-before-you-send-it), [7.14](#714-connect-the-guard-to-your-broker) |
| `load_ohlcv_csv`, `block_bootstrap`, `HistoryScenarios`, `label_history` | Actual price history, and sign-offs on the history of a stock. | [7.17](#717-use-actual-price-history) |
| `pick_covered_call`, `CoveredCallPlan`, `CallCandidate` | Choose a covered call, and get the plan and the scored calls. | [7.18](#718-choose-a-covered-call-for-7-14-or-21-days) |
| `analyze_stock`, `StockView`, `find_levels`, `PriceLevel` | The trend, performance, volatility, support levels and resistance levels of a stock. | [7.18](#718-choose-a-covered-call-for-7-14-or-21-days) |
| `load_prices`, `load_option_chain`, `model_chain`, `fetch_yahoo` | The data for the covered-call planner. | [7.18](#use-your-own-data) |
| `pattern_book`, `PatternBook`, `Pattern`, `pattern_card` | The pattern book (knowledge graph) and its queries. | [7.19](#the-pattern-book) |
| `scan_candles`, `CandleScan`, `PatternMatch`, `CandleRules` | Find candlestick patterns in prices. | [7.19](#find-patterns-in-your-prices) |
| `pattern_stats`, `PatternStats`, `PatternStat`, `pattern_signals` | Measure the patterns, or get one column for each pattern. | [7.19](#measure-the-patterns-on-your-prices) |
| `example_prices`, `pattern_svg`, `cheat_sheet_svg`, `book_markdown`, `export_book` | Examples, images, the reference page and the graph files. | [7.19](#export-the-reference-page-the-images-and-the-graph) |
| `candle_check`, `CandleCheck`, `CandleTimeline`, `Evidence`, `ACTIONS`, `action_direction`, `order_direction` | The candle check of a decision. | [7.20](#720-use-the-candle-check-in-each-decision) |
| `CandleRule`, `no_trade_against_candles`, `config_for_rules` | The candle rule of backtests, and the engine configuration for a list of rules. | [7.20](#use-the-candle-check-in-a-strategy-and-in-a-sign-off) |
| `prices_until`, `fetch_yahoo_prices` | Daily prices up to a date, and daily prices from Yahoo Finance. | [7.19](#find-patterns-in-your-prices) |
| `check_covered_call`, `CallCheck`, `RollIdea`, `headline_tone`, `fetch_yahoo_news` | Check a covered call that you sold: chance to keep the shares, hold or close, roll ideas, headline tone. | [7.23](#723-check-a-covered-call-that-you-sold-hold-or-close) |
| `spy_guide`, `SpyGuide`, `fetch_spy_data` | Only for SPY and SPYX: the entry and exit guide with its evidence, and the data from Yahoo Finance. | [7.24](#724-know-when-to-buy-and-when-to-sell-spy-and-spyx) |
| `PaperAccount`, `PaperConfig`, `Journal`, `CsvFeed`, `YahooFeed`, `run_cycle`, `replay`, `run_forever`, `parse_occ`, `occ_symbol` | Paper trading: virtual accounts, the configuration, the journal of assessments, the price feeds and the runs. | [7.22](#722-test-your-theories-with-paper-trading) |

The module `stratsignoff.report` contains `write_all`, `write_html`, `write_junit` and `write_json`. The module `stratsignoff.examples` contains the built-in strategies `SmaCrossWithStop`, `LeakyMomentum` and `AllInBreakout`.

`SignoffResult` has these members:

| Member | Description |
|---|---|
| `verdict` | `"PASS"` or `"FAIL"`. |
| `passed` | `True` if the verdict is PASS. |
| `reasons` | The list of reasons for a FAIL. |
| `percent_tested()` | The tested percentage, without the removed conditions. |
| `untested()` | The list of untested conditions, without the removed conditions. |
| `tested_history` | The tested percentage after the random phase and after each targeted round. |
| `runs` | A list of `RunRecord` objects. Each record has `seed`, `phase`, `mix`, `total_return`, `max_drawdown`, `trades` (the number of fills), `breaches` and `breaks`. |
| `lookahead` | The result of the look-ahead bias test. |
| `featured` | The run in the chart of the HTML report. |
| `policy_fingerprint` | The fingerprint of the policy, or an empty string. |
| `source` | The scenarios: synthetic, or the block bootstrap of a price history. |
| `replay_args` | The options that replay a run of a price history, for example `--prices FILE --block 20`. |
| `candle_summary()` | The orders with a candle check, the orders against the candles, and the runs with such an order. `None` if the rules have no candle rule. |

## 10. Troubleshooting

| Problem | Cause | Do this |
|---|---|---|
| The shell does not find the command `stratsignoff`. | The virtual environment is not active, or stratsignoff is not installed. | Activate the virtual environment. Refer to step 5 of [5.1](#51-install-from-github). You can also use `python -m stratsignoff`. |
| PowerShell does not run `Activate.ps1`. | The execution policy of PowerShell stops the script. | Use the Command Prompt and the command `.venv\Scripts\activate.bat`. |
| `ModuleNotFoundError: No module named 'stratsignoff'` | The Python that you use is not the Python of the virtual environment. | Activate the virtual environment. Then run `pip install -e .` again. |
| `strategy must look like file.py:ClassName or package.module:ClassName` | The strategy argument has no colon. | Give the file, a colon and the class name. |
| `prepare() must return one row per bar` | The `prepare()` method returned a different number of rows. | Return a `DataFrame` with the same index as the data. |
| `unknown policy fields: [...]` | The policy file contains a field name that stratsignoff does not know. | Correct the field name. Refer to [7.12](#712-write-a-risk-policy). |
| `CSV is missing columns: [...]` | The CSV file does not have all the price columns. | Add the columns `open`, `high`, `low` and `close`. |
| `history shorter than block size` | The history is shorter than the block size. | Use a longer history or a smaller `block`. |
| The tested percentage is less than the target. | The runs did not test some conditions. | Read the untested conditions in the report. Increase `--targeted-rounds` or `--scenarios`, or remove conditions from the target with a reason. |
| The report shows look-ahead bias. | An indicator uses data from a bar after t. | In `prepare()`, find `shift(-n)`, centered windows and normalization with the full data. |
| The `replay` command shows 0 failures for a failed targeted run. | The market mix, the number of bars or the policy are not the same as in the sign-off. | Copy the `mix` of the run from the JSON report. Use the same `--bars` and `--policy`. |
| The MCP client does not start the server. | The client cannot find the command or the policy file. | Use full paths for the command and the policy file. |
| The `check-order` command gives `stale_price`. | The `price_time` is older than `max_price_age_seconds`. | Send a recent price, or set `max_price_age_seconds` to `null`. |
| `need at least 60 daily bars of prices` | The prices file for the covered-call planner is too short. | Use 60 or more daily bars. For the 52-week levels and SMA200, use 252 or more. |
| `the yfinance package is not installed` | The option `--ticker` uses the optional package `yfinance`. | Run `pip install yfinance`, or give `--prices` and `--chain`. |
| `no pattern named '...' in the pattern book` | The name is not an id, a name or another name of a pattern. | Use a close match from the message, or run `stratsignoff candles list`. |
| The `At level` column of the scan is empty. | The patterns do not touch a strong level, or there are less than 30 bars before the pattern. | Use a longer price history. A strong level has 2 or more touches or confirmations. |
| `candles stats` shows no table. | No directional pattern has enough matches. | Use a longer price history, or a lower `--min-count`. |
| `NO CALL PASSES THE FILTERS` | The filters removed all calls. The NOTES part of the plan shows the number for each filter. | Change `--cost-basis`, `--max-delta`, `--min-open-interest` or `--tenors`. Outside market hours, many quotes have a bid of 0. |

## 11. Limits

Read these limits before you use the results:

- A PASS shows that the strategy obeyed its rules in the generated scenarios. It does not show that the strategy will make a profit.
- Synthetic markets are not predictions. Actual markets can be different from all scenarios.
- The engine simulates one instrument with market orders and one stop price. It does not simulate limit orders, partial fills, order books, borrow costs or dividends.
- The engine uses fixed slippage and fixed fees. Actual costs can be higher.
- The guard examines only the data that you give it. It does not get data from a broker.
- The covered-call planner uses the Black-Scholes model for European options. Stock options in the United States are American options. The values are approximate, mostly before an ex-dividend date.
- The `Keep` chance comes from option prices. It is not a forecast. Support levels and resistance levels show where the price stopped before. They do not show where the price will stop.
- The call check gives estimates. Below 10%, its chance of assignment was too low in the past test. The tone of headlines is a weak signal.
- The SPY guide is only for SPY and SPYX. Its chances come from the history of the fund. In a walk-forward test they agreed with the results, but they did not forecast the next 20 days better than the base rate. The trend rule had smaller drawdowns than buy and hold in the past, with a lower yearly return. It sells after a fall, not before it.
- The weights of the covered-call score are only a first estimate. Change them for your own risk preference.
- Candlestick patterns do not predict prices. Many tests show a small edge or no edge. Books and tests often disagree about the signal of a pattern.
- The rules of the pattern book are one version of each pattern. Other tools use different thresholds, so they can find different matches.
- The pattern statistics use one stock and one period. Matches that are near each other share bars. When you test many patterns, some get high values by chance.
- stratsignoff is version 0.1.0, with the status Alpha. The API can change.

## 12. Directory structure

This section defines the folders and the files of the repository. It also defines the folders and the files that stratsignoff makes when you use it. The root folder has the name of the repository, `Stratsignoff_stocks`. The Python package and the command have the name `stratsignoff`.

### 12.1 Folders and files in Git

```text
Stratsignoff_stocks/
├── src/stratsignoff/                 the Python package
│   ├── __init__.py                   the Python API
│   ├── __main__.py                   makes "python -m stratsignoff" work
│   ├── cli.py                        the command stratsignoff and its subcommands
│   ├── strategy.py                   Strategy and Context: the base class of a strategy
│   ├── examples.py                   the built-in strategies of the demo
│   ├── scenarios.py                  stress scenarios, scenarios from stock history, CSV loader
│   ├── engine.py                     backtest engine: next-open fills, slippage, fees, stops, halts
│   ├── rules.py                      Limit, Prohibit, TimeLimit and the built-in risk rules
│   ├── checklist.py                  market-condition checklist
│   ├── reconcile.py                  independent P&L reconciliation (shadow ledger)
│   ├── lookahead.py                  look-ahead bias test
│   ├── signoff.py                    random phase, targeted rounds, verdict
│   ├── report.py                     HTML, JUnit XML and JSON reports
│   ├── policy.py                     risk policy, and risk rules from the policy
│   ├── guard.py                      pre-trade guard and GuardedBroker
│   ├── mcp_server.py                 MCP server for AI agents (stdio)
│   ├── covered_call.py               covered-call planner: trend, levels, option scores
│   ├── call_check.py                 call check: chance to keep the shares, hold or close a sold call
│   ├── spy_guide.py                  SPY guide: when to buy and when to sell SPY and SPYX, with evidence
│   ├── market_calendar.py            US market holidays and trading days
│   ├── candles.py                    pattern rules, pattern scan, pattern statistics
│   ├── candle_book.py                pattern book (knowledge graph): queries, images, export
│   ├── candle_check.py               candle check of a decision: evidence, score, bias, verdict
│   ├── paper.py                      paper trading: accounts, price feeds, theories, journal, daily run
│   └── data/candle_patterns.json     the pattern book: 108 patterns, rules, examples and links
├── examples/                         files that you can copy and change
│   ├── my_strategy.py                strategy template
│   ├── policy.json                   risk policy
│   ├── order_ok.json                 an order that the guard allows
│   ├── order_bad.json                an order that the guard rejects
│   ├── portfolio.json                a portfolio for check-order
│   ├── portfolio_covered.json        a portfolio with 100 shares of DEMO
│   ├── guarded_agent.py              an agent that sends its orders through GuardedBroker
│   ├── mcp.json                      MCP configuration for an AI agent
│   ├── demo_prices.csv               daily prices of DEMO, a synthetic stock (generated)
│   ├── demo_chain.csv                option quotes of DEMO (generated)
│   ├── make_covered_call_demo.py     makes demo_prices.csv and demo_chain.csv
│   ├── paper.json                    paper trading: six stocks, data from Yahoo Finance
│   ├── paper_demo.json               paper trading: DEMO, data from paper_data/
│   └── paper_data/                   the data folder of paper_demo.json
│       ├── DEMO.csv                  daily prices (a copy of demo_prices.csv)
│       ├── chains/DEMO_chain.csv     option quotes (a copy of demo_chain.csv)
│       └── events.json               earnings date, ex-dividend date and dividend
├── docs/
│   ├── concepts.md                   the concepts and the modules that contain them
│   ├── landscape.md                  survey of 16 open-source trading projects
│   ├── candlestick-patterns.md       reference page of the pattern book (generated)
│   ├── candle-knowledge-graph.json   the pattern book as nodes and edges (generated)
│   ├── candle-knowledge-graph.mmd    the graph in Mermaid format (generated)
│   ├── candle-knowledge-graph.dot    the graph in Graphviz DOT format (generated)
│   ├── patterns/                     <pattern id>.svg for each pattern, cheat-sheet.svg (generated)
│   └── sample-report/                sample output (generated)
│       ├── <strategy>.html           sign-off report of each built-in strategy
│       ├── <strategy>.json           the same report as JSON
│       ├── <strategy>.junit.xml      the same report as JUnit XML
│       ├── candle_check_demo.json    candle check of DEMO
│       ├── candles_demo_scan.json    pattern scan of DEMO
│       ├── candles_demo_stats.json   pattern statistics of DEMO
│       └── covered_call_demo.json    covered-call plan of DEMO
├── tests/                            unit tests: synthetic data, no internet
│   ├── __init__.py
│   ├── test_scenarios.py             stress scenarios and block bootstrap
│   ├── test_checks.py                risk rules, checklist, P&L reconciliation, engine
│   ├── test_signoff.py               sign-off verdicts, exclusions and reports
│   ├── test_guard.py                 pre-trade guard, GuardedBroker and MCP
│   ├── test_covered_call.py          covered-call planner
│   ├── test_call_check.py            call check: chances, verdicts, roll ideas, headlines, command, MCP
│   ├── test_spy_guide.py             SPY guide: rules, actions, chances, SPYX with SPY, command, MCP
│   ├── test_stock_test_contract.py   the package keeps what the private stock tests use
│   ├── stock_test_contract.json      what the private stock tests use (names only)
│   ├── test_candles.py               pattern book, pattern scan and pattern statistics
│   ├── test_candle_check.py          candle check in the guard, the engine, MCP and the commands
│   ├── test_history_and_calendar.py  market calendar, stock history, corrections of the stock tests
│   ├── test_paper.py                 paper trading
│   ├── test_ci_workflow.py           the CI check "CI passed" that the rule for main requires
│   └── test_packaging.py             the license and the build settings in pyproject.toml
├── .github/                          files for GitHub
│   ├── workflows/ci.yml              CI: ruff and pytest on Python 3.10 to 3.13, a sign-off, then the check "CI passed"
│   └── pull_request_template.md      the checklist of each pull request
├── README.md                         this guide
├── CHANGELOG.md                      the changes of each version
├── CONTRIBUTING.md                   the rules for contributions
├── SECURITY.md                       how to report a vulnerability
├── LICENSE                           the MIT license
├── pyproject.toml                    package data, dependencies, the command, pytest and ruff settings
└── .gitignore                        keeps build files, reports, paper accounts and the private stock tests out of Git
```

- `<strategy>` is `sma_cross_with_stop`, `leaky_momentum` or `all_in_breakout`.
- A file or a folder with the mark "(generated)" comes from a command. Do not edit it. Section [12.5](#125-make-the-generated-files-again) gives the commands.
- The code of the package is only in `src/stratsignoff/`. The data files of the package are in `src/stratsignoff/data/`, because the package installs only the files `data/*.json`.
- The unit tests in `tests/` and the files in `examples/` use only synthetic data. The market data of real stocks stays out of Git (section [12.3](#123-folders-and-files-that-stratsignoff-makes)).

### 12.2 Modules of each feature

| Feature | Files | Command | Section |
|---|---|---|---|
| Sign-off of a strategy | `strategy.py`, `scenarios.py`, `engine.py`, `rules.py`, `checklist.py`, `reconcile.py`, `lookahead.py`, `signoff.py`, `report.py`, `examples.py` | `run`, `demo`, `replay` | [7.1](#71-do-a-sign-off-of-a-strategy) to [7.11](#711-replay-one-run), [7.16](#716-add-the-sign-off-to-ci), [7.17](#717-use-actual-price-history) |
| Pre-trade guard | `policy.py`, `guard.py` | `check-order` | [7.12](#712-write-a-risk-policy) to [7.14](#714-connect-the-guard-to-your-broker) |
| MCP server for AI agents | `mcp_server.py` | `mcp` | [7.15](#715-connect-an-ai-agent-with-mcp) |
| Covered-call planner | `covered_call.py`, `market_calendar.py` | `covered-call` | [7.18](#718-choose-a-covered-call-for-7-14-or-21-days) |
| Call check of a sold call | `call_check.py` | `call-check` | [7.23](#723-check-a-covered-call-that-you-sold-hold-or-close) |
| SPY guide (SPY and SPYX only) | `spy_guide.py` | `spy-guide` | [7.24](#724-know-when-to-buy-and-when-to-sell-spy-and-spyx) |
| Candlestick pattern book | `candles.py`, `candle_book.py`, `data/candle_patterns.json` | `candles scan`, `stats`, `info`, `list`, `export` | [7.19](#719-find-candlestick-patterns) |
| Candle check | `candle_check.py` | `candles check`, `check-order --prices` | [7.20](#720-use-the-candle-check-in-each-decision) |
| Paper trading | `paper.py` | `paper run`, `status`, `order`, `sell-call`, `close`, `cancel` | [7.22](#722-test-your-theories-with-paper-trading) |
| Command line | `cli.py`, `__main__.py` | `stratsignoff` | [9.1](#91-commands) |
| Python API | `__init__.py` | none | [9.7](#97-python-api) |
| Stock tests | a separate private repository, cloned into `stock_tests/` | `python stock_tests/run_all.py` | [7.21](#721-test-every-feature-on-the-prices-of-your-stocks) |

All the modules are in `src/stratsignoff/`.

### 12.3 Folders and files that stratsignoff makes

The commands make these folders and files. The file `.gitignore` keeps them out of Git.

| Folder or file | Made by | Contents |
|---|---|---|
| `signoff-report/` | `stratsignoff run` and `stratsignoff demo` (option `--out`) | `<strategy>.html`, `<strategy>.json` and `<strategy>.junit.xml` |
| `pattern-book/` | `stratsignoff candles export` (option `--out`) | The reference page, the pattern images and the graph files |
| `audit*.jsonl` | `GuardedBroker(audit_path=...)`, for example `audit.jsonl` of `examples/guarded_agent.py` | One line for each order: the order, the decision of the guard and if the order went to the broker |
| `paper/` | `stratsignoff paper` with `examples/paper.json` (the field `dir`) | The paper accounts, the journal, the log and the report |
| `paper-demo/` | `stratsignoff paper` with `examples/paper_demo.json` | The same files for the demo |
| `replay.log` | The replay example of section [7.22](#722-test-your-theories-with-paper-trading) | The output of the replay |
| `stock_tests/` | A clone of the private repository of the stock tests (section [7.21](#721-test-every-feature-on-the-prices-of-your-stocks)) | The stock tests, their data in `stock_tests/data/` and their results in `stock_tests/out/` |
| `build/`, `dist/`, `*.egg-info/`, `.venv/`, `__pycache__/`, `.pytest_cache/`, `.ruff_cache/` | Python, pip, pytest and ruff | Build files and caches |

The folder of a paper-trading configuration:

```text
paper/                        the field "dir" of the configuration, from the current folder
├── accounts/
│   ├── <theory name>.json    the virtual account of each theory, for example candle-swing.json
│   └── manual.json           the account of your own orders (option --account, default manual)
├── journal.json              each assessment of the theories, and its result
├── log.jsonl                 one line for each daily cycle
└── report.md                 the scorecard: return, hit rate against the base rate, positions
```

A paper-trading configuration with `"data": {"source": "csv", "folder": "..."}` reads a data folder with the layout of `examples/paper_data/`: the daily prices of each stock in `<SYMBOL>.csv`, the option quotes in `chains/<SYMBOL>_chain.csv` and the event dates in `events.json`. The path of the folder is relative to the configuration file.

The options `--json` and `--order-out` write a file where you tell them to. The file `.gitignore` does not include these files.

> **CAUTION:** Do not put the folders `stock_tests/` or `paper/` in a public repository. The data of Yahoo Finance is for personal use only.

### 12.4 Where to put your own files

| To do this | Use this file or folder | Section |
|---|---|---|
| Write a strategy | Copy `examples/my_strategy.py` into your project. Run `stratsignoff run <file>.py:<Class>`. | [7.2](#72-write-a-strategy) |
| Set your risk limits | Copy `examples/policy.json`. Give the copy with `--policy`. | [7.12](#712-write-a-risk-policy) |
| Use the prices of a stock | A CSV file with the columns `date`, `open`, `high`, `low`, `close` and, optionally, `volume`. Give it with `--prices`. | [7.17](#717-use-actual-price-history) |
| Use the option quotes of your broker | A CSV file with the columns `expiration`, `strike`, `bid` and `ask`, and optionally `type`, `iv` and `open_interest`. Give it with `--chain`. | [7.18](#718-choose-a-covered-call-for-7-14-or-21-days) |
| Do paper trading | Copy `examples/paper.json` to `paper.json` in the folder where you run `stratsignoff paper`. The accounts go into `paper/` in that folder. | [7.22](#722-test-your-theories-with-paper-trading) |
| Do paper trading on your own data files | A data folder with the layout of `examples/paper_data/`. | [7.22](#722-test-your-theories-with-paper-trading) |
| Run the stock tests | Clone the private repository of the stock tests into `stock_tests/`. Then do the steps in `stock_tests/README.md`. | [7.21](#721-test-every-feature-on-the-prices-of-your-stocks) |
| Add or change a candlestick pattern | `src/stratsignoff/data/candle_patterns.json` and the `_RULES` table of `src/stratsignoff/candles.py` | [7.19](#719-find-candlestick-patterns) |
| Add a test | `tests/test_<feature>.py` | [15](#15-contribute-security-and-license) |

### 12.5 Make the generated files again

When you change the source of a generated file, run these commands from the root folder of the repository:

```bash
# the pattern files of docs/ (source: src/stratsignoff/data/candle_patterns.json)
stratsignoff candles export --out docs

# the demo data of examples/ (source: examples/make_covered_call_demo.py)
python examples/make_covered_call_demo.py
cp examples/demo_prices.csv examples/paper_data/DEMO.csv
cp examples/demo_chain.csv examples/paper_data/chains/DEMO_chain.csv

# the sample output of docs/sample-report/
stratsignoff demo --out docs/sample-report
stratsignoff candles check --prices examples/demo_prices.csv --symbol DEMO --as-of 2026-12-15 \
  --json docs/sample-report/candle_check_demo.json
stratsignoff candles scan --prices examples/demo_prices.csv --symbol DEMO \
  --json docs/sample-report/candles_demo_scan.json
stratsignoff candles stats --prices examples/demo_prices.csv --symbol DEMO \
  --json docs/sample-report/candles_demo_stats.json
stratsignoff covered-call --prices examples/demo_prices.csv --chain examples/demo_chain.csv --symbol DEMO \
  --earnings 2027-01-13 --ex-dividend 2027-01-07 --dividend 0.25 --json docs/sample-report/covered_call_demo.json
```

Then run `pytest -q`, and add the changed files to your commit.

## 13. Roadmap

Contributions are welcome. These items are in the plan:

- Adapters that do the same checks on the output of NautilusTrader and LEAN, and on fill files from brokers.
- A checklist for more than one instrument, for example regimes with a correlation break, and buckets for option Greeks.
- An interactive chart in the HTML report, with TradingView Lightweight Charts.
- Seed reduction: a feature that makes a failed scenario into the shortest scenario that also fails.
- More types of known error for control tests.
- Cash-secured puts, and a backtest of the covered-call rules on price history.
- More chart patterns in the pattern book, for example head and shoulders, flags and triangles. Pattern statistics over many stocks.

## 14. Related projects

stratsignoff does not replace a backtest engine or a chart application. It is a review layer that you use with them. The survey in [`docs/landscape.md`](docs/landscape.md) compares 16 open-source trading projects. The file [`docs/concepts.md`](docs/concepts.md) gives a table of the concepts and the modules that contain them.

The look-ahead bias test uses the same idea as the lookahead analysis of freqtrade. It is an independent implementation. The pattern book has a pattern with the same idea for 59 of the 61 pattern functions of TA-Lib. The project does not use TA-Lib, and its rules are independent. stratsignoff does not contain code from other projects.

## 15. Contribute, security and license

- To contribute, read [`CONTRIBUTING.md`](CONTRIBUTING.md). Each change must have tests. Each new check must have two tests. One test shows that the check can find an error. The other test shows that it gives no failure on correct input.
- A change can go into `main` only through a pull request. GitHub Actions runs the CI workflow on each pull request. The workflow runs `ruff`, the unit tests on Python 3.10 to 3.13 and a sign-off of the example strategy. The last job, `CI passed`, is green only when all the other jobs pass. A pull request can merge only when `CI passed` is green and the branch has the latest commits of `main`. A rule of the repository blocks direct pushes, force pushes and the deletion of `main`, also for the maintainers. The steps are in [`CONTRIBUTING.md`](CONTRIBUTING.md).
- To report a vulnerability, use GitHub Security Advisories. Do not report it in a public issue. If an input makes the guard give ALLOW when the correct decision is REJECT or HALT, report it. Refer to [`SECURITY.md`](SECURITY.md).
- stratsignoff has the MIT license. Refer to [`LICENSE`](LICENSE).

> **CAUTION:** This software is for research and education only. It does not give investment advice. You are responsible for all orders that your systems send.
