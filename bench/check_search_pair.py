"""Compare all 36 outputs to ordered binary64 arithmetic and the real capped pair."""
from collections import Counter
from decimal import Decimal as D, localcontext
from fractions import Fraction as Q
import math
import random
import subprocess

from bench import check_charge_product, check_contact_join, check_electrostatic, check_interaction
from bench.check_alignment import floating, word


def check_cap(raw, words):
    e, s, g = raw
    if e > 0.:
        t = 10. / (10. + e)
        raw = e*t, s*(t*t), g*(t*t)
    if tuple(words) != tuple(map(word, raw)):
        raise ValueError("search cap changed a returned word")


def analytic(row):
    # Use exact site charges in the rational term even if the implementation
    # rounded the scaled product to zero and skipped that term.
    r, f, x, y, scale, charged = row[11:]
    q = Q(x)*Q(y)*(Q(scale) if charged else 1)
    de, ds = check_electrostatic.target((r, f, q, 0., 0.))[-2:]
    e, s, g = check_contact_join.analytic(row[:11])
    e += D(de.numerator) / de.denominator
    s += D(ds.numerator) / ds.denominator
    # Differentiate 10 E / (10 + E) as a rational function of E.
    if e > 0:
        denominator = 10 + e
        return 10*e/denominator, 100*s/denominator**2, 100*g/denominator**2
    return e, s, g


def difference_kind(row, p, q, energy):
    if energy == 0.:
        if not any(row[1:8]) and row[13] and row[14]:
            if p == 0.:
                return "raw_underflow"
            if q == 0. and row[-1] and row[-2]:
                return "scaled_underflow"
        if row[1] and row[12] and q and row[1] == -83*row[12]*q and row[0] == 0. and row[11] == 1.:
            return "cancellation"
    return "other"


def check(row, words):
    if len(words) != 36 or any(type(w) is not int or not 0 <= w < 2**64 for w in words):
        raise ValueError("expected 36 binary64 words")
    check_charge_product.check(row[13:], words[:2])
    check_interaction.check(row[:13] + (floating(words[1]),), words[2:33])
    raw = tuple(floating(words[i]) for i in (31, 32, 21))
    check_cap(raw, words[33:])
    with localcontext() as ctx:
        ctx.prec = 110
        ideal = analytic(row)
        errors = []
        for w, y, power in zip(words[33:], ideal, (30, 21, 30), strict=True):
            error = abs(D(floating(w)) - y)
            if error > D(2)**-power:
                raise ValueError(f"capped pair exceeded absolute error at {row}")
            errors.append(float(error))
        if abs(floating(words[34])) > 4096:
            raise ValueError("radial projection domain exceeded")
        different = (raw[0] > 0) != (ideal[0] > 0)
        cause = difference_kind(row, floating(words[0]), floating(words[1]), raw[0]) if different else None
        return errors, cause


def cancellations():
    for sign in (-1, 1):
        f = sign*4503599627370497*2.**-59
        yield (0., -83*f, 0., 0., 0., 0., 0., 0., False, False, False, 1., f, 1., 1., 1., False)


def cases():
    rng = random.Random(20261221)
    for i, row in enumerate(check_interaction.cases()):
        yield row[:13] + (rng.uniform(-4., 4.), rng.uniform(-4., 4.), rng.uniform(-1., 1.), bool(i & 1))
    prefix = (0.,)*8 + (False,)*3 + (1., 1.)
    for product in check_charge_product.cases():
        yield prefix + product
    yield from cancellations()


def request(row):
    fields = (*map(int, row[8:11]), *map(word, row[:8]), int(row[-1]), *map(word, row[11:-1]))
    return "search_pair " + " ".join(map(str, fields)) + "\n"


def invalid(row):
    for n in (16, 18):
        yield "search_pair " + "0 " * n + "\n"
    for i in (0, 1, 2, 11):
        fields = [0] * 17
        fields[i] = 2
        yield "search_pair " + " ".join(map(str, fields)) + "\n"
    for i, limit in enumerate((6.,) + (1.,)*7 + (8., 1., 4., 4., 1.)):
        outside = math.nextafter(limit, math.inf)
        for v in (outside, -outside, math.inf, math.nan):
            bad = list(row)
            bad[i if i < 8 else i+3] = v
            yield request(tuple(bad))
    yield request(row[:11] + (-5e-324,) + row[12:])


def validate(executable):
    rows = list(cases())
    run = subprocess.run([executable], input="".join(map(request, rows)), check=True,
                         text=True, capture_output=True, timeout=120)
    maxima = [0.] * 3
    disagreements = Counter()
    for row, result in zip(rows, run.stdout.splitlines(), strict=True):
        errors, mismatch = check(row, tuple(map(int, result.split())))
        maxima = list(map(max, maxima, errors))
        if mismatch:
            disagreements[mismatch] += 1
    bad = list(invalid(rows[0]))
    for payload in bad:
        proc = subprocess.run([executable], input=payload, text=True, capture_output=True, timeout=15)
        if proc.returncode != 2 or proc.stdout:
            raise ValueError(f"accepted malformed search pair {payload}")
    return dict(cases=len(rows), rejected=len(bad), branch_differences=disagreements.total(),
                causes=dict(disagreements),
                max_energy=maxima[0], max_radial=maxima[1], max_angular=maxima[2])
