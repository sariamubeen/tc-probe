"""Tables of the seminar paper, built from results/ with the probe's own loader (harness/dataset.py),
so no number in the paper is typed by hand.

Standard library only.

Usage: python paper/build_tables.py   -> paper/out/tables.json, paper/out/tables.md
"""
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROBE = HERE.parent
OUT = HERE / "out"
sys.path.insert(0, str(PROBE / "harness"))
import dataset  # noqa: E402

ATTACKS = [  # data row name -> table column
    ("R1 Listing 1 (TS)", "Listing 1 TS"), ("R4 Listing 1 (Py)", "Listing 1 Py"),
    ("R2 __proto__ path (TS)", "__proto__ path"), ("R3 Listing 4 NestJS (TS)", "Nest @Body"),
    ("R3 Listing 4 NestJS @Query (TS)", "Nest @Query"), ("R3 Listing 4 FastAPI (Py)", "FastAPI body"),
    ("R5 path traversal (TS)", "Traversal TS"), ("R5 path traversal (Py)", "Traversal Py"),
]
NONE = {"none", "none (Listing 2 check)", "no pipe"}


def matrix(A):
    cols = [c for _, c in ATTACKS]
    colof = dict(ATTACKS)
    grid, kinds, order = {}, {}, []
    for c in A["cells"]:
        d = "none (no defense)" if c["column"] in NONE else c["column"]
        if d not in grid:
            grid[d], kinds[d] = {}, c["kind"]
            order.append(d)
        grid[d][colof[c["row"]]] = c["outcome"] + ("*" if not c["matches_prediction"] else "")
    head = ["Defense", "Kind"] + cols
    rows = [[d, kinds[d]] + [grid[d].get(c, "") for c in cols] for d in order]
    note = (f"{len(A['cells'])} cells, {A['invalid']} invalid. S rejected statically, R rejected at runtime, "
            "C coerced, P passed (attack works), X passed and crashed (HTTP 500 or TypeError). "
            "* differs from the prediction. Empty: not applicable. Versions: "
            + ", ".join(f"{k} {v}" for k, v in {**A["env"]["npm"], **A["env"]["pip"]}.items())
            + f", pyright {A['env']['pyright']}; Node {A['env']['node']}, {A['env']['python']}.")
    return {"title": "Countermeasure matrix (workload A)", "head": head, "rows": rows, "note": note,
            "source": "results/matrix.jsonl"}


def sweep(B):
    rows = []
    for fam in B["families"]:
        for cell in fam["cells"]:
            seq = [(v, dataset.code_of(lbl)) for v, lbl in cell["seq"]]
            runs = "; ".join(f"{a}-{b} {code}" if a != b else f"{a} {code}" for a, b, code in dataset.runs(seq))
            rows.append([fam["family"], cell["cell"], str(fam["n"]), runs])
    jobs = sum(B["status"].values())
    note = (f"{jobs} installs ({', '.join(f'{k} {v}' for k, v in sorted(B['status'].items()))}). Ranges are contiguous runs "
            "of one outcome in version order. NA: feature absent or the PoC had no effect for an unrelated reason; "
            "inc: does not install or import.")
    return {"title": "Version sweep (workload B)", "head": ["Package", "Cell", "Versions", "Outcome by version range"],
            "rows": rows, "note": note, "source": "results/sweep.jsonl"}


def rates(C):
    f = lambda n, d: f"{100 * n / d:.2f}% ({n:,}/{d:,})" if d else "n/a"
    rows = []
    for r in C["rates"]:
        entry = f(r["entry_n"], r["den"]) if r.get("entry_n") is not None else "n/a"
        rows.append([r["population"], f(r["paper_n"], r["den"]), f(r["ext_n"], r["den"]), entry])
    m = C["rates_meta"]
    note = (f"{m['repos']:,} repos with all three queries, artifact query unchanged. Per-project mean for annotated "
            f"parameters: {m['mean_ann']:.2f}% (paper definition) vs {m['mean_ann_ext']:.2f}% (with validators).")
    return {"title": "Type-check rates re-measured (workload C)",
            "head": ["Population", "Paper definition", "+ schema validators", "+ validated entry points"],
            "rows": rows, "note": note, "source": "results/codeql_merged.jsonl"}


def scope(C):
    s, n, v = C["status"], C["nest"], C["validators"]
    rep = {r["metric"]: r for r in C["replication"]}
    pt = rep["par_total"]
    rows = [
        ["Repos attempted / analysed", f"{C['attempted']:,} / {C['ok']:,} of {C['order']['n']:,} eligible"],
        ["Not analysed", ", ".join(f"{k} {v}" for k, v in sorted(s.items()) if k != "ok")],
        ["Replication, par_total", f"exact {pt['exact']:,}/{pt['n']:,}, within 15% {pt['within15']:,}"],
        ["Repos calling a listed validator", f"{v['users']:,} ({v['calls']:,} calls)"],
        ["Nest repos with @Body/@Query/@Param", f"{n['nest_repos']} ({n['nest_params']:,} parameters)"],
        ["Primitive-annotated Nest parameters", f"{n['nest_prim_params']} in {n['prim_repos']} repos, {n['nest_prim_tc']} with a type check"],
        ["Of those repos without a ValidationPipe", f"{n['prim_repos_no_pipe']}"],
        ["DTO parameters (with class-validator rules)", f"{n['dto_params']} ({n['dto_params_rules']})"],
    ]
    eq = C["report"]["equivalence"] if C.get("report") else None
    if eq:
        rows.append(["Host equivalence (Linux vs Windows)", f"{eq['identical']}/{eq['pairs']} identical"])
    return {"title": "Re-measurement scope and NestJS entry points (workload C)", "head": ["Measure", "Value"],
            "rows": rows, "note": "CodeQL 2.16.2; each repo at its last commit before 2024-06-03 (the artifact's TS date).",
            "source": "results/codeql_merged.jsonl, results/codeql_merge_report.json"}


def md(t):
    out = [f"### {t['title']}", "", "| " + " | ".join(t["head"]) + " |", "|" + "---|" * len(t["head"])]
    out += ["| " + " | ".join(str(x).replace("|", "/") for x in r) + " |" for r in t["rows"]]
    return "\n".join(out + ["", t["note"], ""])


def build(results: Path = PROBE / "results") -> dict:
    d = dataset.build(results)
    return {"matrix": matrix(d["A"]), "sweep": sweep(d["B"]), "rates": rates(d["C"]), "scope": scope(d["C"])}


def render(tables: dict) -> tuple[str, str]:
    """(tables.json, tables.md) text, byte-stable across platforms."""
    return (json.dumps(tables, indent=1, ensure_ascii=False) + "\n",
            "# Paper tables (generated by paper/build_tables.py)\n\n" + "\n".join(md(t) for t in tables.values()))


def main():
    tables = build()
    OUT.mkdir(exist_ok=True)
    j, m = render(tables)
    (OUT / "tables.json").write_text(j, encoding="utf-8", newline="\n")
    (OUT / "tables.md").write_text(m, encoding="utf-8", newline="\n")
    print("wrote paper/out/tables.json and tables.md:", {k: len(t["rows"]) for k, t in tables.items()})


if __name__ == "__main__":
    main()
