"""Compare the represented hydrogen-bond switch and both partial derivatives."""
from fractions import Fraction as Q
import math
import random
import subprocess

from bench.check_alignment import floating, word

LOWER = Q(-3152519739159347, 4503599627370496)
BOUNDS = (6., 1., 1., 128., 512.)


def target(row):
    d, w, c, e, s = map(Q, row)
    v = min(Q(1), max(Q(0), d / LOWER))
    g = 1 / LOWER if LOWER < d < 0 else Q(0)
    return v, g, w*v, w*v*c, e + w*v*c, s + w*g*c


def check(row, words):
    _, w, c, e, s = row
    exact = target(row)
    v, g = map(float, exact[:2])
    angular = w*v
    term = angular*c
    ordered = (v, g, angular, term, e + term, s + w*g*c)
    if tuple(words) != tuple(map(word, ordered)):
        raise ValueError(f"wrong hydrogen-bond fields for {row}: {words}")
    errors = tuple(abs(Q(floating(n)) - q) for n, q in zip(words, exact, strict=True))
    for err, p in zip(errors, (42, 42, 41, 41, 41, 41), strict=True):
        if err > Q(1, 2**p):
            raise ValueError(f"hydrogen-bond bound exceeded for {row}: {errors}")
    return errors


def cases():
    for knot in (float(LOWER), -.35, -0., 0.):
        for d in (math.nextafter(knot, -math.inf), knot, math.nextafter(knot, math.inf)):
            for w, c in ((-.587439, 1.), (-.767, .375), (-.791096, 0.), (1., -1.),
                         (-0., -0.), (-5e-324, .5), (-1., 5e-324)):
                for e, s in ((-0., -0.), (-128., 512.), (128., -512.)):
                    yield d, w, c, e, s
    rng = random.Random(77237)
    for i in range(2048):
        d = rng.uniform(-6., 6.) if i % 2 else rng.uniform(-.7, 0.)
        yield (d, *(rng.uniform(-b, b) for b in BOUNDS[1:]))


def request(row):
    return "hbond " + " ".join(str(word(x)) for x in row) + "\n"


def validate(executable):
    rows = list(cases())
    proc = subprocess.run([executable], input="".join(map(request, rows)), text=True,
                          capture_output=True, timeout=60, check=True)
    maxima = [Q(0)] * 6
    for row, line in zip(rows, proc.stdout.splitlines(), strict=True):
        maxima = list(map(max, maxima, check(row, tuple(map(int, line.split())))))
    invalid = ["hbond 0 0 0 0\n", "hbond 0 0 0 0 0 0\n"]
    for i, bound in enumerate(BOUNDS):
        for x in (math.nextafter(bound, math.inf), -math.nextafter(bound, math.inf), math.nan, math.inf):
            row = [0.] * 5
            row[i] = x
            invalid.append(request(row))
    for payload in invalid:
        bad = subprocess.run([executable], input=payload, text=True, capture_output=True, timeout=15)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError(f"unexpected acceptance of {payload}")
    names = ("value", "slope", "angular", "component", "energy", "radial")
    return dict(cases=len(rows), rejected=len(invalid), max_abs=dict(zip(names, map(float, maxima), strict=True)))
