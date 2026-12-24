"""Group 5: the pattern book (knowledge graph) itself: once, not for a stock."""
import json
import os
import xml.etree.ElementTree as ET

from harness import OUT, cli, feature
import stratsignoff as ss


def run():
    book = ss.pattern_book()
    with feature("F27", "Pattern book: size, links, example prices of each pattern find the pattern", "ALL") as f:
        f.check("108 patterns", len(book) == 108, len(book))
        f.check("16 families", len(book.families) == 16, len(book.families))
        n_links = sum(len(book.related(p.id)) for p in book)
        f.check("links exist for the patterns", n_links > 0, n_links)
        missed = []
        for p in book:
            df = ss.example_prices(p, book=book)
            sig = ss.pattern_signals(df, patterns=[p.id], book=book)
            if not bool(sig[p.id].iloc[-1]):
                missed.append(p.id)
        f.check("the example prices of every pattern match the pattern on the last bar", not missed, missed)
        for p in list(book)[:108]:
            ET.fromstring(ss.pattern_svg(p, book=book))
        f.check("every pattern image is valid SVG", True)
        ET.fromstring(ss.cheat_sheet_svg(book=book))
        f.check("the sheet of all patterns is valid SVG", True)
        md = ss.book_markdown(book)
        f.check("the reference page names every pattern", all(p.name in md for p in book))
        f.notes = {"links": n_links}

    with feature("F28", "candles list (filters) and candles export", "ALL") as f:
        code, out, err = cli(f, "candles", "list", "--json")
        allp = json.loads(out)
        f.check("list: 108 patterns", len(allp) == 108)
        for opt, val, key in (("--family", "doji", "family"), ("--direction", "bullish", None), ("--kind", "reversal", None),
                              ("--role", "signal", None), ("--feature", "gap", None)):
            code, out, err = cli(f, "candles", "list", opt, val, "--json")
            got = json.loads(out)
            want = book.select(**{opt[2:]: val})
            f.check(f"list {opt} {val}: same patterns as the book", sorted(x["id"] for x in got) == sorted(p.id for p in want),
                    (len(got), len(want)))
            f.check(f"list {opt} {val}: a subset", 0 < len(got) < 108, len(got))
        code, out, err = cli(f, "candles", "list", "--family", "no_such_family")
        f.check("list with an unknown family: exit 1 or no patterns", code == 1 or "0 of 108" in out, (code, out[:100], err[:100]))
        exp = os.path.join(OUT, "work", "pattern-book")
        code, out, err = cli(f, "candles", "export", "--out", exp)
        f.check("export: exit 0", code == 0, err[-200:])
        g = json.load(open(os.path.join(exp, "candle-knowledge-graph.json")))
        f.check("export: graph JSON has 108 pattern nodes", sum(1 for n in g["nodes"] if n.get("type") == "pattern") == 108
                or len([n for n in g["nodes"] if n.get("kind") == "pattern"]) == 108 or len(g.get("patterns", [])) == 108,
                list(g.keys()))
        svgs = [x for x in os.listdir(os.path.join(exp, "patterns")) if x.endswith(".svg")]
        f.check("export: one image for each pattern", len(svgs) >= 108, len(svgs))
        for n in ("candle-knowledge-graph.mmd", "candle-knowledge-graph.dot", "candlestick-patterns.md"):
            f.check(f"export: {n}", os.path.exists(os.path.join(exp, n)))
        code, out, err = cli(f, "candles", "info", "no such pattern")
        f.check("info with an unknown name: exit 1 with a message", code == 1 and err.strip(), err[-200:])
