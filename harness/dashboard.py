"""Self-contained HTML dashboard of all three workloads (inline SVG, no external requests).

  python harness/dashboard.py [--results DIR] [--out FILE] [--refresh SECONDS]
  python harness/dashboard.py --serve [--port 8765] [--results DIR]   live view on 127.0.0.1

The numbers come from dataset.py, the same loader summary.md uses.
"""
from __future__ import annotations

import argparse
import html
import json
import math
import sys
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dataset  # noqa: E402
import report  # noqa: E402
from common import RESULTS  # noqa: E402

E = lambda x: html.escape(str(x), quote=True)  # noqa: E731
HOST_SLOTS = {"laptop": 1, "server": 2, "server-night": 3}
OUTCOME_TEXT = [("S", "rejected statically"), ("R", "rejected at runtime"), ("C", "coerced (not enforced)"),
                ("X", "passed and crashed (HTTP 500)"), ("P", "passed: the attack works"),
                ("NA", "feature absent / PoC not applicable"), ("inc", "could not be installed"),
                ("INV", "controls failed (harness problem)")]


def fmt(n) -> str:
    if n is None:
        return "n/a"
    if isinstance(n, float):
        return f"{n:,.1f}"
    return f"{n:,}"


def pct(x) -> str:
    return "n/a" if x is None else f"{x:.2f}%"


def tip(value: str, *lines: str) -> str:
    """Tooltip attributes: the value leads (strong), labels follow."""
    return f' data-v="{E(value)}" data-l="{E(chr(10).join(x for x in lines if x))}"'


def host_slot(h: str | None) -> str:
    return f"s{HOST_SLOTS[h]}" if h in HOST_SLOTS else "s-other"


def chip(code: str, text: str | None = None) -> str:
    c = dataset.code_of(code)
    return f'<span class="chip o-{E(c)}">{E(text if text is not None else code)}</span>'


def run_label(lbl: str) -> str:
    """'R(incidental: x)' -> chip R + muted '(incidental: x)'."""
    code, _, rest = lbl.partition("(")
    return chip(lbl, code) + (f' <span class="muted">({E(rest)}</span>' if rest else "")


def plural(n: int, word: str, many: str = "") -> str:
    return f"{n:,} {word if n == 1 else (many or word + 's')}"


def table(head: list[str], rows: list[list], num_cols: set[int] = frozenset()) -> str:
    th = "".join(f'<th{" class=num" if i in num_cols else ""}>{E(h)}</th>' for i, h in enumerate(head))
    body = "".join("<tr>" + "".join(f'<td{" class=num" if i in num_cols else ""}>{E(c)}</td>' for i, c in enumerate(r))
                   + "</tr>" for r in rows)
    return f'<div class="tablewrap"><table><thead><tr>{th}</tr></thead><tbody>{body}</tbody></table></div>'


def details(summary: str, inner: str) -> str:
    return f'<details class="tv"><summary>{E(summary)}</summary>{inner}</details>'


def tile(label: str, value: str, sub: str = "", status: str = "") -> str:
    st = f' <span class="badge b-{status}">{E({"good": "ok", "critical": "attention", "warning": "check"}[status])}</span>' if status else ""
    return (f'<div class="tile"><div class="tl">{E(label)}{st}</div><div class="tv-val">{E(value)}</div>'
            f'<div class="ts">{E(sub)}</div></div>')


def hbar_path(x: float, y: float, w: float, h: float, r: float = 4) -> str:
    """Horizontal bar: square at the baseline (left), 4px rounded data-end (right)."""
    if w <= 0:
        return ""
    r = min(r, w, h / 2)
    return (f"M{x:.1f},{y:.1f}H{x + w - r:.1f}Q{x + w:.1f},{y:.1f} {x + w:.1f},{y + r:.1f}"
            f"V{y + h - r:.1f}Q{x + w:.1f},{y + h:.1f} {x + w - r:.1f},{y + h:.1f}H{x:.1f}Z")


def nice_ticks(vmax: float, n: int = 4) -> list[float]:
    if vmax <= 0:
        return [0, 1]
    raw = vmax / n
    mag = 10 ** math.floor(math.log10(raw))
    step = next(m * mag for m in (1, 2, 2.5, 5, 10) if m * mag >= raw)
    return [i * step for i in range(int(math.ceil(vmax / step)) + 1)]


def tick_label(v: float) -> str:
    if v >= 10000:
        return f"{v / 1000:g}K"
    return f"{v:,.0f}" if v == int(v) else f"{v:g}"


# ------------------------------------------------------------------ sections

def overview(data: dict) -> str:
    A, B, C = data["A"], data["B"], data["C"]
    cov = C.get("coverage") or {}
    tiles = [
        tile("A: core matrix cells", fmt(len(A["cells"])), f"{A['invalid']} invalid, {plural(A['mismatch'], 'differs', 'differ')} from prediction",
             "good" if A["cells"] and not A["invalid"] else ("critical" if A["invalid"] else "")),
        tile("B: version-sweep jobs", fmt(B["jobs"]),
             f"{B['status'].get('incompatible', 0)} incompatible, {len(B['invalid'])} invalid, {len(B['harness_errors'])} harness errors",
             "good" if B["jobs"] and not B["invalid"] and not B["harness_errors"] else ("critical" if B["jobs"] else "")),
        tile("C: repos analysed", fmt(C["attempted"]),
             f"{fmt(C['ok'])} ok" + (f", {100 * cov['attempted'] / cov['n']:.0f}% of {fmt(cov['n'])} eligible" if cov else "")),
    ]
    eq = C["report"]["equivalence"]
    if eq["pairs"]:
        tiles.append(tile("C: host equivalence", f"{fmt(eq['identical'])}/{fmt(eq['pairs'])}",
                          "repos analysed twice give identical values", "good" if not eq["differing"] else "critical"))
    hb = []
    for h in data["heartbeats"]:
        if h["workload"] == "B":
            hb.append(f'<li><b>{E(h["file"])}</b>: {E(h.get("current"))} <span class="muted">at {E(h.get("at"))}</span></li>')
        else:
            state = f"stopped: {h['stopped']}" if h.get("stopped") else f"running, {len(h.get('in_flight') or [])} in flight"
            hb.append(f'<li><span class="key {host_slot(h.get("host"))}"></span><b>{E(h.get("host"))}</b>: '
                      f'{fmt(h.get("finished"))} finished this session, {fmt(h.get("remaining"))} remaining, '
                      f'{E(h.get("rate_per_h") or "n/a")}/h, {E(state)} <span class="muted">at {E(h.get("at"))} (host clock)</span></li>')
    runs = f'<h3>Run state</h3><ul class="hb">{"".join(hb)}</ul>' if hb else ""
    return f'<section id="overview"><div class="tiles">{"".join(tiles)}</div>{runs}</section>'


