"""Check Vina contact decomposition against exact rational surface distances."""
from fractions import Fraction as Q
import math
import random
import subprocess

from bench.check_alignment import floating, word


def check(row, words):
    d, h, a, aromatic, e, s = row
    x, H, A, E, S = map(Q, (d, h, a, e, s))
    # Slopes at the two kinks use the constant branch.
    v = min(Q(1), max(Q(0), Q(3, 2) - x))
    g = Q(-1) if Q(1, 2) < x < Q(3, 2) else Q(0)
    coeff = H + (A if aromatic else 0)
    exact = (v, g, H*v, A*v if aromatic else Q(0), E + coeff*v, S + coeff*g)
    V, G = float(v), float(g)
    factor = h + (a if aromatic else 0.)
    ordered = (V, G, h*V, a*V if aromatic else 0., e + factor*V, s + factor*G)
    if tuple(words) != tuple(map(word, ordered)):
        raise ValueError(f"wrong contact fields for {row}: {words}")
    errors = tuple(abs(Q(floating(n)) - q) for n, q in zip(words, exact, strict=True))
    if any(err > Q(1, 2**p) for err, p in zip(errors, (42, 42, 41, 41, 40, 40), strict=True)):
        raise ValueError(f"contact bound exceeded for {row}: {errors}")
    return errors


def cases():
    for knot in (.5, 1.5):
        for d in (math.nextafter(knot, 0.), knot, math.nextafter(knot, 2.)):
            for h, a in ((-1., 1.), (1., 1.), (-.042773, .03834), (-0., 0.), (5e-324, -5e-324)):
                for e, s in ((-0., -0.), (-64., 256.), (64., -256.)):
                    for aromatic in (False, True):
                        yield d, h, a, aromatic, e, s
    rng = random.Random(1234567)
    for i in range(2048):
        d = rng.uniform(-6., 6.) if i % 2 else rng.uniform(.5, 1.5)
        yield d, rng.uniform(-1., 1.), rng.uniform(-1., 1.), bool(i & 2), rng.uniform(-64., 64.), rng.uniform(-256., 256.)


def request(row):
    d, h, a, aromatic, e, s = row
    return f"hydrophobic {int(aromatic)} " + " ".join(str(word(x)) for x in (d, h, a, e, s)) + "\n"


def validate(executable):
    rows = list(cases())
    proc = subprocess.run([executable], input="".join(map(request, rows)), text=True,
                          capture_output=True, timeout=60, check=True)
    maxima = [Q(0)] * 6
    for row, line in zip(rows, proc.stdout.splitlines(), strict=True):
        maxima = list(map(max, maxima, check(row, tuple(map(int, line.split())))))
    invalid = ["hydrophobic 2 0 0 0 0 0\n", "hydrophobic 0 0 0 0 0\n", "hydrophobic 1 0 0 0 0 0 0\n"]
    for i, limit in ((0, 6.), (1, 1.), (2, 1.), (4, 64.), (5, 256.)):
        for x in (math.nextafter(limit, math.inf), -math.nextafter(limit, math.inf), math.nan, math.inf):
            row = [0., 0., 0., False, 0., 0.]
            row[i] = x
            invalid.append(request(row))
    for payload in invalid:
        bad = subprocess.run([executable], input=payload, text=True, capture_output=True, timeout=15)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError(f"unexpected acceptance of {payload}")
    names = ("value", "slope", "hydrophobic", "aromatic", "energy", "radial")
    return dict(cases=len(rows), rejected=len(invalid), max_abs=dict(zip(names, map(float, maxima), strict=True)))
