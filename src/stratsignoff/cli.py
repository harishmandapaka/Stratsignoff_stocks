"""Command line: stratsignoff demo | run | replay | check-order | covered-call | call-check | spy-guide | candles |
paper | mcp"""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import os
import sys

from .policy import Policy

#: the actions of ``stratsignoff candles check`` (the same keys as ``candle_check.ACTIONS``)
CHECK_ACTIONS = ("buy", "sell", "sell-call", "buy-call", "buy-put", "sell-put")


def load_strategy(target: str):
    """'builtin:name', 'path/to/file.py:Class' or 'package.module:Class'."""
    from .examples import BUILTIN
    if target.startswith("builtin:"):
        return BUILTIN[target.split(":", 1)[1]]
    if target in BUILTIN:
        return BUILTIN[target]
    mod_name, _, cls_name = target.rpartition(":")
    if not mod_name:
        raise SystemExit("strategy must look like file.py:ClassName or package.module:ClassName")
    if mod_name.endswith(".py") or os.path.sep in mod_name:
        spec = importlib.util.spec_from_file_location("user_strategy", mod_name)
        mod = importlib.util.module_from_spec(spec)
        sys.modules["user_strategy"] = mod
        spec.loader.exec_module(mod)
    else:
        mod = importlib.import_module(mod_name)
    return getattr(mod, cls_name)


def _policy(path):
    return Policy.from_json(path) if path else Policy()


def _generator(args):
    """History scenarios of --prices FILE, or None for the synthetic generator."""
    if not getattr(args, "prices", None):
        return None
    from .scenarios import HistoryScenarios
    return HistoryScenarios.from_csv(args.prices, block=args.block)


def _signoff_one(cls, args, policy, generator=None):
    from .report import write_all
    from .signoff import signoff
    sr = signoff(cls, scenarios=args.scenarios, n_bars=args.bars, policy=policy, target=args.target,
                 targeted_rounds=args.targeted_rounds, first_seed=args.first_seed, exclude=args.exclude or (),
                 generator=generator)
    paths = write_all(sr, args.out)
    print(f"{sr.strategy:<24} {sr.verdict:<5} conditions tested {sr.percent_tested():5.1f}%  runs {len(sr.runs)}")
    for r in sr.reasons:
        print(f"    - {r}")
    cs = sr.candle_summary()
    if cs is not None:
        print(f"    candles: {cs['conflicts']} of {cs['orders']} orders against the candle check "
              f"({'soft' if cs['soft'] else 'hard'} limit)")
    print(f"    report: {paths['html']}")
    return sr


def _covered_call(a) -> int:
    from .covered_call import fetch_yahoo, load_option_chain, load_prices, pick_covered_call
    prices = chain = None
    events: dict = {}
    symbol, label = a.symbol, None
    try:
        if a.ticker:
            prices, chain, events = fetch_yahoo(a.ticker)
            symbol = symbol or a.ticker.upper()
            label = "Yahoo Finance" if chain is not None else None
        if a.prices:
            prices = load_prices(a.prices)
            symbol = symbol or os.path.splitext(os.path.basename(a.prices))[0].upper()
        if a.chain:
            chain, label = load_option_chain(a.chain), a.chain
        if prices is None:
            raise ValueError("give --prices FILE or --ticker SYMBOL")
        plan = pick_covered_call(
            prices, chain, symbol=symbol or "", as_of=a.as_of, tenors=a.tenors, shares=a.shares,
            cost_basis=a.cost_basis, earnings=a.earnings or events.get("earnings"),
            ex_dividend=a.ex_dividend or events.get("ex_dividend"),
            dividend=a.dividend if a.dividend is not None else events.get("dividend", 0.0),
            rate=a.rate, iv=a.iv, fee=a.fee, max_delta=a.max_delta, min_open_interest=a.min_open_interest,
            chain_label=label, candles=not a.no_candles)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(plan.report(top=a.top))
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(plan.to_dict(), f, indent=2)
        print(f"plan: {a.json}")
    if a.order_out and plan.best is not None:
        with open(a.order_out, "w", encoding="utf-8") as f:
            json.dump(plan.order(), f, indent=2)
        print(f"order: {a.order_out}")
    return 0 if plan.best is not None else 2


