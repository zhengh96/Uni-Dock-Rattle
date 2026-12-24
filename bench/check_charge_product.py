"""Independently bound the two charge products, including binary64 subnormals."""
from fractions import Fraction as Q
import itertools
import math
import random
import subprocess

from bench.check_alignment import floating, word

BUDGETS = Q(1, 2**49), Q(1, 2**48)


def check(row, words):
    x, y, scale, charged = row
    p = x*y
    expected = p, p*(scale if charged else 1.)
    if tuple(words) != tuple(map(word, expected)):
        raise ValueError(f"charge product order or sign differs at {row}")
    raw = Q(x)*Q(y)
    ideals = raw, raw*Q(scale) if charged else raw
    values = tuple(Q(floating(u)) for u in words)
    errors = tuple(abs(v-t) for v, t in zip(values, ideals, strict=True))
    if max(map(abs, values)) > 16 or any(e > b for e, b in zip(errors, BUDGETS, strict=True)):
        raise ValueError(f"charge preparation exceeds pair limits at {row}")
    return errors


def cases():
    signs = (False, True)
    values = (0., -0., 5e-324, -5e-324, 2.**-537, -.75, 2., -4., math.nextafter(4., 0.), 4.)
    scales = (-1., -.5, -0., 0., 5e-324, .65, math.nextafter(1., 0.), 1.)
    yield from itertools.product(values, values, scales, signs)
    rng = random.Random(1234567)
    for i in range(2048):
        yield rng.uniform(-4., 4.), rng.uniform(-4., 4.), rng.uniform(-1., 1.), bool(i & 1)


def request(row):
    return f"charge_product {int(row[3])} " + " ".join(str(word(x)) for x in row[:3]) + "\n"


def validate(executable):
    rows = list(cases())
    result = subprocess.run([executable], input="".join(map(request, rows)), text=True,
                            capture_output=True, check=True, timeout=60)
    maxima = [Q(0), Q(0)]
    for row, line in zip(rows, result.stdout.splitlines(), strict=True):
        maxima = list(map(max, maxima, check(row, tuple(map(int, line.split())))))
    invalid = ["charge_product 1 0 0\n", "charge_product 1 0 0 0 0\n", "charge_product 2 0 0 0\n"]
    for i, limit in enumerate((4., 4., 1.)):
        for value in (math.nan, math.inf, -math.inf, math.nextafter(limit, math.inf), -math.nextafter(limit, math.inf)):
            row = [1., 1., .5, False]
            row[i] = value
            invalid.append(request(row))
    for payload in invalid:
        result = subprocess.run([executable], input=payload, text=True, capture_output=True, timeout=10)
        if result.returncode != 2 or result.stdout:
            raise ValueError(f"unexpected input acceptance at {payload}")
    return dict(cases=len(rows), rejected=len(invalid), raw=float(maxima[0]), scaled=float(maxima[1]))
