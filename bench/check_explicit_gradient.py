"""Non-blind geometry diagnostic on synthetic D,H,A coordinates in Å.

Check all ten binary64 words. Report exact-real branch changes separately
from the smooth-pose central differences. No direction selection or scoring.
"""
import argparse
from collections import Counter
from decimal import Decimal, localcontext
from fractions import Fraction
import json
import math
from pathlib import Path
import subprocess

from bench.check_alignment import word
from bench.check_explicit_angle import SPAN

MIN_LENGTH = 1.e-6
WIDTH = float(SPAN)
SMOOTH = ("general", "skew")


def cases():
    yield "general", (1.25, -.375, .8125, -.25, .125, .0625, -.875, 1.875, 1.3125)
    yield "skew", (.3, -.1, .6, .1, .2, -.2, -.5, 1.1, .1)
    yield "limits", (16384., 0., 0., 0., 0., 0., -16384., 16384., 0.)
    yield "coincident", (-0., 0., 0., 0., 0., 0., 1., 1., 1.)
    yield "negative-zero", (1., 0., 0., 0., 0., 0., -0., -1., -0.)
    for step, end in (("below", -math.inf), ("at", None), ("above", math.inf)):
        length = MIN_LENGTH if end is None else math.nextafter(MIN_LENGTH, end)
        a = (length, 0., 0.)
        b = (-.5, 1., 0.)
        yield "donor-" + step, (*a, 0., 0., 0., *b)
        yield "acceptor-" + step, (*b, 0., 0., 0., *a)
        for name, cutoff in (("lower", -WIDTH), ("upper", 0.)):
            x = cutoff if end is None else math.nextafter(cutoff, end)
            yield name + "-" + step, (1., 0., 0., 0., 0., 0., x, math.sqrt(1.-x*x), 0.)
    yield "short-margin", (MIN_LENGTH, 0., 0., 2.**-80, 0., 0., -.5, 1., 0.)
    y = math.nextafter(math.sqrt(1.-WIDTH*WIDTH), 1.)
    yield "lower-margin", (1., 0., 0., 0., 0., 0., -WIDTH, y, 0.)
    yield "upper-margin", (1., 2.**-50, -1., 0., 0., 0., 1., -2.**-50, 1.)


def rays(row):
    return tuple(tuple(x-h for x, h in zip(end, row[3:6], strict=True))
                 for end in (row[:3], row[6:]))


def dot(a, b):
    return (a[0]*b[0] + a[1]*b[1]) + a[2]*b[2]


def exact_branch(row):
    """Compare the signed cosine without rounding a radius or square root."""
    x, y = rays(tuple(map(Fraction, row)))
    xx, yy, xy = dot(x, x), dot(y, y), dot(x, y)
    if min(xx, yy) < Fraction(MIN_LENGTH)**2:
        return "short"
    if xy >= 0:
        return "zero"
    return "full" if xy*xy >= SPAN**2 * xx * yy else "ramp"


def staged(row):
    """Rounded operation order including reciprocal multiplication and signed zero."""
    x, y = rays(row)
    left, right = math.sqrt(dot(x, x)), math.sqrt(dot(y, y))
    if min(left, right) < MIN_LENGTH:
        return "short", (0.,) * 10
    u = [(1./left)*v for v in x]
    v = [(1./right)*w for w in y]
    c = dot(u, v)
    if c <= -WIDTH:
        return "full", (1.,) + (0.,) * 9
    if c >= 0.:
        return "zero", (0.,) * 10
    donor = [-1./(WIDTH*left)*(b-c*a) for a, b in zip(u, v, strict=True)]
    acceptor = [-1./(WIDTH*right)*(a-c*b) for a, b in zip(u, v, strict=True)]
    hydrogen = [-(d+a) for d, a in zip(donor, acceptor, strict=True)]
    return "ramp", ((0.-c)/WIDTH, *donor, *hydrogen, *acceptor)


def smooth(row):
    """Independent central differences of the scalar potential, in inverse Å."""
    def value(p):
        x, y = rays(p)
        xx, yy = dot(x, x), dot(y, y)
        if min(xx, yy) < Decimal("1e-8"):
            raise ValueError("too close to the length guard")
        w = -dot(x, y) / ((xx*yy).sqrt() * Decimal(WIDTH))
        if not Decimal("1e-8") < w < Decimal("0.99999999"):
            raise ValueError("outside smooth interior")
        return w

    with localcontext() as ctx:
        ctx.prec = 90
        p = tuple(map(Decimal, row))
        h = Decimal("1e-25")
        result = [value(p)]
        for i, x in enumerate(p):
            above = value(p[:i] + (x+h,) + p[i+1:])
            below = value(p[:i] + (x-h,) + p[i+1:])
            result.append((above-below)/(2*h))
        return tuple(map(float, result))


def check(row, line):
    branch, values = staged(row)
    if line != " ".join(str(word(v)) for v in values):
        raise ValueError(f"incorrect explicit weight or gradient words at {row}")
    return branch, values


def validate(executable):
    rows = list(cases())
    text = "".join("explicit_gradient " + " ".join(str(word(x)) for x in row) + "\n"
                   for _, row in rows)
    proc = subprocess.run([executable], input=text, text=True, capture_output=True,
                          check=True, timeout=30)
    branches = Counter()
    changes, errors = {}, {}
    for (name, row), line in zip(rows, proc.stdout.splitlines(), strict=True):
        branch, values = check(row, line)
        branches[branch] += 1
        exact = exact_branch(row)
        if branch != exact:
            changes[name] = dict(rounded=branch, exact=exact)
        if name in SMOOTH:
            delta = [abs(a-b) for a, b in zip(values, smooth(row), strict=True)]
            if max(delta) > 5.e-14:
                raise ValueError(f"explicit derivative discrepancy at {name}")
            errors[name] = dict(weight=delta[0], max_gradient=max(delta[1:]))
    bad = ["", "0 " * 8, "0 " * 10, "0 " * 8 + "x"]
    for i in range(9):
        for x in (math.inf, -math.inf, math.nan, math.nextafter(16384., math.inf),
                  math.nextafter(-16384., -math.inf)):
            fields = [0] * 9
            fields[i] = word(x)
            bad.append(" ".join(map(str, fields)))
    for line in bad:
        run = subprocess.run([executable], input=f"explicit_gradient {line}\n", text=True,
                             capture_output=True, timeout=10)
        if run.returncode != 2 or run.stdout:
            raise ValueError(f"invalid explicit geometry accepted: {line}")
    return dict(cases=len(rows), rejected=len(bad), model_branches=dict(branches),
                model_branch_changes=changes, smooth_absolute_errors=errors)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("probe", type=Path)
    print(json.dumps(validate(parser.parse_args().probe.resolve()), allow_nan=False, sort_keys=True))