def _call_check(a) -> int:
    from .call_check import check_covered_call, fetch_yahoo_news, yahoo_company_words
    from .covered_call import fetch_yahoo, load_option_chain, load_prices
    prices = chain = None
    events: dict = {}
    headlines = None
    symbol = a.symbol
    try:
        if a.ticker:
            from datetime import date as _date
            exp_d = _date.fromisoformat(a.expiration)
            # quotes up to 35 days after your expiration (for the roll ideas), whatever the expiration
            days_out = (exp_d - _date.today()).days + 35
            prices, chain, events = fetch_yahoo(a.ticker, max_days=max(60, days_out))
            symbol = symbol or a.ticker.upper()
            if not a.news and not a.no_news:
                headlines = fetch_yahoo_news(a.ticker)
            if not a.names:
                a.names = [symbol] + yahoo_company_words(a.ticker)
        if a.prices:
            prices = load_prices(a.prices)
            symbol = symbol or os.path.splitext(os.path.basename(a.prices))[0].upper()
        if a.chain:
            chain = load_option_chain(a.chain)
        if a.news and not a.no_news:
            headlines = a.news
        if prices is None:
            raise ValueError("give --prices FILE or --ticker SYMBOL")
        if (a.bid is None) != (a.ask is None):
            raise ValueError("give both --bid and --ask, or neither")
        names = a.names or ([symbol] if symbol else [])
        chk = check_covered_call(
            prices, strike=a.strike, expiration=a.expiration, symbol=symbol or "", as_of=a.as_of, chain=chain,
            bid=a.bid, ask=a.ask, premium=a.premium, contracts=a.contracts, keep_shares=not a.assignment_ok,
            earnings=a.earnings or events.get("earnings"), ex_dividend=a.ex_dividend or events.get("ex_dividend"),
            dividend=a.dividend if a.dividend is not None else events.get("dividend", 0.0), rate=a.rate, iv=a.iv,
            headlines=headlines, names=names, news_days=a.news_days, close_prob=a.close_prob,
            watch_prob=a.watch_prob, take_profit=a.take_profit, fee=a.fee, candles=not a.no_candles,
            market_weight=a.market_weight)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(chk.report())
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(chk.to_dict(), f, indent=2)
        print(f"check: {a.json}")
    if a.order_out:
        with open(a.order_out, "w", encoding="utf-8") as f:
            json.dump(chk.order(), f, indent=2)
        print(f"buy-to-close order: {a.order_out}")
    return 2 if chk.verdict in ("CLOSE", "TAKE PROFIT") else 0


def _spy_guide(a) -> int:
    from .spy_guide import check_symbol, fetch_spy_data, spy_guide
    try:
        prices = reference = headlines = None
        symbol = a.symbol
        if a.ticker:
            tick = check_symbol(a.ticker)
            if symbol and check_symbol(symbol) != tick:
                raise ValueError("--symbol and --ticker name different funds")
            symbol = tick
            prices, reference, headlines = fetch_spy_data(tick, news=not (a.no_news or a.news))
        if a.prices:
            prices = a.prices
            if not symbol:
                name = os.path.splitext(os.path.basename(a.prices))[0]
                if name.upper() not in ("SPY", "SPYX"):
                    raise ValueError(f"give --symbol SPY or --symbol SPYX (the file name {name!r} is not SPY or SPYX)")
                symbol = name
        if prices is None:
            raise ValueError("give --prices FILE or --ticker SPY|SPYX")
        symbol = check_symbol(symbol)
        if a.reference:
            reference = a.reference
        if a.news and not a.no_news:
            headlines = a.news
        if a.no_news:
            headlines = None
        g = spy_guide(prices, symbol=symbol, as_of=a.as_of, reference=reference, shares=a.shares,
                      entry_price=a.entry_price, entry_date=a.entry_date, stop=a.stop, account=a.account, risk=a.risk,
                      horizon=a.horizon, band=a.band, trail_atr=a.trail_atr, cost=a.cost, cash_rate=a.cash_rate,
                      headlines=headlines, names=a.names, news_days=a.news_days, candles=not a.no_candles)
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    print(g.report())
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(g.to_dict(), f, indent=2)
        print(f"guide: {a.json}")
    if a.order_out:
        order = g.order()
        if order is None:
            why = (f"the entry action is {g.entry_action}" if g.entry_action == "WAIT" or a.account
                   else "give --account for the size of a buy")
            print(f"order: none (no SELL or TRIM of your shares, and no buy: {why})")
        else:
            with open(a.order_out, "w", encoding="utf-8") as f:
                json.dump(order, f, indent=2)
            print(f"order: {a.order_out}")
    return 2 if g.exit_action == "SELL" else 0


