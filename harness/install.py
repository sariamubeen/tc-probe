"""Set up a fresh clone: case dependencies, the Python venv, and (for workload C) the pinned
CodeQL bundle and the Zenodo artifact. Uses tools already on PATH; downloads only CodeQL and
the artifact, into tools/ and work/artifact/. Safe to re-run: finished steps are skipped.

Usage: python harness/install.py [--ts] [--py] [--codeql] [--artifact] [--all]
       (no flag = --ts --py, enough for workloads A and B)
"""
from __future__ import annotations

import argparse
import hashlib
import os
import platform
import shutil
import sys
import tarfile
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from common import IS_WIN, ROOT, TS, run  # noqa: E402

CODEQL_VERSION = "2.16.2"  # the version the artifact README names
CODEQL_URL = "https://github.com/github/codeql-action/releases/download/codeql-bundle-v{v}/codeql-bundle-{p}.tar.gz"
CODEQL_SIZES = {"linux64": 808225284, "win64": 465861790, "osx64": 1055645495}  # bytes, from the release API
ARTIFACT_URL = "https://zenodo.org/records/13760256/files/typeconfusion_study.zip?download=1"
ARTIFACT_MD5 = "5fc3a1f2f0d98fd8ebc2a43828acc0ea"
ARTIFACT_DIR = ROOT / "work" / "artifact"
ARTIFACT_ROOT = ARTIFACT_DIR / "x" / "typeconfusion_study"
QDIR = ROOT / "codeql" / "artifact-queries"
OUR_QUERIES = ["tcprobe_ext.ql", "tcprobe_entry.ql", "TcprobeValidators.qll"]
PY_VERSION = "3.12"
PYRIGHT_VERSION = "1.1.414"
TOOLS = ROOT / "tools"


def tool_path() -> list[Path]:
    """Private tool dirs that go first on PATH when present (server/setup.sh layout)."""
    dirs = [TOOLS / "codeql", TOOLS / "node" / ("" if IS_WIN else "bin"), TOOLS / "bun" / "bin", TOOLS / "uv"]
    if os.environ.get("TCPROBE_CODEQL"):
        dirs.insert(0, Path(os.environ["TCPROBE_CODEQL"]))
    return [d for d in dirs if d.is_dir()]


def with_tool_path() -> None:
    os.environ["PATH"] = os.pathsep.join([*map(str, tool_path()), os.environ.get("PATH", "")])


def version_of(cmd: list[str]) -> str | None:
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    r = run([exe, *cmd[1:]], cwd=ROOT, timeout=60)
    return (r.stdout or r.stderr).strip().splitlines()[0] if r.rc == 0 and (r.stdout or r.stderr).strip() else None


def tools() -> dict[str, str | None]:
    return {"git": version_of(["git", "--version"]), "node": version_of(["node", "--version"]),
            "bun": version_of(["bun", "--version"]), "npm": version_of(["npm", "--version"]),
            "uv": version_of(["uv", "--version"]), "codeql": version_of(["codeql", "version", "--format=terse"]),
            "python": sys.version.split()[0]}


def step(name: str) -> None:
    print(f"== {name}", flush=True)


def must(r, what: str) -> None:
    if r.rc != 0:
        raise SystemExit(f"{what} failed:\n{(r.stdout + r.stderr)[-2000:]}")


def install_ts() -> None:
    step("TypeScript cases: dependencies and build")
    bun, npm, node = shutil.which("bun"), shutil.which("npm"), shutil.which("node")
    if not node:
        raise SystemExit("node is not on PATH (Node 22 LTS is the tested version)")
    if bun:
        r = run([bun, "install", "--frozen-lockfile"], cwd=TS, timeout=1200)
    elif npm:
        print("   bun not found: falling back to npm (bun.lock is then ignored, transitive versions may differ)")
        r = run([npm, "install", "--no-audit", "--no-fund"], cwd=TS, timeout=1200)
    else:
        raise SystemExit("neither bun nor npm is on PATH")
    must(r, "dependency install")
    must(run([node, str(TS / "node_modules" / "typescript" / "bin" / "tsc"), "-p", "tsconfig.build.json"], cwd=TS, timeout=600),
         "TypeScript build")
    npx = shutil.which("npx")
    if npx:  # warm the shared npx cache so the matrix does not download during a timed run
        run([npx, "--yes", f"pyright@{PYRIGHT_VERSION}", "--version"], cwd=ROOT, timeout=600)


def install_py() -> None:
    step("Python cases: .venv and pinned packages")
    venv = ROOT / ".venv"
    py = venv / ("Scripts/python.exe" if IS_WIN else "bin/python")
    uv = shutil.which("uv")
    if not py.exists():
        if uv:
            must(run([uv, "venv", str(venv), "--python", PY_VERSION], cwd=ROOT, timeout=900), "uv venv")
        else:
            print(f"   uv not found: using {sys.executable} for the venv (tested with Python {PY_VERSION})")
            must(run([sys.executable, "-m", "venv", str(venv)], cwd=ROOT, timeout=600), "python -m venv")
    if uv:
        r = run([uv, "pip", "install", "--python", str(py), "-r", "requirements.txt"], cwd=ROOT, timeout=1800)
    else:
        r = run([str(py), "-m", "pip", "install", "-r", "requirements.txt"], cwd=ROOT, timeout=1800)
    must(r, "pip install")


