"""Audit the Cartesian radius against rational squared distances, without a fitted tolerance."""
from fractions import Fraction as Q
import math
import random
import subprocess

from bench.check_alignment import floating, word
from bench.check_radius import verify as check_sqrt


def cases():
    for x in (0., -0., 5e-324, 2.**-538, 2.**-537, 2.**-511, math.nextafter(1., 0.),
              1., 8., math.nextafter(1022., 0.), 1022., math.nextafter(1022., math.inf), 16384.):
        yield x, -x, x, x, -x, x
        yield x, 0., -0., 0., -0., 0.
        yield x, x, x, -x, -x, -x
        yield x, -x, x, math.nextafter(x, 0.), -x, math.nextafter(x, 0.)
    rng = random.Random(78204)
    for scale in (1.e-160, 1.e-12, 1., 256., 16384.):
        for _ in range(256):
            yield tuple(rng.uniform(-scale, scale) for _ in range(6))


def inspect(row, line):
    sb, rb = map(int, line.split())
    s = floating(sb)
    x, y, z = (a-b for a, b in zip(row[:3], row[3:], strict=True))
    if word(x*x+y*y+z*z) != sb:
        raise ValueError("squared distance arithmetic order")
    q = sum((Q(a)-Q(b))**2 for a, b in zip(row[:3], row[3:], strict=True))
    if abs(Q(s)-q) > q / 2**49 + Q(1, 2**95):
        raise ValueError("squared distance envelope")
    if q > 1022**2:
        return False
    check_sqrt(s, rb)
    r = Q(floating(rb))
    e = Q(1, 2**38)
    if not max(r-e, Q(0))**2 <= q <= (r+e)**2:
        raise ValueError("Cartesian radius")
    return True


def request(row):
    return "norm " + " ".join(map(str, map(word, row))) + "\n"


def check(binary, *, pass_fds=()):
    rows = list(cases())
    result = subprocess.run([binary], input="".join(map(request, rows)), timeout=30,
                            capture_output=True, text=True, check=True, pass_fds=pass_fds)
    checked = sum(inspect(row, line) for row, line in zip(rows, result.stdout.splitlines(), strict=True))
    for x in (math.nextafter(16384., math.inf), -math.inf, math.nan):
        invalid = subprocess.run([binary], input=request((0., 0., 0., 0., x, 0.)),
                                 capture_output=True, text=True, timeout=10, pass_fds=pass_fds)
        if invalid.returncode != 2 or invalid.stdout:
            raise ValueError("invalid Cartesian input accepted")
    return dict(squared=len(rows), radius=checked)
