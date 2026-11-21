"""Run one static tool on one file and return normalized diagnostics.

Every function returns (diags, failure) where diags is a list of
{"file": basename, "line": int, "code": str} and failure is None or a message.
Each file is analyzed in its own invocation so files cannot influence each other
(ts-reset, for instance, is a global type augmentation).
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from common import run, which

TSC_FLAGS_MODERN = ["--noEmit", "--pretty", "false", "--strict", "--target", "es2022",
                    "--module", "nodenext", "--moduleResolution", "nodenext", "--types", "node",
                    "--skipLibCheck", "--experimentalDecorators", "--emitDecoratorMetadata"]
TSC_LINE = re.compile(r"^(?P<file>.+?)\((?P<line>\d+),\d+\): error (?P<code>TS\d+):", re.M)


def tsc(ts_root: Path, file: Path, flags: list[str] | None = None, tsc_js: Path | None = None):
    tsc_js = tsc_js or ts_root / "node_modules" / "typescript" / "bin" / "tsc"
    r = run([which("node"), str(tsc_js), *(flags or TSC_FLAGS_MODERN), str(file)], cwd=ts_root, timeout=180)
    if r.timed_out:
        return [], "tsc timed out"
    out = r.stdout + r.stderr
    diags = [{"file": Path(m["file"]).name, "line": int(m["line"]), "code": m["code"]}
             for m in TSC_LINE.finditer(out)]
    if r.rc not in (0, 1, 2) or (r.rc != 0 and not diags):
        return diags, f"tsc rc={r.rc}: {out.strip()[:300]}"
    return diags, None


def eslint(ts_root: Path, file: Path):
    r = run([which("node"), str(ts_root / "node_modules" / "eslint" / "bin" / "eslint.js"),
             "--format", "json", "--no-warn-ignored", str(file)], cwd=ts_root, timeout=180)
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        return [], f"eslint rc={r.rc}: {(r.stdout + r.stderr).strip()[:300]}"
    diags = []
    for f in data:
        for m in f.get("messages", []):
            if m.get("fatal") or not m.get("ruleId"):
                return [], f"eslint fatal: {m.get('message', '')[:300]}"
            diags.append({"file": Path(f["filePath"]).name, "line": m["line"], "code": m["ruleId"]})
    return diags, None


MYPY_LINE = re.compile(r"^(?P<file>[^:\n]+):(?P<line>\d+): error: .*\[(?P<code>[a-z0-9-]+)\]\s*$", re.M)


def mypy(python: str, file: Path, extra: list[str]):
    r = run([python, "-m", "mypy", "--strict", "--no-incremental", "--show-error-codes",
             "--no-error-summary", *extra, file.name], cwd=file.parent, timeout=300)
    diags = [{"file": Path(m["file"]).name, "line": int(m["line"]), "code": m["code"]}
             for m in MYPY_LINE.finditer(r.stdout)]
    if r.rc not in (0, 1) or (r.rc == 1 and not diags):
        return diags, f"mypy rc={r.rc}: {(r.stdout + r.stderr).strip()[:300]}"
    return diags, None


def pyright(file: Path, version: str, strict: bool = True):
    cfg = file.parent / "pyrightconfig.json"
    cfg.write_text(json.dumps({"typeCheckingMode": "strict" if strict else "standard"}), encoding="utf-8")
    try:
        r = run([which("npx"), "--yes", f"pyright@{version}", "--outputjson", str(file.name)],
                cwd=file.parent, timeout=300)
    finally:
        cfg.unlink(missing_ok=True)
    try:
        data = json.loads(r.stdout)
    except json.JSONDecodeError:
        return [], f"pyright rc={r.rc}: {(r.stdout + r.stderr).strip()[:300]}"
    diags = [{"file": Path(d["file"]).name, "line": d["range"]["start"]["line"] + 1,
              "code": d.get("rule") or "error"}
             for d in data.get("generalDiagnostics", []) if d.get("severity") == "error"]
    return diags, None
