"""One loader for every consumer of the results (summary.md, dashboard.html, status), so the
numbers in each can never disagree. Pure functions of a results directory."""
from __future__ import annotations

import datetime as dt
import json
import re
import statistics as st
from collections import Counter, defaultdict
from pathlib import Path

import merge as merge_mod

OUTCOME_CODES = ("S", "R", "C", "P", "X", "NA")


def load_jsonl(p: Path) -> list[dict]:
    if not p.exists():
        return []
    out = []
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


def load_json(p: Path) -> dict | None:
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def vkey(v: str) -> tuple:
    return tuple(int(x) for x in v.split("."))


# ---------------------------------------------------------------- A

def matrix(d: Path) -> dict:
    recs = load_jsonl(d / "matrix.jsonl")
    cells = [r for r in recs if r.get("kind") in ("runtime", "static")]
    env = next((r["versions"] for r in recs if r.get("kind") == "env"), {})
    rows: dict[str, list[dict]] = defaultdict(list)
    for r in cells:
        rows[r["row"]].append(r)
    return {"cells": cells, "env": env, "rows": dict(rows),
            "invalid": sum(1 for r in cells if not r["valid"]),
            "mismatch": sum(1 for r in cells if r["valid"] and not r["matches_prediction"])}


# ---------------------------------------------------------------- B

def label(fam: str, cell: dict | None) -> str:
    """Outcome label for one sweep cell; immer R/NA are split by cause."""
    if not cell:
        return "-"
    o = cell.get("outcome") or "INV"
    if fam == "immer":
        msg = (cell.get("consequence") or "").lower()
        if o == "NA" and "import failed" in msg:
            return "NA(broken package)"
        if o == "R":
            if "reserved" in msg or "prototype" in msg:
                return "R(reserved-key guard)"
            why = msg.replace("rejected: ", "").replace("[immer] ", "")[:40] or "no effect"
            return f"R(incidental: {why})"
    return o


def code_of(lbl: str) -> str:
    """Colour class of a label: S R C P X NA inc ERR INV, with R(incidental) as neutral."""
    if lbl.startswith("R(incidental"):
        return "NA"
    if lbl.startswith("NA"):
        return "NA"
    for c in ("inc", "ERR", "INV", "S", "R", "C", "P", "X"):
        if lbl.startswith(c):
            return c
    return "NA"


def runs(seq: list[tuple[str, str]]) -> list[tuple[str, str, str]]:
    """[(version, label)] -> [(first, last, label)] for contiguous runs of the same label."""
    out: list[list[str]] = []
    for v, o in seq:
        if out and out[-1][2] == o:
            out[-1][1] = v
        else:
            out.append([v, v, o])
    return [tuple(x) for x in out]


def runs_text(seq: list[tuple[str, str]]) -> str:
    return "; ".join(f"{a}{'' if a == b else '-' + b} **{o}**" for a, b, o in runs(seq))


def sweep(d: Path) -> dict:
    recs = load_jsonl(d / "sweep.jsonl")
    by = defaultdict(list)
    for r in recs:
        by[r["family"]].append(r)
    fams = []
    for fam in sorted(by):
        rs = sorted(by[fam], key=lambda r: vkey(r["version"]))
        names = sorted({k for r in rs for k in r["cells"] if not k.startswith("_")})
        cells = []
        for c in names:
            seq, detail = [], []
            for r in rs:
                if r["status"] == "incompatible":
                    lbl, why = "inc", r["cells"].get("_incompatible") or ""
                elif r["status"] == "harness_error":
                    lbl, why = "ERR", r["cells"].get("_error") or ""
                else:
                    cell = r["cells"].get(c)
                    lbl, why = label(fam, cell), (cell or {}).get("consequence") or (cell or {}).get("reason") or ""
                seq.append((r["version"], lbl))
                detail.append(clean(str(why).strip().splitlines()[-1] if str(why).strip() else "", 140))
            cells.append({"cell": c, "seq": seq, "detail": detail, "runs": runs(seq), "text": runs_text(seq)})
        fams.append({"family": fam, "n": len(rs), "first": rs[0]["version"], "last": rs[-1]["version"], "cells": cells})
    bad = [r for r in recs if r["status"] == "harness_error"]
    inv = [(r["job"], k, c.get("reason")) for r in recs for k, c in r["cells"].items()
           if isinstance(c, dict) and not k.startswith("_") and c.get("valid") is False]
    return {"jobs": len(recs), "status": dict(Counter(r["status"] for r in recs)), "families": fams,
            "harness_errors": bad, "invalid": inv}


