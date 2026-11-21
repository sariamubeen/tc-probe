#!/usr/bin/env python3
"""tc-probe command line. Every subcommand is a thin wrapper around one script in harness/,
which also runs on its own (python harness/<name>.py --help).

  python tcprobe.py doctor                 check the tools each workload needs
  python tcprobe.py setup [--all]          install case deps (A, B); --codeql --artifact for C
  python tcprobe.py matrix                 workload A, the core countermeasure matrix
  python tcprobe.py sweep [...]            workload B, the version sweep
  python tcprobe.py fixture                gate for C: our queries on hand-counted fixtures
  python tcprobe.py codeql --host NAME ... workload C, resumable, one host per end of the order
  python tcprobe.py pull                   copy a remote host's C results here (TCP_SSH=user@host)
  python tcprobe.py merge                  merge C results of all hosts
  python tcprobe.py report                 results/summary.md
  python tcprobe.py dashboard [--serve]    results/dashboard.html, or a live view on 127.0.0.1
  python tcprobe.py status                 progress of running workloads
  python tcprobe.py scrub                  remove home and checkout paths from results/*.jsonl before sharing
  python tcprobe.py test                   unit tests
"""
from __future__ import annotations

import os
import runpy
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HARNESS = ROOT / "harness"
sys.path.insert(0, str(HARNESS))

SCRIPTS = {"setup": "install", "matrix": "matrix", "sweep": "sweep", "fixture": "fixture", "codeql": "codeql_run",
           "merge": "merge", "report": "report", "dashboard": "dashboard"}


def run_script(name: str, argv: list[str]) -> int:
    import install  # noqa: PLC0415 - puts tools/ first on PATH for every subcommand
    install.with_tool_path()
    if name == "codeql_run":
        argv = with_codeql_defaults(argv)
    sys.argv = [str(HARNESS / f"{name}.py"), *argv]
    try:
        runpy.run_path(str(HARNESS / f"{name}.py"), run_name="__main__")
    except SystemExit as e:
        return e.code if isinstance(e.code, int) else (0 if e.code is None else 1)
    return 0


def with_codeql_defaults(argv: list[str]) -> list[str]:
    import install  # noqa: PLC0415
    if "--artifact" not in argv:
        argv = ["--artifact", str(install.ARTIFACT_ROOT), *argv]
    if os.name == "nt":  # CodeQL and git write large temp files; keep them off the system drive
        tmp = ROOT / "work" / "tmp"
        tmp.mkdir(parents=True, exist_ok=True)
        os.environ["TMP"] = os.environ["TEMP"] = str(tmp)
    return argv


def doctor(_: list[str]) -> int:
    import install  # noqa: PLC0415
    install.with_tool_path()
    t = install.tools()
    venv = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    checks = [
        ("python (this CLI)", t["python"], sys.version_info >= (3, 10), "3.10 or newer"),
        ("git", t["git"], bool(t["git"]), "needed for C"),
        ("node", t["node"], bool(t["node"]), "A and B; tested with Node 22 LTS"),
        ("bun", t["bun"], bool(t["bun"]), "B installs every version with bun; setup falls back to npm"),
        ("npm", t["npm"], bool(t["npm"]), "B lists versions with npm view"),
        ("uv", t["uv"], bool(t["uv"]), "B builds Python environments with uv"),
        ("case build", "cases/ts/dist" if (ROOT / "cases/ts/dist").exists() else None, (ROOT / "cases/ts/dist").exists(),
         "python tcprobe.py setup"),
        (".venv", str(venv.relative_to(ROOT)) if venv.exists() else None, venv.exists(), "python tcprobe.py setup"),
        ("codeql", t["codeql"], t["codeql"] == install.CODEQL_VERSION, f"C needs exactly {install.CODEQL_VERSION}: setup --codeql"),
        ("artifact", "work/artifact/x" if install.ARTIFACT_ROOT.exists() else None,
         (install.QDIR / "type_annotations_js.ql").exists(), "C: setup --artifact"),
    ]
    width = max(len(c[0]) for c in checks)
    for name, val, ok, hint in checks:
        print(f"{'ok ' if ok else '-- '} {name:<{width}}  {val or 'missing':<28} {'' if ok else hint}")
    ready = {"A": all(c[2] for c in checks if c[0] in ("node", "case build", ".venv")),
             "B": all(c[2] for c in checks if c[0] in ("node", "bun", "npm", "uv", "case build")),
             "C": all(c[2] for c in checks if c[0] in ("git", "codeql", "artifact"))}
    print("ready: " + ", ".join(f"{k} {'yes' if v else 'no'}" for k, v in ready.items()))
    return 0


