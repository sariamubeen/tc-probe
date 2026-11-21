"""Workload A: the core countermeasure matrix at pinned versions.

Usage: python harness/matrix.py [--out results/matrix.jsonl]
Writes one JSON record per cell and a Markdown table next to it.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import classify  # noqa: E402
import static_tools  # noqa: E402
from common import (PY_CASES, RESULTS, ROOT, TS, append_jsonl, boundary_lines, environment,  # noqa: E402
                    last_json_line, npm_version, pip_versions, run, venv_python, which)

PYRIGHT_VERSION = "1.1.414"

INPUTS = {
    "value": {"ok": {"name": "Alice"}, "blocked": {"name": "admin"}, "attack": {"name": ["admin"]}},
    "proto": {
        "ok": {"draft": {"a": {"b": 0}}, "patches": [{"op": "replace", "path": ["a", "b"], "value": 1}]},
        "blocked": {"draft": {}, "patches": [{"op": "add", "path": ["__proto__", "polluted"], "value": "yes"}]},
        "attack": {"draft": {}, "patches": [{"op": "add", "path": [["__proto__"], "polluted"], "value": "yes"}]},
    },
    "http": {"ok": {"appType": "WebApp"}, "blocked": {"appType": "foo"}, "attack": {"appType": ["foo"]}},
    # query strings cannot carry a one-element array portably, so the attack repeats the key
    "http_query": {"ok": {"appType": "WebApp"}, "blocked": {"appType": "foo"}, "attack": {"appType": ["WebApp", "x"]}},
    "path": {"ok": {"name": "report.pdf"}, "blocked": {"name": "../../../../etc/passwd"},
             "attack": {"name": ["../../../../etc/passwd"]}},
}

# (row, column, family, argv-prefix builder, cwd, defended, predicted)
# Predictions: plan-stated ones were fixed in the approved plan before any run; the
# rest were written after the manual smoke test, which README states.


def runtime_cells(py: str, node: str):
    d = TS / "dist"
    return [
        ("R1 Listing 1 (TS)", "none", "value", [node, str(d / "r1" / "baseline.js")], TS, False, "P"),
        ("R1 Listing 1 (TS)", "zod 4", "value", [node, str(d / "r1" / "zod.js")], TS, True, "R"),
        ("R2 __proto__ path (TS)", "none (Listing 2 check)", "proto", [node, str(d / "r2" / "baseline.js")], TS, False, "P"),
        ("R2 __proto__ path (TS)", "zod 4", "proto", [node, str(d / "r2" / "zod.js")], TS, True, "R"),
        ("R2 __proto__ path (TS)", "immer 8.0.1 (real)", "proto_lib", [node, str(TS / "immer" / "r2_immer.mjs"), "immer-8"], TS, True, "P"),
        ("R2 __proto__ path (TS)", "immer current (real)", "proto_lib", [node, str(TS / "immer" / "r2_immer.mjs"), "immer"], TS, True, "R"),
        ("R3 Listing 4 NestJS (TS)", "no pipe", "http", [node, str(d / "r3" / "app.js"), "none"], TS, False, "X"),
        ("R3 Listing 4 NestJS (TS)", "ValidationPipe default", "http", [node, str(d / "r3" / "app.js"), "vp-default"], TS, True, "X"),
        ("R3 Listing 4 NestJS (TS)", "ValidationPipe transform:true", "http", [node, str(d / "r3" / "app.js"), "vp-transform"], TS, True, "C"),
        ("R3 Listing 4 NestJS (TS)", "DTO + @IsString()", "http", [node, str(d / "r3" / "app.js"), "dto"], TS, True, "R"),
        ("R3 Listing 4 NestJS @Query (TS)", "no pipe", "http_query", [node, str(d / "r3" / "app.js"), "query-none"], TS, False, "X"),
        ("R3 Listing 4 NestJS @Query (TS)", "ValidationPipe transform:true", "http_query", [node, str(d / "r3" / "app.js"), "query-vp-transform"], TS, True, "C"),
        ("R3 Listing 4 FastAPI (Py)", "FastAPI Body(embed) str", "http", [py, str(PY_CASES / "r3_fastapi.py")], PY_CASES, True, "R"),
        ("R4 Listing 1 (Py)", "none", "value", [py, str(PY_CASES / "r4_listing1.py"), "baseline"], PY_CASES, False, "X"),
        ("R4 Listing 1 (Py)", "pydantic validate_call", "value", [py, str(PY_CASES / "r4_listing1.py"), "pydantic"], PY_CASES, True, "R"),
        ("R4 Listing 1 (Py)", "beartype", "value", [py, str(PY_CASES / "r4_listing1.py"), "beartype"], PY_CASES, True, "R"),
        ("R4 Listing 1 (Py)", "typeguard", "value", [py, str(PY_CASES / "r4_listing1.py"), "typeguard"], PY_CASES, True, "R"),
        ("R5 path traversal (TS)", "none", "path", [node, str(d / "r5" / "baseline.js")], TS, False, "P"),
        ("R5 path traversal (TS)", "zod 4", "path", [node, str(d / "r5" / "zod.js")], TS, True, "R"),
        ("R5 path traversal (Py)", "none", "path", [py, str(PY_CASES / "r5_path_traversal.py"), "baseline"], PY_CASES, False, "P"),
        ("R5 path traversal (Py)", "pydantic validate_call", "path", [py, str(PY_CASES / "r5_path_traversal.py"), "pydantic"], PY_CASES, True, "R"),
        ("R5 path traversal (Py)", "beartype", "path", [py, str(PY_CASES / "r5_path_traversal.py"), "beartype"], PY_CASES, True, "R"),
        ("R5 path traversal (Py)", "typeguard", "path", [py, str(PY_CASES / "r5_path_traversal.py"), "typeguard"], PY_CASES, True, "R"),
    ]


def observe(argv: list[str], cwd: Path, body: dict) -> tuple[dict | None, dict]:
    r = run([*argv, json.dumps(body)], cwd=cwd, timeout=90)
    meta = {"rc": r.rc, "timed_out": r.timed_out, "duration_s": round(r.duration_s, 2),
            "stderr_tail": r.stderr.strip()[-300:]}
    return last_json_line(r.stdout), meta


def classify_runtime(family: str, obs: dict, defended: bool) -> dict:
    if family == "value":
        return classify.value_row(obs, defended)
    if family == "proto":
        return classify.proto_row(obs)
    if family == "proto_lib":
        return classify.proto_row(obs, require_blocked_control=False)
    if family in ("http", "http_query"):
        return classify.http_row(obs)
    if family == "path":
        return classify.path_row(obs, defended)
    raise ValueError(family)


def run_runtime(py: str, node: str, out: Path) -> None:
    for row, col, family, argv, cwd, defended, predicted in runtime_cells(py, node):
        inputs = INPUTS["proto" if family.startswith("proto") else family]
        obs, meta = {}, {}
        for name, body in inputs.items():
            obs[name], meta[name] = observe(argv, cwd, body)
        v = classify_runtime(family, obs, defended)
        rec = {"workload": "A", "kind": "runtime", "row": row, "column": col, "predicted": predicted,
               **v, "matches_prediction": v["valid"] and v["outcome"] == predicted,
               "inputs": inputs, "observed": obs, "process": meta}
        if family == "proto_lib" and obs.get("blocked"):
            rec["string_path_polluted"] = obs["blocked"].get("polluted")  # CVE-2020-28477 check
        append_jsonl(out, rec)
        print(f"  {row:30} | {col:32} | {v['outcome'] or 'INVALID':3} | {v['consequence'] or v['reason']}")


def run_static(py: str, out: Path) -> None:
    st = TS / "static"
    pst = PY_CASES / "static"
    ts_expected = {"TS2345", "TS18046", "TS2571"}
    lint_expected = {"@typescript-eslint/no-unsafe-argument", "@typescript-eslint/no-unsafe-assignment",
                     "@typescript-eslint/no-unsafe-member-access"}
    tsc = lambda f: static_tools.tsc(TS, f)  # noqa: E731
    lint = lambda f: static_tools.eslint(TS, f)  # noqa: E731
    mypy_s = lambda f: static_tools.mypy(py, f, [])  # noqa: E731
    mypy_a = lambda f: static_tools.mypy(py, f, ["--disallow-any-expr"])  # noqa: E731
    pyr = lambda f: static_tools.pyright(f, PYRIGHT_VERSION)  # noqa: E731
    cells = [
        ("R1 Listing 1 (TS)", "tsc --strict", tsc, st / "r1_case.ts", st / "r1_posctl.ts", st / "clean.ts", ts_expected, "P"),
        ("R1 Listing 1 (TS)", "tsc + ts-reset (JSON.parse: unknown)", tsc, st / "r1_reset.ts", st / "r1_posctl.ts", st / "clean.ts", ts_expected, "S"),
        ("R1 Listing 1 (TS)", "typescript-eslint no-unsafe-*", lint, st / "r1_case.ts", st / "posctl_any.ts", st / "clean.ts", lint_expected, "S"),
        ("R3 Listing 4 NestJS (TS)", "tsc --strict", tsc, st / "r3_case.ts", st / "r1_posctl.ts", st / "clean.ts", ts_expected, "P"),
        ("R3 Listing 4 NestJS (TS)", "typescript-eslint no-unsafe-*", lint, st / "r3_case.ts", st / "posctl_any.ts", st / "clean.ts", lint_expected, "P"),
        ("R4 Listing 1 (Py)", "mypy --strict", mypy_s, pst / "r4_case.py", pst / "r4_posctl.py", pst / "clean.py", {"arg-type", "misc"}, "P"),
        ("R4 Listing 1 (Py)", "mypy --strict --disallow-any-expr", mypy_a, pst / "r4_case.py", pst / "r4_posctl.py", pst / "clean.py", {"arg-type", "misc"}, "S"),
        ("R4 Listing 1 (Py)", f"pyright {PYRIGHT_VERSION} strict", pyr, pst / "r4_case.py", pst / "r4_posctl.py", pst / "clean.py", {"reportArgumentType", "reportGeneralTypeIssues", "reportAny"}, "P"),
    ]
    for row, col, tool, case, pos, neg, expected, predicted in cells:
        t0 = time.monotonic()
        results, failure = {}, None
        for name, f in (("case", case), ("posctl", pos), ("negctl", neg)):
            diags, fail = tool(f)
            results[name] = [d for d in diags if d["file"] == f.name]
            failure = failure or fail
        v = classify.static_cell(results["case"], results["posctl"], results["negctl"],
                                 boundary_lines(case), boundary_lines(pos), expected, failure)
        rec = {"workload": "A", "kind": "static", "row": row, "column": col, "predicted": predicted,
               **v, "matches_prediction": v["valid"] and v["outcome"] == predicted,
               "files": {"case": case.name, "posctl": pos.name, "negctl": neg.name},
               "diagnostics": results, "duration_s": round(time.monotonic() - t0, 2)}
        append_jsonl(out, rec)
        print(f"  {row:30} | {col:32} | {v['outcome'] or 'INVALID':3} | {v['consequence'] or v['reason']}")


def versions(py: str) -> dict:
    nm = TS / "node_modules"
    npm = {p: npm_version(nm, p) for p in ["typescript", "eslint", "typescript-eslint", "@total-typescript/ts-reset",
                                           "zod", "immer", "immer-8", "@nestjs/common", "@nestjs/core",
                                           "@nestjs/platform-express", "class-validator", "class-transformer",
                                           "reflect-metadata", "rxjs"]}
    pip = pip_versions(py, ["mypy", "pydantic", "pydantic-core", "beartype", "typeguard", "fastapi", "starlette"])
    return {"npm": npm, "pip": pip, "pyright": PYRIGHT_VERSION, **environment()}


def write_markdown(jsonl: Path, md: Path) -> None:
    recs = [json.loads(line) for line in jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
    lines = ["| Row | Defense | Kind | Outcome | Predicted | Consequence / reason |", "|---|---|---|---|---|---|"]
    for r in recs:
        if r.get("kind") == "env":
            continue
        out = r["outcome"] or "INVALID"
        flag = "" if r["matches_prediction"] else " (!)"
        lines.append(f"| {r['row']} | {r['column']} | {r['kind']} | **{out}**{flag} | {r['predicted']} | "
                     f"{(r['consequence'] or r['reason']).replace('|', '/')} |")
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=str(RESULTS / "matrix.jsonl"))
    args = ap.parse_args()
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("", encoding="utf-8")
    py, node = venv_python(), which("node")
    append_jsonl(out, {"kind": "env", "versions": versions(py), "started": time.strftime("%Y-%m-%dT%H:%M:%S%z")})
    if not (TS / "dist" / "r1" / "baseline.js").exists():
        raise SystemExit("cases/ts/dist missing: run the TS build first")
    print("Runtime cells:")
    run_runtime(py, node, out)
    print("Static cells:")
    run_static(py, out)
    write_markdown(out, out.with_suffix(".md"))
    recs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines() if x.strip()]
    cells = [r for r in recs if r.get("kind") != "env"]
    invalid = [r for r in cells if not r["valid"]]
    mism = [r for r in cells if r["valid"] and not r["matches_prediction"]]
    print(f"\n{len(cells)} cells, {len(invalid)} INVALID, {len(mism)} differ from prediction")
    for r in mism:
        print(f"  differs: {r['row']} / {r['column']}: predicted {r['predicted']}, got {r['outcome']} ({r['consequence']})")
    return 1 if invalid else 0


if __name__ == "__main__":
    sys.exit(main())
