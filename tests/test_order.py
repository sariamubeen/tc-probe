"""codeql_run.order: the shared repo order every host derives on its own."""
import csv
import hashlib
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "harness"))

import codeql_run  # noqa: E402
import install  # noqa: E402

# sha256 of the newline-joined order over the real artifact; identical on Linux (Python 3.12)
# and Windows (Python 3.13) for the run reported in the paper
ORDER_SHA16 = "08ac6bf98a418a5d"


def fake_artifact(tmp_path: Path, n: int) -> Path:
    (tmp_path / "results").mkdir()
    (tmp_path / "data").mkdir()
    items = [{"name": f"o/r{i}", "stargazers": 1000 - i, "size": 4e6 if i % 7 == 0 else 100} for i in range(n)]
    json.dump({"items": items}, (tmp_path / "data" / "ts_packages.json").open("w"))
    with (tmp_path / "results" / "typescript_03_06_24.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["name", "par_total"])
        w.writeheader()
        for it in items[:-3]:  # the last three have no CSV row
            w.writerow({"name": it["name"], "par_total": 1})
    return tmp_path


def test_filter_and_determinism(tmp_path):
    art = fake_artifact(tmp_path, 40)
    names, rows = codeql_run.eligible(art)
    assert all(int(n.split("r")[1]) % 7 for n in names)  # size filter
    assert "o/r39" not in names and "o/r10" in names  # CSV filter
    a, _, n1 = codeql_run.order(art)
    b, _, _ = codeql_run.order(art)
    assert a == b and sorted(a) == sorted(names) and n1 == len(names)


@pytest.mark.skipif(not (install.ARTIFACT_ROOT / "data" / "ts_packages.json").exists(), reason="artifact not downloaded")
def test_real_order_is_the_published_one():
    full, _, n1 = codeql_run.order(install.ARTIFACT_ROOT)
    assert len(full) == 9935 and n1 == 300
    assert hashlib.sha256("\n".join(full).encode()).hexdigest()[:16] == ORDER_SHA16
