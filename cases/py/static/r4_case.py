# Static view of Listing 1 in Python. Diagnostics count only on lines marked @boundary.
import json


def foo(username: str) -> str:
    secret = {"admin": "secret", "Alice": "foo"}
    if username != "admin":
        return secret[username]
    raise PermissionError("Not allowed")


data = json.loads('{"name": ["admin"]}')  # @boundary
foo(data["name"])  # @boundary
