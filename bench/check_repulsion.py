"""Vina repulsion on represented binary64 inputs. Distances are in angstroms."""
from fractions import Fraction as Q
import math
import random
import subprocess

from bench.check_alignment import floating, word


def check(row, words):
    d, w, e, s = row
    gap = d if d <= 0. else 0.
    penalty = w * gap * gap
    expected = (penalty, e + penalty, s + (2. * w) * gap)
    if tuple(words) != tuple(map(word, expected)):
        raise ValueError(f"wrong ordered result for {row}: {words}")
    # Real arithmetic with exact rationals, no intermediate rounding.
    x, k, base, slope = map(Q, row)
    h = min(x, Q(0))
    term = k * h**2
    exact = (term, base + term, slope + 2*k*h)
    errors = tuple(abs(Q(floating(a)) - b) for a, b in zip(words, exact, strict=True))
    if any(error > Q(1, 2**p) for error, p in zip(errors, (42, 41, 39), strict=True)):
        raise ValueError(f"out of bounds for {row}: {errors}")
    return errors


def cases():
    for d in (-6., math.nextafter(-6., 0.), -3., -1., -5e-324, -0.,
              0., 5e-324, 1., 6.):
        for w in (-1., -0., 0., .840245, 1.):
            for e, s in ((-0., -0.), (4., -128.), (-4., 128.), (-w, 2*w)):
                yield d, w, e, s
    for k in range(1, 1075):
        yield -(2.**-k), .840245, 0., 0.
    rng = random.Random(1234567)
    for _ in range(1024):
        yield tuple(rng.uniform(-limit, limit) for limit in (6., 1., 4., 128.))


def request(row):
    return "repulsion " + " ".join(str(word(x)) for x in row) + "\n"


def validate(executable, *, pass_fds=()):
    rows = list(cases())
    proc = subprocess.run([executable], pass_fds=pass_fds, input="".join(map(request, rows)), text=True,
                          capture_output=True, timeout=60, check=True)
    maxima = [Q(0)] * 3
    reordered = 0
    for row, line in zip(rows, proc.stdout.splitlines(), strict=True):
        errors = check(row, tuple(map(int, line.split())))
        maxima = list(map(max, maxima, errors))
        d, w, _, _ = row
        if d < 0 and (w*d)*d != w*(d*d):
            reordered += 1
    if not reordered:
        raise ValueError("no order-sensitive products")
    invalid = ["repulsion 0 0 0\n", "repulsion 0 0 0 0 0\n"]
    for i, limit in enumerate((6., 1., 4., 128.)):
        for x in (math.nextafter(limit, math.inf), -math.nextafter(limit, math.inf),
                  math.nan, math.inf):
            row = [0.] * 4
            row[i] = x
            invalid.append(request(row))
    for payload in invalid:
        bad = subprocess.run([executable], pass_fds=pass_fds, input=payload, text=True, capture_output=True, timeout=15)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError(f"unexpected acceptance of {payload}")
    return dict(cases=len(rows), rejected=len(invalid), order_sensitive=reordered,
                max_abs=dict(zip(("component", "energy", "radial"), map(float, maxima), strict=True)))
