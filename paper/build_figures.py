"""Figures of the seminar paper, drawn from results/ with the probe's own loaders (harness/dataset.py,
harness/merge.py), so every mark comes from a result record.

Usage: uv run --no-project --with-requirements paper/requirements.txt python paper/build_figures.py
Writes paper/out/<name>.pdf (vector, TrueType fonts, no metadata) and paper/out/<name>.png (300 dpi):
  fig_boundaries   boundary model (B1 to B5) with the probe cells that test each boundary
  fig_sweep        version sweep: outcome per release for the rows that change or matter most
  fig_replication  artifact vs re-measured par_total per repo (workload C)
  fig_rates_ecdf   per-repo type-check rate of annotated and unannotated parameters (workload C)
"""
from __future__ import annotations

import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROBE = HERE.parent
OUT = HERE / "out"
sys.path.insert(0, str(PROBE / "harness"))
import dataset  # noqa: E402
import merge as merge_mod  # noqa: E402

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Rectangle  # noqa: E402

INK, INK2, MUTED, RULE = "#0b0b0b", "#52514e", "#898781", "#c9c8c1"
BOX = "#f4f3ef"
# status palette: S and R blocked, C coerced, X crash, P attack passes; neutral for NA and inc
FILL = {"S": "#0ca30c", "R": "#0ca30c", "C": "#fab219", "X": "#ec835a", "P": "#d03b3b",
        "NA": "#d6d5ce", "inc": "#ecebe6", "ERR": "#ffffff", "INV": "#ffffff"}
TEXT_ON = {"C": INK, "NA": INK2, "inc": INK2, "ERR": INK, "INV": INK}
SERIES = ("#2a78d6", "#eb6834")  # categorical slots 1 and 2

plt.rcParams.update({
    "font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 8,
    "pdf.fonttype": 42, "ps.fonttype": 42, "svg.fonttype": "none",
    "axes.linewidth": 0.6, "axes.edgecolor": MUTED, "axes.labelcolor": INK, "axes.labelsize": 8,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.labelsize": 7.5, "ytick.labelsize": 7.5,
    "xtick.major.width": 0.6, "ytick.major.width": 0.6, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
    "legend.fontsize": 7.5, "legend.frameon": False, "hatch.linewidth": 0.5, "hatch.color": "#ffffff",
})
MONO = {"family": "DejaVu Sans Mono", "size": 6.6}


def save(fig, name: str) -> None:
    OUT.mkdir(exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf", metadata={"Creator": None, "Producer": None, "CreationDate": None})
    fig.savefig(OUT / f"{name}.png", dpi=300, metadata={"Software": None})
    plt.close(fig)
    print("wrote", f"paper/out/{name}.pdf", "and .png")


def canvas(w: float, h: float):
    """A figure whose data coordinates are inches, origin bottom left."""
    fig = plt.figure(figsize=(w, h))
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set_xlim(0, w)
    ax.set_ylim(0, h)
    ax.axis("off")
    return fig, ax


# ---------------------------------------------------------------- Fig. 1, boundary model

def box(ax, x, y, w, h, title, lines, fill=BOX, edge=MUTED, dashed=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=0.05", fc=fill, ec=edge,
                                lw=0.7, ls=(0, (3, 2)) if dashed else "-"))
    ty = y + h - 0.07
    ax.text(x + 0.07, ty, title, va="top", ha="left", fontsize=8, weight="bold", color=INK)
    ty -= 0.165
    for kind, txt in lines:
        if kind == "mono":
            ax.text(x + 0.07, ty, txt, va="top", ha="left", color=INK, fontdict=MONO)
        else:
            ax.text(x + 0.07, ty, txt, va="top", ha="left", fontsize=7.5, color=INK2 if kind == "muted" else INK)
        ty -= 0.135


def arrow(ax, a, b):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=7, lw=0.8, color=INK2,
                                 shrinkA=0, shrinkB=0))


