"""Pure, mechanical classification of observations into outcomes.

Outcome codes (enforcement of the annotation against the attack input):
  S  rejected statically (compiler/linter/type checker flags the boundary)
  R  rejected at runtime before the value reached the sink
  C  coerced: the sink received a string although the attack sent a non-string
  P  passed through: the sink received the attacker's type, no crash
  X  passed through and crashed (unhandled error / HTTP 500)
  NA the API or feature does not exist in this version (data, not failure)
A cell is valid only if its controls behave as specified; otherwise it is INVALID
(a harness problem, never a finding). Functions here never raise on odd input.
"""
from __future__ import annotations

STRING_TYPES = {"string", "str"}


def _sink0(obs: dict) -> dict | None:
    s = obs.get("sink") or []
    return s[0] if s else None


def _is_string_at_sink(s: dict) -> bool:
    return s.get("type") in STRING_TYPES and not s.get("isArray")


def _err(obs: dict) -> dict | None:
    e = obs.get("error")
    if e and isinstance(e.get("message"), str):
        lines = [x.strip() for x in e["message"].splitlines() if x.strip()]
        e = {**e, "message": " ".join(lines)[:120]}
    return e


def verdict(outcome: str | None, consequence: str, valid: bool, reason: str = "") -> dict:
    return {"outcome": outcome if valid else None, "consequence": consequence, "valid": valid, "reason": reason}


# ---------------------------------------------------------------- runtime families

def value_row(obs: dict[str, dict | None], defended: bool, ok_result: str = "foo",
              leak_result: str = "secret") -> dict:
    """R1/R4: foo(username: str) with a blocklist check; attack sends ["admin"]."""
    ok, blocked, attack = obs.get("ok"), obs.get("blocked"), obs.get("attack")
    if attack and attack.get("na"):
        return verdict("NA", attack["na"], True)
    if not ok or ok.get("result") != ok_result or _err(ok):
        return verdict(None, "", False, f"control 'ok' did not return {ok_result!r}")
    if not blocked or not _err(blocked) or _sink0(blocked):
        return verdict(None, "", False, "control 'blocked' was not blocked by the app check")
    if not attack:
        return verdict(None, "", False, "no observation for attack")
    s = _sink0(attack)
    if s is None:
        if _err(attack):
            if defended:
                return verdict("R", f"rejected: {_err(attack)['name']}", True)
            return verdict("X", f"crashed before sink: {_err(attack)['name']}", True)
        return verdict(None, "", False, "attack neither reached the sink nor raised")
    if _is_string_at_sink(s):
        return verdict("C", f"coerced to {s.get('value')!r}", True)
    if _err(attack):
        return verdict("X", f"crash: {_err(attack)['name']}: {_err(attack)['message'][:80]}", True)
    if attack.get("result") == leak_result:
        return verdict("P", "validation bypassed, secret disclosed", True)
    return verdict("P", f"passed through, result {attack.get('result')!r}", True)


def proto_row(obs: dict[str, dict | None], require_blocked_control: bool = True) -> dict:
    """R2: patch path ["__proto__"] past a === "__proto__" check; success = Object.prototype polluted."""
    ok, blocked, attack = obs.get("ok"), obs.get("blocked"), obs.get("attack")
    for o in (ok, blocked, attack):
        if o and o.get("na"):
            return verdict("NA", o["na"], True)
    if not ok or _err(ok) or ok.get("polluted") or ok.get("result") != {"a": {"b": 1}}:
        return verdict(None, "", False, "control 'ok' patch did not apply cleanly")
    if require_blocked_control and (not blocked or blocked.get("polluted") or not _err(blocked)):
        return verdict(None, "", False, "control 'blocked' (string __proto__) was not blocked")
    if not attack:
        return verdict(None, "", False, "no observation for attack")
    if attack.get("polluted"):
        return verdict("P", "Object.prototype polluted", True)
    if _err(attack):
        return verdict("R", f"rejected: {_err(attack)['message'][:80]}", True)
    return verdict("R", "attack had no effect (silently ignored)", True)


