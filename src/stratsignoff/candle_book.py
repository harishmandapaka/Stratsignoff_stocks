"""The pattern book: a knowledge graph of candlestick and price-action patterns.

The book is the JSON file ``data/candle_patterns.json`` in this package. Each pattern has its signal, the
prior trend it needs, its rules in plain words, its features and one example. Typed links between patterns
(opposite, same shape, variant of, contains, confirms, builds on, similar to) make the graph. Features link
each pattern to the parts of a candle that its rules look at.

The scanner in ``candles.py`` uses the links to keep the most specific match on each bar. This module loads,
queries, draws and exports the book. It has no detection logic.
"""
from __future__ import annotations

import difflib
import html
import json
import re
from dataclasses import asdict, dataclass
from functools import lru_cache
from importlib import resources
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Set, Tuple, Union

import pandas as pd

BOOK_FILE = "candle_patterns.json"
DIRECTIONS = ("bullish", "bearish", "neutral")
KINDS = ("reversal", "continuation", "breakout", "momentum", "indecision")
TRENDS = ("up", "down", "any")
ROLES = ("signal", "shape")
RELATIONS: Dict[str, str] = {
    "opposite": "The mirror pattern. Its signal is the opposite signal, if the pattern has one.",
    "same_shape": "The same candles. The prior trend sets the signal.",
    "variant_of": "A stricter form of the linked pattern.",
    "contains": "The pattern ends with the linked pattern. The scan shows only the larger pattern.",
    "confirms": "The linked pattern plus one candle that confirms it.",
    "builds_on": "The pattern starts from the linked pattern.",
    "similar_to": "A related shape or signal.",
}
SYMMETRIC = frozenset({"opposite", "same_shape", "similar_to"})
_LABEL = {"opposite": "opposite", "same_shape": "same shape", "variant_of": "variant of", "contains": "contains",
          "confirms": "confirms", "builds_on": "builds on", "similar_to": "similar to"}
_INVERSE = {"variant_of": "stricter form", "contains": "part of", "confirms": "confirmed by", "builds_on": "used by"}
_ORDER = ["opposite", "same shape", "variant of", "stricter form", "contains", "part of", "confirms", "confirmed by",
          "builds on", "used by", "similar to"]
LEAD_BARS = 12  # bars before an example: they set the prior trend and the averages


