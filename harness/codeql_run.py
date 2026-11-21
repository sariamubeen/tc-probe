"""Workload C: re-measure the artifact's TypeScript metrics with three queries per repo:
  paper  the artifact's type_annotations_js.ql, unchanged
  ext    + in-function schema-validator calls (tcprobe_ext.ql)
  entry  + entry-point validation: Nest DTOs with class-validator rules, values passed on
         after a validator call (tcprobe_entry.ql)

Every repo is checked out at its last commit before the artifact's TS analysis date, so
the paper query doubles as a replication check against the artifact's per-repo CSV row.

Repo order (deterministic, shared by every host):
  batch 1 = seed 20261121 sample of 300 (the first run), then batch 2 = all other eligible
  repos shuffled with seed 20261122. One host works from the front (--end front), another
  from the back (--end back); together they cover a prefix and a suffix of one random
  permutation, which is itself a uniform random sample. Hosts never coordinate.

Stopping rule: at the deadline no new repo is claimed; repos in flight finish (bounded by
the per-step timeouts), so the analysed set is contiguous in list order.

Usage:
  python harness/codeql_run.py --artifact DIR --host NAME [--end front|back] [--workers 3]
         [--threads 4] [--ram 4000] [--deadline EPOCH] [--limit N] [--repos-file F]
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import shutil
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from common import IS_WIN, RESULTS, ROOT, append_jsonl, rmtree, run, which  # noqa: E402

SCHEMA_VERSION = 2
SEED_BATCH1, SEED_BATCH2, BATCH1_N = 20261121, 20261122, 300
CUTOFF = "2024-06-03T00:00:00"
QDIR = ROOT / "codeql" / "artifact-queries"
QUERIES = {"paper": QDIR / "type_annotations_js.ql", "ext": QDIR / "tcprobe_ext.ql", "entry": QDIR / "tcprobe_entry.ql"}
LIBS = [QDIR / "TA_model.qll", QDIR / "TcprobeValidators.qll"]
WORK = ROOT / "work" / "codeql" / "typeconfusion_study"  # the artifact query only counts paths under /typeconfusion_study/
TMP = ROOT / "work" / "tmp"
# credential.helper= stops Git Credential Manager from popping up login dialogs for deleted/private repos
GIT_CFG = ["-c", "core.longpaths=true", "-c", "core.autocrlf=false", "-c", "credential.helper="]
REPLICATION_KEYS = ["file_total", "fun_total", "par_total", "par_ann", "tc_ann", "tc_unann", "par_prim_total",
                    "rfs_total", "trans_total"]


def sha256(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


def eligible(artifact: Path) -> tuple[list[str], dict[str, dict]]:
    rows = {r["name"]: r for r in csv.DictReader(open(artifact / "results" / "typescript_03_06_24.csv", encoding="utf-8"))}
    items = json.load(open(artifact / "data" / "ts_packages.json", encoding="utf-8"))["items"]
    items = sorted(items, key=lambda x: x["stargazers"], reverse=True)
    return [x["name"] for x in items[:10000] if x["size"] < 3e6 and x["name"] in rows], rows  # git_utils.py filter


def order(artifact: Path) -> tuple[list[str], dict[str, dict], int]:
    names, rows = eligible(artifact)
    b1 = random.Random(SEED_BATCH1).sample(names, min(BATCH1_N, len(names)))  # identical to the first run
    rest = sorted(set(names) - set(b1))
    random.Random(SEED_BATCH2).shuffle(rest)
    return b1 + rest, rows, len(b1)


def decode(bqrs: Path) -> dict | None:
    r = run([which("codeql"), "bqrs", "decode", str(bqrs), "--format=csv"], cwd=ROOT, timeout=120)
    if r.rc != 0:
        return None
    lines = list(csv.DictReader(r.stdout.splitlines()))
    return {k: int(v) for k, v in lines[0].items()} if lines else None


def replication(ours: dict, theirs: dict) -> dict:
    return {k: {"ours": ours.get(k), "artifact": int(theirs[k]) if k in theirs else None} for k in REPLICATION_KEYS}


def free_gb(path: Path) -> float:
    return shutil.disk_usage(path).free / 1e9


def disk_ok(min_gb: float) -> tuple[bool, str]:
    checks = [(ROOT, min_gb)]
    if IS_WIN:  # pagefile and anything that ignores TMP live on the system drive
        checks.append((Path(os.environ.get("SystemDrive", "C:") + "\\"), 3.0))
    for p, need in checks:
        f = free_gb(p)
        if f < need:
            return False, f"{p}: {f:.1f} GB free < {need} GB"
    return True, ""


NET_ERRORS = ("empty reply", "could not resolve", "connection", "timed out", "early eof", "rpc failed", "502", "503",
              "504", "429", "tls", "ssl", "unexpected disconnect", "remote end hung up", "could not fetch")


def git_retry(argv: list[str], cwd: Path, timeout: float, env: dict, tries: int = 3):
    """Retry transient network failures; a real failure ("Repository not found") returns at once."""
    r = None
    for i in range(tries):
        r = run(argv, cwd=cwd, timeout=timeout, env=env)
        if r.rc == 0 or not any(x in (r.stderr or "").lower() for x in NET_ERRORS):
            return r
        time.sleep(10 * (i + 1))
    return r


def hide_dot_dirs(root: Path) -> int:
    """Windows only. The Linux JS extractor skips hidden directories, and on Linux every
    dot-directory is hidden (it still extracts .github). Windows decides by the hidden
    attribute, so without this it extracts e.g. .yarn/releases/*.cjs and .circleci/*.yml and
    the counts differ between hosts. Marking dot-directories hidden makes both hosts equal."""
    import ctypes
    k32 = ctypes.windll.kernel32
    n = 0
    for dirpath, dirnames, _ in os.walk(root):
        keep = []
        for dn in dirnames:
            if dn.startswith(".") and dn not in (".git", ".github"):
                p = os.path.join(dirpath, dn)
                attrs = k32.GetFileAttributesW(p)
                if attrs != 0xFFFFFFFF:
                    k32.SetFileAttributesW(p, attrs | 0x2)
                    n += 1
            elif dn != ".git":
                keep.append(dn)
        dirnames[:] = keep
    return n


def analyse(repo: str, row: dict, threads: int, ram: int, wid: int) -> dict:
    d = WORK / repo.replace("/", "__")
    src, db = d / "src", d / "db"
    tmp = TMP / f"w{wid}"
    if not rmtree(d):
        return {"status": "harness_error", "t": {}, "error": f"could not clear leftover work dir {d}"}
    d.mkdir(parents=True)
    tmp.mkdir(parents=True, exist_ok=True)
    env = {"GIT_TERMINAL_PROMPT": "0", "GCM_INTERACTIVE": "never", "TMP": str(tmp), "TEMP": str(tmp), "TMPDIR": str(tmp)}
    rec: dict = {"status": None, "t": {}}
    try:
        t = time.monotonic()
        r = git_retry([which("git"), *GIT_CFG, "clone", "-q", *GIT_CFG, "--filter=blob:none", "--no-checkout", "--single-branch",
                       f"https://github.com/{repo}.git", str(src)], cwd=d, timeout=600, env=env)
        if r.rc != 0:
            return {**rec, "status": "clone_failed", "error": (r.stderr or "timeout")[-300:]}
        sha = run([which("git"), *GIT_CFG, "rev-list", "-1", f"--before={CUTOFF}", "HEAD"], cwd=src, timeout=120, env=env).stdout.strip()
        if not sha:
            return {**rec, "status": "no_commit_before_cutoff"}
        r = git_retry([which("git"), *GIT_CFG, "checkout", "-q", sha], cwd=src, timeout=900, env=env)
        if r.rc != 0:
            return {**rec, "status": "checkout_failed", "sha": sha, "error": (r.stderr or "timeout")[-300:]}
        rec["sha"] = sha
        if IS_WIN:
            rec["hidden_dot_dirs"] = hide_dot_dirs(src)
        rec["commit_date"] = run([which("git"), "show", "-s", "--format=%cI", sha], cwd=src, env=env).stdout.strip()
        rec["t"]["clone"] = round(time.monotonic() - t, 1)
        t = time.monotonic()
        r = run([which("codeql"), "database", "create", str(db), "-s", str(src), "-l", "javascript",
                 f"--threads={threads}", f"--ram={ram}", "--overwrite"], cwd=d, timeout=600, env=env)
        rec["t"]["db"] = round(time.monotonic() - t, 1)
        if r.timed_out or r.rc != 0:
            return {**rec, "status": "db_timeout" if r.timed_out else "db_failed", "error": (r.stdout + r.stderr)[-300:]}
        for name, q in QUERIES.items():
            t = time.monotonic()
            bq = d / f"{name}.bqrs"
            r = run([which("codeql"), "query", "run", str(q), "-d", str(db), "-o", str(bq),
                     f"--threads={threads}", f"--ram={ram}"], cwd=d, timeout=900, env=env)
            rec["t"][name] = round(time.monotonic() - t, 1)
            if r.timed_out or r.rc != 0:
                return {**rec, "status": f"query_{name}_" + ("timeout" if r.timed_out else "failed"),
                        "error": (r.stdout + r.stderr)[-300:]}
            rec[name] = decode(bq)
        rec["status"] = "ok"
        rec["artifact_row"] = row
        rec["replication"] = replication(rec["paper"] or {}, row)
        return rec
    finally:
        rmtree(d)


def precompile(threads: int) -> None:
    """Compile every query once before workers start, so parallel runs never race on the cache."""
    for q in QUERIES.values():
        r = run([which("codeql"), "query", "compile", f"--threads={threads}", str(q)], cwd=ROOT, timeout=1800)
        if r.rc != 0:
            raise SystemExit(f"query compile failed for {q.name}: {(r.stdout + r.stderr)[-800:]}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--artifact", required=True)
    ap.add_argument("--host", required=True)
    ap.add_argument("--end", choices=["front", "back"], default="front")
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--threads", type=int, default=2)
    ap.add_argument("--ram", type=int, default=2500)
    ap.add_argument("--deadline", type=float, default=0)
    ap.add_argument("--limit", type=int, default=0, help="stop after claiming N repos (pilot)")
    ap.add_argument("--repos-file", default="", help="analyse exactly these repos (retries), one per line")
    ap.add_argument("--min-free-gb", type=float, default=10)
    a = ap.parse_args()
    RESULTS.mkdir(exist_ok=True)
    out = RESULTS / f"codeql_v2_{a.host}.jsonl"
    hb = RESULTS / f"heartbeat_codeql_{a.host}.json"
    att_f = RESULTS / f"codeql_attempts_{a.host}.json"

    full, rows, n1 = order(Path(a.artifact))
    (RESULTS / "codeql_order.json").write_text(json.dumps({"seed_batch1": SEED_BATCH1, "seed_batch2": SEED_BATCH2,
                                                            "batch1_size": n1, "cutoff": CUTOFF, "repos": full}), encoding="utf-8")
    index = {r: i for i, r in enumerate(full)}
    if a.repos_file:
        todo = [x.strip() for x in Path(a.repos_file).read_text(encoding="utf-8").splitlines() if x.strip() in index]
    else:
        todo = full if a.end == "front" else list(reversed(full))
    done = set()
    if out.exists():
        done = {json.loads(x)["repo"] for x in out.read_text(encoding="utf-8").splitlines() if x.strip()}
    todo = [r for r in todo if r not in done]

    prov = {"schema_version": SCHEMA_VERSION, "host": a.host, "end": a.end,
            "codeql": run([which("codeql"), "version", "--format=terse"], cwd=ROOT).stdout.strip(),
            "queries": {k: sha256(v) for k, v in QUERIES.items()}, "libs": {p.name: sha256(p) for p in LIBS},
            "runner": sha256(Path(__file__)), "threads": a.threads, "ram": a.ram, "workers": a.workers}
    print(f"[{a.host}] {len(full)} repos in order, {len(done)} done, {len(todo)} to go; precompiling", flush=True)
    precompile(a.threads)

    lock = threading.Lock()
    state = {"claimed": 0, "finished": 0, "in_flight": [], "stopped": "", "t0": time.time()}
    attempts = json.loads(att_f.read_text()) if att_f.exists() else {}
    queue = iter(todo)

    def heartbeat():
        el = time.time() - state["t0"]
        hb.write_text(json.dumps({"host": a.host, "finished": state["finished"], "in_flight": state["in_flight"],
                                  "remaining": len(todo) - state["claimed"], "stopped": state["stopped"],
                                  "rate_per_h": round(state["finished"] / el * 3600, 1) if el > 60 else None,
                                  "at": time.strftime("%Y-%m-%dT%H:%M:%S")}), encoding="utf-8")

    def claim() -> str | None:
        with lock:
            if a.deadline and time.time() > a.deadline:
                state["stopped"] = state["stopped"] or "deadline"
                return None
            if a.limit and state["claimed"] >= a.limit:
                state["stopped"] = state["stopped"] or "limit"
                return None
            ok, why = disk_ok(a.min_free_gb)
            if not ok:
                state["stopped"] = f"disk guard: {why}"
                return None
            repo = next(queue, None)
            if repo is None:
                state["stopped"] = state["stopped"] or "list exhausted"
                return None
            state["claimed"] += 1
            state["in_flight"].append(repo)
            attempts[repo] = attempts.get(repo, 0) + 1
            att_f.write_text(json.dumps(attempts), encoding="utf-8")
            heartbeat()
            return repo

    def worker(wid: int):
        while (repo := claim()) is not None:
            t0 = time.monotonic()
            started = time.strftime("%Y-%m-%dT%H:%M:%S")
            if attempts[repo] > 2:  # took the runner down twice before: record, never loop
                body = {"status": "killed_oom", "t": {}, "error": "runner died twice while analysing this repo"}
            else:
                try:
                    body = analyse(repo, rows[repo], a.threads, a.ram, wid)
                except Exception as e:  # noqa: BLE001 - one repo never stops the run
                    body = {"status": "harness_error", "t": {}, "error": repr(e)[-300:]}
            body["t"]["total"] = round(time.monotonic() - t0, 1)
            rec = {"workload": "C", "repo": repo, "order_index": index[repo], "batch": 1 if index[repo] < n1 else 2,
                   **prov, "started": started, "finished": time.strftime("%Y-%m-%dT%H:%M:%S"), **body}
            with lock:
                append_jsonl(out, rec)
                state["finished"] += 1
                state["in_flight"].remove(repo)
                heartbeat()
                e = rec.get("entry") or {}
                print(f"[{a.host} {state['finished']}] #{index[repo]} {repo} {rec['status']} {rec['t']} "
                      f"ann={e.get('par_ann')} paper={(rec.get('paper') or {}).get('tc_ann')} "
                      f"ext={(rec.get('ext') or {}).get('tc_ann_ext')} all={e.get('tc_ann_all')} "
                      f"nest_prim={e.get('nest_prim_params')}", flush=True)

    with ThreadPoolExecutor(max_workers=a.workers) as ex:
        list(ex.map(worker, range(a.workers)))
    heartbeat()
    print(f"[{a.host}] stopped: {state['stopped']}; finished {state['finished']}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