def legend_outcomes(codes: list[str]) -> str:
    items = "".join(f'<span class="lg">{chip(c)} {E(t)}</span>' for c, t in OUTCOME_TEXT if c in codes)
    return f'<div class="legend">{items}</div>'


def section_a(A: dict) -> str:
    if not A["cells"]:
        return '<section id="a"><h2>A. Core matrix</h2><p class="muted">not run</p></section>'
    env = A["env"]
    cards = []
    for row, cells in A["rows"].items():
        items = []
        for r in cells:
            o = r["outcome"] or "INV"
            pred = E(r["predicted"])
            mism = "" if r["matches_prediction"] else f'<span class="mism" title="predicted {pred}">predicted {pred}</span>'
            t = tip(o + ": " + r["column"], r["kind"] + " cell", r["consequence"] or r["reason"], "predicted " + str(r["predicted"]))
            items.append(f'<li tabindex="0"{t}>{chip(o)}<span class="cn">{E(r["column"])}</span>{mism}</li>')
        cards.append(f'<div class="card"><h3>{E(row)}</h3><ul class="cells">{"".join(items)}</ul></div>')
    rows = [[r["row"], r["column"], r["kind"], r["outcome"] or "INVALID", r["predicted"], (r["consequence"] or r["reason"])[:140]]
            for r in A["cells"]]
    vers = ", ".join(f"{k} {v}" for k, v in {**env.get("npm", {}), **env.get("pip", {})}.items())
    return (f'<section id="a"><h2>A. Core matrix</h2><p class="lede">Each cell feeds a benign input, a blocked control and the '
            f'attack through one defense at pinned versions. {fmt(len(A["cells"]))} cells, {A["invalid"]} invalid, '
            f'{plural(A["mismatch"], "differs", "differ")} from the prediction written before the run.</p>'
            f'{legend_outcomes(["S", "R", "C", "X", "P", "NA", "INV"])}<div class="cards">{"".join(cards)}</div>'
            f'<p class="muted small">Node {E(env.get("node"))}, {E(env.get("python"))}, {E(env.get("os", ""))}. {E(vers)}</p>'
            + details("Table view", table(["Row", "Defense", "Kind", "Outcome", "Predicted", "Consequence"], rows)) + "</section>")


def strip_svg(cell: dict, fam: str) -> str:
    seq, det = cell["seq"], cell["detail"]
    n = len(seq)
    W, H = 720.0, 14.0
    w = W / max(1, n)
    parts = []
    i = 0
    for a, b, lbl in cell["runs"]:
        j = i
        while j < n and seq[j][1] == lbl:
            j += 1
        x0, x1 = i * w, j * w - (2 if j < n else 0)
        parts.append(f'<rect class="seg o-{E(dataset.code_of(lbl))}" x="{x0:.2f}" y="0" width="{max(0.8, x1 - x0):.2f}" height="{H}" rx="3"/>')
        i = j
    hits = "".join(f'<rect class="hit" x="{k * w:.2f}" y="0" width="{w:.2f}" height="{H}"'
                   + tip(seq[k][1] + ": " + fam + " " + seq[k][0], cell["cell"], det[k]) + "/>" for k in range(n))
    return (f'<svg class="strip" viewBox="0 0 {W:.0f} {H:.0f}" preserveAspectRatio="none" role="img" '
            f'aria-label="{E(fam)} {E(cell["cell"])} outcomes across {n} versions">{"".join(parts)}{hits}</svg>')


def section_b(B: dict) -> str:
    if not B["jobs"]:
        return '<section id="b"><h2>B. Version sweep</h2><p class="muted">not run</p></section>'
    fams = []
    for f in B["families"]:
        rows = []
        for c in f["cells"]:
            runs_html = "; ".join(f'{E(a)}{"" if a == b else "-" + E(b)} {run_label(o)}' for a, b, o in c["runs"])
            rows.append(f'<div class="srow"><div class="sname">{E(c["cell"])}</div><div class="sbody">{strip_svg(c, f["family"])}'
                        f'<div class="sruns">{runs_html}</div></div></div>')
        note = ""
        if f["family"] == "immer":
            note = ('<p class="muted small">string_path = CVE-2020-28477 PoC, array_path = CVE-2021-23436 PoC. '
                    'R(incidental) is drawn neutral: the PoC failed for an unrelated reason, which does not show the version is safe.</p>')
        fams.append(f'<div class="fam"><h3>{E(f["family"])} <span class="muted">{fmt(f["n"])} versions, {E(f["first"])} to '
                    f'{E(f["last"])}</span></h3>{"".join(rows)}{note}</div>')
    rows = [[f["family"], c["cell"], c["text"].replace("**", "")] for f in B["families"] for c in f["cells"]]
    anomalies = [f'harness error: {r["job"]}' for r in B["harness_errors"]] + [f"INVALID: {j} / {k}: {w}" for j, k, w in B["invalid"]]
    return (f'<section id="b"><h2>B. Version sweep</h2><p class="lede">Every version installed fresh; one strip per cell, '
            f'versions in release order, left to right. Hover a strip for the version. {fmt(B["jobs"])} jobs: '
            + E(", ".join(f"{k} {v}" for k, v in sorted(B["status"].items()))) + '.</p>'
            f'{legend_outcomes(["S", "R", "C", "X", "P", "NA", "inc"])}<div class="fams">{"".join(fams)}</div>'
            + details("Table view", table(["Family", "Cell", "Version ranges"], rows))
            + (details(f"Anomalies ({len(anomalies)})", "<ul>" + "".join(f"<li>{E(x)}</li>" for x in anomalies[:80]) + "</ul>")
               if anomalies else '<p class="muted small">No harness errors or invalid cells.</p>') + "</section>")