# ---------------------------------------------------------------- C

REPLICATION_METRICS = ["file_total", "fun_total", "par_total", "par_ann", "tc_ann", "tc_unann", "par_prim_total",
                       "rfs_total", "trans_total"]


def _rate(n: int, d: int) -> float | None:
    return 100 * n / d if d else None


def _ts(s: str | None) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(s) if s else None
    except ValueError:
        return None


def progress_series(recs: list[dict]) -> list[tuple[float, int]]:
    """Cumulative finished count against hours since the host's first start (host-local clock,
    so hosts in different time zones are comparable)."""
    fin = sorted(t for t in (_ts(r.get("finished")) for r in recs) if t)
    starts = [t for t in (_ts(r.get("started")) for r in recs) if t]
    if not fin:
        return []
    t0 = min(starts) if starts else fin[0]
    return [(round((t - t0).total_seconds() / 3600, 3), i + 1) for i, t in enumerate(fin)]


HOST_ORDER = ["laptop", "server", "server-night"]  # colour slots 1-3 follow the host, never its rank


def scrub_paths(s: str) -> str:
    """Replace absolute home and checkout paths, which name the user or the machine."""
    s = re.sub(r"[A-Za-z]:[\\/]Users[\\/][^\\/]+", "~", s)
    s = re.sub(r"/(home/[^/ ]+|root)(?=/)", "~", s)
    return re.sub(r"[A-Za-z]:[\\/]probe(?=[\\/])", "<root>", s)


def clean(text: str | None, n: int = 160) -> str:
    """One line, no absolute home or work paths (these files are shared)."""
    return scrub_paths(" ".join(str(text or "").split()))[-n:]


def _walk(x):
    if isinstance(x, str):
        return scrub_paths(x)
    if isinstance(x, list):
        return [_walk(v) for v in x]
    if isinstance(x, dict):
        return {k: _walk(v) for k, v in x.items()}
    return x


def scrub_file(p: Path) -> int:
    """Rewrite every string in a JSONL file through scrub_paths. Unchanged lines keep their
    exact bytes. Returns the number of changed records."""
    out, changed = [], 0
    for line in p.read_text(encoding="utf-8").splitlines():
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            out.append(line)
            continue
        new = _walk(rec)
        if new != rec:
            changed += 1
            line = json.dumps(new)
        out.append(line)
    if changed:
        with p.open("w", encoding="utf-8", newline="\n") as f:
            f.write("".join(x + "\n" for x in out))
    return changed


def coverage(runs_: dict[str, list[dict]], n_total: int | None) -> dict | None:
    """Who attempted each position of the shared order, as contiguous segments."""
    if not n_total:
        return None
    owner: dict[int, tuple] = {}
    for recs in runs_.values():
        if merge_mod.is_retry(recs[0]["host"]):
            continue  # a retry fills single positions inside another host's range
        for r in recs:
            i = r.get("order_index")
            if i is None:
                continue
            key = (r.get("schema_version", 1), r.get("finished", ""))
            if i not in owner or key > owner[i][0]:
                owner[i] = (key, r["host"])
    segs: list[list] = []
    for i in range(n_total):
        h = owner.get(i, (None, None))[1]
        if segs and segs[-1][0] == h:
            segs[-1][2] = i
        else:
            segs.append([h, i, i])
    return {"n": n_total, "attempted": len(owner),
            "segments": [{"host": h, "start": a, "end": b, "count": b - a + 1} for h, a, b in segs]}


