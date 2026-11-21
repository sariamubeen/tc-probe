"""Shared instrumentation for the Python cases (mirror of cases/ts/src/lib/sink.ts)."""
import json
import sys

SINK = []


def sink(label, value):
    SINK.append({"label": label, "type": type(value).__name__,
                 "isArray": isinstance(value, list), "value": value})


def describe(error):
    if error is None:
        return None
    return {"name": type(error).__name__, "message": str(error)[:500]}


def report(result, error, **extra):
    line = {"sink": SINK, "result": result, "error": describe(error)}
    line.update(extra)
    sys.stdout.write(json.dumps(line, default=repr) + "\n")


def wrap(variant, func):
    """Apply one runtime defense to func. Returns (wrapped, na_reason)."""
    if variant == "baseline":
        return func, None
    if variant == "pydantic":
        import pydantic
        deco = getattr(pydantic, "validate_call", None) or getattr(pydantic, "validate_arguments", None)
        if deco is None:
            return None, "neither validate_call nor validate_arguments exists"
        return deco(func), None
    if variant == "beartype":
        from beartype import beartype
        return beartype(func), None
    if variant == "typeguard":
        from typeguard import typechecked
        return typechecked(func), None
    raise SystemExit(f"unknown variant {variant}")
