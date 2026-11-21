# Negative control: every tool must report nothing for this file.
def ident(s: str) -> str:
    return s


ident("x")  # @boundary