def coverage_bar(C: dict) -> str:
    cov = C.get("coverage")
    if not cov:
        return ""
    W, H = 1000.0, 28.0
    segs = [s for s in cov["segments"] if s["count"] > 0]
    out, x = [], 0.0
    names = {None: "not yet analysed"}
    for i, s in enumerate(segs):
        w = W * s["count"] / cov["n"]
        gap = 2 if i < len(segs) - 1 else 0
        cls = "track" if s["host"] is None else host_slot(s["host"])
        label = names.get(s["host"], s["host"])
        share = 100 * s["count"] / cov["n"]
        txt = f"{share:.0f}%"
        text = (f'<text x="{x + 6:.1f}" y="{H / 2 + 4:.1f}" class="inbar{" dark" if s["host"] is None else ""}">{txt}</text>'
                if w - gap > 8 * len(txt) + 12 else "")
        t = tip(f"{s['count']:,} repos ({share:.1f}%)", label, f"order positions {s['start']:,} to {s['end']:,}")
        out.append(f'<g tabindex="0"{t}><rect class="{cls}" x="{x:.1f}" y="0" width="{max(0.5, w - gap):.1f}" height="{H}" rx="4"/>'
                   f'{text}</g>')
        x += w
    hosts = []
    for s in segs:
        if s["host"] not in hosts:
            hosts.append(s["host"])
    lg = "".join(f'<span class="lg"><span class="sw {"track" if h is None else host_slot(h)}"></span>{E(names.get(h, h))}</span>' for h in hosts)
    rows = [[names.get(s["host"], s["host"]), f"{s['start']:,}", f"{s['end']:,}", f"{s['count']:,}"] for s in segs]
    b1 = (C.get("order") or {}).get("batch1_size")
    return (f'<h3>Coverage of the shared order</h3><p class="small muted">{fmt(cov["n"])} eligible repos in one random order'
            f'{f"; positions 0 to {b1 - 1} are batch 1, the first 300-repo sample" if b1 else ""}. The front host works left to right, '
            f'the back host right to left.</p><div class="legend">{lg}</div>'
            f'<div class="chartwrap"><svg class="chart" viewBox="0 0 {W:.0f} {H:.0f}" role="img" aria-label="coverage of the repo order">{"".join(out)}</svg></div>'
            + details("Table view", table(["Analysed by", "From", "To", "Repos"], rows, {1, 2, 3})))


