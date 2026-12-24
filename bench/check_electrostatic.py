"""Exact rational reference for the switched Vina charge term and radial partial."""
from fractions import Fraction as Q
import math
import random
import subprocess

from bench.check_alignment import floating, word

LIMITS = (8., 1., 16., 256., 1024.)
BUDGETS = (Q(1, 2**42), Q(1, 2**42), 0, Q(1, 2**36), Q(1, 2**40), Q(1, 2**31), Q(1, 2**31), Q(1, 2**29))


def target(row):
    r, w, q, e, s = map(Q, row)
    c = max(Q(1), r)
    v = min(Q(1), max(Q(0), (8-r)/2))
    g = Q(-1, 2) if 6 < r < 8 else Q(0)
    # Differentiate the reciprocal dielectric directly at fixed q.
    inv = 1 / (4*c*c)
    rate = Q(0) if r < 1 else -1 / (2*r**3)
    scale = 332*w*q
    term = scale * inv * v
    decay = Q(0) if r < 1 else 2*v/c
    return v, g, c, scale*inv, decay, term, e+term, s + scale*(rate*v + inv*g)


def check(row, words):
    r, w, q, e, s = row
    exact = target(row)
    v, g, c = map(float, exact[:3])
    a = (83.*w*q) / (c*c)
    z = 0. if r < 1 else 2.*v/c
    ordered = (v, g, c, a, z, a*v, e + a*v, s + a*(g-z))
    if tuple(words) != tuple(map(word, ordered)):
        raise ValueError(f"incorrect switched charge result for {row}: {words}")
    errors = tuple(abs(Q(floating(n))-y) for n, y in zip(words, exact, strict=True))
    if any(x > limit for x, limit in zip(errors, BUDGETS, strict=True)):
        raise ValueError(f"charge error outside budget for {row}: {errors}")
    return errors


def cases():
    for knot in (-0., 0., 1., 6., 8.):
        for r in (math.nextafter(knot, -math.inf), knot, math.nextafter(knot, math.inf)):
            if 0 <= r <= 8:
                for w, q in ((1., 16.), (-1., 16.), (.125, -.375), (.5, -5e-324), (-0., -0.)):
                    for e, s in ((256., -1024.), (-256., 1024.), (-0., -0.)):
                        yield r, w, q, e, s
    rng = random.Random(77237)
    for i in range(2048):
        r = rng.uniform(6., 8.) if i % 2 else rng.uniform(0., 8.)
        yield (r, *(rng.uniform(-limit, limit) for limit in LIMITS[1:]))


def request(row):
    return "electrostatic " + " ".join(str(word(x)) for x in row) + "\n"


def validate(executable):
    rows = list(cases())
    proc = subprocess.run([executable], input="".join(map(request, rows)), text=True,
                          capture_output=True, timeout=60, check=True)
    maxima = [Q(0)] * 8
    for row, line in zip(rows, proc.stdout.splitlines(), strict=True):
        maxima = list(map(max, maxima, check(row, tuple(map(int, line.split())))))
    invalid = ["electrostatic 0 0 0 0\n", "electrostatic 0 0 0 0 0 0\n", request((-5e-324, 0., 0., 0., 0.))]
    for i, bound in enumerate(LIMITS):
        for x in (math.nextafter(bound, math.inf), -math.nextafter(bound, math.inf), math.nan, math.inf):
            row = [0.] * 5
            row[i] = x
            invalid.append(request(row))
    for payload in invalid:
        bad = subprocess.run([executable], input=payload, text=True, capture_output=True, timeout=15)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError(f"unexpected acceptance of {payload}")
    names = ("value", "slope", "clamped", "amplitude", "decay", "component", "energy", "radial")
    return dict(cases=len(rows), rejected=len(invalid), max_abs=dict(zip(names, map(float, maxima), strict=True)))
