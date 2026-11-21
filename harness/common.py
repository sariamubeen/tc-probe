"""Shared helpers: paths, subprocess execution, JSON-line parsing, version capture."""
from __future__ import annotations

import json
import os
import platform
import shutil
import stat
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TS = ROOT / "cases" / "ts"
PY_CASES = ROOT / "cases" / "py"
RESULTS = ROOT / "results"
IS_WIN = os.name == "nt"


def venv_python() -> str:
    p = ROOT / ".venv" / ("Scripts/python.exe" if IS_WIN else "bin/python")
    if not p.exists():
        raise SystemExit(f"missing venv interpreter {p}; run setup first")
    return str(p)


def which(name: str) -> str:
    found = shutil.which(name)
    if not found:
        raise SystemExit(f"required tool not on PATH: {name}")
    return found


@dataclass
class Run:
    argv: list[str]
    rc: int | None
    stdout: str
    stderr: str
    duration_s: float
    timed_out: bool


def run(argv: list[str], cwd: Path | str, timeout: float = 120, env: dict | None = None) -> Run:
    start = time.monotonic()
    full_env = dict(os.environ)
    full_env.setdefault("NO_COLOR", "1")
    full_env["PYTHONWARNINGS"] = "ignore"
    if env:
        full_env.update(env)
    try:
        p = subprocess.run(argv, cwd=str(cwd), capture_output=True, text=True,
                           encoding="utf-8", errors="replace", timeout=timeout, env=full_env)
        return Run(argv, p.returncode, p.stdout, p.stderr, time.monotonic() - start, False)
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = e.stderr.decode("utf-8", "replace") if isinstance(e.stderr, bytes) else (e.stderr or "")
        return Run(argv, None, out, err, time.monotonic() - start, True)


def last_json_line(text: str) -> dict | None:
    """Cases print exactly one JSON object on their last stdout line."""
    for line in reversed(text.strip().splitlines()):
        line = line.strip()
        if line.startswith("{") and line.endswith("}"):
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                return None
    return None


def npm_version(node_modules: Path, pkg: str) -> str | None:
    pj = node_modules / pkg / "package.json"
    try:
        return json.loads(pj.read_text(encoding="utf-8"))["version"]
    except (OSError, KeyError, json.JSONDecodeError):
        return None


def pip_versions(python: str, pkgs: list[str]) -> dict[str, str | None]:
    code = ("import json,sys\nfrom importlib import metadata\nout={}\n"
            "for p in sys.argv[1:]:\n"
            "    try: out[p]=metadata.version(p)\n"
            "    except Exception: out[p]=None\n"
            "print(json.dumps(out))")
    r = run([python, "-c", code, *pkgs], cwd=ROOT, timeout=60)
    return json.loads(r.stdout) if r.rc == 0 else {p: None for p in pkgs}


def environment() -> dict:
    node = run([which("node"), "--version"], cwd=ROOT).stdout.strip()
    py = run([venv_python(), "--version"], cwd=ROOT).stdout.strip()
    return {"os": platform.platform(), "node": node, "python": py, "harness_python": sys.version.split()[0]}


def boundary_lines(path: Path) -> set[int]:
    return {i for i, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1) if "@boundary" in line}


def append_jsonl(path: Path, record: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, default=repr) + "\n")
        f.flush()
        os.fsync(f.fileno())


def rmtree(p: Path | str) -> bool:
    """Delete a tree, including read-only files (git packs are read-only on Windows, which
    makes shutil.rmtree(ignore_errors=True) leave whole clones behind). True if gone."""
    p = Path(p)

    def onexc(func, path, exc):
        try:
            os.chmod(path, stat.S_IWRITE)
            func(path)
        except OSError:
            pass

    if p.exists():
        if sys.version_info >= (3, 12):
            shutil.rmtree(p, onexc=onexc)
        else:
            shutil.rmtree(p, onerror=lambda f, path, ei: onexc(f, path, ei[1]))
    return not p.exists()