def fig_boundaries() -> None:
    fig, ax = canvas(7.16, 2.3)
    box(ax, 0.02, 0.66, 1.30, 0.98, "Attacker input",
        [("t", "remote; controls the JSON"), ("t", "body and the query string;"), ("t", "qs-style parsing yields"),
         ("t", "arrays and objects"), ("mono", '{"t": ["admin"]}')])
    box(ax, 1.62, 1.36, 1.82, 0.90, "B1  Deserialization to any",
        [("mono", "JSON.parse(body): any"), ("t", "check: type it unknown (ts-reset),"),
         ("t", "no-unsafe-* lint, schema validator"), ("muted", "probe: Listing 1 (TS, Python)")])
    box(ax, 1.62, 0.04, 1.82, 0.90, "B2  Framework binding",
        [("mono", "@Body('t') t: string"), ("t", "check: DTO with class-validator,"),
         ("t", "pydantic or FastAPI; tsc cannot"), ("muted", "probe: Nest @Body, @Query, FastAPI")])
    box(ax, 3.72, 0.04, 1.84, 2.22, "Annotated code", [("muted", "types erased at run time")], fill="none", dashed=True)
    box(ax, 3.80, 1.30, 1.68, 0.54, "B3  Transition functions",
        [("t", "untyped caller, typed callee"), ("muted", "check: Proposal 1")], fill=BOX)
    box(ax, 3.80, 0.70, 1.68, 0.54, "B4  Library declarations",
        [("t", ".d.ts type differs from the JS"), ("muted", "check: declaration tests")], fill=BOX)
    box(ax, 3.80, 0.10, 1.68, 0.54, "B5  Escape hatches",
        [("mono", "any, as, cast(), type: ignore"), ("muted", "check: lint, code review")], fill=BOX)
    box(ax, 5.84, 0.50, 1.30, 1.28, "Sink",
        [("t", "the check is type-sensitive:"), ("mono", "!==  ===  .includes()"), ("t", "the use coerces:"),
         ("mono", "obj[k]  +  `${x}`"), ("t", "result: bypass or crash"),
         ("muted", "probe: __proto__ path,"), ("muted", "path traversal")])
    arrow(ax, (1.32, 1.42), (1.62, 1.81))
    arrow(ax, (1.32, 0.88), (1.62, 0.49))
    arrow(ax, (3.44, 1.81), (3.72, 1.81))
    arrow(ax, (3.44, 0.49), (3.72, 0.49))
    arrow(ax, (5.56, 1.14), (5.84, 1.14))
    save(fig, "fig_boundaries")


# ---------------------------------------------------------------- Fig. 2, version sweep

SWEEP_ROWS = [  # (group, family, cell, label, {version at a change point: label})
    ("immer", "immer", "string_path", "immer: string path (CVE-2020-28477 PoC)", {"7.0.0": "7.0.0", "8.0.1": "8.0.1"}),
    ("immer", "immer", "array_path", "immer: array path (CVE-2021-23436 PoC)", {"7.0.0": "7.0.0", "9.0.6": "9.0.6"}),
    ("nest", "nest", "none", "NestJS @Body: no pipe", {}),
    ("nest", "nest", "vp-default", "NestJS @Body: ValidationPipe", {}),
    ("nest", "nest", "vp-transform", "NestJS @Body: ValidationPipe, transform", {}),
    ("nest", "nest", "dto", "NestJS @Body: DTO with @IsString()", {}),
    ("nest", "nest-query", "query-vp-transform", "NestJS @Query: ValidationPipe, transform", {"10.4.22": "10.4.12 (bisected)"}),
    ("ts", "typescript", "tsc_strict", "TypeScript: tsc --strict", {}),
    ("ts", "typescript", "ts_reset", "TypeScript: JSON.parse typed unknown", {"3.2.4": "3.2.4"}),
    ("ts", "ts-eslint", "eslint_unsafe", "typescript-eslint: no-unsafe-*", {}),
    ("py", "mypy", "strict", "mypy --strict", {}),
    ("py", "mypy", "any_expr", "mypy --disallow-any-expr", {}),
    ("py", "pydantic", "R4", "pydantic: validate_arguments / validate_call", {"1.5.1": "1.5.1"}),
]
LEGEND = [("S", "rejected statically"), ("R", "rejected at run time"), ("C", "coerced"),
          ("X", "crash"), ("P", "attack passes"), ("NA", "not applicable"), ("inc", "not installable")]


def run_mark(ax, x, y, w, h, code):
    ax.add_patch(Rectangle((x, y), w, h, fc=FILL.get(code, "#ffffff"), ec="#ffffff" if code == "P" else "none",
                           lw=0, hatch="/////" if code == "P" else None))
    label = {"NA": "NA", "inc": "inc"}.get(code, code)
    if w >= (0.24 if len(label) > 1 else 0.13):
        ax.text(x + w / 2, y + h / 2, label, ha="center", va="center", fontsize=6.8, weight="bold",
                color=TEXT_ON.get(code, "#ffffff"))


