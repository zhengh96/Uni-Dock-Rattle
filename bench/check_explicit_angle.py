"""Check the explicit-hydrogen cosine switch at the represented endpoints."""
from fractions import Fraction
import math
import random
import subprocess

from bench.check_reduction import word


SPAN = Fraction(6899914909066481, 2**53)


def cases():
    for point in (-float(SPAN), -0.0, 0.0):
        yield from (math.nextafter(point, -math.inf), point, math.nextafter(point, math.inf))
    yield from (-2.0, -1.0, -float(SPAN)/2, 1.0, 2.0)
    rng = random.Random(2741)
    for _ in range(1024):
        yield rng.uniform(-float(SPAN), 0.0)


def target(c):
    x = Fraction(c)
    if x <= -SPAN:
        return Fraction(1), Fraction(0)
    if x >= 0:
        return Fraction(0), Fraction(0)
    return -x / SPAN, -1 / SPAN


def validate(executable, *, pass_fds=()):
    rows = list(cases())
    payload = "".join(f"explicit_angle {word(c)}\n" for c in rows)
    proc = subprocess.run([executable], input=payload, text=True, capture_output=True,
                          timeout=60, check=True, pass_fds=pass_fds)
    maximum = Fraction(0)
    for c, line in zip(rows, proc.stdout.splitlines(), strict=True):
        ideal = target(c)
        want = tuple(float(v) for v in ideal)
        if tuple(map(int, line.split())) != tuple(map(word, want)):
            raise ValueError(f"incorrect direction response at {c.hex()}")
        maximum = max(maximum, *(abs(Fraction(r) - v) for r, v in zip(want, ideal, strict=True)))
    if maximum > Fraction(1, 2**42):
        raise ValueError("explicit direction exceeded its switch budget")
    bad = ["", "0 0", *(str(word(x)) for x in (math.inf, -math.inf, math.nan,
                                               math.nextafter(2., 3.), math.nextafter(-2., -3.)))]
    for value in bad:
        run = subprocess.run([executable], input=f"explicit_angle {value}\n", text=True,
                             capture_output=True, timeout=10, pass_fds=pass_fds)
        if run.returncode != 2 or run.stdout:
            raise ValueError("invalid angle input accepted")
    return dict(cases=len(rows), rejected=len(bad), max_error=float(maximum))
