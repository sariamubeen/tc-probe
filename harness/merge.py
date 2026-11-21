"""Merge workload-C results from several hosts and runs into results/codeql_merged.jsonl.

  - host equivalence: every repo analysed ok by two runs at the same commit must give
    identical `paper` and `ext` values; differences are listed (file_total separately)
  - choice per repo: the newest-schema ok record (has all three queries), else any ok
    record, else the latest failure
  - contiguity: a front host must cover order indexes 0..k without gaps, a back host
    N-m..N-1; gaps mean repos were lost (crash) and are listed
  - retries: repos a Windows host could not check out go to results/retry_on_linux.txt; a run
    over that list uses a host name ending in -retry, which is Linux and has no order range

Usage: python harness/merge.py [--results DIR] [--linux-hosts server,server-night]
"""
from __future__ import annotations

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import RESULTS  # noqa: E402

COMPARE = ("paper", "ext")
# The Windows JS extractor extracted some files in dot-directories that the Linux one skips
# (codeql_run.hide_dot_dirs fixes this for later runs). Only file_total can move from YAML files,
# so it is reported separately and every other column must be identical.
SOFT = {"file_total"}
LINUX_HOSTS = ("server", "server-night")
RETRY_SUFFIX = "-retry"  # retry runs: Linux, scattered indexes, never contiguous


def is_retry(host: str | None) -> bool:
    return bool(host) and host.endswith(RETRY_SUFFIX)
OUTPUTS = ("codeql_merged.jsonl",)


def load_runs(d: Path) -> dict[str, list[dict]]:
    """{file name: records} for every codeql*.jsonl in d; v1 records get host server-night."""
    order_f = d / "codeql_order.json"
    index = {r: i for i, r in enumerate(json.loads(order_f.read_text(encoding="utf-8"))["repos"])} if order_f.exists() else {}
    runs = {}
    for f in sorted(d.glob("codeql*.jsonl")):
        if f.name in OUTPUTS:
            continue
        recs = []
        for line in f.read_text(encoding="utf-8").splitlines():
            try:
                r = json.loads(line)
            except json.JSONDecodeError:
                continue
            if "repo" not in r or "status" not in r:
                continue
            r.setdefault("schema_version", 1)
            r.setdefault("host", "server-night" if r["schema_version"] == 1 else "unknown")
            if "order_index" not in r and r["repo"] in index:
                r["order_index"] = index[r["repo"]]
            r["_source"] = f.name
            recs.append(r)
        if recs:
            runs[f.name] = recs
    return runs


def rank(r: dict) -> tuple:
    return (r["status"] == "ok", r.get("schema_version", 1), bool(r.get("entry")), is_retry(r.get("host")), r.get("finished", ""))


def equivalence(by_repo: dict[str, list[dict]]) -> dict:
    pairs, same, diffs, soft_diffs = 0, 0, [], []
    for repo, recs in by_repo.items():
        oks = [r for r in recs if r["status"] == "ok" and all(r.get(k) for k in COMPARE)]
        for i in range(len(oks)):
            for j in range(i + 1, len(oks)):
                a, b = oks[i], oks[j]
                if a.get("sha") and b.get("sha") and a["sha"] != b["sha"]:
                    continue  # different commit: not comparable
                if a["host"] == b["host"] and a.get("finished") == b.get("finished"):
                    continue  # the same record in two copies of one file
                pairs += 1
                bad = {k: {m: (a[k].get(m), b[k].get(m)) for m in a[k] if a[k].get(m) != b[k].get(m)} for k in COMPARE}
                soft = {m: v for k in bad for m, v in bad[k].items() if m in SOFT}
                hard = {k: {m: v for m, v in d.items() if m not in SOFT} for k, d in bad.items()}
                hard = {k: v for k, v in hard.items() if v}
                if hard:
                    diffs.append({"repo": repo, "hosts": [a["host"], b["host"]], "diff": hard})
                else:
                    same += 1
                if soft:
                    soft_diffs.append({"repo": repo, "hosts": [a["host"], b["host"]], "diff": soft})
    return {"pairs": pairs, "identical": same, "differing": diffs, "file_total_only": soft_diffs}


