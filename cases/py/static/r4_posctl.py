# Positive control: a direct ill-typed call must be rejected.
def foo(username: str) -> str:
    return username


foo(["admin"])  # @boundary
