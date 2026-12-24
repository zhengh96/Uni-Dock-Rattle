"""Check the 40-field intermolecular kernel through its raw-word protocol."""
from decimal import Decimal as D, localcontext
import math
import random
import subprocess

from bench import check_projection, check_search_pair
from bench.check_alignment import floating, word


def check_axes(row, delta, slope, words):
    radius = row[11]
    check_projection.check((radius, slope, *delta), words)
    if radius == 0.:
        return 0.
    with localcontext() as ctx:
        ctx.prec = 110
        ideal = check_search_pair.analytic(row)[1]
        maximum = max(abs(D(floating(w)) - ideal*D(x)/D(radius))
                      for x, w in zip(delta, words[1:], strict=True))
        if maximum > D(2)**-20 + D(2)**-38:
            raise ValueError(f"composed Cartesian radial error at {row}, {delta}")
        return float(maximum)


def cases():
    rng = random.Random(77237)
    for i, row in enumerate(check_search_pair.cases()):
        radius = row[11]
        if i % 2:
            yield row, (2*radius, -radius, -0.)
        else:
            yield row, tuple(radius*rng.uniform(-2., 2.) for _ in range(3))
    # Use a nonzero radial slope at the smallest accepted positive radius.
    for r, _, dx, dy, dz in check_projection.cases():
        yield (-1., 0., 0., .5, 0., 0., 0., 0., False, False, False,
               r, 0., 1., 1., 1., False), (dx, dy, dz)


def request(row, delta):
    pair = check_search_pair.request(row).split(" ", 1)[1].rstrip()
    return "search_gradient " + pair + " " + " ".join(map(str, map(word, delta))) + "\n"


def invalid():
    row = (0.,)*8 + (False,)*3 + (1., 1., 1., 1., 1., False)
    for message in check_search_pair.invalid(row):
        suffix = message.removeprefix("search_pair ").rstrip()
        yield "search_gradient " + suffix + " 0 0 0\n"
    for i, x in ((3, 1.25), (13, 4.05), (14, -4.05), (15, 1.2)):
        yield request(row[:i]+(x,)+row[i+1:], (0.,)*3)
    for n in (2, 4):
        yield request(row, (0.,)*n)
    for i in range(3):
        outside = math.nextafter(2., math.inf)
        for x in (outside, -outside, math.nan, math.inf):
            delta = [0.]*3
            delta[i] = x
            yield request(row, delta)
    r = math.nextafter(check_projection.MIN_RADIUS, 0.)
    yield request(row[:11]+(r,)+row[12:], (0.,)*3)


def validate(executable, *, pass_fds=()):
    rows, tiny = [], []
    for row, delta in cases():
        if 0. < row[11] < check_projection.MIN_RADIUS:
            tiny.append(request(row, delta))
        else:
            rows.append((row, delta))
    run = subprocess.run([executable], pass_fds=pass_fds, input="".join(request(*r) for r in rows),
                         text=True, capture_output=True, timeout=180, check=True)
    maximum = 0.
    singular = 0
    for (row, delta), answer in zip(rows, run.stdout.splitlines(), strict=True):
        words = tuple(map(int, answer.split()))
        if len(words) != 40:
            raise ValueError("expected 40 binary64 words")
        check_search_pair.check(row, words[:36])
        error = check_axes(row, delta, floating(words[34]), words[36:])
        maximum = max(maximum, error)
        singular += row[11] == 0.
    bad = list(invalid()) + tiny
    for payload in bad:
        proc = subprocess.run([executable], pass_fds=pass_fds, input=payload, text=True, capture_output=True, timeout=15)
        if proc.returncode != 2 or proc.stdout:
            raise ValueError(f"accepted invalid search gradient {payload}")
    return dict(cases=len(rows), singular=singular, subthreshold=len(tiny), rejected=len(bad), max_axis=maximum)