def status(argv: list[str]) -> int:
    import dataset  # noqa: PLC0415
    d = Path(argv[argv.index("--results") + 1]) if "--results" in argv else ROOT / "results"
    hb = dataset.heartbeats(d)
    if not hb:
        print(f"no heartbeat files in {d}")
    for h in hb:
        if h["workload"] == "B":
            print(f"B  {h['file']}: {h.get('current')} at {h.get('at')}")
        else:
            print(f"C  {h.get('host')}: {h.get('finished')} finished this session, {h.get('remaining')} remaining, "
                  f"{h.get('rate_per_h')}/h, in flight {len(h.get('in_flight') or [])}"
                  + (f", stopped: {h['stopped']}" if h.get("stopped") else "") + f" (at {h.get('at')}, host clock)")
    for f in sorted(d.glob("codeql*.jsonl")):
        if f.name != "codeql_merged.jsonl":
            print(f"   {f.name}: {sum(1 for _ in f.open(encoding='utf-8'))} records")
    free = shutil.disk_usage(ROOT).free / 1e9
    print(f"disk free at {ROOT}: {free:.0f} GB")
    return 0


def pull(argv: list[str]) -> int:
    """Copy a remote host's C results (records, heartbeat, log) into results/."""
    import argparse  # noqa: PLC0415
    ap = argparse.ArgumentParser(prog="tcprobe.py pull", description=pull.__doc__)
    ap.add_argument("--ssh", default=os.environ.get("TCP_SSH", ""), help="user@host (default: $TCP_SSH)")
    ap.add_argument("--key", default=os.environ.get("TCP_KEY", ""), help="ssh key file (default: $TCP_KEY or ssh config)")
    ap.add_argument("--remote-dir", default="tc-probe", help="tc-probe checkout on the remote, relative to its home")
    ap.add_argument("--host", default="server", help="host name the remote run uses (--host of its codeql run)")
    ap.add_argument("--results", default=str(ROOT / "results"))
    a = ap.parse_args(argv)
    if not a.ssh:
        ap.error("set --ssh user@host or TCP_SSH")
    key = ["-i", a.key] if a.key else []
    names = [f"codeql_v2_{a.host}.jsonl", f"heartbeat_codeql_{a.host}.json", f"codeql_attempts_{a.host}.json"]
    src = [f"{a.ssh}:{a.remote_dir}/results/{n}" for n in names]
    r = subprocess.run(["scp", "-q", "-o", "BatchMode=yes", *key, *src, a.results], check=False)
    if r.returncode == 0:
        print(f"pulled {', '.join(names)} into {a.results}")
    return r.returncode


def scrub(argv: list[str]) -> int:
    """Remove absolute home and checkout paths from every results/*.jsonl before sharing them."""
    import dataset  # noqa: PLC0415
    d = Path(argv[argv.index("--results") + 1]) if "--results" in argv else ROOT / "results"
    total = 0
    for f in sorted(d.glob("*.jsonl")):
        n = dataset.scrub_file(f)
        total += n
        if n:
            print(f"{f.name}: {n} records rewritten")
    print(f"scrubbed {d}: {total} records changed")
    return 0


def test(argv: list[str]) -> int:
    venv = ROOT / ".venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    py = str(venv) if venv.exists() else sys.executable
    return subprocess.run([py, "-m", "pytest", "-q", str(ROOT / "tests"), *argv], cwd=ROOT, check=False).returncode


def main() -> int:
    if len(sys.argv) < 2 or sys.argv[1] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    cmd, argv = sys.argv[1], sys.argv[2:]
    local = {"doctor": doctor, "status": status, "pull": pull, "scrub": scrub, "test": test}
    if cmd in local:
        return local[cmd](argv)
    if cmd in SCRIPTS:
        return run_script(SCRIPTS[cmd], argv)
    print(f"unknown command {cmd!r}\n{__doc__}")
    return 2


if __name__ == "__main__":
    sys.exit(main())
