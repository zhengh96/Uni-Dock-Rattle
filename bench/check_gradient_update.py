"""Ordered binary64 comparison and exact per-axis chain-rule error."""
from fractions import Fraction as Q
import itertools
import math
import random
import subprocess

from bench.check_alignment import floating, word


LIMITS = (2.**30, 8193., 3., 2.**24)
BOUND = Q(1, 2**22) + Q(1, 2**28)
# Both sums tie down. The exact product is 31*2^-80 above its rounded value.
TIES = (2.**30, 2.**-23, math.nextafter(2., 3.), 2.**23 + 31*2.**-29, True)


def check(row, words):
    old, radial, angular, derivative, enabled = row
    base = old + radial if enabled else old
    term = angular * derivative if angular else 0.
    total = base + term if angular else base
    if tuple(words) != tuple(map(word, (base, term, total))):
        raise ValueError(f"changed gradient evaluation order or sign at {row}")
    ideal = Q(old) + (Q(radial) if enabled else 0) + Q(angular)*Q(derivative)
    error = abs(Q(floating(words[2])) - ideal)
    if error > BOUND:
        raise ValueError(f"gradient step exceeds its rational budget at {row}")
    return error


def cases():
    yield TIES
    yield 2.**30, 2.**-23, 1., 2.**-23, True
    for enabled in (False, True):
        edges = [(0., -0., 5e-324, -5e-324, x, -x) for x in LIMITS]
        for row in itertools.product(*edges):
            yield *row, enabled
        rng = random.Random(32904)
        for _ in range(2048):
            yield *(rng.uniform(-x, x) for x in LIMITS), enabled


def request(row):
    return f"gradient_update {int(row[4])} " + " ".join(str(word(x)) for x in row[:4]) + "\n"


def invalid():
    yield "gradient_update 0 0 0 0\n"
    yield "gradient_update 0 0 0 0 0 0\n"
    yield "gradient_update 2 0 0 0 0\n"
    for i, limit in enumerate(LIMITS):
        outside = math.nextafter(limit, math.inf)
        for bad in (math.nan, math.inf, -math.inf, outside, -outside):
            row = [0., 0., 0., 0., True]
            row[i] = bad
            yield request(row)


def validate(executable, *, pass_fds=()):
    rows = list(cases())
    proc = subprocess.run([executable], pass_fds=pass_fds, input="".join(map(request, rows)), text=True,
                          capture_output=True, timeout=60, check=True)
    maximum = Q(0)
    excess = 0
    for row, response in zip(rows, proc.stdout.splitlines(), strict=True):
        error = check(row, tuple(map(int, response.split())))
        excess += error > Q(1, 2**22)
        maximum = max(maximum, error)
    rejected = list(invalid())
    for payload in rejected:
        bad = subprocess.run([executable], pass_fds=pass_fds, input=payload, text=True, capture_output=True, timeout=15)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError(f"unexpected acceptance of {payload}")
    return dict(cases=len(rows), rejected=len(rejected), above_two_sums=excess, max_step=str(maximum))
