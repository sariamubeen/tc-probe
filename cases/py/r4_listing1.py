"""Listing 1 of Troppmann et al. ported to Python.
Usage: python r4_listing1.py <baseline|pydantic|beartype|typeguard> <json>"""
import json
import sys

from _common import report, sink, wrap


def foo(username: str) -> str:
    secret = {"admin": "secret", "Alice": "foo"}
    # Input validation
    if username != "admin":
        sink("secret[username]", username)
        return secret[username]
    raise PermissionError("Not allowed")


def main():
    variant, body = sys.argv[1], sys.argv[2]
    f, na = wrap(variant, foo)
    if na:
        report(None, None, na=na)
        return
    try:
        report(f(json.loads(body)["name"]), None)
    except Exception as e:  # noqa: BLE001 - every outcome is data
        report(None, e)


main()
