"""dataset.py, report.py and dashboard.py on a small synthetic results directory."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "harness"))

import dashboard  # noqa: E402
import dataset  # noqa: E402
import report  # noqa: E402
from test_merge import rec, write  # noqa: E402


def cell(row, col, outcome, predicted=None, kind="runtime"):
    return {"workload": "A", "kind": kind, "row": row, "column": col, "predicted": predicted or outcome, "outcome": outcome,
            "consequence": "c", "valid": outcome is not None, "reason": "" if outcome else "control failed",
            "matches_prediction": (predicted or outcome) == outcome}


def sweep_rec(fam, v, outcome=None, status="ok"):
    cells = {"_incompatible": "no wheel\nfor this python"} if status == "incompatible" else {
        "body": {"outcome": outcome, "consequence": f"saw {outcome}", "valid": True}}
    return {"workload": "B", "job": f"{fam}@{v}", "family": fam, "version": v, "status": status, "cells": cells}


def results(tmp_path: Path) -> Path:
    env = {"kind": "env", "versions": {"npm": {"typescript": "6.0.3"}, "pip": {"mypy": "2.4.1"}, "node": "v22", "python": "3.12"}}
    write(tmp_path, "matrix.jsonl", [env, cell("R1", "none", "P"), cell("R1", "zod", "R"), cell("R3", "pipe", "X", "C")])
    write(tmp_path, "sweep.jsonl", [sweep_rec("fastapi", "0.1.0", status="incompatible"), sweep_rec("fastapi", "0.9.0", "R"),
                                    sweep_rec("fastapi", "0.10.0", "R"), sweep_rec("fastapi", "0.2.0", "P")])
    (tmp_path / "codeql_order.json").write_text(json.dumps({"repos": [f"o/r{i}" for i in range(10)], "seed_batch1": 1,
                                                            "seed_batch2": 2, "batch1_size": 3, "cutoff": "2024-06-03T00:00:00"}),
                                                encoding="utf-8")
    ok = rec("o/r0", "laptop", 0, started="2026-11-21T10:00:00", finished="2026-11-21T10:30:00")
    ok["paper"] |= {"tc_unann": 0, "par_prim_total": 4, "rfs_total": 0, "trans_total": 2}
    ok["ext"] |= {"tc_ann": 1, "tc_unann": 0, "tc_unann_ext": 0, "par_prim_tc": 0, "par_prim_tc_ext": 1, "par_prim_total": 4,
                  "rfs_tc": 0, "rfs_tc_ext": 0, "rfs_total": 0, "trans_tc": 1, "trans_tc_ext": 1, "trans_total": 2,
                  "validator_calls": 3, "validator_files": 1}
    ok["entry"] = {"par_ann": 12, "tc_ann_all": 3, "tc_unann_all": 0, "par_prim_tc_all": 2, "nest_params": 2,
                   "nest_prim_params": 1, "nest_prim_tc": 0, "validation_pipe": 0, "dto_params": 1, "dto_params_rules": 1,
                   "entry_dto_ann": 0, "entry_up_ann": 1, "entry_up_unann": 0}
    ok["replication"] = {k: {"ours": 30, "artifact": 30 if k != "par_total" else 33} for k in dataset.REPLICATION_METRICS}
    fail = rec("o/r1", "laptop", 1, status="clone_failed", error=r"fatal: C:\Users\Some One\x not found",
               started="2026-11-21T10:00:00", finished="2026-11-21T11:00:00")
    write(tmp_path, "codeql_v2_laptop.jsonl", [ok, fail])
    (tmp_path / "heartbeat_codeql_laptop.json").write_text(json.dumps({"host": "laptop", "finished": 2, "remaining": 8,
                                                                       "rate_per_h": 2.0, "stopped": "", "in_flight": []}))
    return tmp_path


def test_runs_compress_contiguous_labels():
    seq = [("1.0", "NA"), ("1.1", "NA"), ("2.0", "P"), ("3.0", "R"), ("3.1", "R")]
    assert dataset.runs(seq) == [("1.0", "1.1", "NA"), ("2.0", "2.0", "P"), ("3.0", "3.1", "R")]
    assert dataset.runs_text(seq) == "1.0-1.1 **NA**; 2.0 **P**; 3.0-3.1 **R**"


def test_code_of_treats_incidental_as_neutral():
    assert dataset.code_of("R(incidental: no effect)") == "NA"
    assert dataset.code_of("R(reserved-key guard)") == "R"
    assert dataset.code_of("NA(broken package)") == "NA"
    assert dataset.code_of("inc") == "inc"


def test_clean_removes_home_paths():
    s = dataset.clean(r"err C:\Users\Some One\AppData\x and /home/bob/y and /root/tc-probe/z")
    assert "Some One" not in s and "bob" not in s and "/root" not in s


def test_build_numbers(tmp_path):
    data = dataset.build(results(tmp_path))
    A, B, C = data["A"], data["B"], data["C"]
    assert len(A["cells"]) == 3 and A["invalid"] == 0 and A["mismatch"] == 1
    fam = B["families"][0]
    assert [v for v, _ in fam["cells"][0]["seq"]] == ["0.1.0", "0.2.0", "0.9.0", "0.10.0"]  # numeric version order
    assert fam["cells"][0]["runs"][-1] == ("0.9.0", "0.10.0", "R")
    assert C["attempted"] == 2 and C["ok"] == 1
    assert C["rates"][0]["paper"] == 100 / 12 and C["rates"][0]["entry"] == 300 / 12
    assert C["nest"]["prim_repos_no_pipe"] == 1
    assert C["coverage"]["segments"][0] == {"host": "laptop", "start": 0, "end": 1, "count": 2}
    assert C["hosts"][0]["series"] == [(0.5, 1), (1.0, 2)]
    assert "Some One" not in json.dumps(C["failures"])


def test_report_and_dashboard_render(tmp_path):
    data = dataset.build(results(tmp_path))
    md = report.render(data)
    for s in ("## A. Core matrix", "## B. Version sweep", "### Check rates, all three queries", "### NestJS entry points"):
        assert s in md
    page = dashboard.render(data, refresh=30)
    assert page.startswith("<!doctype html>") and 'http-equiv="refresh" content="30"' in page
    for s in ('id="a"', 'id="b"', 'id="c"', 'class="xy chartwrap"', 'class="sc chartwrap"'):
        assert s in page
    assert "<script src" not in page and "https://" not in page  # self-contained


def test_empty_results_dir(tmp_path):
    data = dataset.build(tmp_path)
    assert "not run" in report.render(data)
    assert "not run" in dashboard.render(data)


def test_scrub_file_rewrites_only_records_with_paths(tmp_path):
    p = tmp_path / "x.jsonl"
    keep = '{"repo": "o/r0", "error": "Repository not found"}'
    bad = json.dumps({"repo": "o/r1", "t": {"total": 1.5}, "error": r"at C:\Users\Some One\AppData\x and /root/tc-probe/w"})
    p.write_text(keep + "\n" + bad + "\n", encoding="utf-8")
    assert dataset.scrub_file(p) == 1
    lines = p.read_text(encoding="utf-8").splitlines()
    assert lines[0] == keep and "Some One" not in lines[1] and "/root/" not in lines[1]
    assert json.loads(lines[1])["t"] == {"total": 1.5}
    assert dataset.scrub_file(p) == 0