def download(url: str, dest: Path) -> None:
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_suffix(dest.suffix + ".part")
    req = urllib.request.Request(url, headers={"User-Agent": "tc-probe-setup"})
    with urllib.request.urlopen(req, timeout=60) as resp, part.open("wb") as f:
        total, got, last = int(resp.headers.get("Content-Length") or 0), 0, -1
        while chunk := resp.read(1 << 20):
            f.write(chunk)
            got += len(chunk)
            pct = int(100 * got / total) if total else -1
            if pct // 10 != last // 10:
                print(f"   {dest.name}: {got / 1e6:.0f} MB" + (f" ({pct}%)" if total else ""), flush=True)
                last = pct
    part.replace(dest)


def platform_tag() -> str:
    if IS_WIN:
        return "win64"
    if sys.platform == "darwin":
        return "osx64"
    if platform.machine() not in ("x86_64", "AMD64"):
        raise SystemExit(f"CodeQL {CODEQL_VERSION} bundles exist for x86-64 only, not {platform.machine()}")
    return "linux64"


def install_codeql() -> None:
    step(f"CodeQL CLI {CODEQL_VERSION}")
    have = version_of(["codeql", "version", "--format=terse"])
    if have == CODEQL_VERSION:
        print(f"   found {shutil.which('codeql')}, version {have}")
        return
    if have:
        print(f"   ignoring codeql {have} on PATH: results are only comparable with {CODEQL_VERSION}")
    tag = platform_tag()
    tgz = TOOLS / f"codeql-bundle-{CODEQL_VERSION}-{tag}.tar.gz"
    if not tgz.exists() or tgz.stat().st_size != CODEQL_SIZES[tag]:
        download(CODEQL_URL.format(v=CODEQL_VERSION, p=tag), tgz)
    if tgz.stat().st_size != CODEQL_SIZES[tag]:
        raise SystemExit(f"{tgz.name}: size {tgz.stat().st_size}, expected {CODEQL_SIZES[tag]}")
    print("   extracting (a few minutes, about 2 GB)", flush=True)
    shutil.rmtree(TOOLS / "codeql", ignore_errors=True)
    with tarfile.open(tgz) as t:
        if hasattr(tarfile, "data_filter"):
            t.extractall(TOOLS, filter="data")
        else:
            t.extractall(TOOLS)  # noqa: S202 - pinned GitHub release, Python without extraction filters
    tgz.unlink()
    exe = TOOLS / "codeql" / ("codeql.exe" if IS_WIN else "codeql")
    r = run([str(exe), "version", "--format=terse"], cwd=ROOT, timeout=120)
    if r.stdout.strip() != CODEQL_VERSION:
        raise SystemExit(f"extracted CodeQL reports {r.stdout.strip()!r}, expected {CODEQL_VERSION}")
    print(f"   installed {exe}")


def md5(p: Path) -> str:
    h = hashlib.md5()  # noqa: S324 - Zenodo publishes md5 checksums
    with p.open("rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def safe_extract_zip(z: Path, dest: Path) -> None:
    dest = dest.resolve()
    with zipfile.ZipFile(z) as zf:
        for m in zf.infolist():
            target = (dest / m.filename).resolve()
            if dest not in target.parents and target != dest:
                raise SystemExit(f"refusing to extract {m.filename!r} outside {dest}")
        zf.extractall(dest)


def fetch_artifact() -> None:
    step("Zenodo artifact (record 13760256, GPL-3.0)")
    z = ARTIFACT_DIR / "typeconfusion_study.zip"
    if not z.exists() or md5(z) != ARTIFACT_MD5:
        download(ARTIFACT_URL, z)
    got = md5(z)
    if got != ARTIFACT_MD5:
        raise SystemExit(f"artifact md5 {got}, expected {ARTIFACT_MD5}")
    print(f"   md5 {got} ok")
    if not (ARTIFACT_ROOT / "results" / "typescript_03_06_24.csv").exists():
        safe_extract_zip(z, ARTIFACT_DIR / "x")
    assemble_queries()


def assemble_queries() -> None:
    """codeql/artifact-queries = the artifact's JS query pack, unchanged, plus our queries."""
    src = ARTIFACT_ROOT / "codeql" / "codeql-custom-queries-javascript"
    if not src.is_dir():
        raise SystemExit(f"missing {src}; run with --artifact first")
    QDIR.mkdir(parents=True, exist_ok=True)
    for f in src.iterdir():
        if f.is_file():
            shutil.copy2(f, QDIR / f.name)
    for name in OUR_QUERIES:
        shutil.copy2(ROOT / "codeql" / name, QDIR / name)
    print(f"   assembled {QDIR.relative_to(ROOT)} ({len(list(QDIR.iterdir()))} files)")


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--ts", action="store_true", help="TypeScript case dependencies and build")
    ap.add_argument("--py", action="store_true", help="Python venv with the pinned packages")
    ap.add_argument("--codeql", action="store_true", help=f"CodeQL CLI {CODEQL_VERSION} into tools/codeql")
    ap.add_argument("--artifact", action="store_true", help="download and verify the Zenodo artifact, assemble queries")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args(argv)
    if not (a.ts or a.py or a.codeql or a.artifact or a.all):
        a.ts = a.py = True
    with_tool_path()
    if a.ts or a.all:
        install_ts()
    if a.py or a.all:
        install_py()
    if a.codeql or a.all:
        install_codeql()
    if a.artifact or a.all:
        fetch_artifact()
    print("SETUP_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
