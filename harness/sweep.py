"""Workload B: version sweep. Every job installs one version into a fresh directory,
runs the relevant cells with the same controls as the core matrix, and appends one
JSON record to results/sweep.jsonl. Resumable: finished job ids are skipped.

Usage: python harness/sweep.py [--families a,b] [--limit N] [--workers 2] [--deadline EPOCH]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import sys
import threading
import time
import traceback
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import classify  # noqa: E402
import static_tools  # noqa: E402
from common import (IS_WIN, PY_CASES, RESULTS, ROOT, TS, append_jsonl, boundary_lines, rmtree,  # noqa: E402
                    last_json_line, npm_version, run, which)
from matrix import INPUTS  # noqa: E402

WORK = ROOT / "work" / "sweep"
OUT = RESULTS / "sweep.jsonl"
STABLE = re.compile(r"^\d+\.\d+(\.\d+)?$")
LOCK = threading.Lock()
PY_FALLBACKS = ["3.12", "3.8"]


def vkey(v: str) -> tuple:
    return tuple(int(x) for x in v.split("."))


def npm_versions(pkg: str) -> list[str]:
    r = run([which("npm"), "view", pkg, "versions", "--json"], cwd=ROOT, timeout=120)
    vs = json.loads(r.stdout)
    return sorted({v for v in vs if STABLE.match(v)}, key=vkey)


def pypi_versions(pkg: str) -> list[str]:
    with urllib.request.urlopen(f"https://pypi.org/pypi/{pkg}/json", timeout=60) as f:
        data = json.load(f)
    out = []
    for v, files in data["releases"].items():
        if STABLE.match(v) and files and not all(x.get("yanked") for x in files):
            out.append(v)
    return sorted(out, key=vkey)


def latest_per_minor(vs: list[str]) -> list[str]:
    best: dict[tuple, str] = {}
    for v in vs:
        k = vkey(v)[:2]
        if k not in best or vkey(v) > vkey(best[k]):
            best[k] = v
    return sorted(best.values(), key=vkey)


def between(vs, lo, hi=None):
    return [v for v in vs if vkey(v) >= vkey(lo) and (hi is None or vkey(v) < vkey(hi))]


# ------------------------------------------------------------------ install helpers

def retry(fn, tries=3):
    last = None
    for i in range(tries):
        last = fn()
        if last.rc == 0:
            return last
        text = (last.stdout + last.stderr).lower()
        if not any(s in text for s in ("etimedout", "econnreset", "network", "timed out", "503", "502", "429",
                                       "connection", "tls", "fetch failed", "getaddrinfo")):
            return last
        time.sleep(5 * (i + 1))
    return last


def npm_install(d: Path, deps: dict[str, str]) -> tuple[bool, str]:
    d.mkdir(parents=True, exist_ok=True)
    (d / "package.json").write_text(json.dumps({"name": "job", "private": True, "dependencies": deps}), encoding="utf-8")
    r = retry(lambda: run([which("bun"), "install", "--no-summary"], cwd=d, timeout=600))
    return r.rc == 0, (r.stdout + r.stderr).strip()[-400:]


def py_env(d: Path, reqs: list[str], probe: str = "") -> tuple[str | None, str, str]:
    """Create a venv with the requirements, trying newer then older interpreters."""
    log = ""
    d.mkdir(parents=True, exist_ok=True)
    for pyv in PY_FALLBACKS:
        venv = d / f".venv{pyv}"
        r = retry(lambda: run([which("uv"), "venv", "--python", pyv, str(venv)], cwd=d, timeout=600))
        if r.rc != 0:
            log += f"[{pyv} venv] {(r.stdout + r.stderr).strip()[-200:]}\n"
            continue
        py = str(venv / ("Scripts/python.exe" if IS_WIN else "bin/python"))
        r = retry(lambda: run([which("uv"), "pip", "install", "--python", py, *reqs], cwd=d, timeout=900))
        if r.rc == 0:
            if not probe:
                return py, pyv, log
            chk = run([py, "-c", probe], cwd=d, timeout=120)
            if chk.rc == 0:
                return py, pyv, log
            log += f"[{pyv} import] {(chk.stdout + chk.stderr).strip()[-300:]}\n"
            continue
        log += f"[{pyv} install] {(r.stdout + r.stderr).strip()[-300:]}\n"
    return None, "", log


def observe(argv, cwd, inputs) -> tuple[dict, dict]:
    obs, meta = {}, {}
    for name, body in inputs.items():
        r = run([*argv, json.dumps(body)], cwd=cwd, timeout=90)
        obs[name] = last_json_line(r.stdout)
        meta[name] = {"rc": r.rc, "timed_out": r.timed_out, "stderr_tail": r.stderr.strip()[-300:]}
    return obs, meta


def copy_dist(d: Path, parts: list[str]) -> None:
    for p in ["lib", *parts]:
        shutil.copytree(TS / "dist" / p, d / "dist" / p, dirs_exist_ok=True)


# ------------------------------------------------------------------ families
# Each job returns a dict of cell results: {cell_name: verdict + extras}

def job_immer(v: str, d: Path) -> dict:
    ok, log = npm_install(d, {"immer": v})
    if not ok:
        return {"_incompatible": log}
    shutil.copy(TS / "immer" / "r2_immer.mjs", d / "r2_immer.mjs")
    obs, meta = observe([which("node"), str(d / "r2_immer.mjs"), "immer"], d, INPUTS["proto"])
    v_arr = classify.proto_row(obs, require_blocked_control=False)
    blocked = obs.get("blocked") or {}
    string_res = ("NA" if blocked.get("na") else "P" if blocked.get("polluted") else "R")
    return {"array_path": {**v_arr, "observed": obs, "process": meta},
            "string_path": {"outcome": string_res, "valid": v_arr["valid"], "consequence":
                            (blocked.get("error") or {}).get("message", "")[:120] or ("polluted" if blocked.get("polluted") else ""),
                            "patches_enabled": (obs.get("ok") or {}).get("patches_enabled")}}


def nest_deps(v: str) -> dict[str, str]:
    major = vkey(v)[0]
    deps = {"@nestjs/common": v, "@nestjs/core": v, "class-validator": "0.14.1", "class-transformer": "0.5.1",
            "rxjs": "6.6.7" if major < 8 else "7.8.2", "reflect-metadata": "0.1.14" if major < 11 else "0.2.2"}
    if major >= 6:
        deps["@nestjs/platform-express"] = v
    return deps


def job_nest(v: str, d: Path, configs=("none", "vp-default", "vp-transform", "dto")) -> dict:
    ok, log = npm_install(d, nest_deps(v))
    if not ok:
        return {"_incompatible": log}
    copy_dist(d, ["r3"])
    out = {}
    for cfg in configs:
        inputs = INPUTS["http_query" if cfg.startswith("query-") else "http"]
        obs, meta = observe([which("node"), str(d / "dist" / "r3" / "app.js"), cfg], d, inputs)
        out[cfg] = {**classify.http_row(obs), "observed": obs, "process": meta}
    out["_resolved"] = {p: npm_version(d / "node_modules", p) for p in nest_deps(v)}
    return out


def job_class_validator(v: str, d: Path) -> dict:
    deps = {**nest_deps("12.6.0"), "class-validator": v}
    ok, log = npm_install(d, deps)
    if not ok:
        return {"_incompatible": log}
    copy_dist(d, ["r3"])
    obs, meta = observe([which("node"), str(d / "dist" / "r3" / "app.js"), "dto"], d, INPUTS["http"])
    return {"dto": {**classify.http_row(obs), "observed": obs, "process": meta}}


def job_zod(v: str, d: Path) -> dict:
    ok, log = npm_install(d, {"zod": v})
    if not ok:
        return {"_incompatible": log}
    copy_dist(d, ["r1", "r2", "r5"])
    node = which("node")
    o1, _ = observe([node, str(d / "dist" / "r1" / "zod.js")], d, INPUTS["value"])
    o2, _ = observe([node, str(d / "dist" / "r2" / "zod.js")], d, INPUTS["proto"])
    o5, _ = observe([node, str(d / "dist" / "r5" / "zod.js")], d, INPUTS["path"])
    return {"R1": {**classify.value_row(o1, True), "observed": o1},
            "R2": {**classify.proto_row(o2), "observed": o2},
            "R5": {**classify.path_row(o5, True), "observed": o5}}


TS_FLAGS_ERA = ["--noEmit", "--pretty", "false", "--strict", "--target", "es2017", "--module", "commonjs",
                "--skipLibCheck"]


def tsc_js_path(d: Path) -> Path:
    pj = json.loads((d / "node_modules" / "typescript" / "package.json").read_text(encoding="utf-8"))
    b = pj.get("bin", {})
    rel = b.get("tsc") if isinstance(b, dict) else None
    return d / "node_modules" / "typescript" / (rel or "bin/tsc")


def static_job(tool, files: dict[str, Path], expected: set[str], case_key="case") -> dict:
    res, fail, outside = {}, None, []
    for name, f in files.items():
        diags, fl = tool(f)
        res[name] = [x for x in diags if x["file"] == f.name]
        outside += [x for x in diags if x["file"] != f.name]
        fail = fail or fl
    case = files[case_key]
    hit = any(x["code"] in expected and x["line"] in boundary_lines(case) for x in res[case_key])
    lib_only = bool(outside) and not hit
    v = classify.static_cell(res[case_key], res["posctl"], res["negctl"], boundary_lines(case),
                             boundary_lines(files["posctl"]), expected, None if lib_only else fail, lib_only)
    return {**v, "diagnostics": res, "outside": outside[:5], "tool_failure": fail}


def job_typescript(v: str, d: Path) -> dict:
    ok, log = npm_install(d, {"typescript": v, "@total-typescript/ts-reset": "0.6.1"})
    if not ok:
        return {"_incompatible": log}
    for f in ["r1_case.ts", "r1_reset.ts", "r1_posctl.ts", "clean.ts"]:
        shutil.copy(TS / "static" / f, d / f)
    js = tsc_js_path(d)
    tool = lambda f: static_tools.tsc(d, f, TS_FLAGS_ERA, js)  # noqa: E731
    exp = {"TS2345", "TS18046", "TS2571"}
    out = {"tsc_strict": static_job(tool, {"case": d / "r1_case.ts", "posctl": d / "r1_posctl.ts", "negctl": d / "clean.ts"}, exp)}
    reset = static_job(tool, {"case": d / "r1_reset.ts", "posctl": d / "r1_posctl.ts", "negctl": d / "clean.ts"}, exp)
    if not reset["valid"] and any(x["code"] == "TS2307" for x in reset["diagnostics"].get("case", [])):
        reset = {**reset, **classify.verdict("NA", "ts-reset not resolvable on this TypeScript", True)}
    out["ts_reset"] = reset
    return out


ESLINT_ERA = {4: ("7.32.0", "4.4.4", False), 5: ("8.57.1", "4.9.5", False), 6: ("8.57.1", "5.3.3", False),
              7: ("8.57.1", "5.4.5", False), 8: ("9", "5.5.4", True)}
UNSAFE_RULES = ["no-unsafe-argument", "no-unsafe-assignment", "no-unsafe-member-access"]


def job_ts_eslint(v: str, d: Path) -> dict:
    eslint_v, ts_v, flat = ESLINT_ERA[vkey(v)[0]]
    ok, log = npm_install(d, {"eslint": eslint_v, "typescript": ts_v, "@typescript-eslint/parser": v,
                              "@typescript-eslint/eslint-plugin": v})
    if not ok:
        return {"_incompatible": log}
    for f in ["r1_case.ts", "posctl_any.ts", "clean.ts"]:
        shutil.copy(TS / "static" / f, d / f)
    (d / "tsconfig.json").write_text(json.dumps({"compilerOptions": {"strict": True, "target": "es2017", "module": "commonjs",
                                                                     "skipLibCheck": True, "noEmit": True}, "include": ["*.ts"]}), encoding="utf-8")
    r = run([which("node"), "-e", "console.log(JSON.stringify(Object.keys(require('@typescript-eslint/eslint-plugin').rules)))"], cwd=d)
    try:
        present = [x for x in UNSAFE_RULES if x in json.loads(r.stdout)]
    except json.JSONDecodeError:
        return {"_incompatible": "plugin not loadable: " + (r.stdout + r.stderr)[-300:]}
    if not present:
        return {"eslint_unsafe": classify.verdict("NA", "no no-unsafe-* rule in this version", True), "_rules": []}
    rules = {f"@typescript-eslint/{x}": "error" for x in present}
    if flat:
        (d / "eslint.config.mjs").write_text(
            'import parser from "@typescript-eslint/parser";\nimport plugin from "@typescript-eslint/eslint-plugin";\n'
            'export default [{ files: ["**/*.ts"], languageOptions: { parser, parserOptions: { project: "./tsconfig.json", '
            'tsconfigRootDir: import.meta.dirname } }, plugins: { "@typescript-eslint": plugin }, rules: '
            + json.dumps(rules) + " }];\n", encoding="utf-8")
    else:
        (d / ".eslintrc.json").write_text(json.dumps({"root": True, "parser": "@typescript-eslint/parser",
                                                      "parserOptions": {"project": "./tsconfig.json"},
                                                      "plugins": ["@typescript-eslint"], "rules": rules}), encoding="utf-8")

    def tool(f: Path):
        r = run([which("node"), str(d / "node_modules" / "eslint" / "bin" / "eslint.js"), "--format", "json", f.name],
                cwd=d, timeout=300, env={"ESLINT_USE_FLAT_CONFIG": "true" if flat else "false"})
        try:
            data = json.loads(r.stdout)
        except json.JSONDecodeError:
            return [], f"eslint rc={r.rc}: {(r.stdout + r.stderr).strip()[-300:]}"
        diags = []
        for fr in data:
            for m in fr.get("messages", []):
                if m.get("fatal") or not m.get("ruleId"):
                    return [], f"eslint fatal: {m.get('message', '')[:300]}"
                diags.append({"file": Path(fr["filePath"]).name, "line": m["line"], "code": m["ruleId"]})
        return diags, None

    res = static_job(tool, {"case": d / "r1_case.ts", "posctl": d / "posctl_any.ts", "negctl": d / "clean.ts"}, set(rules))
    return {"eslint_unsafe": res, "_rules": present, "_resolved": {p: npm_version(d / "node_modules", p) for p in
                                                                    ["eslint", "typescript", "@typescript-eslint/eslint-plugin"]}}


def py_runtime(pkg: str, variant: str):
    def job(v: str, d: Path) -> dict:
        py, pyv, log = py_env(d, [f"{pkg}=={v}"], f"import {pkg}")
        if not py:
            return {"_incompatible": log}
        o4, m4 = observe([py, str(PY_CASES / "r4_listing1.py"), variant], PY_CASES, INPUTS["value"])
        o5, m5 = observe([py, str(PY_CASES / "r5_path_traversal.py"), variant], PY_CASES, INPUTS["path"])
        return {"R4": {**classify.value_row(o4, True), "observed": o4, "process": m4},
                "R5": {**classify.path_row(o5, True), "observed": o5}, "_python": pyv}
    return job


def job_fastapi(v: str, d: Path) -> dict:
    reqs = [f"fastapi=={v}", "httpx<0.28", "requests"]
    if vkey(v) < (0, 88):
        reqs.append("anyio<4")  # Starlette <= 0.20 TestClient calls anyio.start_blocking_portal, removed in anyio 4
    py, pyv, log = py_env(d, reqs, "import fastapi, starlette.testclient")
    if not py:
        return {"_incompatible": log}
    obs, meta = observe([py, str(PY_CASES / "r3_fastapi.py")], PY_CASES, INPUTS["http"])
    r = run([py, "-c", "import importlib.metadata as m;print(m.version('pydantic'),m.version('starlette'))"], cwd=d)
    return {"body_str": {**classify.http_row(obs), "observed": obs, "process": meta}, "_python": pyv,
            "_resolved": r.stdout.strip()}


def job_mypy(v: str, d: Path) -> dict:
    py, pyv, log = py_env(d, [f"mypy=={v}"], "import mypy.api")
    if not py:
        return {"_incompatible": log}
    st = PY_CASES / "static"
    for f in ["r4_case.py", "r4_posctl.py", "clean.py"]:
        shutil.copy(st / f, d / f)
    files = {"case": d / "r4_case.py", "posctl": d / "r4_posctl.py", "negctl": d / "clean.py"}
    exp = {"arg-type", "misc"}
    return {"strict": static_job(lambda f: static_tools.mypy(py, f, []), files, exp),
            "any_expr": static_job(lambda f: static_tools.mypy(py, f, ["--disallow-any-expr"]), files, exp),
            "_python": pyv}


def families() -> dict:
    return {
        "immer": (lambda: between(npm_versions("immer"), "1.0.0"), job_immer),
        "nest": (lambda: between(latest_per_minor(npm_versions("@nestjs/common")), "5.0.0"), job_nest),
        "nest-query": (lambda: between(latest_per_minor(npm_versions("@nestjs/common")), "5.0.0"),
                       lambda v, d: job_nest(v, d, ("query-none", "query-vp-transform"))),
        # bisection of the query-vp-transform change point: every patch of the 10.x line
        "nest-query-bisect": (lambda: between(npm_versions("@nestjs/common"), "10.3.0", "10.5.0"),
                              lambda v, d: job_nest(v, d, ("query-vp-transform",))),
        "typescript": (lambda: between(latest_per_minor(npm_versions("typescript")), "3.0.0"), job_typescript),
        "ts-eslint": (lambda: between(latest_per_minor(npm_versions("@typescript-eslint/eslint-plugin")), "4.0.0", "9.0.0"), job_ts_eslint),
        "zod": (lambda: between(latest_per_minor(npm_versions("zod")), "3.0.0"), job_zod),
        "class-validator": (lambda: between(latest_per_minor(npm_versions("class-validator")), "0.9.0"), job_class_validator),
        "pydantic": (lambda: between(latest_per_minor(pypi_versions("pydantic")), "1.0"), py_runtime("pydantic", "pydantic")),
        "beartype": (lambda: between(latest_per_minor(pypi_versions("beartype")), "0.1.0"), py_runtime("beartype", "beartype")),
        "typeguard": (lambda: between(latest_per_minor(pypi_versions("typeguard")), "2.0.0"), py_runtime("typeguard", "typeguard")),
        "fastapi": (lambda: between(latest_per_minor(pypi_versions("fastapi")), "0.1.0"), job_fastapi),
        "mypy": (lambda: between(latest_per_minor(pypi_versions("mypy")), "0.800"), job_mypy),
    }


def done_ids() -> set[str]:
    if not OUT.exists():
        return set()
    ids = set()
    for line in OUT.read_text(encoding="utf-8").splitlines():
        try:
            ids.add(json.loads(line)["job"])
        except (json.JSONDecodeError, KeyError):
            pass
    return ids


def heartbeat(state: dict) -> None:
    (RESULTS / "heartbeat_sweep.json").write_text(json.dumps({**state, "at": time.strftime("%Y-%m-%dT%H:%M:%S")}), encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--families", default="")
    ap.add_argument("--limit", type=int, default=0, help="max versions per family (smoke runs)")
    ap.add_argument("--only", default="", help="comma list of versions (with one family)")
    ap.add_argument("--workers", type=int, default=2)
    ap.add_argument("--deadline", type=float, default=0)
    a = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    fams = families()
    chosen = [f for f in (a.families.split(",") if a.families else fams)]
    vfile = RESULTS / "sweep_versions.json"
    vlists = json.loads(vfile.read_text(encoding="utf-8")) if vfile.exists() else {}
    jobs = []
    for fam in chosen:
        if fam not in vlists:
            try:
                vlists[fam] = fams[fam][0]()
            except Exception as e:  # noqa: BLE001
                print(f"version list for {fam} failed: {e}")
                continue
        vs = vlists[fam]
        if a.only:
            vs = [v for v in vs if v in a.only.split(",")]
        if a.limit:
            idx = sorted({0, len(vs) - 1, *range(0, len(vs), max(1, len(vs) // max(1, a.limit - 1)))})[: a.limit]
            vs = [vs[i] for i in idx]
        jobs += [(fam, v) for v in vs]
    vfile.write_text(json.dumps(vlists, indent=1), encoding="utf-8")
    done = done_ids()
    todo = [(f, v) for f, v in jobs if f"{f}@{v}" not in done]
    print(f"{len(jobs)} jobs, {len(todo)} to run")
    state = {"total": len(jobs), "done_before": len(jobs) - len(todo), "finished": 0, "current": []}

    def work(fv):
        fam, v = fv
        if a.deadline and time.time() > a.deadline:
            return
        jid = f"{fam}@{v}"
        d = WORK / re.sub(r"[^A-Za-z0-9._-]", "_", jid)
        rmtree(d)
        with LOCK:
            state["current"].append(jid)
            heartbeat(state)
        t0 = time.monotonic()
        try:
            cells = fams[fam][1](v, d)
            status = "incompatible" if "_incompatible" in cells else "ok"
        except Exception:  # noqa: BLE001
            cells, status = {"_error": traceback.format_exc()[-1500:]}, "harness_error"
        rec = {"workload": "B", "job": jid, "family": fam, "version": v, "status": status,
               "duration_s": round(time.monotonic() - t0, 1), "cells": cells}
        with LOCK:
            append_jsonl(OUT, rec)
            state["finished"] += 1
            state["current"].remove(jid)
            heartbeat(state)
            summ = " ".join(f"{k}={c.get('outcome') or 'INV'}" for k, c in cells.items()
                            if isinstance(c, dict) and not k.startswith("_"))
            print(f"[{state['finished']}/{len(todo)}] {jid} {status} {summ} ({rec['duration_s']}s)", flush=True)
        rmtree(d)

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(work, todo))
    state["current"] = ["finished"]
    heartbeat(state)
    return 0


if __name__ == "__main__":
    sys.exit(main())