def _paper(a) -> int:
    """stratsignoff paper run | status | order | sell-call | close | cancel"""
    from .paper import (PaperAccount, PaperConfig, _guard, make_feed, occ_symbol, parse_occ, replay, run_cycle,
                        run_forever, write_report)
    try:
        cfg = PaperConfig.from_json(a.config)
        if a.paper_cmd == "run":
            if a.replay:
                replay(cfg, a.replay[0], a.replay[1])
                print(f"report: {cfg.dir}/report.md")
            elif a.once:
                run_cycle(cfg, make_feed(cfg.data))
                print(f"report: {cfg.dir}/report.md")
            else:
                run_forever(cfg)
            return 0
        if a.paper_cmd == "status":
            feed = make_feed(cfg.data)
            if a.account:
                acct = PaperAccount.load(cfg.account_path(a.account))
                print(json.dumps(acct.summary(), indent=2))
                for f in acct.state["fills"][-10:]:
                    print(f"  {f['date']}  {f['symbol']:<22}{f['qty']:>9g} at {f['price']:>10.2f}  {f['reason']}")
                for x in acct.state["pending"] + acct.state["open_orders"]:
                    o = x["order"]
                    print(f"  open {x['id']}  {o['side']} {o['qty']:g} {o['symbol']}"
                          + (f" limit {o['limit_price']}" if o.get("limit_price") is not None else " at the next open"))
                problems = acct.verify()
                print("check: " + ("OK" if not problems else "; ".join(problems)))
                return 0 if not problems else 1
            print(write_report(cfg, feed))
            return 0
        feed = make_feed(cfg.data, as_of=a.as_of)
        sym = a.symbol.upper() if getattr(a, "symbol", None) else None
        und = sym
        if sym:
            try:
                und = parse_occ(sym)["underlying"]
            except ValueError:
                und = sym
        today = feed.today([und] if und else cfg.watchlist)
        acct = cfg.open_account(a.account, today)
        acct.advance(feed, today)
        if a.paper_cmd == "cancel":
            ok = acct.cancel(a.id)
            acct.save()
            print("canceled" if ok else f"no open order {a.id}")
            return 0 if ok else 1
        guard = _guard(cfg.policy)
        if a.paper_cmd == "order":
            order = {"symbol": sym, "side": a.side, "qty": a.qty}
            if a.stop is not None:
                order["stop_price"] = a.stop
            if a.limit is not None:
                order["limit_price"] = a.limit
            bars = feed.bars(sym)
        elif a.paper_cmd == "close":
            pos = acct.positions.get(sym)
            if pos is None:
                print(f"error: account {acct.name} has no position in {sym}", file=sys.stderr)
                return 1
            order = {"symbol": sym, "side": "sell" if pos["qty"] > 0 else "buy", "qty": abs(pos["qty"])}
            if pos.get("asset_class") == "option":
                order.update(asset_class="option", option_type=pos["option_type"], underlying=pos["underlying"],
                             iv=pos.get("iv"))
            bars = feed.bars(pos.get("underlying") or sym)
        else:  # sell-call
            from .covered_call import pick_covered_call, realized_vol
            bars = feed.bars(sym)
            c = bars["close"].to_numpy()
            iv = 0.6 * (realized_vol(c, 20) + realized_vol(c, 60)) / 2.0
            if a.strike is not None and a.expiration:
                order = {"symbol": occ_symbol(sym, a.expiration, "call", a.strike), "side": "sell", "qty": a.contracts,
                         "asset_class": "option", "option_type": "call", "underlying": sym, "iv": iv}
            else:
                chain = feed.chain(sym)
                plan = pick_covered_call(bars, chain, symbol=sym, as_of=today.isoformat(), tenors=a.tenors,
                                         shares=max(int(acct.qty(sym)), 100), iv=None if chain is not None else iv)
                if plan.best is None:
                    print("no call passes the filters of the planner", file=sys.stderr)
                    return 2
                b = plan.best
                order = {**plan.order(), "qty": min(a.contracts, plan.contracts), "iv": b.iv or iv}
                print(f"best call: {b.expiration} {b.strike:g} ({b.tenor}-day, delta {b.delta:.2f}, keep {b.p_keep:.0%})")
        r = acct.place(order, feed, today, guard, bars, immediate=True, note=f"manual {a.paper_cmd}")
        acct.snapshot(feed, today)
        acct.save()
        d = r.get("decision") or {}
        print(f"{r['id']}  {r['status'].upper()}  {order['side']} {order['qty']:g} {order['symbol']}"
              + (f" at {r['fill']['price']:.2f}" if r.get("fill") else "")
              + (f"  ({r['why']})" if r.get("why") else ""))
        for v in d.get("violations", []):
            print(f"  violation {v['rule']}: {v['message']}")
        for w in d.get("warnings", []):
            print(f"  warning {w['rule']}: {w['message']}")
        print(f"account {acct.name}: cash {acct.cash:,.2f}, equity {acct.equity(acct.marks(feed, today)):,.2f}")
        return 0 if r["status"] in ("filled", "open", "pending") else 2
    except (ValueError, KeyError, OSError, RuntimeError) as exc:
        msg = exc.args[0] if isinstance(exc, KeyError) and exc.args else str(exc)
        print(f"error: {msg}", file=sys.stderr)
        return 1


