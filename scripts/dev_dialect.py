"""Build a rustc numerical preview from the executable text of the Rattle kernels.

This intentionally accepts only the current top-level scalar function layout.
Nothing generated here is consumed by the proof or native build.
"""
import argparse
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]
FUNCTION = re.compile(
    r"^(?P<inline>#\[inline(?:\((?:always|never)\))?\]\n)"
    r"(?P<total>#\[total\]\n)?"
    r"(?P<signature>pub fn (?P<name>\w+)\([^{}\n]*\)(?:\n   )? -> [\w(), ]+\n)"
    r"(?:    ensures(?: \w+)? \{ [^{}\n]+ \}\n)+"
    r"(?P<body>^\{\n(?:^[^\n]*\n)*?^\}$)", re.MULTILINE,
)


def functions(source):
    """Return unmodified function signatures and bodies for development testing."""
    if "/*" in source or re.search(r'^[^/\n]*"', source.replace('#![targets("x86_64-linux")]', ""), re.M):
        raise ValueError("unsupported literal or block comment in a preview module")
    matches = list(FUNCTION.finditer(source))
    names = re.findall(r"^pub fn (\w+)\(", source, re.MULTILINE)
    if not matches or names != [m["name"] for m in matches] or len(set(names)) != len(names):
        raise ValueError("expected one contracted definition per top-level kernel")
    if "#![total]" not in source.splitlines() and any(not m["total"] for m in matches):
        raise ValueError("expected total kernels")
    return "\n\n".join(m["inline"] + m["signature"] + m["body"] for m in matches)


def render(root):
    return "\n\n".join(functions((root / crate / "src/lib.rt").read_text())
                        for crate in ("kernel", "gaussian", "physics")) + "\n"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    path = parser.parse_args().directory / "kernels.rs"
    source = render(ROOT)
    with path.open("x") as stream:
        stream.write(source)