def codeql(d: Path) -> dict:
    m = merge_mod.merge(d)
    merged = m["merged"]
    ok = [r for r in merged if r["status"] == "ok" and r.get("paper") and r.get("ext")]
    out: dict = {"report": m["report"], "retry": m["retry"], "attempted": len(merged),
                 "status": dict(Counter(r["status"] for r in merged)), "ok": len(ok),
                 "gate": load_json(d / "codeql_gate.json"), "order": None}
    order = load_json(d / "codeql_order.json")
    if order:
        out["order"] = {k: order[k] for k in ("seed_batch1", "seed_batch2", "batch1_size", "cutoff")} | {"n": len(order["repos"])}

    hosts = []
    for name, recs in m["runs"].items():
        h = recs[0]
        c = m["report"]["contiguity"].get(name, {})
        hosts.append({"source": name, "host": h["host"], "end": c.get("end", h.get("end")), "records": len(recs),
                      "ok": sum(r["status"] == "ok" for r in recs), "range": c.get("range"), "gaps": c.get("n_gaps", 0),
                      "schema": h.get("schema_version", 1), "codeql": h.get("codeql"), "runner": h.get("runner"),
                      "queries": h.get("queries"), "threads": h.get("threads"), "workers": h.get("workers"),
                      "series": progress_series(recs),
                      "median_s": st.median([r["t"]["total"] for r in recs if r["status"] == "ok"]) if any(
                          r["status"] == "ok" for r in recs) else None})
    hosts.sort(key=lambda h: (HOST_ORDER.index(h["host"]) if h["host"] in HOST_ORDER else 99, h["host"], h["source"]))
    out["hosts"] = hosts
    out["coverage"] = coverage(m["runs"], m["report"]["n_order"])
    if not ok:
        out.update(replication=[], scatter=[], rates=[], rates_all=[], validators={}, nest={}, failures=[])
        return out

    tt = [r["t"]["total"] for r in ok]
    out["time"] = {"median": st.median(tt), "max": max(tt)}
    rep = []
    for k in REPLICATION_METRICS:
        pairs = [(r["replication"][k]["ours"], r["replication"][k]["artifact"]) for r in ok
                 if r.get("replication", {}).get(k, {}).get("ours") is not None
                 and r["replication"][k].get("artifact") is not None]
        if not pairs:
            continue
        diffs = [abs(a - b) / max(1, abs(b)) for a, b in pairs]
        rep.append({"metric": k, "n": len(pairs), "exact": sum(a == b for a, b in pairs),
                    "within5": sum(x <= .05 for x in diffs), "within15": sum(x <= .15 for x in diffs),
                    "median_pct": 100 * st.median(diffs)})
    out["replication"] = rep
    out["scatter"] = [(r["repo"], r["replication"]["par_total"]["artifact"], r["replication"]["par_total"]["ours"])
                      for r in ok if r.get("replication", {}).get("par_total", {}).get("artifact") is not None
                      and r["replication"]["par_total"].get("ours") is not None]

    def rates_for(rs: list[dict], with_entry: bool) -> list[dict]:
        E = [r["ext"] for r in rs]
        P = [r["paper"] for r in rs]
        N = [r.get("entry") or {} for r in rs]
        unann = [e["par_total"] - e["par_ann"] for e in E]
        rows = [("annotated parameters", [e["tc_ann"] for e in E], [e["tc_ann_ext"] for e in E],
                 [n.get("tc_ann_all", 0) for n in N], [e["par_ann"] for e in E]),
                ("unannotated parameters", [e["tc_unann"] for e in E], [e["tc_unann_ext"] for e in E],
                 [n.get("tc_unann_all", 0) for n in N], unann),
                ("annotated primitive parameters", [e["par_prim_tc"] for e in E], [e["par_prim_tc_ext"] for e in E],
                 [n.get("par_prim_tc_all", 0) for n in N], [e["par_prim_total"] for e in E]),
                ("RFS functions", [e["rfs_tc"] for e in E], [e["rfs_tc_ext"] for e in E], None, [e["rfs_total"] for e in E]),
                ("transition functions", [e["trans_tc"] for e in E], [e["trans_tc_ext"] for e in E], None,
                 [e["trans_total"] for e in E])]
        res = []
        for name, a, b, c, den in rows:
            D = sum(den)
            res.append({"population": name, "den": D, "paper_n": sum(a), "ext_n": sum(b),
                        "entry_n": sum(c) if (with_entry and c is not None) else None,
                        "paper": _rate(sum(a), D), "ext": _rate(sum(b), D),
                        "entry": _rate(sum(c), D) if (with_entry and c is not None) else None})
        means = [r["tc_ann"] / r["par_ann"] for r in P if r.get("par_ann")]
        means_x = [e["tc_ann_ext"] / e["par_ann"] for e in E if e["par_ann"]]
        res_meta = {"repos": len(rs), "mean_ann": 100 * st.mean(means) if means else None,
                    "mean_ann_ext": 100 * st.mean(means_x) if means_x else None}
        return [res, res_meta]

    v2 = [r for r in ok if r.get("entry")]
    out["rates_all"], out["rates_all_meta"] = rates_for(ok, False)
    out["rates"], out["rates_meta"] = rates_for(v2, True) if v2 else ([], {"repos": 0})

    E = [r["ext"] for r in ok]
    users = [e for e in E if e["validator_files"] > 0]
    out["validators"] = {"repos": len(E), "users": len(users), "calls": sum(e["validator_calls"] for e in E),
                         "new_ann": sum(e["tc_ann_ext"] - e["tc_ann"] for e in E),
                         "new_unann": sum(e["tc_unann_ext"] - e["tc_unann"] for e in E),
                         "users_rate_paper": _rate(sum(e["tc_ann"] for e in users), sum(e["par_ann"] for e in users)),
                         "users_rate_ext": _rate(sum(e["tc_ann_ext"] for e in users), sum(e["par_ann"] for e in users))}
    N = [r["entry"] for r in v2]
    nest_repos = [n for n in N if n["nest_params"] > 0]
    out["nest"] = {"repos": len(N), "nest_repos": len(nest_repos),
                   "nest_params": sum(n["nest_params"] for n in N),
                   "nest_prim_params": sum(n["nest_prim_params"] for n in N),
                   "nest_prim_tc": sum(n["nest_prim_tc"] for n in N),
                   "prim_repos": sum(1 for n in N if n["nest_prim_params"] > 0),
                   "pipe_repos": sum(1 for n in nest_repos if n["validation_pipe"]),
                   "prim_repos_no_pipe": sum(1 for n in N if n["nest_prim_params"] > 0 and not n["validation_pipe"]),
                   "dto_params": sum(n["dto_params"] for n in N), "dto_params_rules": sum(n["dto_params_rules"] for n in N),
                   "entry_dto_ann": sum(n["entry_dto_ann"] for n in N),
                   "entry_up_ann": sum(n["entry_up_ann"] for n in N), "entry_up_unann": sum(n["entry_up_unann"] for n in N)}
    out["failures"] = [{"repo": r["repo"], "status": r["status"], "host": r.get("host"),
                        "error": clean(r.get("error"), 120)} for r in merged if r["status"] != "ok"]
    return out


# ---------------------------------------------------------------- run state

def heartbeats(d: Path) -> list[dict]:
    out = []
    for p in sorted(d.glob("heartbeat_*.json")):
        hb = load_json(p)
        if hb:
            out.append({"file": p.name, "workload": "B" if "sweep" in p.name else "C", **hb})
    return out


def build(d: Path) -> dict:
    d = Path(d)
    return {"dir": str(d), "generated": dt.datetime.now().astimezone().isoformat(timespec="seconds"),
            "A": matrix(d), "B": sweep(d), "C": codeql(d), "heartbeats": heartbeats(d)}
