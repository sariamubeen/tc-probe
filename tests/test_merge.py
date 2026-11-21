"""merge.py: host equivalence, record choice, contiguity and the retry list on synthetic records."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "harness"))

import merge  # noqa: E402

PAPER = {"file_total": 10, "fun_total": 20, "par_total": 30, "par_ann": 12, "tc_ann": 1}
EXT = {"par_total": 30, "par_ann": 12, "tc_ann_ext": 2}


def rec(repo, host, idx, status="ok", schema=2, end="front", finished="2026-11-21T10:00:00", **kw):
    r = {"repo": repo, "host": host, "order_index": idx, "status": status, "schema_version": schema, "end": end,
         "finished": finished, "sha": "abc", "t": {"total": 1.0}}
    if status == "ok":
        r |= {"paper": dict(PAPER), "ext": dict(EXT)}
        if schema == 2:
            r["entry"] = {"par_ann": 12, "tc_ann_all": 2}
    if schema == 1:
        del r["host"], r["schema_version"], r["order_index"], r["end"]
    r.update(kw)
    return r


def write(d: Path, name: str, recs: list[dict]) -> None:
    (d / name).write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")


def setup(tmp_path, laptop, server, night=()):
    (tmp_path / "codeql_order.json").write_text(json.dumps({"repos": [f"o/r{i}" for i in range(10)]}), encoding="utf-8")
    write(tmp_path, "codeql_v2_laptop.jsonl", laptop)
    write(tmp_path, "codeql_v2_server.jsonl", server)
    if night:
        write(tmp_path, "codeql.jsonl", list(night))
    return merge.merge(tmp_path)


def test_identical_pair_counts(tmp_path):
    m = setup(tmp_path, [rec("o/r0", "laptop", 0)], [rec("o/r0", "server", 0, end="back")])
    eq = m["report"]["equivalence"]
    assert eq["pairs"] == 1 and eq["identical"] == 1 and not eq["differing"]


def test_hard_and_soft_differences(tmp_path):
    a = rec("o/r0", "laptop", 0)
    b = rec("o/r0", "server", 0, end="back")
    b["paper"]["file_total"] = 11  # soft: YAML files only
    c = rec("o/r1", "laptop", 1)
    d = rec("o/r1", "server", 1, end="back")
    d["paper"]["par_total"] = 31  # hard
    eq = setup(tmp_path, [a, c], [b, d])["report"]["equivalence"]
    assert eq["pairs"] == 2 and eq["identical"] == 1
    assert [x["repo"] for x in eq["differing"]] == ["o/r1"]
    assert [x["repo"] for x in eq["file_total_only"]] == ["o/r0"]


def test_different_commits_are_not_compared(tmp_path):
    b = rec("o/r0", "server", 0, end="back", sha="def")
    b["paper"]["par_total"] = 99
    eq = setup(tmp_path, [rec("o/r0", "laptop", 0)], [b])["report"]["equivalence"]
    assert eq["pairs"] == 0


def test_duplicate_file_copies_are_not_pairs(tmp_path):
    r = rec("o/r0", "laptop", 0)
    (tmp_path / "codeql_order.json").write_text(json.dumps({"repos": ["o/r0"]}), encoding="utf-8")
    write(tmp_path, "codeql_v2_laptop.jsonl", [r])
    write(tmp_path, "codeql_copy.jsonl", [r])
    assert merge.merge(tmp_path)["report"]["equivalence"]["pairs"] == 0


def test_choice_prefers_ok_then_newest_schema(tmp_path):
    night = [rec("o/r0", None, None, schema=1)]
    m = setup(tmp_path, [rec("o/r0", "laptop", 0), rec("o/r1", "laptop", 1, status="clone_failed")],
              [rec("o/r1", "server", 1, end="back")], night)
    by = {r["repo"]: r for r in m["merged"]}
    assert by["o/r0"]["host"] == "laptop" and by["o/r0"]["schema_version"] == 2
    assert by["o/r1"]["status"] == "ok" and by["o/r1"]["host"] == "server"


def test_v1_records_get_host_and_order_index(tmp_path):
    m = setup(tmp_path, [], [], [rec("o/r3", None, None, schema=1)])
    r = m["runs"]["codeql.jsonl"][0]
    assert r["host"] == "server-night" and r["order_index"] == 3


def test_contiguity_gaps(tmp_path):
    m = setup(tmp_path, [rec("o/r0", "laptop", 0), rec("o/r2", "laptop", 2)],
              [rec("o/r9", "server", 9, end="back"), rec("o/r7", "server", 7, end="back")])
    c = m["report"]["contiguity"]
    assert c["codeql_v2_laptop.jsonl"]["gaps"] == [1]
    assert c["codeql_v2_server.jsonl"]["gaps"] == [8]


def test_retry_list_only_for_windows_checkout_failures(tmp_path):
    m = setup(tmp_path, [rec("o/r0", "laptop", 0, status="checkout_failed")],
              [rec("o/r9", "server", 9, end="back", status="checkout_failed")],
              [rec("o/r5", None, None, schema=1, status="checkout_failed")])
    assert m["retry"] == ["o/r0"]


def test_retry_host_is_linux_and_not_a_range(tmp_path):
    m = setup(tmp_path, [rec("o/r0", "laptop", 0), rec("o/r1", "laptop", 1, status="checkout_failed")],
              [rec("o/r9", "server", 9, end="back")])
    write(tmp_path, "codeql_v2_server-retry.jsonl", [rec("o/r1", "server-retry", 1, status="checkout_failed")])
    m = merge.merge(tmp_path)
    c = m["report"]["contiguity"]
    assert c["codeql_v2_server-retry.jsonl"]["end"] == "retry" and c["codeql_v2_server.jsonl"]["n_gaps"] == 0
    assert m["retry"] == []  # the Linux retry failed too: final, not listed again
