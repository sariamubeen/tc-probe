"""Unit tests: every classifier branch on synthetic observations with known answers."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "harness"))

import classify as c  # noqa: E402

S = lambda t, v: [{"label": "x", "type": t, "isArray": isinstance(v, list), "value": v}]  # noqa: E731
OK = {"sink": S("string", "Alice"), "result": "foo", "error": None}
BLOCKED = {"sink": [], "result": None, "error": {"name": "Error", "message": "Not allowed"}}


def value(attack, defended=False):
    return c.value_row({"ok": OK, "blocked": BLOCKED, "attack": attack}, defended)


def test_value_bypass():
    assert value({"sink": S("object", ["admin"]), "result": "secret", "error": None})["outcome"] == "P"


def test_value_crash():
    v = value({"sink": S("list", ["admin"]), "result": None, "error": {"name": "TypeError", "message": "unhashable"}})
    assert v["outcome"] == "X"


def test_value_rejected_needs_defense():
    att = {"sink": [], "result": None, "error": {"name": "ValidationError", "message": "bad"}}
    assert value(att, defended=True)["outcome"] == "R"
    assert value(att, defended=False)["outcome"] == "X"


def test_value_coerced():
    assert value({"sink": S("string", "admin"), "result": None, "error": None})["outcome"] == "C"


def test_value_invalid_controls():
    bad_ok = c.value_row({"ok": {**OK, "result": "nope"}, "blocked": BLOCKED, "attack": OK}, False)
    assert not bad_ok["valid"] and bad_ok["outcome"] is None
    unblocked = c.value_row({"ok": OK, "blocked": OK, "attack": OK}, False)
    assert not unblocked["valid"]


def test_value_na():
    assert value({"na": "no api"})["outcome"] == "NA"


P_OK = {"result": {"a": {"b": 1}}, "error": None, "polluted": False}
P_BLOCK = {"result": None, "error": {"name": "Error", "message": "blocked"}, "polluted": False}


def test_proto():
    assert c.proto_row({"ok": P_OK, "blocked": P_BLOCK, "attack": {"error": None, "polluted": True}})["outcome"] == "P"
    assert c.proto_row({"ok": P_OK, "blocked": P_BLOCK, "attack": P_BLOCK})["outcome"] == "R"
    assert not c.proto_row({"ok": P_OK, "blocked": {"polluted": True, "error": None}, "attack": P_BLOCK})["valid"]
    lib = c.proto_row({"ok": P_OK, "blocked": {"polluted": True, "error": None}, "attack": P_BLOCK},
                      require_blocked_control=False)
    assert lib["valid"] and lib["outcome"] == "R"


H_OK = {"status": 200, "sink": S("string", "WebApp"), "error": None}
H_BLOCK = {"status": 400, "sink": S("string", "foo"), "error": None}


def http(attack):
    return c.http_row({"ok": H_OK, "blocked": H_BLOCK, "attack": attack})


def test_http():
    assert http({"status": 500, "sink": S("object", ["foo"]), "error": None})["outcome"] == "X"
    assert http({"status": 400, "sink": [], "error": None})["outcome"] == "R"
    assert http({"status": 422, "sink": [], "error": None})["outcome"] == "R"
    assert http({"status": 400, "sink": S("string", "foo"), "error": None})["outcome"] == "C"
    assert not http({"status": None, "sink": [], "error": {"name": "Error", "message": "boot"}})["valid"]
    assert not http({"status": 200, "sink": [], "error": None})["valid"]


def test_path():
    ok = {"sink": S("string", "r"), "result": "/srv/files/r", "error": None, "escapes": False}
    bl = {"sink": [], "error": {"name": "Error", "message": "blocked"}}
    esc = {"sink": S("object", ["../x"]), "result": "/etc/passwd", "error": None, "escapes": True}
    inside = {**esc, "escapes": False, "result": "/srv/files/x"}
    assert c.path_row({"ok": ok, "blocked": bl, "attack": esc}, False)["outcome"] == "P"
    assert "inside" in c.path_row({"ok": ok, "blocked": bl, "attack": inside}, False)["consequence"]
    assert c.path_row({"ok": ok, "blocked": bl, "attack": bl}, True)["outcome"] == "R"


def test_static():
    lines = {10, 11}
    pos = [{"line": 5, "code": "TS2345"}]
    exp = {"TS2345", "TS18046"}
    assert c.static_cell([{"line": 11, "code": "TS18046"}], pos, [], lines, {5}, exp)["outcome"] == "S"
    assert c.static_cell([], pos, [], lines, {5}, exp)["outcome"] == "P"
    assert not c.static_cell([], [], [], lines, {5}, exp)["valid"]                      # positive control silent
    assert not c.static_cell([], pos, [{"line": 1, "code": "TS1"}], lines, {5}, exp)["valid"]  # dirty negative control
    assert not c.static_cell([{"line": 3, "code": "TS7053"}], pos, [], lines, {5}, exp)["valid"]  # unexpected diag
    assert not c.static_cell([], pos, [], lines, {5}, exp, tool_failed="boom")["valid"]
    assert c.static_cell([], [], [], lines, {5}, exp, lib_only_errors=True)["outcome"] == "NA"


def test_path_exact_vs_mangled():
    ok = {"sink": S("string", "r"), "result": "/srv/files/r", "error": None, "escapes": False}
    bl = {"sink": [], "error": {"name": "Error", "message": "blocked"}}
    exact = {"sink": S("object", ["../x"]), "result": "/etc/passwd", "error": None, "escapes": True}
    mangled = {**exact, "result": "/etc/passwd']"}
    assert "exact target" in c.path_row({"ok": ok, "blocked": bl, "attack": exact}, False)["consequence"]
    assert "mangled" in c.path_row({"ok": ok, "blocked": bl, "attack": mangled}, False)["consequence"]
