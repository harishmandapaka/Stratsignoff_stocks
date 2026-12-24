"""Sign-off reports: a self-contained HTML page, JUnit XML for CI, and JSON."""
from __future__ import annotations

import html
import json
import os
from typing import List
from xml.sax.saxutils import escape, quoteattr

from .signoff import SignoffResult


def _svg_chart(sr: SignoffResult, w: int = 900, h: int = 260) -> str:
    rec = sr.featured
    if rec is None or rec.result is None:
        return ""
    tr = rec.result.snapshots
    close = [s["close"] for s in tr]
    eq = [s["equity"] for s in tr]
    n = len(tr)
    pad = 30

    def path(vals, top, height):
        lo, hi = min(vals), max(vals)
        rng = (hi - lo) or 1.0
        pts = [(pad + i * (w - 2 * pad) / max(1, n - 1), top + height - (v - lo) / rng * height) for i, v in enumerate(vals)]
        return "M" + " L".join(f"{x:.1f},{y:.1f}" for x, y in pts)

    ph = (h - 3 * pad) / 2
    parts = [f'<svg viewBox="0 0 {w} {h}" width="100%" role="img" aria-label="price and equity">',
             f'<text x="{pad}" y="{pad - 10}" class="lbl">Price (seed {rec.seed}, {rec.phase})</text>',
             f'<path d="{path(close, pad, ph)}" fill="none" stroke="#2563eb" stroke-width="1.2"/>',
             f'<text x="{pad}" y="{2 * pad + ph - 10}" class="lbl">Equity</text>',
             f'<path d="{path(eq, 2 * pad + ph, ph)}" fill="none" stroke="#059669" stroke-width="1.2"/>']
    # shade regimes lightly and mark events and rule breaches
    colors = {"crash": "#fee2e2", "rally": "#dcfce7", "high_vol": "#fef9c3"}
    for i, s in enumerate(tr):
        x = pad + i * (w - 2 * pad) / max(1, n - 1)
        if s["regime"] in colors:
            parts.insert(1, f'<rect x="{x:.1f}" y="{pad}" width="{(w - 2 * pad) / n + 0.5:.1f}" height="{ph}" fill="{colors[s["regime"]]}"/>')
        if s["event"] == "halt":
            parts.insert(1, f'<rect x="{x:.1f}" y="{pad}" width="{(w - 2 * pad) / n + 0.5:.1f}" height="{ph}" fill="#e5e7eb"/>')
    fail_ts = sorted({b.t for v in rec.breaches.values() for b in v})
    for t in fail_ts[:200]:
        x = pad + t * (w - 2 * pad) / max(1, n - 1)
        parts.append(f'<line x1="{x:.1f}" x2="{x:.1f}" y1="{pad}" y2="{h - pad}" stroke="#dc2626" stroke-opacity=".35"/>')
    parts.append("</svg>")
    return "".join(parts)


def write_html(sr: SignoffResult, path: str) -> str:
    e = html.escape
    ok = sr.passed
    rows_runs = []
    for r in sorted(sr.runs, key=lambda r: (-(r.n_breaches > 0 or bool(r.breaks)), r.seed))[:60]:
        first = min((b for v in r.breaches.values() for b in v), key=lambda b: b.t, default=None)
        status = "fail" if (r.n_breaches or r.breaks) else "pass"
        rows_runs.append(
            f"<tr class='{status}'><td>{r.seed}</td><td>{r.phase}</td><td>{r.total_return:+.1%}</td>"
            f"<td>{r.max_drawdown:.1%}</td><td>{r.trades}</td><td>{r.n_breaches}</td><td>{len(r.breaks)}</td>"
            f"<td>{e(f'bar {first.t}: {first.rule} - {first.message}') if first else ''}</td></tr>")
    rule_rows = []
    for p in sr.rules:
        nfail = sum(1 for r in sr.runs if r.breaches.get(p.name))
        kind = " <span class='note'>(soft limit)</span>" if p.soft else ""
        rule_rows.append(f"<tr class='{'fail' if nfail else 'pass'}'><td><code>{e(p.name)}</code>{kind}</td><td>{e(p.description)}</td>"
                         f"<td>{len(sr.runs) - nfail}/{len(sr.runs)}</td></tr>")
    cond_rows = []
    for g, b, n in sr.checklist.items():
        key = f"{g}:{b}"
        cls = "excluded" if key in sr.exclusions else ("hit" if n else "untested")
        cond_rows.append(f"<tr class='{cls}'><td>{e(g)}</td><td>{e(b)}</td><td>{n}</td></tr>")
    hist = " &rarr; ".join(f"{x:.0f}%" for x in sr.tested_history)
    cs = sr.candle_summary()
    candle_kpi = "" if cs is None else (
        f'<div class="kpi">Orders against the candles<b>{cs["conflicts"]} of {cs["orders"]}</b>'
        f'<span class="note">candle check of the pattern book · {"soft" if cs["soft"] else "hard"} limit</span></div>')
    reasons = "".join(f"<li>{e(x)}</li>" for x in sr.reasons) or "<li>All checks passed.</li>"
    page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<title>Sign-off: {e(sr.strategy)}</title><meta name="viewport" content="width=device-width,initial-scale=1">
