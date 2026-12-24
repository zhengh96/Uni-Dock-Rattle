"""Check binary64 score ramps against exact values on the represented endpoints."""

from fractions import Fraction as Q
import math
import random
import subprocess

from bench.check_reduction import word


LIMIT = Q(1, 2**42)


def switches():
    rng = random.Random(20034)
    for lo, hi in ((0.5, 1.5), (-0.7, 0.), (6., 8.), (-8., 8.), (5., 5.5)):
        for a in (lo, hi, 0., -0.):
            for x in (math.nextafter(a, -math.inf), a, math.nextafter(a, math.inf)):
                if abs(x) <= 8:
                    yield x, lo, hi
        for _ in range(128):
            yield rng.uniform(lo, hi), lo, hi


def packet(row):
    return "switch " + " ".join(map(str, map(word, row))) + "\n"


def check(binary):
    rows = list(switches())
    run = subprocess.run([binary], text=True, input="".join(map(packet, rows)),
                         capture_output=True, timeout=30)
    if run.returncode:
        raise ValueError(f"switch probe returned {run.returncode}")
    kinds = dict(low=0, high=0, interior=0)
    errors = [Q(), Q()]
    for (x, a, b), line in zip(rows, run.stdout.splitlines(), strict=True):
        if x <= a:
            kind, exact, rounded = "low", (Q(1), Q(0)), (1., 0.)
        elif x >= b:
            kind, exact, rounded = "high", (Q(0), Q(0)), (0., 0.)
        else:
            width = Q(b) - Q(a)
            kind, exact = "interior", ((Q(b)-Q(x))/width, -1/width)
            rounded = ((b-x)/(b-a), -1./(b-a))
        kinds[kind] += 1
        if tuple(map(int, line.split())) != tuple(map(word, rounded)):
            raise ValueError(f"incorrect switch or endpoint convention for {(x, a, b)}")
        for i in range(2):
            errors[i] = max(errors[i], abs(Q(rounded[i]) - exact[i]))
    if max(errors) > LIMIT or min(kinds.values()) == 0:
        raise ValueError("switch error bound or coverage failure")
    for row in ((0., 0., 0.), (0., 1., 0.), (0., 0., 0.1), (math.inf, 0., 1.),
                (0., 2.**-60, 0.5), (0., -0.5, -(2.**-60)),
                (1., math.nan, 2.), (0., 0., 9.), (0., 1.), (0., 0., 1., 2.)):
        run = subprocess.run([binary], text=True, input=packet(row), capture_output=True, timeout=10)
        if run.returncode != 2 or run.stdout:
            raise ValueError("invalid switch input accepted")
    return dict(branches=kinds, max_value=float(errors[0]), max_slope=float(errors[1]))
