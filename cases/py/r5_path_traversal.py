"""Path-traversal filter that assumes `name` is a str.
Usage: python r5_path_traversal.py <baseline|pydantic|beartype|typeguard> <json>"""
import json
import posixpath
import sys

from _common import report, sink, wrap

ROOT = "/srv/files/"


def resolve_file(name: str) -> str:
    if ".." in name:
        raise PermissionError("blocked: traversal")
    sink("name", name)
    return posixpath.normpath(f"{ROOT}{name}")


def main():
    variant, body = sys.argv[1], sys.argv[2]
    f, na = wrap(variant, resolve_file)
    if na:
        report(None, None, na=na)
        return
    try:
        p = f(json.loads(body)["name"])
        report(p, None, escapes=not p.startswith(ROOT))
    except Exception as e:  # noqa: BLE001
        report(None, e)


main()