def in_flight(d: Path, host: str, index: dict[str, int]) -> set[int]:
    """Order indexes a running host is analysing now (from its heartbeat): not gaps yet."""
    try:
        hb = json.loads((d / f"heartbeat_codeql_{host}.json").read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return set()
    return {index[r] for r in hb.get("in_flight") or [] if r in index} if not hb.get("stopped") else set()


def contiguity(runs: dict[str, list[dict]], n_total: int | None, flying: dict[str, set[int]] | None = None) -> dict:
    out = {}
    for name, recs in runs.items():
        idx = sorted({r["order_index"] for r in recs if "order_index" in r})
        if not idx:
            continue
        if is_retry(recs[0]["host"]):
            out[name] = {"end": "retry", "covered": len(idx), "range": [idx[0], idx[-1]], "gaps": [], "n_gaps": 0}
            continue
        end = recs[0].get("end", "front")
        if recs[0].get("schema_version", 1) == 1:
            out[name] = {"end": "sample", "covered": len(idx), "range": [idx[0], idx[-1]], "gaps": [], "n_gaps": 0}
            continue
        if end == "front":
            expected = set(range(0, idx[-1] + 1))
        else:
            expected = set(range(idx[0], (n_total or idx[-1] + 1)))
        fly = (flying or {}).get(recs[0]["host"], set())
        missing = sorted(expected - set(idx) - fly)
        out[name] = {"end": end, "covered": len(idx), "range": [idx[0], idx[-1]], "gaps": missing[:50], "n_gaps": len(missing),
                     "in_flight": len(fly & expected)}
    return out


def merge(d: Path, linux_hosts: tuple[str, ...] = LINUX_HOSTS) -> dict:
    """Everything the report and the dashboard need about C, computed once."""
    runs = load_runs(d)
    by_repo: dict[str, list[dict]] = defaultdict(list)
    for recs in runs.values():
        for r in recs:
            by_repo[r["repo"]].append(r)
    order_f = d / "codeql_order.json"
    order = json.loads(order_f.read_text(encoding="utf-8"))["repos"] if order_f.exists() else []
    n_total = len(order) or None
    index = {r: i for i, r in enumerate(order)}
    flying = {h: in_flight(d, h, index) for h in {recs[0]["host"] for recs in runs.values()}}
    merged = []
    for repo, recs in by_repo.items():
        best = max(recs, key=rank)
        merged.append({k: v for k, v in best.items() if k != "_source"} | {"source": best["_source"]})
    merged.sort(key=lambda r: r.get("order_index", 10**9))
    retry = sorted({r["repo"] for r in merged if r["status"] == "checkout_failed"
                    and r.get("host") not in linux_hosts and not is_retry(r.get("host"))})
    report = {"runs": {k: len(v) for k, v in runs.items()}, "repos": len(merged), "n_order": n_total,
              "ok": sum(r["status"] == "ok" for r in merged),
              "with_entry_query": sum(bool(r.get("entry")) for r in merged if r["status"] == "ok"),
              "equivalence": equivalence(by_repo), "contiguity": contiguity(runs, n_total, flying), "retry_on_linux": len(retry)}
    return {"runs": runs, "merged": merged, "retry": retry, "report": report}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--results", default=str(RESULTS))
    ap.add_argument("--linux-hosts", default=",".join(LINUX_HOSTS),
                    help="hosts whose checkout failures are final (no retry list entry)")
    a = ap.parse_args(argv)
    d = Path(a.results)
    m = merge(d, tuple(x for x in a.linux_hosts.split(",") if x))
    if not m["runs"]:
        print(f"no codeql*.jsonl files in {d}")
        return 1
    (d / "codeql_merged.jsonl").write_text("".join(json.dumps(r) + "\n" for r in m["merged"]), encoding="utf-8")
    (d / "retry_on_linux.txt").write_text("".join(x + "\n" for x in m["retry"]), encoding="utf-8")
    rep = m["report"]
    (d / "codeql_merge_report.json").write_text(json.dumps(rep, indent=1), encoding="utf-8")
    eq = rep["equivalence"]
    print(f"merged {rep['repos']} repos ({rep['ok']} ok, {rep['with_entry_query']} with entry query); "
          f"host equivalence {eq['identical']}/{eq['pairs']} identical on all function/parameter/check columns "
          f"({len(eq['file_total_only'])} differ in file_total only); retry_on_linux {len(m['retry'])}")
    for x in eq["differing"][:10]:
        print("  DIFF", x["repo"], x["hosts"], json.dumps(x["diff"])[:300])
    for k, v in rep["contiguity"].items():
        print(f"  {k}: {v['end']} covered {v['covered']} range {v['range']} gaps {v['n_gaps']}"
              + (f", {v['in_flight']} in flight" if v.get("in_flight") else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
