"""Check the two actual output tuples against their ordered and real specifications."""
from decimal import Decimal as D, localcontext
import math
import random
import subprocess

from bench.check_alignment import floating, word
from bench.check_repulsion import check as check_repulsion


def check_row(row, words):
    from bench.check_numeric import gaussian_result

    if len(words) != 11 or any(type(i) is not int or not 0 <= i < 2**64 for i in words):
        raise ValueError("expected eleven binary64 words")
    d, a, b, w = row
    gaussian_result(d, a, b, words[:8])
    e, s = (floating(i) for i in words[6:8])
    check_repulsion((d, w, e, s), words[8:])
    actual_e, actual_s = (floating(i) for i in words[9:])
    with localcontext() as ctx:
        ctx.prec = 100
        gap, left, right, weight = map(D, row)
        h = min(gap, D(0))
        z = gap - 3
        p = left * (-4 * gap**2).exp()
        q = right * (-z**2 / 4).exp()
        energy = p + q + weight*h**2
        radial = -8*gap*p - z*q/2 + 2*weight*h
        de, ds = abs(D(actual_e) - energy), abs(D(actual_s) - radial)
        if de > D(2)**-39 + D(2)**-41 or ds > D(2)**-35 + D(2)**-39:
            raise ValueError(f"composed error outside bound at {row}")
    return float(de), float(ds)


def cases():
    for d in (-6., -3., -1., -5e-324, -0., 0., 5e-324, 1., 3., 6.):
        for x in (math.nextafter(d, -math.inf), d, math.nextafter(d, math.inf)):
            if abs(x) <= 6:
                for weights in ((-0.035579, -0.005156, .840245), (-0.0534, -0.0034, .840245),
                                (-0.041677, -0.002722, .840245), (1., -1., -1.),
                                (-1., 1., 1.), (-0., 0., 0.)):
                    yield x, *weights
    rng = random.Random(77237)
    for _ in range(512):
        yield tuple(rng.uniform(-x, x) for x in (6., 1., 1., 1.))


def request(row):
    return "pair " + " ".join(str(word(x)) for x in row) + "\n"


def validate(executable):
    rows = list(cases())
    result = subprocess.run([executable], input="".join(map(request, rows)), text=True,
                            capture_output=True, check=True, timeout=90)
    maxima = [0., 0.]
    for row, line in zip(rows, result.stdout.splitlines(), strict=True):
        maxima = list(map(max, maxima, check_row(row, tuple(map(int, line.split())))))
    invalid = ["pair 0 0 0\n", "pair 0 0 0 0 0\n"]
    for i, limit in enumerate((6., 1., 1., 1.)):
        for x in (math.nextafter(limit, math.inf), -math.nextafter(limit, math.inf),
                  math.nan, math.inf):
            values = [0.] * 4
            values[i] = x
            invalid.append(request(values))
    for row in invalid:
        bad = subprocess.run([executable], input=row, text=True, capture_output=True, timeout=15)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError("invalid pair accepted")
    return dict(cases=len(rows), rejected=len(invalid), max_energy=maxima[0], max_slope=maxima[1])