def fig_sweep(B: dict) -> None:
    fams = {f["family"]: f for f in B["families"]}
    W, xs, xe, lab_x, rt_x = 7.16, 2.30, 6.02, 2.22, 6.08
    strip_h, pitch, mark_extra, gap = 0.115, 0.16, 0.095, 0.05
    rows, group = [], None
    for g, fam, cell, label, marks in SWEEP_ROWS:
        f = fams[fam]
        c = next(c for c in f["cells"] if c["cell"] == cell)
        rows.append((g != group and group is not None, f, c, label, marks))
        group = g
    legend_h = 0.24
    H = legend_h + 0.06 + sum(pitch + (mark_extra if m else 0) + (gap if newg else 0) for newg, _, _, _, m in rows) + 0.02
    fig, ax = canvas(W, H)
    # legend, one row on top
    renderer = fig.canvas.get_renderer()
    lx, ly = 0.02, H - 0.17
    for code, text in LEGEND:
        sw = 0.16 if len(code) == 1 else 0.26
        run_mark(ax, lx, ly, sw, 0.12, code)
        lx += sw + 0.04
        t = ax.text(lx, ly + 0.06, text, va="center", ha="left", fontsize=7.5, color=INK)
        lx += t.get_window_extent(renderer).width / fig.dpi + 0.12
    y = H - legend_h - 0.06
    for newg, f, c, label, marks in rows:
        if newg:
            y -= gap
        if marks:
            y -= mark_extra
        y -= pitch
        sy = y + (pitch - strip_h) / 2
        seq = [(v, dataset.code_of(lbl)) for v, lbl in c["seq"]]  # draw by outcome class
        n = len(seq)
        cw = (xe - xs) / n
        ax.text(lab_x, sy + strip_h / 2, label, ha="right", va="center", fontsize=7.5, color=INK)
        versions = [v for v, _ in seq]
        i = 0
        for first, last, lbl in dataset.runs(seq):
            j = versions.index(last, i) + 1
            run_mark(ax, xs + i * cw + 0.006, sy, (j - i) * cw - 0.012, strip_h, lbl)
            if first in marks:
                bx = xs + i * cw
                ax.plot([bx, bx], [sy + strip_h, sy + strip_h + 0.035], color=INK2, lw=0.6)
                ax.text(bx, sy + strip_h + 0.04, marks[first], ha="center", va="bottom", fontsize=7, color=INK)
            i = j
        ax.text(rt_x, sy + strip_h / 2, f"{seq[0][0]} to {seq[-1][0]}, n = {n}", ha="left", va="center",
                fontsize=7, color=INK2)
    save(fig, "fig_sweep")


# ---------------------------------------------------------------- appendix figures, workload C

def ok_records() -> list[dict]:
    merged = merge_mod.merge(PROBE / "results")["merged"]
    return [r for r in merged if r["status"] == "ok" and r.get("paper") and r.get("ext")]


def fig_replication(C: dict) -> None:
    pts = C["scatter"]
    rep = next(r for r in C["replication"] if r["metric"] == "par_total")
    fig, ax = plt.subplots(figsize=(3.5, 3.0))
    ax.set_xscale("log")
    ax.set_yscale("log")
    xs = [a + 1 for _, a, _ in pts]
    ys = [o + 1 for _, _, o in pts]
    hi = max(xs + ys) * 1.5
    ax.plot([1, hi], [1, hi], color=MUTED, lw=0.8, zorder=1)
    ax.scatter(xs, ys, s=3, color=SERIES[0], alpha=0.35, lw=0, zorder=2)
    ax.set_xlim(1, hi)
    ax.set_ylim(1, hi)
    ax.set_xlabel("parameters in the artifact (par_total + 1)")
    ax.set_ylabel("parameters re-measured (par_total + 1)")
    ax.text(1.4, hi / 1.6, f"{rep['n']:,} repos\nexact: {rep['exact']:,}\nwithin 15%: {rep['within15']:,}",
            va="top", ha="left", fontsize=7.5, color=INK)
    ax.grid(True, which="major", color="#e1e0d9", lw=0.5)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout(pad=0.3)
    save(fig, "fig_replication")


def ecdf(vals: list[float]):
    v = sorted(vals)
    n = len(v)
    return v, [(i + 1) / n for i in range(n)]


def fig_rates_ecdf() -> None:
    recs = ok_records()
    ann = [100 * r["paper"]["tc_ann"] / r["paper"]["par_ann"] for r in recs if r["paper"]["par_ann"] > 0]
    una = [100 * r["paper"]["tc_unann"] / (r["paper"]["par_total"] - r["paper"]["par_ann"]) for r in recs
           if r["paper"]["par_total"] - r["paper"]["par_ann"] > 0]
    fig, ax = plt.subplots(figsize=(3.5, 2.5))
    cut = 15.0
    for vals, color, ls, name in ((ann, SERIES[0], "-", "annotated"), (una, SERIES[1], (0, (4, 2)), "unannotated")):
        x, y = ecdf(vals)
        mean = sum(vals) / len(vals)
        med = x[len(x) // 2]
        above = sum(v > cut for v in vals)
        ax.step([min(v, cut) for v in x], y, where="post", color=color, lw=1.4, ls=ls,
                label=f"{name}: n = {len(vals):,}, median {med:.2f}%, mean {mean:.2f}%, {above} above {cut:.0f}%")
    ax.set_xlim(0, cut)
    ax.set_ylim(0, 1.0)
    ax.set_xlabel("type-checked parameters per repository (%)")
    ax.set_ylabel("share of repositories")
    ax.legend(loc="lower right", handlelength=2.2, fontsize=6.6)
    ax.grid(True, color="#e1e0d9", lw=0.5)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    fig.tight_layout(pad=0.3)
    save(fig, "fig_rates_ecdf")


def main():
    res = PROBE / "results"
    fig_boundaries()
    fig_sweep(dataset.sweep(res))
    C = dataset.codeql(res)
    fig_replication(C)
    fig_rates_ecdf()


if __name__ == "__main__":
    main()