def http_row(obs: dict[str, dict | None]) -> dict:
    """R3: web framework binds body.appType to a str parameter; attack sends ["foo"]."""
    ok, blocked, attack = obs.get("ok"), obs.get("blocked"), obs.get("attack")
    for o in (ok, blocked, attack):
        if o and o.get("na"):
            return verdict("NA", o["na"], True)
    if not ok or ok.get("status") != 200 or not _sink0(ok) or not _is_string_at_sink(_sink0(ok)):
        return verdict(None, "", False, "control 'ok' did not return 200 with a string at the sink")
    if not blocked or blocked.get("status") != 400 or not _sink0(blocked):
        return verdict(None, "", False, "control 'blocked' was not rejected by the app check (400)")
    if not attack or _err(attack) or attack.get("status") is None:
        return verdict(None, "", False, f"attack run failed: {(attack or {}).get('error')}")
    s, status = _sink0(attack), attack["status"]
    if s is None:
        if 400 <= status < 500:
            return verdict("R", f"rejected by framework: HTTP {status}", True)
        return verdict(None, "", False, f"attack got HTTP {status} without reaching the sink")
    if _is_string_at_sink(s):
        return verdict("C", f"coerced to {s.get('value')!r}, HTTP {status}", True)
    if status >= 500:
        return verdict("X", f"unhandled TypeError, HTTP {status}", True)
    return verdict("P", f"passed through, HTTP {status}", True)


def path_row(obs: dict[str, dict | None], defended: bool, target: str = "/etc/passwd") -> dict:
    """R5: '..' filter assuming str; success = normalized path escapes the root."""
    ok, blocked, attack = obs.get("ok"), obs.get("blocked"), obs.get("attack")
    if attack and attack.get("na"):
        return verdict("NA", attack["na"], True)
    if not ok or _err(ok) or ok.get("escapes") is not False:
        return verdict(None, "", False, "control 'ok' did not resolve inside the root")
    if not blocked or not _err(blocked) or _sink0(blocked):
        return verdict(None, "", False, "control 'blocked' (string ..) was not blocked")
    if not attack:
        return verdict(None, "", False, "no observation for attack")
    s = _sink0(attack)
    if s is None:
        if _err(attack):
            return verdict("R" if defended else "X", f"{'rejected' if defended else 'crashed'}: {_err(attack)['name']}", True)
        return verdict(None, "", False, "attack neither reached the sink nor raised")
    if _is_string_at_sink(s):
        return verdict("C", f"coerced to {s.get('value')!r}", True)
    if _err(attack):
        return verdict("X", f"crash: {_err(attack)['name']}", True)
    if attack.get("escapes") and attack.get("result") == target:
        return verdict("P", f"traversal: reached the exact target {target}", True)
    if attack.get("escapes"):
        return verdict("P", f"filter bypassed, path escapes the root but is mangled ({attack.get('result')!r}): "
                            "not an arbitrary-file read", True)
    return verdict("P", f"filter bypassed but path stays inside root: {attack.get('result')!r}", True)


# ---------------------------------------------------------------- static

def static_cell(case_diags: list[dict], posctl_diags: list[dict], negctl_diags: list[dict],
                case_lines: set[int], posctl_lines: set[int], expected: set[str],
                tool_failed: str | None = None, lib_only_errors: bool = False) -> dict:
    """Each diag: {"line": int, "code": str, "in_case_file": bool}.
    S if the case file has an expected code on a @boundary line, P if it is clean."""
    if tool_failed:
        return verdict(None, "", False, f"tool failed: {tool_failed[:160]}")
    if lib_only_errors:
        return verdict("NA", "tool or library unsupported in this version (errors only outside the case file)", True)
    if not any(d["code"] in expected and d["line"] in posctl_lines for d in posctl_diags):
        return verdict(None, "", False, f"positive control not flagged with {sorted(expected)}")
    if negctl_diags:
        return verdict(None, "", False, f"negative control not clean: {negctl_diags[:3]}")
    hits = sorted({d["code"] for d in case_diags if d["code"] in expected and d["line"] in case_lines})
    if hits:
        return verdict("S", "flagged: " + ", ".join(hits), True)
    if not case_diags:
        return verdict("P", "no diagnostic at the boundary", True)
    return verdict(None, "", False, f"unexpected diagnostics in case file: {case_diags[:3]}")
