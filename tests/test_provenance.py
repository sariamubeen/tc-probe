"""The shipped C records were produced by the code in this repository: every schema-2 record's
runner and query hashes must equal the files here (see .gitattributes for why codeql_run.py
keeps its CRLF bytes)."""
import hashlib
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
FILES = sorted((ROOT / "results").glob("codeql_v2_*.jsonl"))


def sha16(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()[:16]


@pytest.mark.skipif(not FILES, reason="no schema-2 C results in results/")
@pytest.mark.parametrize("f", FILES, ids=lambda f: f.name)
def test_records_match_repo_files(f):
    prov = set()
    for line in f.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        prov.add((r["runner"], r["queries"]["ext"], r["queries"]["entry"], r["libs"]["TcprobeValidators.qll"], r["codeql"]))
    assert prov == {(sha16(ROOT / "harness" / "codeql_run.py"), sha16(ROOT / "codeql" / "tcprobe_ext.ql"),
                     sha16(ROOT / "codeql" / "tcprobe_entry.ql"), sha16(ROOT / "codeql" / "TcprobeValidators.qll"), "2.16.2")}
