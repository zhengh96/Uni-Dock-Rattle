"""Check all 31 fields against ordered arithmetic and a separate analytic pair."""
from decimal import Decimal as D, localcontext
import math
import random
import subprocess

from bench import check_contact_join as contacts, check_electrostatic as charge
from bench.check_alignment import floating, word


def check(row, words):
    if len(words) != 31:
        raise ValueError("expected 31 binary64 words")
    contacts.check(row[:11], words[:23])
    r, f, q = row[11:]
    if f != 0 and q != 0:
        charge.check((r, f, q, floating(words[21]), floating(words[22])), words[23:])
    elif tuple(words[23:]) != (0, 0, 0, 0, 0, 0, words[21], words[22]):
        raise ValueError("disabled charge changed a returned field")
    with localcontext() as ctx:
        ctx.prec = 100
        e, s, u = contacts.analytic(row[:11])
        # Use the unconditionally defined rational potential and derivative.
        de, ds = charge.target((r, f, q, 0., 0.))[-2:]
        targets = e + D(de.numerator)/de.denominator, s + D(ds.numerator)/ds.denominator, u
        errors = []
        powers = ((39, 41, 40, 41, 31), (35, 39, 40, 41, 29), (41,))
        for i, ideal, terms in zip((29, 30, 19), targets, powers, strict=True):
            error = abs(D(floating(words[i])) - ideal)
            if error > sum(D(2)**-n for n in terms):
                raise ValueError(f"uncapped pair exceeded composed bound at {i} for {row}")
            errors.append(float(error))
    return errors


def cases():
    rng = random.Random(20261220)
    for i, base in enumerate(contacts.cases()):
        # Deliberately allow the gap and represented radius to vary independently.
        yield (*base, rng.uniform(0., 8.), rng.uniform(-1., 1.), rng.uniform(-16., 16.))
        yield (*base, (0., 1., 6., 8.)[i % 4], *[(0., 1.), (-0., 2.), (1., -0.), (-1., 0.)][i % 4])
    for i, (r, f, q, _, _) in enumerate(charge.cases()):
        yield (r-3.5, -.041677, -.002722, .840245, -.042773, .03834, -.791096, .375,
               bool(i & 1), bool(i & 2), bool(i & 4), r, f, q)


def request(row):
    return "interaction " + " ".join(map(str, (*map(int, row[8:11]), *map(word, row[:8]+row[11:])))) + "\n"


def validate(executable):
    rows = list(cases())
    proc = subprocess.run([executable], input="".join(map(request, rows)), text=True,
                          capture_output=True, timeout=90, check=True)
    maxima = [0.] * 3
    for row, line in zip(rows, proc.stdout.splitlines(), strict=True):
        maxima = list(map(max, maxima, check(row, tuple(map(int, line.split())))))
    invalid = ["interaction " + "0 " * n + "\n" for n in (13, 15)]
    for i in range(3):
        bad = [0] * 14
        bad[i] = 2
        invalid.append("interaction " + " ".join(map(str, bad)) + "\n")
    for i, bound in enumerate((6.,) + (1.,)*7 + (8., 1., 16.)):
        for x in (math.nextafter(bound, math.inf), -math.nextafter(bound, math.inf), math.nan, math.inf):
            trial = list(rows[0])
            trial[i if i < 8 else i+3] = x
            invalid.append(request(tuple(trial)))
    invalid.append(request(rows[0][:11]+(-5e-324, 0., 0.)))
    for payload in invalid:
        result = subprocess.run([executable], input=payload, text=True, capture_output=True, timeout=15)
        if result.returncode != 2 or result.stdout:
            raise ValueError(f"unexpected acceptance of {payload}")
    return dict(cases=len(rows), rejected=len(invalid), max_energy=maxima[0],
                max_radial=maxima[1], max_angular=maxima[2])
