"""Check signed components as well as the norm on one pinned native numeric probe."""
from fractions import Fraction
import subprocess

from bench import check_norm, check_numeric


def inspect(row, words):
    expected = check_numeric.staged(row)[:4]
    if len(words) != 21 or tuple(words[:4]) != tuple(map(check_numeric.bits, expected)):
        raise ValueError("wrong signed difference or squared distance")
    exact = sum((Fraction(a) - Fraction(b))**2 for a, b in zip(row[:3], row[3:6], strict=True))
    if abs(Fraction(expected[3]) - exact) > exact / 2**49 + Fraction(1, 2**95):
        raise ValueError("squared distance envelope exceeded")


def check(binary, *, pass_fds):
    rows = list(check_numeric.cases())
    payload = "".join(" ".join(map(str, map(check_numeric.bits, row))) + "\n" for row in rows)
    output = subprocess.run([binary], input=payload, text=True, capture_output=True,
                            timeout=90, check=True, pass_fds=pass_fds)
    for row, line in zip(rows, output.stdout.splitlines(), strict=True):
        inspect(row, tuple(map(int, line.split())))
    return dict(cases=len(rows), norm=check_norm.check(binary, pass_fds=pass_fds))
