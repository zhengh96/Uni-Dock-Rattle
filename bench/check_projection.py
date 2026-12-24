"""Independent rational Cartesian target and ordered IEEE words for radial projection."""
from fractions import Fraction as Q
import math
import random
import subprocess

from bench.check_alignment import floating, word


MIN_RADIUS = 2.**-537
SCALED = Q(1, 2**40)
AXIS = Q(1, 2**38)


def check(row, words):
    r, g, *d = row
    if not r:
        if tuple(words) != (0, 0, 0, 0):
            raise ValueError("coincident points require positive zero")
        return Q(0), Q(0)
    k = g / r
    expected = (k, *(k*v for v in d))
    if tuple(words) != tuple(map(word, expected)):
        raise ValueError(f"changed Cartesian projection for {row}")
    factor, *out = map(lambda w: Q(floating(w)), words)
    discrepancy = abs(factor*Q(r) - Q(g))
    axis = max(abs(u - Q(g)*Q(x)/Q(r)) for u, x in zip(out, d, strict=True))
    if discrepancy > SCALED or axis > AXIS:
        raise ValueError(f"radial projection exceeds its bound for {row}")
    return discrepancy, axis


def cases():
    for r in (0., -0.):
        yield r, -4096., 0., -0., 5e-324
        yield r, 4096., -1., 1., -1.
    rng = random.Random(77237)
    # Cover every admissible exponent, including tiny gradients with zero quotients.
    for exponent in range(-537, 4):
        for r in (2.**exponent, min(8., 1.5*2.**exponent)):
            for g in (4096., -4096., -0., -5e-324, rng.uniform(-4096., 4096.)):
                yield r, g, 2*r, -2*r, rng.uniform(-r, r)
    yield 3*MIN_RADIUS, 1., MIN_RADIUS, 2*MIN_RADIUS, -MIN_RADIUS
    yield 5., 1., 3., -4., 0.
    for _ in range(1024):
        r = rng.uniform(MIN_RADIUS, 8.)
        yield r, rng.uniform(-4096., 4096.), *(rng.uniform(-2*r, 2*r) for _ in range(3))


def request(row):
    return "projection " + " ".join(str(word(x)) for x in row) + "\n"


def invalid_rows():
    yield "projection 0 0 0 0\n"
    yield "projection 0 0 0 0 0 0\n"
    for i, limit in enumerate((8., 4096., 2., 2., 2.)):
        for x in (math.nan, -math.inf, math.inf, math.nextafter(limit, math.inf), -math.nextafter(limit, math.inf)):
            row = [1., 0., 0., 0., 0.]
            row[i] = x
            yield request(row)
    for r in (-5e-324, 5e-324, math.nextafter(MIN_RADIUS, 0.)):
        yield request((r, 1., 0., 0., 0.))


def validate(executable, *, pass_fds=()):
    rows = list(cases())
    proc = subprocess.run([executable], pass_fds=pass_fds, input="".join(map(request, rows)), text=True,
                          capture_output=True, timeout=60, check=True)
    scaled = axis = Q(0)
    for row, line in zip(rows, proc.stdout.splitlines(), strict=True):
        first, second = check(row, tuple(map(int, line.split())))
        scaled, axis = max(scaled, first), max(axis, second)
    invalid = list(invalid_rows())
    for payload in invalid:
        result = subprocess.run([executable], pass_fds=pass_fds, input=payload, text=True, capture_output=True, timeout=15)
        if result.returncode != 2 or result.stdout:
            raise ValueError(f"unexpected acceptance of {payload}")
    return dict(cases=len(rows), rejected=len(invalid), scaled=float(scaled), axis=float(axis))
