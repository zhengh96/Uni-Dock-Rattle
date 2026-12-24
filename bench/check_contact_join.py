"""Check each conditional handoff plus the full real pair before electrostatics."""
from decimal import Decimal as D, localcontext
from itertools import product
import math
import random
import subprocess

from bench import check_hbond, check_hydrophobic, check_pair_total
from bench.check_alignment import floating, word


def analytic(row):
    d, a, b, w, h, t, k, direction = map(D, row[:8])
    hydro, aromatic, bond = row[8:]
    z, overlap = d - 3, min(d, D(0))
    p, q = a * (-4*d*d).exp(), b * (-z*z/4).exp()
    e = p + q + w*overlap**2
    s = -8*d*p - z*q/2 + 2*w*overlap
    if hydro:
        coeff = h + (t if aromatic else 0)
        e += coeff * min(1, max(0, D("1.5") - d))
        if D("0.5") < d < D("1.5"):
            s -= coeff
    # c is independent of d. Use the stored lower endpoint, exactly.
    lo = D.from_float(-.7)
    angular = D(0)
    if bond and d < 0:
        angular = k * min(1, d/lo)
        e += angular * direction
        if lo < d:
            s += k*direction/lo
    return e, s, angular


def check(row, words):
    if len(words) != 23 or any(type(x) is not int or not 0 <= x < 2**64 for x in words):
        raise ValueError("expected 23 binary64 words")
    d, _, _, _, h, t, k, direction, hydro, aromatic, bond = row
    check_pair_total.check_row(row[:4], words[:11])
    for enabled, start, checker, args in (
        (hydro, 11, check_hydrophobic.check, (d, h, t, aromatic)),
        (bond and d < 0, 17, check_hbond.check, (d, k, direction)),
    ):
        prior = words[start-2:start]
        block = tuple(words[start:start+6])
        if enabled:
            checker((*args, *map(floating, prior)), block)
        elif block != (0, 0, 0, 0, *prior):
            raise ValueError(f"disabled term changed fields at {start}")
    with localcontext() as ctx:
        ctx.prec = 100
        targets = analytic(row)
        budgets = ((39, 41, 40, 41), (35, 39, 40, 41), (41,))
        errors = []
        for index, target, powers in zip((21, 22, 19), targets, budgets, strict=True):
            error = abs(D(floating(words[index])) - target)
            if error > sum(D(2)**-p for p in powers):
                raise ValueError(f"combined error at slot {index} for {row}")
            errors.append(float(error))
    return errors


def cases():
    weights = ((-.041677, -.002722, .840245, -.042773, .03834, -.791096, .375),
               (1., -1., 1., -1., -1., 1., -1.), (-0., 0., -0., -0., 0., 5e-324, -0.))
    for flags in product((False, True), repeat=3):
        for knot in (-6., -.7, -0., 0., .5, 1.5, 6.):
            for d in (math.nextafter(knot, -math.inf), knot, math.nextafter(knot, math.inf)):
                if abs(d) <= 6:
                    for terms in weights:
                        yield d, *terms, *flags
    rng = random.Random(20261219)
    for i in range(768):
        yield (rng.uniform(-6., 6.), *(rng.uniform(-1., 1.) for _ in range(7)),
               bool(i & 1), bool(i & 2), bool(i & 4))


def request(row):
    return "contacts " + " ".join(map(str, (*map(int, row[8:]), *map(word, row[:8])))) + "\n"


def validate(executable):
    rows = list(cases())
    proc = subprocess.run([executable], input="".join(map(request, rows)), text=True,
                          capture_output=True, timeout=90, check=True)
    maxima = [0.] * 3
    for row, line in zip(rows, proc.stdout.splitlines(), strict=True):
        maxima = list(map(max, maxima, check(row, tuple(map(int, line.split())))))
    invalid = ["contacts " + "0 " * n + "\n" for n in (10, 12)]
    for i in range(3):
        bad = [0] * 11
        bad[i] = 2
        invalid.append("contacts " + " ".join(map(str, bad)) + "\n")
    for i, bound in enumerate((6.,) + (1.,)*7):
        for x in (math.nextafter(bound, math.inf), -math.nextafter(bound, math.inf), math.nan, math.inf):
            row = [0.] * 8 + [False] * 3
            row[i] = x
            invalid.append(request(row))
    for payload in invalid:
        bad = subprocess.run([executable], input=payload, text=True, capture_output=True, timeout=15)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError(f"unexpected acceptance of {payload}")
    return dict(cases=len(rows), rejected=len(invalid), max_energy=maxima[0],
                max_radial=maxima[1], max_angular=maxima[2])