def progress_chart(C: dict) -> str:
    series = [h for h in C["hosts"] if h["series"]]
    if not series:
        return ""
    W, H, ml, mr, mt, mb = 1000, 280, 56, 110, 12, 36
    pw, ph = W - ml - mr, H - mt - mb
    xmax = max(h["series"][-1][0] for h in series) or 1
    ymax = max(h["series"][-1][1] for h in series) or 1
    xt, yt = nice_ticks(xmax, 6), nice_ticks(ymax, 4)
    xmax, ymax = xt[-1], yt[-1]
    X = lambda v: ml + pw * v / xmax  # noqa: E731
    Y = lambda v: mt + ph - ph * v / ymax  # noqa: E731
    g = []
    for v in yt:
        g.append(f'<line class="grid" x1="{ml}" x2="{ml + pw}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>'
                 f'<text class="tick" x="{ml - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{tick_label(v)}</text>')
    for v in xt:
        g.append(f'<text class="tick" x="{X(v):.1f}" y="{mt + ph + 18}" text-anchor="middle">{tick_label(v)}</text>')
    g.append(f'<line class="axis" x1="{ml}" x2="{ml + pw}" y1="{mt + ph}" y2="{mt + ph}"/>')
    g.append(f'<text class="tick" x="{ml + pw / 2}" y="{H - 2}" text-anchor="middle">hours since the host started</text>')
    payload = []
    for h in series:
        pts = h["series"]
        step = max(1, len(pts) // 600)
        pts = pts[::step] + ([pts[-1]] if (len(pts) - 1) % step else [])
        d = "M" + " L".join(f"{X(a):.1f},{Y(b):.1f}" for a, b in pts)
        cls = host_slot(h["host"])
        lx, ly = X(pts[-1][0]), Y(pts[-1][1])
        g.append(f'<path class="line {cls}" d="{d}"/><circle class="dot {cls}" cx="{lx:.1f}" cy="{ly:.1f}" r="4"/>'
                 f'<text class="dlabel" x="{lx + 8:.1f}" y="{ly + 4:.1f}">{E(h["host"])} {fmt(pts[-1][1])}</text>')
        payload.append({"name": h["host"], "cls": cls, "pts": [[round(a, 3), b] for a, b in pts]})
    meta = {"ml": ml, "mt": mt, "pw": pw, "ph": ph, "xmax": xmax, "ymax": ymax, "series": payload}
    lg = "".join(f'<span class="lg"><span class="lk {host_slot(h["host"])}"></span>{E(h["host"])} ({E(h["source"])})</span>' for h in series)
    rows = [[h["host"], h["source"], h["end"], f"{h['records']:,}", f"{h['ok']:,}",
             f"{h['series'][-1][0]:.1f}", "" if h["median_s"] is None else f"{h['median_s']:.0f}",
             f"{h['records'] / h['series'][-1][0]:.0f}" if h["series"][-1][0] > 0 else ""] for h in series]
    return (f'<h3>Progress per host</h3><div class="legend">{lg}</div>'
            f'<div class="xy chartwrap" data-xy="{E(json.dumps(meta))}"><svg class="chart" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="repos finished over time per host">{"".join(g)}<line class="xhair" x1="0" x2="0" y1="{mt}" y2="{mt + ph}" '
            f'visibility="hidden"/><rect class="overlay" x="{ml}" y="{mt}" width="{pw}" height="{ph}"/></svg></div>'
            + details("Table view", table(["Host", "Source", "End", "Records", "ok", "Hours", "Median s/repo", "Repos/h"], rows,
                                          {3, 4, 5, 6, 7})))


def scatter(C: dict) -> str:
    pts = C.get("scatter") or []
    if not pts:
        return ""
    W, H, ml, mr, mt, mb = 1000, 420, 64, 16, 12, 40
    pw, ph = W - ml - mr, H - mt - mb
    vmax = max(max(a, b) for _, a, b in pts)
    lmax = math.ceil(math.log10(vmax + 1)) or 1
    P = lambda v: math.log10(v + 1) / lmax  # noqa: E731
    X = lambda v: ml + pw * P(v)  # noqa: E731
    Y = lambda v: mt + ph - ph * P(v)  # noqa: E731
    g = []
    for k in range(lmax + 1):
        v = 10 ** k - 1
        lab = tick_label(10 ** k) if k else "0"
        g.append(f'<line class="grid" x1="{ml}" x2="{ml + pw}" y1="{Y(v):.1f}" y2="{Y(v):.1f}"/>'
                 f'<text class="tick" x="{ml - 8}" y="{Y(v) + 4:.1f}" text-anchor="end">{lab}</text>'
                 f'<text class="tick" x="{X(v):.1f}" y="{mt + ph + 18}" text-anchor="middle">{lab}</text>')
    g.append(f'<line class="diag" x1="{X(0):.1f}" y1="{Y(0):.1f}" x2="{X(10 ** lmax - 1):.1f}" y2="{Y(10 ** lmax - 1):.1f}"/>')
    g.append(f'<text class="tick" x="{ml + pw / 2}" y="{H - 4}" text-anchor="middle">parameters in the artifact CSV (log scale)</text>')
    g.append(f'<text class="tick" transform="translate(14 {mt + ph / 2}) rotate(-90)" text-anchor="middle">parameters, this run</text>')
    coords = []
    for name, a, b in pts:
        x, y = X(a), Y(b)
        g.append(f'<circle class="pt" cx="{x:.1f}" cy="{y:.1f}" r="4"/>')
        coords.append([round(x, 1), round(y, 1), name, a, b])
    exact = sum(1 for _, a, b in pts if a == b)
    meta = {"pts": coords}
    worst = sorted(pts, key=lambda t: -abs(t[2] - t[1]) / max(1, t[1]))[:25]
    rows = [[n, f"{a:,}", f"{b:,}", f"{100 * (b - a) / max(1, a):+.1f}%"] for n, a, b in worst]
    rep = C.get("replication") or []
    rep_rows = [[r["metric"], f"{r['exact']}/{r['n']}", r["within5"], r["within15"], f"{r['median_pct']:.1f}%"] for r in rep]
    return (f'<h3>Replication: parameters per repo, this run vs the artifact</h3><p class="small muted">The artifact query, '
            f'unchanged, at each repo\'s last commit before the artifact date. {fmt(exact)} of {fmt(len(pts))} repos match exactly; '
            f'points on the diagonal are equal.</p>'
            f'<div class="sc chartwrap" data-sc="{E(json.dumps(meta))}"><svg class="chart" viewBox="0 0 {W} {H}" role="img" '
            f'aria-label="replication scatter">{"".join(g)}<circle class="hl" r="6" cx="0" cy="0" visibility="hidden"/>'
            f'<rect class="overlay" x="{ml}" y="{mt}" width="{pw}" height="{ph}"/></svg></div>'
            + table(["Metric", "Exact", "Within 5%", "Within 15%", "Median rel. diff"], rep_rows, {1, 2, 3, 4})
            + details("Largest differences (25)", table(["Repo", "Artifact", "This run", "Diff"], rows, {1, 2, 3})))


def rates_chart(C: dict) -> str:
    rows = [r for r in (C.get("rates") or C.get("rates_all") or []) if r["den"]]
    if not rows:
        return ""
    three = bool(C.get("rates"))
    keys = [("paper", "paper definition", "s1"), ("ext", "+ schema validators", "s2")] + (
        [("entry", "+ entry points", "s3")] if three else [])
    n_repos = (C["rates_meta"] if three else C["rates_all_meta"])["repos"]
    bh, gap, group_gap, ml, mr = 14, 2, 18, 200, 70
    W = 1000
    pw = W - ml - mr
    vmax = max((r[k] or 0) for r in rows for k, _, _ in keys) or 1
    xt = nice_ticks(vmax, 4)
    vmax = xt[-1]
    y = 8
    g = []
    for r in rows:
        ks = [k for k in keys if r[k[0]] is not None]
        gh = len(ks) * (bh + gap) - gap
        g.append(f'<text class="cat" x="{ml - 10}" y="{y + gh / 2 + 4:.1f}" text-anchor="end">{E(r["population"])}</text>')
        for k, name, cls in ks:
            v = r[k]
            w = pw * v / vmax
            n = r[f"{k}_n"]
            t = tip(pct(v), name, f"{r['population']}: {n:,} of {r['den']:,}")
            g.append(f'<path class="bar {cls}" d="{hbar_path(ml, y, w, bh)}" tabindex="0"{t}/>'
                     f'<text class="val" x="{ml + w + 6:.1f}" y="{y + bh - 3}">{pct(v)}</text>')
            y += bh + gap
        y += group_gap - gap
    H = y + 22
    grid = "".join(f'<line class="grid" x1="{ml + pw * v / vmax:.1f}" x2="{ml + pw * v / vmax:.1f}" y1="0" y2="{H - 22}"/>'
                   f'<text class="tick" x="{ml + pw * v / vmax:.1f}" y="{H - 6}" text-anchor="middle">{v:g}%</text>' for v in xt)
    lg = "".join(f'<span class="lg"><span class="sw {cls}"></span>{E(name)}</span>' for _, name, cls in keys)
    trows = [[r["population"], f"{r['den']:,}"] + [pct(r[k]) for k, _, _ in keys] for r in rows]
    return (f'<h3>Check rates by definition ({fmt(n_repos)} repos)</h3><p class="small muted">Share of parameters (or functions) with a '
            f'type check. Each definition adds to the previous one, so the bars can only grow; the extensions are lower bounds.</p>'
            f'<div class="legend">{lg}</div><div class="chartwrap"><svg class="chart" viewBox="0 0 {W} {H}" role="img" aria-label="check rates">'
            f'{grid}<line class="axis" x1="{ml}" x2="{ml}" y1="0" y2="{H - 22}"/>{"".join(g)}</svg></div>'
            + details("Table view", table(["Population", "Denominator"] + [n for _, n, _ in keys], trows, {1, 2, 3, 4})))


def nest_tiles(C: dict) -> str:
    n = C.get("nest") or {}
    if not n.get("repos"):
        return ""
    pipe = f"{n['pipe_repos']}/{n['nest_repos']}" if n["nest_repos"] else "n/a"
    return ('<h3>NestJS entry points</h3><p class="small muted">From the entry query, over repos analysed with all three queries. '
            'The Listing 4 pattern is a primitive-annotated <code>@Body/@Query/@Param</code> parameter.</p><div class="tiles">'
            + tile("Repos with Nest parameters", fmt(n["nest_repos"]), f"of {fmt(n['repos'])} repos; {fmt(n['nest_params'])} parameters")
            + tile("Listing 4 pattern parameters", fmt(n["nest_prim_params"]),
                   f"in {plural(n['prim_repos'], 'repo')}; {fmt(n['nest_prim_tc'])} type-checked in the handler")
            + tile("Nest repos with a ValidationPipe", pipe, f"{plural(n['prim_repos_no_pipe'], 'repo')} with the pattern {'has' if n['prim_repos_no_pipe'] == 1 else 'have'} none")
            + tile("DTO parameters with rules", f"{fmt(n['dto_params_rules'])}/{fmt(n['dto_params'])}",
                   f"{fmt(n['entry_dto_ann'])} counted as checked (rules + pipe)") + "</div>")


def attrition(C: dict) -> str:
    st = {k: v for k, v in C["status"].items() if k != "ok"}
    if not st:
        return ""
    items = sorted(st.items(), key=lambda kv: -kv[1])
    W, bh, ml, mr = 1000, 16, 200, 60
    pw = W - ml - mr
    vmax = max(v for _, v in items)
    g, y = [], 4
    for k, v in items:
        w = pw * v / vmax
        g.append(f'<text class="cat" x="{ml - 10}" y="{y + bh - 3}" text-anchor="end">{E(k)}</text>'
                 f'<path class="bar s1" d="{hbar_path(ml, y, w, bh)}" tabindex="0"{tip(fmt(v) + " repos", k)}/>'
                 f'<text class="val" x="{ml + w + 6:.1f}" y="{y + bh - 3}">{fmt(v)}</text>')
        y += bh + 8
    fails = C.get("failures") or []
    rows = [[f["repo"], f["status"], f["host"], f["error"]] for f in fails[:300]]
    return (f'<h3>Attrition and failures ({fmt(sum(st.values()))} of {fmt(C["attempted"])})</h3><p class="small muted">'
            f'clone_failed: repo deleted or private now. no_commit_before_cutoff: history rewritten since 2024. These shrink the sample; '
            f'they are not method failures.</p><div class="chartwrap"><svg class="chart" viewBox="0 0 {W} {y + 4}" role="img" '
            f'aria-label="failures by status">{"".join(g)}</svg></div>' + details(f"Failed repos ({len(fails)})", table(["Repo", "Status", "Host", "Error"], rows)))


def section_c(C: dict) -> str:
    if not C["attempted"]:
        return '<section id="c"><h2>C. CodeQL re-measurement</h2><p class="muted">not run</p></section>'
    eq = C["report"]["equivalence"]
    diffs = "".join(f"<li>{E(x['repo'])} {E(x['hosts'])}: {E(json.dumps(x['diff'])[:200])}</li>" for x in eq["differing"][:30])
    soft = f"; {len(eq['file_total_only'])} differ in file_total only" if eq["file_total_only"] else ""
    eq_html = (f'<p class="small">Host equivalence: {fmt(eq["identical"])} of {fmt(eq["pairs"])} repos analysed by two runs at the same '
               f'commit give identical values on every function, parameter and check column{soft}.</p>'
               + (f'<ul class="small">{diffs}</ul>' if diffs else ""))
    o = C.get("order") or {}
    return (f'<section id="c"><h2>C. CodeQL re-measurement</h2><p class="lede">The artifact\'s TypeScript query, unchanged, plus two '
            f'extensions: in-function schema-validator calls and entry-point validation (Nest DTOs with a ValidationPipe, values passed on '
            f'after a validator). CodeQL CLI 2.16.2, cutoff {E(str(o.get("cutoff", ""))[:10])}. For the paper only with the tutor\'s '
            f'agreement.</p>{coverage_bar(C)}{progress_chart(C)}{eq_html}{rates_chart(C)}{nest_tiles(C)}{scatter(C)}{attrition(C)}</section>')


CSS = r"""
:root{color-scheme:light;--page:#f9f9f7;--surface:#fcfcfb;--ink:#0b0b0b;--ink2:#52514e;--muted:#898781;--grid:#e1e0d9;
--axis:#c3c2b7;--ring:rgba(11,11,11,.10);--s1:#2a78d6;--s2:#eb6834;--s3:#1baf7a;--sother:#898781;--track:#e1e0d9;
--good:#0ca30c;--warning:#fab219;--serious:#ec835a;--critical:#d03b3b;--neutral:#d6d5ce;--neutral-ink:#52514e}
@media (prefers-color-scheme:dark){:root:where(:not([data-theme="light"])){color-scheme:dark;--page:#0d0d0d;--surface:#1a1a19;
--ink:#f0efec;--ink2:#c3c2b7;--grid:#2c2c2a;--axis:#383835;--ring:rgba(255,255,255,.10);--s1:#3987e5;--s2:#d95926;--s3:#199e70;
--track:#2c2c2a;--neutral:#45453f;--neutral-ink:#c3c2b7}}
:root[data-theme="dark"]{color-scheme:dark;--page:#0d0d0d;--surface:#1a1a19;--ink:#f0efec;--ink2:#c3c2b7;--grid:#2c2c2a;
--axis:#383835;--ring:rgba(255,255,255,.10);--s1:#3987e5;--s2:#d95926;--s3:#199e70;--track:#2c2c2a;--neutral:#45453f;--neutral-ink:#c3c2b7}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif}
header,main,footer{max-width:1080px;margin:0 auto;padding:0 16px}
header{padding-top:24px;display:flex;flex-wrap:wrap;gap:8px 24px;align-items:baseline;justify-content:space-between}
h1{font-size:24px;margin:0;font-weight:650}
h2{font-size:20px;margin:16px 0 4px;font-weight:650}
h3{font-size:15px;margin:24px 0 8px;font-weight:600}
nav a{color:var(--ink2);margin-right:16px;text-decoration:none;font-size:14px}
nav a:hover{text-decoration:underline}
.muted{color:var(--muted)} .small{font-size:13px} .lede{color:var(--ink2);max-width:72ch;margin:4px 0 12px}
section{background:var(--surface);border:1px solid var(--ring);border-radius:12px;padding:4px 20px 20px;margin:16px 0}
#overview{padding-top:16px}
.tiles{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:12px}
.tile{border:1px solid var(--ring);border-radius:10px;padding:12px 14px;background:var(--surface)}
.tl{font-size:13px;color:var(--ink2)} .tv-val{font-size:28px;font-weight:600;line-height:1.2;margin:2px 0}
.ts{font-size:12px;color:var(--muted)}
.badge{font-size:11px;border-radius:999px;padding:1px 7px;margin-left:6px;color:#fff;vertical-align:1px}
.b-good{background:var(--good)} .b-critical{background:var(--critical)} .b-warning{background:var(--warning);color:#0b0b0b}
.b-good::before{content:"\2713  "} .b-critical::before{content:"! "}
ul.hb{list-style:none;padding:0;margin:0;font-size:14px} ul.hb li{margin:4px 0}
.key,.sw,.lk{display:inline-block;vertical-align:middle;margin-right:6px}
.key,.sw{width:10px;height:10px;border-radius:3px} .lk{width:16px;height:2px;border-radius:1px}
.legend{display:flex;flex-wrap:wrap;gap:6px 16px;font-size:13px;color:var(--ink2);margin:6px 0 10px}
.lg{display:inline-flex;align-items:center;gap:6px}
.chip{display:inline-block;min-width:30px;text-align:center;font-size:12px;font-weight:650;border-radius:4px;padding:1px 6px;color:#fff;
font-variant-numeric:tabular-nums}
.o-S,.o-R{background:var(--good)} .o-C{background:var(--warning);color:#0b0b0b} .o-X{background:var(--serious)}
.o-P{background:var(--critical)} .o-NA{background:var(--neutral);color:var(--neutral-ink)}
.o-inc{background:repeating-linear-gradient(45deg,var(--neutral) 0 3px,transparent 3px 6px);color:var(--neutral-ink);
outline:1px solid var(--neutral);outline-offset:-1px}
.o-INV,.o-ERR{background:transparent;color:var(--critical);outline:1px solid var(--critical);outline-offset:-1px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:12px}
.card{border:1px solid var(--ring);border-radius:10px;padding:2px 12px 10px}
.card h3{margin:10px 0 6px;font-size:14px}
ul.cells{list-style:none;padding:0;margin:0} ul.cells li{display:flex;align-items:center;gap:8px;padding:3px 4px;border-radius:6px;font-size:13px}
ul.cells li:hover,ul.cells li:focus{background:var(--grid);outline:none}
.cn{flex:1} .mism{font-size:11px;color:var(--ink2);border:1px solid var(--axis);border-radius:999px;padding:0 6px}
.mism::before{content:"\2260  "}
.fam{margin:6px 0 14px} .fam h3{margin:16px 0 6px}
.srow{display:grid;grid-template-columns:150px 1fr;gap:10px;align-items:start;margin:6px 0}
.sname{font-size:13px;color:var(--ink2);padding-top:0;overflow-wrap:anywhere}
svg.strip{width:100%;height:14px;display:block}
svg.strip .seg.o-S,svg.strip .seg.o-R{fill:var(--good)} svg.strip .seg.o-C{fill:var(--warning)} svg.strip .seg.o-X{fill:var(--serious)}
svg.strip .seg.o-P{fill:var(--critical)} svg.strip .seg.o-NA{fill:var(--neutral)} svg.strip .seg.o-inc{fill:url(#hatch)}
svg.strip .seg.o-INV,svg.strip .seg.o-ERR{fill:none;stroke:var(--critical)}
svg.strip .hit{fill:transparent} svg.strip .hit:hover{fill:rgba(255,255,255,.35)}
.sruns{font-size:12px;color:var(--ink2);margin-top:4px;line-height:1.9} .sruns .chip{min-width:24px;font-size:11px;padding:0 4px}
svg.chart{width:100%;height:auto;display:block;overflow:visible}
.chartwrap{overflow-x:auto} .chartwrap svg.chart{min-width:640px}
.grid{stroke:var(--grid);stroke-width:1} .axis{stroke:var(--axis);stroke-width:1} .diag{stroke:var(--axis);stroke-width:1}
.tick{fill:var(--muted);font-size:12px;font-variant-numeric:tabular-nums} .cat{fill:var(--ink2);font-size:13px}
.val,.dlabel{fill:var(--ink);font-size:12px;font-variant-numeric:tabular-nums}
.inbar{fill:#fff;font-size:12px;font-weight:600} .inbar.dark{fill:var(--ink2)}
.s1{fill:var(--s1);background:var(--s1)} .s2{fill:var(--s2);background:var(--s2)} .s3{fill:var(--s3);background:var(--s3)}
.s-other{fill:var(--sother);background:var(--sother)} rect.track,.sw.track{fill:var(--track);background:var(--track)}
.lk.s1{background:var(--s1)} .lk.s2{background:var(--s2)} .lk.s3{background:var(--s3)}
path.line{fill:none;stroke-width:2;stroke-linejoin:round;stroke-linecap:round}
path.line.s1{stroke:var(--s1)} path.line.s2{stroke:var(--s2)} path.line.s3{stroke:var(--s3)} path.line.s-other{stroke:var(--sother)}
circle.dot{stroke:var(--surface);stroke-width:2}
circle.pt{fill:var(--s1);fill-opacity:.55;stroke:var(--surface);stroke-width:1}
circle.hl{fill:none;stroke:var(--ink);stroke-width:2}
.xhair{stroke:var(--axis);stroke-width:1}
.overlay{fill:transparent}
path.bar:hover,path.bar:focus,g[tabindex]:hover rect,g[tabindex]:focus rect{opacity:.82;outline:none}
details.tv{margin:8px 0 0;font-size:13px} details.tv summary{cursor:pointer;color:var(--ink2)}
.tablewrap{overflow-x:auto;margin-top:6px}
table{border-collapse:collapse;font-size:13px;width:100%} th,td{text-align:left;padding:4px 8px;border-bottom:1px solid var(--grid);vertical-align:top}
th{color:var(--ink2);font-weight:600} th.num,td.num{text-align:right;font-variant-numeric:tabular-nums}
code{font-size:12px;background:var(--grid);padding:0 4px;border-radius:4px}
#tip{position:fixed;z-index:10;pointer-events:none;background:var(--surface);color:var(--ink2);border:1px solid var(--ring);
border-radius:8px;padding:6px 10px;font-size:12px;box-shadow:0 4px 16px rgba(0,0,0,.12);max-width:340px}
#tip strong{display:block;color:var(--ink);font-size:13px}
#tip .row{display:flex;align-items:center;gap:6px}
button.theme{font:inherit;font-size:13px;background:var(--surface);color:var(--ink2);border:1px solid var(--ring);border-radius:8px;padding:4px 10px;cursor:pointer}
footer{color:var(--muted);font-size:12px;padding-bottom:32px}
@media (max-width:640px){.srow{grid-template-columns:1fr}.tv-val{font-size:24px}section{padding:4px 12px 16px}}
@media (forced-colors:active){.chip{forced-color-adjust:none}}
"""

JS = r"""
(function(){
var tip=document.getElementById('tip');
function place(x,y){var r=tip.getBoundingClientRect();var nx=x+14,ny=y+14;
 if(nx+r.width>innerWidth-8)nx=x-r.width-14; if(ny+r.height>innerHeight-8)ny=y-r.height-14; tip.style.left=Math.max(8,nx)+'px';tip.style.top=Math.max(8,ny)+'px';}
function show(v,lines,x,y,keys){tip.replaceChildren();var s=document.createElement('strong');s.textContent=v;tip.appendChild(s);
 (lines||[]).forEach(function(l,i){if(!l)return;var d=document.createElement('div');d.className='row';
  if(keys&&keys[i]){var k=document.createElement('span');k.className='lk '+keys[i];d.appendChild(k);}
  d.appendChild(document.createTextNode(l));tip.appendChild(d);});tip.hidden=false;place(x,y);}
function hide(){tip.hidden=true;}
function fromEl(el,x,y){show(el.getAttribute('data-v'),(el.getAttribute('data-l')||'').split('\n'),x,y);}
document.addEventListener('pointermove',function(e){var el=e.target.closest&&e.target.closest('[data-v]');
 if(el){fromEl(el,e.clientX,e.clientY);}else if(!e.target.closest('.xy,.sc')){hide();}});
document.addEventListener('focusin',function(e){var el=e.target.closest&&e.target.closest('[data-v]');if(el){var r=el.getBoundingClientRect();fromEl(el,r.left+r.width/2,r.bottom);}});
document.addEventListener('focusout',hide);
function svgPt(svg,e){var p=svg.createSVGPoint();p.x=e.clientX;p.y=e.clientY;return p.matrixTransform(svg.getScreenCTM().inverse());}
document.querySelectorAll('.xy').forEach(function(box){var m=JSON.parse(box.getAttribute('data-xy'));var svg=box.querySelector('svg');
 var xh=svg.querySelector('.xhair');var ov=svg.querySelector('.overlay');
 ov.addEventListener('pointermove',function(e){var p=svgPt(svg,e);var hx=(p.x-m.ml)/m.pw*m.xmax;var lines=[],keys=[];
  m.series.forEach(function(s){var v=null;for(var i=0;i<s.pts.length;i++){if(s.pts[i][0]<=hx)v=s.pts[i][1];else break;}
   var last=s.pts[s.pts.length-1];var past=hx>last[0];
   lines.push((v===null?'not started':v.toLocaleString()+' repos'+(past?' (latest, at '+last[0].toFixed(1)+' h)':''))+'  '+s.name);keys.push(s.cls);});
  xh.setAttribute('x1',p.x);xh.setAttribute('x2',p.x);xh.setAttribute('visibility','visible');
  show(hx.toFixed(1)+' h since start',lines,e.clientX,e.clientY,keys);});
 ov.addEventListener('pointerleave',function(){xh.setAttribute('visibility','hidden');hide();});});
document.querySelectorAll('.sc').forEach(function(box){var m=JSON.parse(box.getAttribute('data-sc'));var svg=box.querySelector('svg');
 var hl=svg.querySelector('.hl');var ov=svg.querySelector('.overlay');
 ov.addEventListener('pointermove',function(e){var p=svgPt(svg,e);var best=null,bd=1e9;
  for(var i=0;i<m.pts.length;i++){var q=m.pts[i];var d=(q[0]-p.x)*(q[0]-p.x)+(q[1]-p.y)*(q[1]-p.y);if(d<bd){bd=d;best=q;}}
  if(best&&bd<24*24){hl.setAttribute('cx',best[0]);hl.setAttribute('cy',best[1]);hl.setAttribute('visibility','visible');
   show(best[4].toLocaleString()+' vs '+best[3].toLocaleString(),[best[2],'this run vs artifact CSV'],e.clientX,e.clientY);}
  else{hl.setAttribute('visibility','hidden');hide();}});
 ov.addEventListener('pointerleave',function(){hl.setAttribute('visibility','hidden');hide();});});
var root=document.documentElement,btn=document.querySelector('button.theme');var modes=['auto','light','dark'];
function apply(m){if(m==='auto')root.removeAttribute('data-theme');else root.setAttribute('data-theme',m);btn.textContent='Theme: '+m;}
var cur='auto';try{cur=localStorage.getItem('tcprobe-theme')||'auto';}catch(e){}
apply(cur);btn.addEventListener('click',function(){cur=modes[(modes.indexOf(cur)+1)%3];apply(cur);try{localStorage.setItem('tcprobe-theme',cur);}catch(e){}});
})();
"""


def render(data: dict, refresh: int = 0) -> str:
    meta = f'<meta http-equiv="refresh" content="{int(refresh)}">' if refresh else ""
    live = f" Live view, refreshes every {int(refresh)} s." if refresh else ""
    hatch = ('<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><pattern id="hatch" width="6" height="6" '
             'patternUnits="userSpaceOnUse" patternTransform="rotate(45)"><rect width="6" height="6" fill="transparent"/>'
             '<rect width="3" height="6" fill="var(--neutral)"/></pattern></defs></svg>')
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">{meta}
<title>tc-probe dashboard</title><style>{CSS}</style></head>
<body>{hatch}
<header><div><h1>tc-probe dashboard</h1><div class="small muted">Type confusion countermeasures and check rates. Generated {E(data['generated'])}
from <code>{E(Path(data['dir']).name)}/</code>.{live}</div></div>
<div><nav><a href="#overview">Overview</a><a href="#a">A. Matrix</a><a href="#b">B. Sweep</a><a href="#c">C. CodeQL</a></nav>
<button class="theme" type="button">Theme: auto</button></div></header>
<main>{overview(data)}{section_a(data['A'])}{section_b(data['B'])}{section_c(data['C'])}</main>
<footer>Outcome colours follow a fixed status scale and always come with their letter. Every chart has a table view. Host timestamps are
each host's own clock, so progress is drawn as hours since that host started. Source: tc-probe, <code>harness/dashboard.py</code>.</footer>
<div id="tip" hidden></div><script>{JS}</script></body></html>
"""


def serve(results: Path, port: int, refresh: int) -> None:
    cache = {"t": 0.0, "html": b"", "md": b"", "json": b""}

    def fresh():
        if time.time() - cache["t"] > 10:
            data = dataset.build(results)
            cache.update(t=time.time(), html=render(data, refresh).encode(), md=report.render(data).encode(),
                         json=json.dumps(data, default=str).encode())
        return cache

    class H(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            routes = {"/": ("html", "text/html"), "/dashboard.html": ("html", "text/html"),
                      "/summary.md": ("md", "text/markdown"), "/data.json": ("json", "application/json")}
            key = routes.get(self.path.split("?")[0])
            if not key:
                self.send_error(404)
                return
            body = fresh()[key[0]]
            self.send_response(200)
            self.send_header("Content-Type", f"{key[1]}; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *a):
            pass

    httpd = ThreadingHTTPServer(("127.0.0.1", port), H)
    print(f"serving {results} on http://127.0.0.1:{port}/ (also /summary.md, /data.json); Ctrl+C to stop", flush=True)
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=str(RESULTS))
    ap.add_argument("--out", default="", help="default: <results>/dashboard.html")
    ap.add_argument("--refresh", type=int, default=0, help="add a meta refresh (seconds) for a live page")
    ap.add_argument("--serve", action="store_true", help="serve a live dashboard on 127.0.0.1")
    ap.add_argument("--port", type=int, default=8765)
    a = ap.parse_args(argv)
    d = Path(a.results)
    if a.serve:
        serve(d, a.port, a.refresh or 60)
        return 0
    out = Path(a.out) if a.out else d / "dashboard.html"
    out.write_text(render(dataset.build(d), a.refresh), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