<style>
body{{font:14px/1.45 system-ui,-apple-system,Segoe UI,Roboto,sans-serif;margin:0;background:#f8fafc;color:#0f172a}}
header{{background:#0f172a;color:#fff;padding:24px 32px}} main{{padding:24px 32px;max-width:1100px}}
.badge{{display:inline-block;padding:4px 12px;border-radius:6px;font-weight:700;background:{'#16a34a' if ok else '#dc2626'}}}
.kpis{{display:flex;gap:16px;flex-wrap:wrap;margin:16px 0}} .kpi{{background:#fff;border:1px solid #e2e8f0;border-radius:8px;padding:12px 16px;min-width:150px}}
.kpi b{{display:block;font-size:20px}} table{{border-collapse:collapse;width:100%;background:#fff;margin:8px 0 24px}}
th,td{{border-bottom:1px solid #e2e8f0;padding:6px 8px;text-align:left;vertical-align:top}} th{{background:#f1f5f9}}
tr.fail td:first-child,tr.untested td:first-child{{border-left:4px solid #dc2626}} tr.pass td:first-child,tr.hit td:first-child{{border-left:4px solid #16a34a}}
tr.excluded td{{color:#94a3b8}} .lbl{{font-size:11px;fill:#475569}} .note{{color:#64748b;font-size:12px}}
</style></head><body>
<header><div class="note" style="color:#cbd5e1">stratsignoff report</div>
<h1 style="margin:4px 0">{e(sr.strategy)} <span class="badge">{sr.verdict}</span></h1></header><main>
<div class="kpis">
<div class="kpi">Runs<b>{len(sr.runs)}</b></div>
<div class="kpi">Conditions tested<b>{sr.percent_tested():.1f}%</b><span class="note">target {sr.target:.0f}% · {hist}</span></div>
<div class="kpi">Rule breaches<b>{sum(r.n_breaches for r in sr.runs)}</b></div>
<div class="kpi">Reconciliation breaks<b>{sum(len(r.breaks) for r in sr.runs)}</b></div>
<div class="kpi">Look-ahead bias<b>{'none' if sr.lookahead.ok else 'FOUND'}</b><span class="note">{e(sr.lookahead.summary())}</span></div>
{candle_kpi}
</div>
<p class="note">Scenarios: {e(sr.source)}</p>
<h2>Verdict</h2><ul>{reasons}</ul>
<h2>Featured run</h2><p class="note">First failing run (or first run). Shading: red = crash, green = rally, yellow = high volatility, grey = halt. Red lines = rule breaches.</p>
{_svg_chart(sr)}
<h2>Risk rules</h2><table><tr><th>Rule</th><th>Description</th><th>Runs without a breach</th></tr>{''.join(rule_rows)}</table>
<h2>Market conditions tested</h2><p class="note">An untested condition is a situation that no run went through. {len(sr.untested())} untested condition(s) remain.</p>
<table><tr><th>Dimension</th><th>Bucket</th><th>Bars</th></tr>{''.join(cond_rows)}</table>
<h2>Runs</h2><p class="note">Replay any run: <code>stratsignoff replay &lt;strategy&gt; --seed N --bars {sr.n_bars}{e((" " + sr.replay_args) if sr.replay_args else "")}</code> (targeted runs also need their market mix, listed in the JSON report).</p>
<table><tr><th>Seed</th><th>Phase</th><th>Return</th><th>Max DD</th><th>Fills</th><th>Rule breaches</th><th>Recon breaks</th><th>First breach</th></tr>{''.join(rows_runs)}</table>
<p class="note">Scenarios for testing only ({e(sr.source)}). Not investment advice. Policy fingerprint: {e(sr.policy_fingerprint or 'n/a')}</p>
</main></body></html>"""
    with open(path, "w", encoding="utf-8") as f:
        f.write(page)
    return path


def write_junit(sr: SignoffResult, path: str) -> str:
    cases: List[str] = []

    def case(name: str, failure: str = "") -> None:
        body = f"<failure message={quoteattr(failure[:200])}>{escape(failure)}</failure>" if failure else ""
        cases.append(f'<testcase classname={quoteattr("stratsignoff." + sr.strategy)} name={quoteattr(name)}>{body}</testcase>')

    for p in sr.rules:
        bad = [r for r in sr.runs if r.breaches.get(p.name)]
        msg = "; ".join(f"seed {r.seed} bar {r.breaches[p.name][0].t}: {r.breaches[p.name][0].message}" for r in bad[:5])
        case(f"rule {p.name}", msg if bad and not p.soft else "")
    brk = [r for r in sr.runs if r.breaks]
    case("reconciliation", "; ".join(f"seed {r.seed} bar {r.breaks[0].t} {r.breaks[0].field}" for r in brk[:5]))
    case("look-ahead bias", "" if sr.lookahead.ok else sr.lookahead.summary())
    tested_ok = sr.percent_tested() >= sr.target
    case("market conditions tested", "" if tested_ok else f"{sr.percent_tested():.1f}% < {sr.target:.0f}%; untested: {', '.join(sr.untested()[:20])}")
    fails = sum(1 for c in cases if "<failure" in c)
    xml = (f'<?xml version="1.0" encoding="utf-8"?>\n<testsuites><testsuite name={quoteattr("signoff." + sr.strategy)} '
           f'tests="{len(cases)}" failures="{fails}">' + "".join(cases) + "</testsuite></testsuites>\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write(xml)
    return path


def _plain(o):
    if hasattr(o, "item"):
        return o.item()  # numpy scalars
    return str(o)


def write_json(sr: SignoffResult, path: str) -> str:
    out = {
        "strategy": sr.strategy, "verdict": sr.verdict, "reasons": sr.reasons,
        "percent_tested": round(sr.percent_tested(), 2), "target": sr.target,
        "tested_history": [round(x, 2) for x in sr.tested_history], "untested": sr.untested(),
        "exclusions": sr.exclusions,
        "lookahead": {"ok": sr.lookahead.ok, "leaky_columns": sr.lookahead.leaky_columns,
                      "first_bad_bar": sr.lookahead.first_bad_bar},
        "policy_fingerprint": sr.policy_fingerprint, "n_bars": sr.n_bars, "candles": sr.candle_summary(),
        "scenarios": sr.source, "replay_args": sr.replay_args,
        "runs": [{"seed": r.seed, "phase": r.phase, "mix": r.mix, "return": round(r.total_return, 6),
                  "max_drawdown": round(r.max_drawdown, 6), "fills": r.trades,
                  "candle_orders": r.candle_orders, "candle_conflicts": r.candle_conflicts,
                  "breaches": {k: [{"t": b.t, "message": b.message} for b in v[:5]] for k, v in r.breaches.items() if v},
                  "breaks": [vars(b) for b in r.breaks[:5]]} for r in sr.runs],
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, default=_plain)
    return path


def write_all(sr: SignoffResult, out_dir: str) -> dict:
    os.makedirs(out_dir, exist_ok=True)
    base = os.path.join(out_dir, sr.strategy)
    return {"html": write_html(sr, base + ".html"), "junit": write_junit(sr, base + ".junit.xml"),
            "json": write_json(sr, base + ".json")}