def _candle_prices(a):
    from .covered_call import fetch_yahoo_prices, load_prices
    if a.ticker:
        return fetch_yahoo_prices(a.ticker), a.symbol or a.ticker.upper()
    if a.prices:
        return load_prices(a.prices), a.symbol or os.path.splitext(os.path.basename(a.prices))[0].upper()
    raise ValueError("give --prices FILE or --ticker SYMBOL")


def _write_json(path, data, label) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"{label}: {path}")


def _candles(a) -> int:
    from .candle_book import export_book, pattern_book, pattern_card
    from .candles import pattern_stats, scan_candles
    try:
        book = pattern_book()
        if a.candles_cmd == "info":
            p = book.find(" ".join(a.name))
            if a.json:
                links = [{"link": label, "id": q.id, "name": q.name} for label, q in book.related(p.id)]
                print(json.dumps({**p.to_dict(), "links": links}, indent=2))
            else:
                print(pattern_card(p, book))
            return 0
        if a.candles_cmd == "list":
            pats = book.select(family=a.family, direction=a.direction, kind=a.kind, role=a.role, feature=a.feature)
            if a.json:
                print(json.dumps([{"id": p.id, "name": p.name, "family": p.family, "signal": p.signal,
                                   "candles": p.candles, "prior_trend": p.prior_trend} for p in pats], indent=2))
                return 0
            print(f"{len(pats)} of {len(book)} patterns")
            print(f"  {'Pattern':<34}{'Signal':<24}{'Candles':>7}  {'Trend':<6}Family")
            for p in pats:
                count = f"{p.candles}{'+' if p.variable else ''}"
                print(f"  {p.name:<34}{p.signal:<24}{count:>7}  {p.prior_trend:<6}{book.families[p.family]['name']}")
            return 0
        if a.candles_cmd == "export":
            paths = export_book(a.out, book)
            print(f"wrote {len(book)} pattern cards to {paths['cards']}")
            for key in ("sheet", "markdown", "graph_json", "mermaid", "dot"):
                print(f"wrote {paths[key]}")
            return 0
        prices, symbol = _candle_prices(a)
        if a.candles_cmd == "check":
            from .candle_check import candle_check
            chk = candle_check(prices, symbol=symbol, as_of=a.as_of, recent=a.recent, min_score=a.min_score,
                               book=book)
            print(chk.report(a.action))
            if a.json:
                _write_json(a.json, chk.to_dict(a.action), "check")
            return 2 if a.action and chk.verdict(a.action) == "CONFLICT" else 0
        if a.candles_cmd == "scan":
            scan = scan_candles(prices, symbol=symbol, as_of=a.as_of, last=a.last, patterns=a.pattern,
                                levels=not a.no_levels, book=book)
            print(scan.report(show_shapes=a.all))
            if a.json:
                _write_json(a.json, scan.to_dict(), "scan")
            return 0
        stats = pattern_stats(prices, symbol=symbol, as_of=a.as_of, horizon=a.horizon, confirm=a.confirm,
                              min_count=a.min_count, patterns=a.pattern, book=book)
        print(stats.report(top=a.top))
        if a.json:
            _write_json(a.json, stats.to_dict(), "stats")
        return 0
    except KeyError as exc:
        print(f"error: {exc.args[0]}", file=sys.stderr)
        return 1
    except (ValueError, RuntimeError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="stratsignoff",
                                 description="Go-live sign-off for trading strategies and AI trading agents.")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--scenarios", type=int, default=20, help="number of random scenarios")
        p.add_argument("--bars", type=int, default=500, help="bars in each scenario")
        p.add_argument("--target", type=float, default=90.0, help="percent of market conditions to test")
        p.add_argument("--targeted-rounds", type=int, default=3, help="maximum extra rounds aimed at untested conditions")
        p.add_argument("--first-seed", type=int, default=0, help="seed of the first scenario")
        p.add_argument("--policy", help="risk policy JSON file")
        p.add_argument("--exclude", action="append",
                       help="market condition to leave out of the target, e.g. 'event_x_position:halt x long'")
        p.add_argument("--out", default="signoff-report", help="folder for the reports")
        p.add_argument("--prices", help="CSV of daily prices of a stock: the scenarios are block-bootstrap paths "
                                        "of this history (default: synthetic scenarios)")
        p.add_argument("--block", type=int, default=20, help="bars in each block of the history (with --prices)")

    p = sub.add_parser("demo", help="sign off the three built-in example strategies")
    common(p)
    p = sub.add_parser("run", help="sign off one strategy")
    p.add_argument("strategy")
    common(p)
    p = sub.add_parser("replay", help="replay one scenario and print every rule breach")
    p.add_argument("strategy")
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--bars", type=int, default=500)
    p.add_argument("--policy")
    p.add_argument("--mix", help="JSON market mix from the report, for targeted runs")
    p.add_argument("--prices", help="CSV of daily prices: replay a scenario of this history (as in the sign-off)")
    p.add_argument("--block", type=int, default=20, help="bars in each block of the history (with --prices)")
    p = sub.add_parser("check-order", help="check one order against a risk policy")
    p.add_argument("--policy")
    p.add_argument("--order", required=True)
    p.add_argument("--portfolio", required=True)
    p.add_argument("--prices", help="CSV of daily prices of the symbol (or the underlying) for the candle check")
    p.add_argument("--as-of", help="last date of the prices to use, YYYY-MM-DD")
    p = sub.add_parser("covered-call", help="choose the best covered call for 7, 14 or 21 days")
    p.add_argument("--prices", help="CSV of daily prices: date, open, high, low, close[, volume]")
    p.add_argument("--chain", help="CSV of option quotes: expiration, strike, bid, ask[, type, iv, open_interest]")
    p.add_argument("--ticker", help="read prices, quotes and events from Yahoo Finance (needs: pip install yfinance)")
    p.add_argument("--symbol", help="stock symbol for the report and the order")
    p.add_argument("--as-of", help="analysis date YYYY-MM-DD (default: the last date in the prices)")
    p.add_argument("--tenors", type=int, nargs="+", default=[7, 14, 21], help="days to expiration to examine")
    p.add_argument("--shares", type=int, default=100, help="shares that you own (100 for each contract)")
    p.add_argument("--cost-basis", type=float, help="your cost for each share: strikes below it are not used")
    p.add_argument("--earnings", help="next earnings date YYYY-MM-DD")
    p.add_argument("--ex-dividend", help="next ex-dividend date YYYY-MM-DD")
    p.add_argument("--dividend", type=float, help="dividend for each share")
    p.add_argument("--rate", type=float, default=0.04, help="risk-free rate as a decimal")
    p.add_argument("--iv", type=float, help="volatility for model prices when there is no chain, for example 0.30")
    p.add_argument("--fee", type=float, default=0.65, help="commission for each contract")
    p.add_argument("--max-delta", type=float, default=0.50, help="highest call delta to use")
    p.add_argument("--min-open-interest", type=int, default=10, help="lowest open interest to use")
    p.add_argument("--top", type=int, default=3, help="calls to show for each tenor")
    p.add_argument("--json", help="write the full plan to this JSON file")
    p.add_argument("--order-out", help="write the best call as an order JSON file for check-order")
    p.add_argument("--no-candles", action="store_true", help="do not use candlestick signals for the target delta")
    p = sub.add_parser("call-check", help="hold or close a covered call that you sold: chance to keep the shares")
    p.add_argument("--strike", type=float, required=True, help="strike of the call that you sold")
    p.add_argument("--expiration", required=True, help="expiration of the call YYYY-MM-DD")
    p.add_argument("--prices", help="CSV of daily prices: date, open, high, low, close[, volume]")
    p.add_argument("--chain", help="CSV of option quotes (the call and the later calls for roll ideas)")
    p.add_argument("--ticker", help="read prices, quotes, events and headlines from Yahoo Finance (needs: pip install yfinance)")
    p.add_argument("--symbol", help="stock symbol for the report and the order")
    p.add_argument("--as-of", help="analysis date YYYY-MM-DD (default: the last date in the prices)")
    p.add_argument("--bid", type=float, help="bid of your call now (with --ask; else the chain)")
    p.add_argument("--ask", type=float, help="ask of your call now (with --bid; else the chain)")
    p.add_argument("--premium", type=float, help="premium that you received for each share when you sold the call")
    p.add_argument("--contracts", type=int, default=1, help="contracts that you sold")
    p.add_argument("--assignment-ok", action="store_true", help="you accept to sell the shares at the strike")
    p.add_argument("--news", help="headlines: a JSON file (list of title and time) or a text file (one per line)")
    p.add_argument("--no-news", action="store_true", help="do not use headlines")
    p.add_argument("--names", nargs="+", help="words that name the stock in a headline (default: the symbol)")
    p.add_argument("--news-days", type=int, default=7, help="days of headlines to use")
    p.add_argument("--earnings", help="next earnings date YYYY-MM-DD")
    p.add_argument("--ex-dividend", help="next ex-dividend date YYYY-MM-DD")
    p.add_argument("--dividend", type=float, help="dividend for each share")
    p.add_argument("--rate", type=float, default=0.04, help="risk-free rate as a decimal")
    p.add_argument("--iv", type=float, help="volatility to use when the quote gives none, for example 0.30")
    p.add_argument("--fee", type=float, default=0.65, help="commission for each contract")
    p.add_argument("--close-prob", type=float, default=0.50, help="chance of assignment that says CLOSE")
    p.add_argument("--watch-prob", type=float, default=0.35, help="chance of assignment that says HOLD, WATCH")
    p.add_argument("--take-profit", type=float, default=0.80, help="share of the premium that says TAKE PROFIT")
    p.add_argument("--market-weight", type=float, default=0.6, help="weight of the market chance in the blend (0 to 1)")
    p.add_argument("--json", help="write the full check to this JSON file")
    p.add_argument("--order-out", help="write the buy-to-close order as a JSON file for check-order")
    p.add_argument("--no-candles", action="store_true", help="do not use candlestick signals in the view")
    p = sub.add_parser("spy-guide", help="when to buy and when to sell SPY or SPYX, with the evidence of their history")
    p.add_argument("--ticker", help="SPY or SPYX: read the whole price history and the headlines from Yahoo Finance "
                                    "(needs: pip install yfinance); SPYX also reads SPY as its reference")
    p.add_argument("--prices", help="CSV of daily prices: date, open, high, low, close[, adj_close, volume]")
    p.add_argument("--symbol", help="SPY or SPYX (default: --ticker, or the name of the price file)")
    p.add_argument("--reference", help="CSV of the SPY prices: the reference of SPYX")
    p.add_argument("--as-of", help="analysis date YYYY-MM-DD (default: the last date in the prices)")
    p.add_argument("--shares", type=float, default=0, help="shares that you hold")
    p.add_argument("--entry-price", type=float, help="the price that you paid for each share")
    p.add_argument("--entry-date", help="the date of your buy YYYY-MM-DD: the protective stop uses the highest close "
                                        "since then (default: the last 63 days)")
    p.add_argument("--stop", type=float, help="your stop price: a close at or below it says SELL")
    p.add_argument("--account", type=float, help="the value of your account, for the size of a new position")
    p.add_argument("--risk", type=float, default=0.01, help="share of the account to lose at the stop (0.01 is 1%%)")
    p.add_argument("--horizon", type=int, default=20, help="trading days for the chances")
    p.add_argument("--band", type=float, default=0.01, help="band around the 200-day average (0.01 is 1%%)")
    p.add_argument("--trail-atr", type=float, default=3.0, help="protective stop: ATRs below the highest close")
    p.add_argument("--cost", type=float, default=0.0005, help="cost of each trade in the test of the trend rule, "
                                                               "as a share of the price")
    p.add_argument("--cash-rate", type=float, default=0.0, help="yearly interest on cash in the test, as a decimal")
    p.add_argument("--news", help="headlines: a JSON file (list of title and time) or a text file (one per line)")
    p.add_argument("--no-news", action="store_true", help="do not use headlines")
    p.add_argument("--names", nargs="+", help="words that make a headline count (default: market words)")
    p.add_argument("--news-days", type=int, default=7, help="days of headlines to use")
    p.add_argument("--no-candles", action="store_true", help="do not use the candle check in the view")
    p.add_argument("--json", help="write the full guide to this JSON file")
    p.add_argument("--order-out", help="write the order of the guide (sell, trim or buy) as a JSON file for check-order")
    p = sub.add_parser("candles", help="find candlestick patterns and read the pattern book")
    csub = p.add_subparsers(dest="candles_cmd", required=True)

    def price_args(q):
        q.add_argument("--prices", help="CSV of daily prices: date, open, high, low, close[, volume]")
        q.add_argument("--ticker", help="read 2 years of daily prices from Yahoo Finance (needs: pip install yfinance)")
        q.add_argument("--symbol", help="stock symbol for the report")
        q.add_argument("--as-of", help="last date to use, YYYY-MM-DD (default: the last date in the prices)")
        q.add_argument("--pattern", nargs="+", help="find only these patterns (ids or names)")
        q.add_argument("--json", help="also write the full result to this JSON file")

    q = csub.add_parser("check", help="examine a stock decision with the candles of the pattern book")
    q.add_argument("--prices", help="CSV of daily prices: date, open, high, low, close[, volume]")
    q.add_argument("--ticker", help="read 2 years of daily prices from Yahoo Finance (needs: pip install yfinance)")
    q.add_argument("--symbol", help="stock symbol for the report")
    q.add_argument("--as-of", help="decision date YYYY-MM-DD (default: the last date in the prices)")
    q.add_argument("--action", choices=CHECK_ACTIONS, help="the decision to examine (default: all decisions)")
    q.add_argument("--min-score", type=float, default=2.0, help="evidence score that sets a bias")
    q.add_argument("--recent", type=int, default=3, help="bars of signals to read, with the decision bar")
    q.add_argument("--json", help="also write the full result to this JSON file")
    q = csub.add_parser("scan", help="find the patterns of the last bars")
    price_args(q)
    q.add_argument("--last", type=int, default=30, help="bars to report (0 = all bars)")
    q.add_argument("--all", action="store_true", help="also show shapes (candles without a trend rule)")
    q.add_argument("--no-levels", action="store_true", help="do not look for support and resistance levels")
    q = csub.add_parser("stats", help="measure how each pattern worked on the prices")
    price_args(q)
    q.add_argument("--horizon", type=int, default=5, help="bars from the signal to the measured close")
    q.add_argument("--confirm", action="store_true", help="start at the close of a confirmation candle")
    q.add_argument("--min-count", type=int, default=5, help="fewest matches for a pattern in the table")
    q.add_argument("--top", type=int, default=20, help="patterns to show")
    q = csub.add_parser("info", help="show one pattern of the pattern book")
    q.add_argument("name", nargs="+", help="pattern id, name or other name, for example: morning star")
    q.add_argument("--json", action="store_true", help="print JSON")
    q = csub.add_parser("list", help="list the patterns of the pattern book")
    q.add_argument("--family", help="family id, for example: doji")
    q.add_argument("--direction", choices=["bullish", "bearish", "neutral"])
    q.add_argument("--kind", choices=["reversal", "continuation", "breakout", "momentum", "indecision"])
    q.add_argument("--role", choices=["signal", "shape"])
    q.add_argument("--feature", help="feature id, for example: gap or long_lower_shadow")
    q.add_argument("--json", action="store_true", help="print JSON")
    q = csub.add_parser("export", help="write the reference page, pattern images and graph files")
    q.add_argument("--out", default="pattern-book", help="output folder")
    p = sub.add_parser("paper", help="paper trading: virtual accounts without money, theories and their scorecard")
    psub = p.add_subparsers(dest="paper_cmd", required=True)

    def pcfg(q):
        q.add_argument("--config", default="paper.json", help="paper-trading configuration (JSON), for example examples/paper.json")

    q = psub.add_parser("run", help="run the theories: one day (--once), past days (--replay), or each trading day")
    pcfg(q)
    q.add_argument("--once", action="store_true", help="run one cycle now, then stop (for a scheduler)")
    q.add_argument("--replay", nargs=2, metavar=("FROM", "TO"), help="run each trading day from FROM to TO (prices in files)")
    q = psub.add_parser("status", help="show the accounts, the positions and the scorecard of the theories")
    pcfg(q)
    q.add_argument("--account", help="show one account: summary, last fills, open orders and the check")
    q = psub.add_parser("order", help="put one stock order into a paper account")
    pcfg(q)
    q.add_argument("--account", default="manual", help="account name (default: manual)")
    q.add_argument("--symbol", required=True)
    q.add_argument("--side", choices=["buy", "sell"], required=True)
    q.add_argument("--qty", type=float, required=True)
    q.add_argument("--stop", type=float, help="protective stop price")
    q.add_argument("--limit", type=float, help="limit price (the order stays open until the price reaches it)")
    q.add_argument("--as-of", help="date of the prices, for prices in files (default: the last date)")
    q = psub.add_parser("sell-call", help="sell a covered call: the best call of the planner, or --strike and --expiration")
    pcfg(q)
    q.add_argument("--account", default="manual")
    q.add_argument("--symbol", required=True)
    q.add_argument("--strike", type=float)
    q.add_argument("--expiration", help="YYYY-MM-DD")
    q.add_argument("--contracts", type=int, default=1)
    q.add_argument("--tenors", type=int, nargs="+", default=[7, 14, 21])
    q.add_argument("--as-of")
    q = psub.add_parser("close", help="close one position at the last price")
    pcfg(q)
    q.add_argument("--account", default="manual")
    q.add_argument("--symbol", required=True, help="stock symbol or OCC option symbol")
    q.add_argument("--as-of")
    q = psub.add_parser("cancel", help="cancel an open limit order or a pending order")
    pcfg(q)
    q.add_argument("--account", default="manual")
    q.add_argument("--id", required=True)
    q.add_argument("--as-of")
    p = sub.add_parser("mcp", help="serve the pre-trade guard and the pattern tools over MCP (stdio)")
    p.add_argument("--policy")

    a = ap.parse_args(argv)
    if a.cmd in ("demo", "run", "replay"):
        try:
            gen = _generator(a)
        except (ValueError, OSError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        if gen is not None and a.cmd != "replay":
            print(f"scenarios: {gen.describe()}")
    if a.cmd == "demo":
        from .examples import BUILTIN
        results = [_signoff_one(c, a, _policy(a.policy), gen) for c in BUILTIN.values()]
        return 0 if results[0].passed and not any(r.passed for r in results[1:]) else 1
    if a.cmd == "run":
        return 0 if _signoff_one(load_strategy(a.strategy), a, _policy(a.policy), gen).passed else 1
    if a.cmd == "replay":
        from .engine import Engine
        from .reconcile import Reconciler
        from .scenarios import ScenarioGenerator
        mix = json.loads(a.mix) if a.mix else {}
        from .signoff import config_for_rules
        data = (gen or ScenarioGenerator()).generate(a.seed, a.bars, **mix)
        rules = _policy(a.policy).as_rules()
        res = Engine(load_strategy(a.strategy)(), data, config_for_rules(rules)).run()
        n = 0
        for rule in rules:
            for b in rule.check(res.snapshots):
                s = res.snapshots[b.t]
                name = f"{b.rule} (soft)" if rule.soft else b.rule
                print(f"bar {b.t:>4}  {name:<24} {b.message}  [regime={s['regime']} event={s['event'] or '-'} qty={s['qty']:g}]")
                n += 0 if rule.soft else 1
        for k in Reconciler().check(res):
            print(f"bar {k.t:>4}  reconciliation {k.field}: engine {k.engine:.4f} vs reference {k.reference:.4f}")
            n += 1
        print(f"{n} failure(s) for seed {a.seed}")
        return 1 if n else 0
    if a.cmd == "check-order":
        from .candles import prices_until
        from .guard import PreTradeGuard
        try:
            bars = prices_until(a.prices, a.as_of) if a.prices else None
        except (ValueError, OSError) as exc:
            print(f"error: {exc}", file=sys.stderr)
            return 1
        with open(a.order) as f1, open(a.portfolio) as f2:
            d = PreTradeGuard(_policy(a.policy)).check(json.load(f1), json.load(f2), bars=bars)
        print(json.dumps(d.to_dict(), indent=2))
        return 0 if d.allowed else 2
    if a.cmd == "covered-call":
        return _covered_call(a)
    if a.cmd == "call-check":
        return _call_check(a)
    if a.cmd == "spy-guide":
        return _spy_guide(a)
    if a.cmd == "candles":
        return _candles(a)
    if a.cmd == "paper":
        return _paper(a)
    if a.cmd == "mcp":
        from .mcp_server import serve
        serve(_policy(a.policy))
        return 0
    return 1


if __name__ == "__main__":  # pragma: no cover
    sys.exit(main())
