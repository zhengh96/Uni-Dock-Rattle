"""Check all 32 words of the internal-pair kernel and its real energy gradient."""
from collections import Counter
from decimal import Decimal as D, localcontext
import math
import random
import subprocess

from bench import check_contact_join, check_projection, check_search_pair
from bench.check_alignment import floating, word


def check_tail(energy, rate, intra, radius, delta, words):
    e, s = intra*energy, intra*rate
    if tuple(words[:2]) != (word(e), word(s)):
        raise ValueError("internal scaling changed")
    check_search_pair.check_cap((e, s, 0.), words[2:5])
    check_projection.check((radius, floating(words[3]), *delta), words[5:])


def branch(contacts, intra, raw, scaled):
    # Recheck the sign of a disagreement far below the subnormal range.
    with localcontext() as ctx:
        ctx.prec = 900
        energy = D(intra) * check_contact_join.analytic(contacts)[0]
    if (energy > 0) == (scaled > 0):
        return None
    if scaled == 0.:
        return "contact_zero" if raw == 0. else "scaling_zero"
    return "other"


def check(row, words):
    if len(words) != 32 or any(type(w) is not int or not 0 <= w < 2**64 for w in words):
        raise ValueError("expected 32 binary64 words")
    d, a, b, w, h, k, hydro, aromatic, bond, intra, radius, *delta = row
    contacts = d, a, b, w, h, 0., k, 1., hydro, aromatic, bond
    check_contact_join.check(contacts, words[:23])
    check_tail(floating(words[21]), floating(words[22]), intra, radius, delta, words[23:])
    with localcontext() as ctx:
        ctx.prec = 110
        u, g, _ = check_contact_join.analytic(contacts)
        e, s = D(intra)*u, D(intra)*g
        denom = 10 + max(e, D(0))
        target = 10*e/denom
        slope = 100*s/denom**2
        axis = max(abs(D(floating(v)) - slope*D(x)/D(radius)) for v, x in
                   zip(words[29:], delta, strict=True)) if radius else D(0)
        errors = abs(D(floating(words[25]))-target), abs(D(floating(words[26]))-slope), axis
        if any(x > limit for x, limit in zip(errors, (D(2)**-33, 3*D(2)**-31, D(2)**-28), strict=True)):
            raise ValueError(f"internal pair outside the real error bound at {row}")
        cause = None
        if (e > 0) != (floating(words[23]) > 0.):
            cause = branch(contacts, intra, floating(words[21]), floating(words[23]))
            if cause is None:
                raise ValueError("uncertain sign of the reference energy")
        return tuple(map(float, errors)), cause


def cases():
    rng = random.Random(81403)
    for i, contact in enumerate(check_contact_join.cases()):
        row = (*contact[:5], contact[6], *contact[8:])
        for intra in (-1., -.5, -0., 0., 5e-324, .5, 1., rng.uniform(-1., 1.)):
            r = (-0., check_projection.MIN_RADIUS, 8., rng.uniform(.1, 8.))[i % 4]
            yield *row, intra, r, 2*r, -2*r, -0.
    for r, _, dx, dy, dz in check_projection.cases():
        yield -1., 0., 0., .5, 0., 0., False, False, False, .5, r, dx, dy, dz


def request(row):
    args = (*map(int, row[6:9]), *map(word, row[:6]), *map(word, row[9:]))
    return "internal_gradient " + " ".join(map(str, args)) + "\n"


def invalid():
    row = (0.,)*6 + (False,)*3 + (1., 1., 0., 0., 0.)
    yield request(row[:-1])
    yield request(row+(0.,))
    for i in range(6, 9):
        yield request(row[:i]+(2,)+row[i+1:])
    for i, limit in enumerate((6., 1., 1., 1., 1., 1., None, None, None, 1., 8., 2., 2., 2.)):
        if limit is None:
            continue
        high = math.nextafter(limit, math.inf)
        for v in (high, -high, math.nan, -math.inf, math.inf):
            yield request(row[:i]+(v,)+row[i+1:])
    for r in (-5e-324, 5e-324, math.nextafter(check_projection.MIN_RADIUS, 0.)):
        yield request(row[:10]+(r,)+row[11:])


def validate(executable, *, pass_fds=()):
    rows = list(cases())
    run = subprocess.run([executable], pass_fds=pass_fds, input="".join(map(request, rows)), check=True,
                         text=True, capture_output=True, timeout=180)
    maxima = (0., 0., 0.)
    disagreements = Counter()
    zeros = 0
    for row, line in zip(rows, run.stdout.splitlines(), strict=True):
        errors, changed = check(row, tuple(map(int, line.split())))
        maxima = tuple(map(max, maxima, errors))
        if changed:
            disagreements[changed] += 1
        zeros += row[10] == 0.
    bad = list(invalid())
    for payload in bad:
        result = subprocess.run([executable], pass_fds=pass_fds, input=payload, text=True, capture_output=True, timeout=15)
        if result.returncode != 2 or result.stdout:
            raise ValueError(f"accepted invalid internal gradient {payload}")
    return dict(cases=len(rows), rejected=len(bad), branch_differences=disagreements.total(),
                causes=dict(disagreements), singular=zeros,
                max_energy=maxima[0], max_radial=maxima[1], max_axis=maxima[2])
