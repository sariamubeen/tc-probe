"""Build summary.md from a results directory (matrix.jsonl, sweep.jsonl, codeql*.jsonl).
Safe to run at any time, also while runs are still writing.

Usage: python harness/report.py [--results DIR] [--out FILE]
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import dataset  # noqa: E402
from common import RESULTS  # noqa: E402


def pct(x: float | None) -> str:
    return "n/a" if x is None else f"{x:.2f}%"


def matrix_section(A: dict) -> list[str]:
    if not A["cells"]:
        return ["## A. Core matrix", "", "not run", ""]
    env = A["env"]
    L = ["## A. Core matrix (pinned versions)", "",
         f"Node {env.get('node')}, {env.get('python')}. Outcomes: S static reject, R runtime reject, C coerced, "
         "P passed (attack works), X passed and crashed, NA feature absent. (!) = differs from prediction.", "",
         "| Row | Defense | Kind | Outcome | Predicted | Consequence |", "|---|---|---|---|---|---|"]
    for r in A["cells"]:
        o = r["outcome"] or "INVALID"
        L.append(f"| {r['row']} | {r['column']} | {r['kind']} | **{o}**{'' if r['matches_prediction'] else ' (!)'} | "
                 f"{r['predicted']} | {(r['consequence'] or r['reason'])[:110].replace('|', '/')} |")
    L += ["", f"{len(A['cells'])} cells, {A['invalid']} INVALID, {A['mismatch']} {'differs' if A['mismatch'] == 1 else 'differ'} from the prediction.", "",
          "Versions: " + ", ".join(f"{k} {v}" for k, v in {**env.get("npm", {}), **env.get("pip", {})}.items()), ""]
    return L


def sweep_section(B: dict) -> list[str]:
    if not B["jobs"]:
        return ["## B. Version sweep", "", "not run", ""]
    L = ["## B. Version sweep", "",
         "Each version installed fresh. Ranges are contiguous runs of the same outcome in version order. "
         "`inc` = could not be installed or imported on Python 3.12 or 3.8 / with the era's peers; `INV` = controls failed.", "",
         f"{B['jobs']} jobs: " + ", ".join(f"{k} {v}" for k, v in sorted(B["status"].items())) + ".", ""]
    for f in B["families"]:
        L += [f"### {f['family']} ({f['n']} versions, {f['first']} to {f['last']})", ""]
        L += [f"- `{c['cell']}`: {c['text']}" for c in f["cells"]]
        if f["family"] == "immer":
            L.append("- `string_path` = CVE-2020-28477 PoC, `array_path` = CVE-2021-23436 PoC. R(incidental) means the PoC "
                     "did not pollute for an unrelated reason; it does not show the version is safe.")
        L.append("")
    L += ["### Sweep anomalies", ""]
    L += [f"- harness error: {r['job']}: {r['cells']['_error'].strip().splitlines()[-1][:160]}" for r in B["harness_errors"][:40]]
    L += [f"- INVALID: {j} / {k}: {why}" for j, k, why in B["invalid"][:60]]
    if not B["harness_errors"] and not B["invalid"]:
        L.append("- none")
    L.append("")
    return L


def rates_table(rows: list[dict], with_entry: bool) -> list[str]:
    if with_entry:
        L = ["| Population | paper definition | + validators | + entry points | Δ total (pp) |", "|---|---|---|---|---|"]
    else:
        L = ["| Population | paper definition | + validators | Δ (pp) |", "|---|---|---|---|"]
    for r in rows:
        if not r["den"]:
            L.append(f"| {r['population']} | n/a | n/a |" + (" n/a |" if with_entry else "") + " n/a |")
            continue
        cells = [f"{pct(r['paper'])} ({r['paper_n']}/{r['den']})", f"{pct(r['ext'])} ({r['ext_n']}/{r['den']})"]
        last = r["ext"]
        if with_entry:
            cells.append("n/a" if r["entry"] is None else f"{pct(r['entry'])} ({r['entry_n']}/{r['den']})")
            last = r["entry"] if r["entry"] is not None else r["ext"]
        L.append(f"| {r['population']} | " + " | ".join(cells) + f" | {last - r['paper']:.2f} |")
    return L


def codeql_section(C: dict) -> list[str]:
    if not C["attempted"]:
        return ["## C. CodeQL re-measurement", "", "not run", ""]
    o = C["order"] or {}
    L = ["## C. CodeQL re-measurement (artifact query unchanged + validator and entry-point extensions)", "",
         f"CodeQL CLI 2.16.2 bundle (artifact README version). One shared random order of the {o.get('n', '?')} eligible "
         f"artifact TS repos (batch 1 = seed {o.get('seed_batch1', '?')} sample of {o.get('batch1_size', '?')}, then the rest "
         f"shuffled with seed {o.get('seed_batch2', '?')}); each repo at its last commit before {o.get('cutoff', '?')[:10]}. "
         "For the paper only if Dominic agrees.", "",
         "Both extensions are lower bounds: `ext` counts a parameter only if it, or a property read of it, flows into a "
         "validator call in the same function; `entry` adds Nest parameters typed by a DTO with class-validator rules in a "
         "project that installs a ValidationPipe, and values passed on after a validator call.", "",
         f"{C['attempted']} repos attempted: " + ", ".join(f"{k} {v}" for k, v in sorted(C["status"].items())) + "."]
    if C.get("gate"):
        g = C["gate"]
        L.append(f"Replication gate (first 5 ok repos, par_total and par_ann within {int(g['tolerance'] * 100)}%): "
                 f"**{'PASSED' if g['passed'] else 'FAILED'}**.")
    L += ["", "### Hosts", "", "| Source | Host | End | Records | ok | Order range | Gaps | Median s/repo |", "|---|---|---|---|---|---|---|---|"]
    for h in C["hosts"]:
        L.append(f"| {h['source']} | {h['host']} | {h['end']} | {h['records']} | {h['ok']} | {h['range']} | {h['gaps']} | "
                 f"{'' if h['median_s'] is None else round(h['median_s'])} |")
    eq = C["report"]["equivalence"]
    L += ["", f"Host equivalence: {eq['identical']}/{eq['pairs']} repos analysed by two runs at the same commit give identical "
          f"paper and ext values on every function, parameter and check column; {len(eq['file_total_only'])} differ in "
          f"file_total only. Repos for a Linux retry: {len(C['retry'])}."]
    L += [f"- DIFF {x['repo']} {x['hosts']}: {x['diff']}" for x in eq["differing"][:20]]
    if not C["ok"]:
        return L + [""]
    L += ["", f"Time per ok repo: median {C['time']['median']:.0f}s, max {C['time']['max']:.0f}s.", "",
          "### Replication against the artifact CSV (unchanged query)", "",
          "| Metric | repos exact | within 5% | within 15% | median rel. diff |", "|---|---|---|---|---|"]
    for r in C["replication"]:
        L.append(f"| {r['metric']} | {r['exact']}/{r['n']} | {r['within5']} | {r['within15']} | {r['median_pct']:.1f}% |")
    if C["rates"]:
        L += ["", f"### Check rates, all three queries ({C['rates_meta']['repos']} repos)", ""]
        L += rates_table(C["rates"], True)
    L += ["", f"### Check rates, paper vs validators ({C['rates_all_meta']['repos']} repos, includes schema-1 records)", ""]
    L += rates_table(C["rates_all"], False)
    m = C["rates_all_meta"]
    L += ["", f"Per-project means (paper's style): annotated {pct(m['mean_ann'])} vs {pct(m['mean_ann_ext'])} with validators.", ""]
    v = C["validators"]
    L.append(f"Repos importing a listed validator in project code: {v['users']}/{v['repos']}; validator calls total {v['calls']}; "
             f"params newly counted: annotated {v['new_ann']}, unannotated {v['new_unann']}.")
    if v["users"]:
        L.append(f"Within validator-using repos: annotated {pct(v['users_rate_paper'])} -> {pct(v['users_rate_ext'])}.")
    n = C["nest"]
    if n.get("repos"):
        L += ["", f"### NestJS entry points ({n['repos']} repos with the entry query)", "",
              f"- repos with `@Body/@Query/@Param` parameters: {n['nest_repos']}; such parameters: {n['nest_params']}",
              f"- primitive-annotated ones (the Listing 4 pattern): {n['nest_prim_params']} in {n['prim_repos']} repos, "
              f"{n['nest_prim_tc']} with an in-function type check; {n['prim_repos_no_pipe']} of those repos install no ValidationPipe",
              f"- Nest repos with a ValidationPipe: {n['pipe_repos']}/{n['nest_repos']}",
              f"- DTO-typed parameters: {n['dto_params']}, of which with class-validator rules: {n['dto_params_rules']}; "
              f"counted as checked (rules + pipe): {n['entry_dto_ann']}",
              f"- parameters receiving a value after a validator call: annotated {n['entry_up_ann']}, unannotated {n['entry_up_unann']}"]
    L += ["", "### C sample attrition and failures", "",
          "clone_failed = repo deleted or private now; no_commit_before_cutoff = history rewritten since 2024. "
          "These are attrition of the sample, not method failures.", ""]
    L += [f"- {f['repo']}: {f['status']} ({f['host']}) {f['error']}" for f in C["failures"][:60]]
    if len(C["failures"]) > 60:
        L.append(f"- ... {len(C['failures']) - 60} more (see codeql_merged.jsonl)")
    L.append("")
    return L


def render(data: dict) -> str:
    L = ["# tc-probe results", "", f"Generated {data['generated']} from `{Path(data['dir']).name}/`.", ""]
    hb = data["heartbeats"]
    if hb:
        L += ["Run state:", ""]
        for h in hb:
            what = h.get("current") if h["workload"] == "B" else (
                f"{h.get('finished')} finished, {h.get('remaining')} remaining, {h.get('rate_per_h')}/h"
                + (f", stopped: {h['stopped']}" if h.get("stopped") else ""))
            L.append(f"- {h['file']}: {what} (at {h.get('at')}, host clock)")
        L.append("")
    L += matrix_section(data["A"]) + sweep_section(data["B"]) + codeql_section(data["C"])
    return "\n".join(L) + "\n"


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=str(RESULTS))
    ap.add_argument("--out", default="", help="default: <results>/summary.md")
    a = ap.parse_args(argv)
    d = Path(a.results)
    out = Path(a.out) if a.out else d / "summary.md"
    out.write_text(render(dataset.build(d)), encoding="utf-8")
    print(f"wrote {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