def _norm(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", str(text).lower())


@dataclass(frozen=True)
class Pattern:
    """One pattern of the book."""

    id: str
    name: str
    family: str
    candles: int                  # candles in the pattern (the minimum for a pattern of variable length)
    direction: str                # bullish, bearish or neutral
    kind: str                     # reversal, continuation, breakout, momentum or indecision
    role: str                     # signal, or shape (one candle described without a trend)
    prior_trend: str              # up, down or any
    about: str
    rules: Tuple[str, ...]
    example: Tuple[Tuple[float, float, float, float], ...]   # open, high, low, close
    aliases: Tuple[str, ...] = ()
    features: Tuple[str, ...] = ()
    variable: bool = False        # True when the number of candles changes from match to match
    note: str = ""
    contested: bool = False       # True when tests disagree with the classic meaning
    talib: str = ""               # the TA-Lib function with the same idea, if any
    confirm: str = ""             # a confirmation rule that replaces the default one

    @property
    def signal(self) -> str:
        """The direction and the kind, for example "bullish reversal" or "indecision"."""
        return self.kind if self.direction == "neutral" else f"{self.direction} {self.kind}"

    @property
    def confirmation(self) -> str:
        if self.confirm:
            return self.confirm
        if self.direction == "bullish":
            return "The next close is higher than the last close of the pattern."
        if self.direction == "bearish":
            return "The next close is lower than the last close of the pattern."
        return "No confirmation rule. The next candles set the direction."

    def all_rules(self) -> List[str]:
        """The rules, with the prior trend as the first rule."""
        trend = {"up": "The prior trend is up.", "down": "The prior trend is down."}.get(self.prior_trend)
        return ([trend] if trend else []) + list(self.rules)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.update(rules=self.all_rules(), example=[list(x) for x in self.example], aliases=list(self.aliases),
                 features=list(self.features), signal=self.signal, confirmation=self.confirmation)
        return d


class PatternBook:
    """Patterns, families, concepts and the links between them, with graph queries."""

    def __init__(self, data: dict):
        self.schema = str(data.get("schema", ""))
        self.version = str(data.get("version", ""))
        self.families: Dict[str, dict] = dict(data["families"])
        self.concepts: Dict[str, dict] = dict(data.get("concepts", {}))
        self.references: List[dict] = list(data.get("references", []))
        self.patterns: Dict[str, Pattern] = {}
        for raw in data["patterns"]:
            p = Pattern(
                id=raw["id"], name=raw["name"], family=raw["family"], candles=int(raw["candles"]),
                direction=raw["direction"], kind=raw["kind"], role=raw["role"], prior_trend=raw["prior_trend"],
                about=raw["about"], rules=tuple(raw["rules"]),
                example=tuple(tuple(float(v) for v in bar) for bar in raw["example"]),
                aliases=tuple(raw.get("aliases", ())), features=tuple(raw.get("features", ())),
                variable=bool(raw.get("variable", False)), note=raw.get("note", ""),
                contested=bool(raw.get("contested", False)), talib=raw.get("talib", ""), confirm=raw.get("confirm", ""))
            if p.id in self.patterns:
                raise ValueError(f"duplicate pattern id: {p.id}")
            self.patterns[p.id] = p
        self.links: List[Tuple[str, str, str]] = [(e["from"], e["type"], e["to"]) for e in data.get("links", [])]
        self._parents: Dict[str, Set[str]] = {pid: set() for pid in self.patterns}
        self._contains: Dict[str, Set[str]] = {pid: set() for pid in self.patterns}
        self._check()
        for a, rel, b in self.links:
            if rel == "variant_of":
                self._parents[a].add(b)
            elif rel == "contains":
                self._contains[a].add(b)
        self._index: Dict[str, str] = {}
        for p in self.patterns.values():
            keys = [p.id, p.name, *p.aliases, *(re.sub(r"\(.*?\)", "", a) for a in p.aliases)]
            for key in keys:
                self._index.setdefault(_norm(key), p.id)
        for pid in self.patterns:   # variant_of must not loop
            self.ancestors(pid)

    # ---- container protocol
    def __len__(self) -> int:
        return len(self.patterns)

    def __iter__(self):
        return iter(self.patterns.values())

    def __contains__(self, name) -> bool:
        return _norm(name) in self._index

    def __getitem__(self, name) -> Pattern:
        return self.find(name)

    # ---- checks
    def _check(self) -> None:
        problems = []
        for p in self.patterns.values():
            for value, allowed, what in ((p.direction, DIRECTIONS, "direction"), (p.kind, KINDS, "kind"),
                                         (p.prior_trend, TRENDS, "prior_trend"), (p.role, ROLES, "role")):
                if value not in allowed:
                    problems.append(f"{p.id}: {what} {value!r} is not one of {allowed}")
            if p.family not in self.families:
                problems.append(f"{p.id}: unknown family {p.family!r}")
            problems += [f"{p.id}: unknown feature {f!r}" for f in p.features if f not in self.concepts]
            if len(p.example) < p.candles:
                problems.append(f"{p.id}: the example has fewer than {p.candles} candles")
            for bar in p.example:
                o, h, lo, c = bar
                if not (h >= max(o, c) and lo <= min(o, c)):
                    problems.append(f"{p.id}: example bar {bar} is not a valid candle")
        for a, rel, b in self.links:
            if rel not in RELATIONS:
                problems.append(f"link {a} {rel} {b}: unknown link type")
            if a not in self.patterns or b not in self.patterns:
                problems.append(f"link {a} {rel} {b}: unknown pattern")
            if a == b:
                problems.append(f"link {a} {rel} {b}: a pattern cannot link to itself")
        for cid, c in self.concepts.items():
            problems += [f"concept {cid}: unknown part {x!r}" for x in c.get("parts", ()) if x not in self.concepts]
        if problems:
            raise ValueError("the pattern book has problems:\n  " + "\n  ".join(problems))

    # ---- lookups
    def find(self, name) -> Pattern:
        """A pattern by id, name or alias. Case, spaces and punctuation do not matter."""
        if isinstance(name, Pattern):
            return name
        pid = self._index.get(_norm(name))
        if pid is None:
            hints = self.suggest(name)
            more = f" Close matches: {', '.join(hints)}." if hints else ""
            raise KeyError(f"no pattern named {name!r} in the pattern book.{more}")
        return self.patterns[pid]

    def suggest(self, text, n: int = 5) -> List[str]:
        """Names of patterns close to the text."""
        key = _norm(text)
        names = {_norm(p.name): p.name for p in self.patterns.values()}
        hits = [names[k] for k in names if key and key in k]
        hits += [names[k] for k in difflib.get_close_matches(key, list(names), n=n, cutoff=0.6) if names[k] not in hits]
        return hits[:n]

    def select(self, family: Optional[str] = None, direction: Optional[str] = None, kind: Optional[str] = None,
               role: Optional[str] = None, feature: Optional[str] = None, candles: Optional[int] = None) -> List[Pattern]:
        """Patterns that match every filter that is not None."""
        out = []
        for p in self.patterns.values():
            if family and p.family != family:
                continue
            if direction and p.direction != direction:
                continue
            if kind and p.kind != kind:
                continue
            if role and p.role != role:
                continue
            if feature and feature not in p.features:
                continue
            if candles and p.candles != candles:
                continue
            out.append(p)
        return out

    def ancestors(self, pid: str) -> Set[str]:
        """Patterns that this pattern is a stricter form of (variant_of links, followed to the end)."""
        out: Set[str] = set()
        todo, path = list(self._parents[pid]), {pid}
        while todo:
            q = todo.pop()
            if q in path:
                raise ValueError(f"variant_of links make a loop at {q}")
            if q not in out:
                out.add(q)
                todo.extend(self._parents[q])
        return out

    def kinds_of(self, pid: str) -> Set[str]:
        """The pattern and all the patterns it is a stricter form of."""
        return {pid} | self.ancestors(pid)

    def contained(self, pid: str) -> Set[str]:
        """Patterns that the last candle of this pattern always is (contains links)."""
        return set(self._contains[pid])

    def related(self, name) -> List[Tuple[str, Pattern]]:
        """(link label, pattern) for every link of the pattern, in both directions."""
        pid = self.find(name).id
        out = []
        for a, rel, b in self.links:
            if a == pid:
                out.append((_LABEL[rel], self.patterns[b]))
            elif b == pid:
                out.append((_LABEL[rel] if rel in SYMMETRIC else _INVERSE[rel], self.patterns[a]))
        return sorted(out, key=lambda x: (_ORDER.index(x[0]), x[1].name))

    def with_feature(self, feature: str) -> List[Pattern]:
        """Patterns that list the feature."""
        return [p for p in self.patterns.values() if feature in p.features]

    def parts_of(self, concept: str) -> Set[str]:
        """The concept and every candle part under it (part links, followed to the end)."""
        out, todo = set(), [concept]
        while todo:
            c = todo.pop()
            if c not in out:
                out.add(c)
                todo.extend(self.concepts[c].get("parts", ()))
        return out

    def uses(self, concept: str) -> List[Pattern]:
        """Patterns whose features are the concept or rest on it (for example every pattern that uses a shadow)."""
        return [p for p in self.patterns.values() if any(concept in self.parts_of(f) for f in p.features)]

    # ---- graph exports
    def graph(self) -> dict:
        """The knowledge graph as nodes and edges (patterns, families, signals and candle concepts)."""
        nodes, edges = [], []
        for fid, f in self.families.items():
            nodes.append({"id": f"family:{fid}", "type": "family", "label": f["name"], "about": f.get("about", "")})
        for cid, c in self.concepts.items():
            nodes.append({"id": f"concept:{cid}", "type": "concept", "label": c["name"], "group": c.get("group", ""),
                          "about": c.get("about", "")})
            edges += [{"source": f"concept:{cid}", "target": f"concept:{x}", "type": "part_of"} for x in c.get("parts", ())]
        signals = sorted({p.signal for p in self.patterns.values()})
        nodes += [{"id": f"signal:{s.replace(' ', '_')}", "type": "signal", "label": s} for s in signals]
        for p in self.patterns.values():
            nodes.append({"id": p.id, "type": "pattern", "label": p.name, "family": p.family, "signal": p.signal,
                          "direction": p.direction, "kind": p.kind, "role": p.role, "candles": p.candles,
                          "prior_trend": p.prior_trend, "contested": p.contested, "talib": p.talib})
            edges.append({"source": p.id, "target": f"family:{p.family}", "type": "member_of"})
            edges.append({"source": p.id, "target": f"signal:{p.signal.replace(' ', '_')}", "type": "signals"})
            edges += [{"source": p.id, "target": f"concept:{f}", "type": "has_feature"} for f in p.features]
        edges += [{"source": a, "target": b, "type": rel} for a, rel, b in self.links]
        return {"schema": "stratsignoff.candle-graph/1", "version": self.version, "directed": True,
                "nodes": nodes, "edges": edges}

    def to_mermaid(self, family: Optional[str] = None) -> str:
        """A Mermaid flowchart of the links. With a family: its patterns and their direct links."""
        inside = {p.id for p in self.patterns.values() if family is None or p.family == family}
        links = [(a, rel, b) for a, rel, b in self.links if a in inside or b in inside]
        shown = sorted(inside | {a for a, _, _ in links} | {b for _, _, b in links},
                       key=lambda pid: list(self.patterns).index(pid))
        lines = ["flowchart LR"]
        for pid in shown:
            lines.append(f'  {pid}["{self.patterns[pid].name}"]')
        arrows = {"opposite": "<-->|opposite|", "same_shape": "---|same shape|", "variant_of": "-->|variant of|",
                  "contains": "-->|contains|", "confirms": "==>|confirms|", "builds_on": "-->|builds on|"}
        for a, rel, b in links:
            lines.append(f"  {a} -. similar .- {b}" if rel == "similar_to" else f"  {a} {arrows[rel]} {b}")
        lines += ["  classDef bull fill:#dcfce7,stroke:#16a34a,color:#14532d",
                  "  classDef bear fill:#fee2e2,stroke:#dc2626,color:#7f1d1d",
                  "  classDef flat fill:#f3f4f6,stroke:#6b7280,color:#111827",
                  "  classDef other fill:#ffffff,stroke:#9ca3af,stroke-dasharray:4 3,color:#374151"]
        groups: Dict[str, List[str]] = {"bull": [], "bear": [], "flat": [], "other": []}
        for pid in shown:
            p = self.patterns[pid]
            key = "other" if pid not in inside else {"bullish": "bull", "bearish": "bear"}.get(p.direction, "flat")
            groups[key].append(pid)
        lines += [f"  class {','.join(ids)} {key}" for key, ids in groups.items() if ids]
        return "\n".join(lines) + "\n"

    def to_dot(self) -> str:
        """A Graphviz DOT graph: one cluster for each family, links as edges."""
        style = {"opposite": 'dir=both,color="#7c3aed"', "same_shape": 'dir=none,style=bold,color="#0891b2"',
                 "variant_of": 'color="#374151"', "contains": 'color="#374151",style=dashed',
                 "confirms": 'color="#16a34a",penwidth=2', "builds_on": 'color="#6b7280"',
                 "similar_to": 'dir=none,style=dotted,color="#9ca3af"'}
        fill = {"bullish": "#dcfce7", "bearish": "#fee2e2", "neutral": "#f3f4f6"}
        lines = ["digraph candle_patterns {", "  rankdir=LR;", '  node [shape=box,style="rounded,filled",fontname="Helvetica"];']
        for fid, f in self.families.items():
            lines.append(f'  subgraph "cluster_{fid}" {{')
            lines.append(f'    label="{f["name"]}"; color="#d1d5db";')
            for p in self.patterns.values():
                if p.family == fid:
                    lines.append(f'    {p.id} [label="{p.name}",fillcolor="{fill[p.direction]}"];')
            lines.append("  }")
        for a, rel, b in self.links:
            lines.append(f'  {a} -> {b} [label="{_LABEL[rel]}",{style[rel]}];')
        lines.append("}")
        return "\n".join(lines) + "\n"


@lru_cache(maxsize=1)
def _default_book() -> PatternBook:
    text = resources.files("stratsignoff").joinpath("data").joinpath(BOOK_FILE).read_text(encoding="utf-8")
    return PatternBook(json.loads(text))


def pattern_book(path: Union[str, Path, None] = None) -> PatternBook:
    """The pattern book of the package, or a book from a JSON file with the same layout."""
    if path is None:
        return _default_book()
    return PatternBook(json.loads(Path(path).read_text(encoding="utf-8")))


def pattern_card(pattern, book: Optional[PatternBook] = None) -> str:
    """A plain-text card of one pattern: signal, rules, confirmation, notes and links."""
    book = book or pattern_book()
    p = book.find(pattern)
    count = f"{p.candles}{' or more' if p.variable else ''} candle{'s' if p.candles > 1 or p.variable else ''}"
    lines = [p.name, f"  Signal        {p.signal} ({count}, role: {p.role})",
             f"  Family        {book.families[p.family]['name']}", f"  Prior trend   {p.prior_trend}"]
    if p.aliases:
        lines.append(f"  Other names   {', '.join(p.aliases)}")
    if p.talib:
        lines.append(f"  TA-Lib        {p.talib}")
    if p.features:
        lines.append(f"  Features      {', '.join(book.concepts[f]['name'].lower() for f in p.features)}")
    lines += ["", p.about, "", "Rules"]
    lines += [f"  {i}. {r}" for i, r in enumerate(p.all_rules(), 1)]
    lines += ["", f"Confirmation: {p.confirmation}"]
    if p.note:
        lines.append(f"Note: {p.note}")
    rel = book.related(p.id)
    if rel:
        lines += ["", "Links"] + [f"  {label:<15}{q.name}" for label, q in rel]
    return "\n".join(lines)


# ---------------------------------------------------------------------------- examples
def _lead_in(trend: str, first_open: float, n: int = LEAD_BARS) -> List[Tuple[float, float, float, float]]:
    """n candles that end at ``first_open`` and set the prior trend: down, up or flat (any)."""
    rows = []
    for k in range(n):
        if trend == "down":
            c = first_open + 0.4 * (n - 1 - k)
            o = c + 0.5
            hi, lo = o + 0.2, c - 0.2
        elif trend == "up":
            c = first_open - 0.4 * (n - 1 - k)
            o = c - 0.5
            hi, lo = c + 0.2, o - 0.2
        else:  # flat: every close is the same, so the trend is neither up nor down
            c = first_open
            o = c - 0.5 if k % 2 == 0 else c + 0.5
            hi, lo = max(o, c) + 0.2, min(o, c) - 0.2
        rows.append(tuple(round(x, 4) for x in (o, hi, lo, c)))
    return rows


def example_prices(pattern, lead: int = LEAD_BARS, start: str = "2026-01-05", book: Optional[PatternBook] = None) -> pd.DataFrame:
    """Daily prices that end with the example of a pattern, after ``lead`` bars that set its prior trend."""
    p = (book or pattern_book()).find(pattern)
    rows = _lead_in(p.prior_trend, p.example[0][0], lead) + [tuple(bar) for bar in p.example]
    df = pd.DataFrame(rows, columns=["open", "high", "low", "close"])
    df.insert(0, "date", pd.bdate_range(start, periods=len(rows)))
    df["volume"] = 1000.0
    return df


# ---------------------------------------------------------------------------- drawings
_GREEN, _RED, _GREY, _INK, _MUTED, _LINE = "#16a34a", "#dc2626", "#b6bcc6", "#111827", "#6b7280", "#e5e7eb"
_FONT = "Helvetica, Arial, sans-serif"
CELL_W, CELL_H = 220, 170


def _f(x: float) -> str:
    return f"{x:.1f}"


def _cell(p: Pattern, x0: float, y0: float, w: float = CELL_W, h: float = CELL_H, lead: int = 3,
          book: Optional[PatternBook] = None) -> List[str]:
    """SVG elements of one pattern card: title, signal, lead-in candles, pattern candles and an arrow."""
    rows = example_prices(p, book=book).tail(len(p.example) + lead)
    o, hi, lo, c = (rows[k].to_numpy(dtype=float) for k in ("open", "high", "low", "close"))
    n = len(rows)
    top, bottom, left, right = y0 + 46, y0 + h - 12, x0 + 12, x0 + w - 38
    pmax, pmin = float(hi.max()), float(lo.min())
    pad = (pmax - pmin) * 0.08 or 1.0
    pmax, pmin = pmax + pad, pmin - pad

    def y(v: float) -> float:
        return top + (pmax - v) / (pmax - pmin) * (bottom - top)

    out = [f'<rect x="{_f(x0 + 0.5)}" y="{_f(y0 + 0.5)}" width="{_f(w - 1)}" height="{_f(h - 1)}" rx="8" '
           f'fill="#ffffff" stroke="{_LINE}"/>']
    size = 12 if len(p.name) <= 24 else 10.5
    out.append(f'<text x="{_f(x0 + w / 2)}" y="{_f(y0 + 19)}" text-anchor="middle" font-family="{_FONT}" '
               f'font-size="{size}" font-weight="700" fill="{_INK}">{html.escape(p.name)}</text>')
    out.append(f'<text x="{_f(x0 + w / 2)}" y="{_f(y0 + 34)}" text-anchor="middle" font-family="{_FONT}" '
               f'font-size="10" fill="{_MUTED}">{html.escape(p.signal)} - {p.candles}{"+" if p.variable else ""} '
               f'candle{"s" if p.candles > 1 or p.variable else ""}</text>')
    slot = (right - left) / n
    bw = max(3.0, min(14.0, slot * 0.6))
    for i in range(n):
        cx = left + slot * (i + 0.5)
        if i < n - len(p.example):
            color = _GREY
        else:
            color = _GREEN if c[i] > o[i] else (_RED if c[i] < o[i] else _INK)
        out.append(f'<line x1="{_f(cx)}" y1="{_f(y(hi[i]))}" x2="{_f(cx)}" y2="{_f(y(lo[i]))}" stroke="{color}" stroke-width="1.5"/>')
        y1, y2 = y(max(o[i], c[i])), y(min(o[i], c[i]))
        out.append(f'<rect x="{_f(cx - bw / 2)}" y="{_f(y1)}" width="{_f(bw)}" height="{_f(max(y2 - y1, 1.6))}" fill="{color}"/>')
    ax, ay = right + 20, min(max(y(c[-1]), top + 16), bottom - 16)
    if p.direction == "bullish":
        out.append(f'<line x1="{_f(ax)}" y1="{_f(ay + 14)}" x2="{_f(ax)}" y2="{_f(ay - 8)}" stroke="{_GREEN}" stroke-width="2.5"/>')
        out.append(f'<path d="M{_f(ax - 6)},{_f(ay - 6)} L{_f(ax)},{_f(ay - 15)} L{_f(ax + 6)},{_f(ay - 6)} Z" fill="{_GREEN}"/>')
    elif p.direction == "bearish":
        out.append(f'<line x1="{_f(ax)}" y1="{_f(ay - 14)}" x2="{_f(ax)}" y2="{_f(ay + 8)}" stroke="{_RED}" stroke-width="2.5"/>')
        out.append(f'<path d="M{_f(ax - 6)},{_f(ay + 6)} L{_f(ax)},{_f(ay + 15)} L{_f(ax + 6)},{_f(ay + 6)} Z" fill="{_RED}"/>')
    else:
        out.append(f'<line x1="{_f(ax - 9)}" y1="{_f(ay)}" x2="{_f(ax + 9)}" y2="{_f(ay)}" stroke="{_MUTED}" stroke-width="2.5"/>')
        out.append(f'<path d="M{_f(ax - 14)},{_f(ay)} L{_f(ax - 7)},{_f(ay - 5)} L{_f(ax - 7)},{_f(ay + 5)} Z" fill="{_MUTED}"/>')
        out.append(f'<path d="M{_f(ax + 14)},{_f(ay)} L{_f(ax + 7)},{_f(ay - 5)} L{_f(ax + 7)},{_f(ay + 5)} Z" fill="{_MUTED}"/>')
    return out


def pattern_svg(pattern, book: Optional[PatternBook] = None) -> str:
    """An SVG card of one pattern, drawn from its example."""
    p = (book or pattern_book()).find(pattern)
    body = "\n".join(_cell(p, 0, 0, book=book))
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{CELL_W}" height="{CELL_H}" '
            f'viewBox="0 0 {CELL_W} {CELL_H}" role="img" aria-label="{html.escape(p.name)}">\n'
            f"<title>{html.escape(p.name)}: {html.escape(p.signal)}</title>\n{body}\n</svg>\n")


