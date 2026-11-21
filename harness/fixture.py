"""Gate for workload C: our two queries must report exactly the hand-counted values on the
fixture projects in codeql/fixture*/ (expected.json next to each). Needs CodeQL and the
assembled codeql/artifact-queries (python harness/install.py --codeql --artifact).

Usage: python harness/fixture.py [--threads 2]
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from codeql_run import QDIR, decode  # noqa: E402
from common import ROOT, rmtree, run, which  # noqa: E402

FIXTURES = [("ext", ROOT / "codeql" / "fixture", QDIR / "tcprobe_ext.ql"),
            ("entry", ROOT / "codeql" / "fixture_entry", QDIR / "tcprobe_entry.ql")]


def check(name: str, src: Path, query: Path, threads: int) -> bool:
    expected = json.loads((src / "expected.json").read_text(encoding="utf-8"))
    tmp = Path(tempfile.mkdtemp(prefix=f"tcprobe-fixture-{name}-"))
    try:
        db = tmp / "db"
        r = run([which("codeql"), "database", "create", str(db), "-s", str(src), "-l", "javascript",
                 f"--threads={threads}", "--overwrite"], cwd=ROOT, timeout=900)
        if r.rc != 0:
            print(f"FAIL {name}: database create\n{(r.stdout + r.stderr)[-1500:]}")
            return False
        bq = tmp / "out.bqrs"
        r = run([which("codeql"), "query", "run", str(query), "-d", str(db), "-o", str(bq), f"--threads={threads}"],
                cwd=ROOT, timeout=1800)
        if r.rc != 0:
            print(f"FAIL {name}: query run\n{(r.stdout + r.stderr)[-1500:]}")
            return False
        got = decode(bq) or {}
        bad = {k: (v, got.get(k)) for k, v in expected.items() if got.get(k) != v}
        if bad:
            print(f"FAIL {name}: (expected, got) {bad}")
            return False
        print(f"PASS {name}: {len(expected)} values match {(src / 'expected.json').relative_to(ROOT).as_posix()}")
        return True
    finally:
        rmtree(tmp)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--threads", type=int, default=2)
    a = ap.parse_args(argv)
    missing = [q for _, _, q in FIXTURES if not q.exists()]
    if missing:
        print(f"missing {', '.join(str(m) for m in missing)}; run: python tcprobe.py setup --codeql --artifact")
        return 2
    results = [check(n, s, q, a.threads) for n, s, q in FIXTURES]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