def cheat_sheet_svg(book: Optional[PatternBook] = None, patterns: Optional[Iterable] = None, cols: int = 8,
                    title: str = "Candlestick pattern book") -> str:
    """One SVG with a card for each pattern, in the order of the book (family by family)."""
    book = book or pattern_book()
    items = [book.find(x) for x in patterns] if patterns is not None else list(book)
    rows = -(-len(items) // cols)
    gap, head = 10, 74
    width = cols * CELL_W + (cols + 1) * gap
    height = head + rows * (CELL_H + gap) + gap
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}" '
           f'role="img" aria-label="{html.escape(title)}">',
           f'<rect width="{width}" height="{height}" fill="#f8fafc"/>',
           f'<text x="{gap + 4}" y="36" font-family="{_FONT}" font-size="26" font-weight="700" fill="{_INK}">{html.escape(title)}</text>',
           f'<text x="{gap + 4}" y="60" font-family="{_FONT}" font-size="13" fill="{_MUTED}">{len(items)} patterns. '
           "Grey candles set the prior trend. Green closes higher than it opens, red closes lower. "
           "The arrow shows the signal. Drawn by stratsignoff from its pattern book.</text>"]
    for i, p in enumerate(items):
        x0 = gap + (i % cols) * (CELL_W + gap)
        y0 = head + (i // cols) * (CELL_H + gap)
        out += _cell(p, x0, y0, book=book)
    out.append("</svg>")
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------- reference page
def _anchor(title: str) -> str:
    """The anchor that GitHub makes for a heading."""
    return re.sub(r"[^a-z0-9 _-]", "", title.lower()).replace(" ", "-")


def book_markdown(book: Optional[PatternBook] = None, image_dir: str = "patterns") -> str:
    """The reference page of the pattern book, in Markdown (GitHub renders the Mermaid graphs)."""
    book = book or pattern_book()
    pats = list(book)
    fam_count = {fid: sum(1 for p in pats if p.family == fid) for fid in book.families}
    lines = [
        "# Candlestick pattern book", "",
        f"This page is the reference for the pattern book of stratsignoff. The book is a knowledge graph of "
        f"{len(pats)} candlestick and price-action patterns in {len(book.families)} families. The command "
        "`stratsignoff candles scan` finds all of them in daily prices.", "",
        "The command `stratsignoff candles export --out docs` makes this page from the file "
        "`src/stratsignoff/data/candle_patterns.json`. Do not edit this page. Edit the JSON file and export again.", "",
        "> **Note:** A pattern is context, not a forecast. Measure each pattern on your own prices with "
        "`stratsignoff candles stats` before you use it.", "",
        "## Contents", "",
        "- [How to read a pattern card](#how-to-read-a-pattern-card)",
        "- [Terms in the rules](#terms-in-the-rules)",
        "- [Parts of a candle and features](#parts-of-a-candle-and-features)",
        "- [Links between patterns](#links-between-patterns)",
        "- [All patterns on one sheet](#all-patterns-on-one-sheet)",
    ]
    for fid, f in book.families.items():
        lines.append(f"- [{f['name']}](#{_anchor(f['name'])}) ({fam_count[fid]})")
    lines += ["- [References](#references)", "",
              "## How to read a pattern card", "",
              "- The grey candles before the pattern show the prior trend.",
              "- A green candle closes higher than it opens. A red candle closes lower than it opens.",
              "- The arrow shows the direction of the signal. A two-way arrow shows a neutral pattern.",
              "- **Signal** is the direction and the kind of the pattern.",
              "- **Role** is `signal` or `shape`. A shape describes one candle without a trend. "
              "The scan shows shapes for the last candle only.",
              "- **Prior trend** is the trend at the bar before the first candle of the pattern.", "",
              "## Terms in the rules", "",
              "| Term | Description (default value) |", "| --- | --- |",
              "| Average body | The average body of the 10 bars before the candle. |",
              "| Average range | The average high-low range of the 10 bars before the candle. |",
              "| Long body | The body is at least 1.2 times the average body. |",
              "| Short body | The body is at most 0.6 times the average body. |",
              "| Doji | The body is at most 10% of the range of the candle. |",
              "| No shadow | The shadow is at most 5% of the range of the candle. |",
              "| Same price | The two prices differ by at most 5% of the average range before the last candle. |",
              "| Gap | The two price ranges in the rule do not overlap. |",
              "| Prior trend up | The close is higher than its 10-bar average and higher than the close 5 bars before. |",
              "| Prior trend down | The close is lower than its 10-bar average and lower than the close 5 bars before. |", "",
              "To change a value, give a `CandleRules` object to the Python API.", "",
              "## Parts of a candle and features", "",
              "| Concept | Group | Description | Patterns |", "| --- | --- | --- | --- |"]
    for cid, c in book.concepts.items():
        lines.append(f"| {c['name']} | {c.get('group', '')} | {c.get('about', '')} | {len(book.uses(cid))} |")
    counts: Dict[str, int] = {}
    for _, rel, _ in book.links:
        counts[rel] = counts.get(rel, 0) + 1
    lines += ["", "## Links between patterns", "", "| Link | Description | Links |", "| --- | --- | --- |"]
    lines += [f"| {_LABEL[rel]} | {text} | {counts.get(rel, 0)} |" for rel, text in RELATIONS.items()]
    lines += ["", "When two matches end on the same bar, the scanner keeps the more specific match. "
              "A `variant of` link or a `contains` link sets which match is more specific.", "",
              "## All patterns on one sheet", "",
              f"![All patterns of the pattern book]({image_dir}/cheat-sheet.svg)", ""]
    for fid, f in book.families.items():
        lines += [f"## {f['name']}", "", f.get("about", ""), "", "```mermaid", book.to_mermaid(fid).rstrip(), "```", ""]
        for p in pats:
            if p.family != fid:
                continue
            lines += [f"### {p.name}", "", f"![{p.name}]({image_dir}/{p.id}.svg)", "",
                      "| Signal | Candles | Prior trend | Role | TA-Lib |", "| --- | --- | --- | --- | --- |",
                      f"| {p.signal} | {p.candles}{' or more' if p.variable else ''} | {p.prior_trend} | {p.role} | "
                      f"{('`' + p.talib + '`') if p.talib else '-'} |", "", p.about, "", "**Rules**", ""]
            lines += [f"{i}. {r}" for i, r in enumerate(p.all_rules(), 1)]
            lines += ["", f"**Confirmation:** {p.confirmation}", ""]
            if p.note:
                lines += [f"**Note:** {p.note}", ""]
            if p.aliases:
                lines += [f"**Other names:** {', '.join(p.aliases)}", ""]
            rel = book.related(p.id)
            if rel:
                lines += ["**Links**", ""] + [f"- {label}: [{q.name}](#{_anchor(q.name)})" for label, q in rel] + [""]
    lines += ["## References", ""]
    lines += [f"- {r['text']}" for r in book.references]
    return "\n".join(lines).rstrip() + "\n"


def export_book(out_dir: Union[str, Path], book: Optional[PatternBook] = None) -> Dict[str, str]:
    """Write the reference page, one SVG card for each pattern, the sheet of all cards and the graph files."""
    book = book or pattern_book()
    out = Path(out_dir)
    img = out / "patterns"
    img.mkdir(parents=True, exist_ok=True)
    paths = {}
    for p in book:
        (img / f"{p.id}.svg").write_text(pattern_svg(p, book=book), encoding="utf-8")
    paths["cards"] = str(img)
    files = {"sheet": (img / "cheat-sheet.svg", cheat_sheet_svg(book)),
             "markdown": (out / "candlestick-patterns.md", book_markdown(book, image_dir="patterns")),
             "graph_json": (out / "candle-knowledge-graph.json", json.dumps(book.graph(), indent=1) + "\n"),
             "mermaid": (out / "candle-knowledge-graph.mmd", book.to_mermaid()),
             "dot": (out / "candle-knowledge-graph.dot", book.to_dot())}
    for key, (path, text) in files.items():
        path.write_text(text, encoding="utf-8")
        paths[key] = str(path)
    return paths
