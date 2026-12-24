"""Surface separation at the actual strict cutoff. Squared rational bounds need no sqrt oracle."""
from fractions import Fraction as Q
import itertools
import math
import random
import subprocess

from bench.check_alignment import floating, word
from bench.check_radius import verify as check_sqrt


def cases():
    # The rounded cutoff disagrees with exact geometry in each direction.
    z = math.nextafter(2.**-51, 0.)
    yield (8., 0., 0., 2.**-53, 0., 0., 1.92, 1.8)
    yield (4., math.sqrt(48.), 0., -z, -z, 0., 1.92, 1.8)
    # Every binary exponent down to the least subnormal. Equal high-order
    # coordinates force cancellation across bins on the other two axes.
    for k in range(52, 1075):
        for sign in (-1, 1):
            a = (8., 16384., -16384.)
            b = (math.ldexp(sign, -k), 16384., -16384.)
            for i in range(3):
                p, q = a[i:]+a[:i], b[i:]+b[:i]
                yield (*p, *q, 1.0625, 1.0625)
                yield (*q, *p, 1.0625, 1.0625)
    for perm in itertools.permutations(range(3)):
        p = tuple((4., math.sqrt(48.), 0.)[i] for i in perm)
        q = tuple((-z, -z, 0.)[i] for i in perm)
        yield (*p, *q, 2.5, 2.5)
        yield (*q, *p, 2.5, 2.5)
    radii = [1.0625, 1.1, 1.2, 1.5, 1.7, 1.8, 1.9, 1.92, 2., 2.1, 2.2, 2.3, 2.5]
    for a, b in itertools.product(radii, repeat=2):
        for x in (0., 5.e-324, math.nextafter(a+b, 0.), a+b, math.nextafter(a+b, math.inf),
                  math.nextafter(8., 0.), 8., math.nextafter(8., math.inf)):
            yield (x, 0., -0., 0., -0., 0., a, b)
    rng = random.Random(62973)
    for _ in range(1024):
        p = [rng.uniform(-16374., 16374.) for _ in range(3)]
        delta = [rng.uniform(-1., 1.) for _ in range(3)]
        length = rng.choice((rng.uniform(0., 8.), math.nextafter(8., 0.), 8., math.nextafter(8., math.inf)))
        u = [x + length*d/math.hypot(*delta) for x, d in zip(p, delta, strict=True)]
        yield (*p, *u, rng.choice(radii), rng.choice(radii))


def verify(row, answer):
    x, y, z = (p-q for p, q in zip(row[:3], row[3:6], strict=True))
    s = x*x+y*y+z*z
    ideal = sum((Q(p)-Q(q))**2 for p, q in zip(row[:3], row[3:6], strict=True))
    mismatch = (ideal < 64) != (s < 64.)
    if (answer != "outside") != (ideal < 64):
        raise ValueError(f"strict cutoff disagreement for {row!r}, got {answer!r}")
    if ideal >= 64:
        return False, mismatch
    rb, gb = map(int, answer.split())
    check_sqrt(s, rb)
    r, g = floating(rb), floating(gb)
    a, b = row[-2:]
    if word(r-(a+b)) != gb or not -6. <= g <= 6.:
        raise ValueError("surface computation")
    center = Q(g)+Q(a)+Q(b)
    e = Q(1, 2**37)
    if center+e < 0 or not max(center-e, Q(0))**2 <= ideal <= (center+e)**2:
        raise ValueError("surface error")
    return True, mismatch


def request(row):
    return "surface " + " ".join(map(str, map(word, row))) + "\n"


def filter_edges(binary, *, pass_fds=()):
    words = list(range(word(64.) - 384, word(64.) + 385))
    words.extend(map(word, (0., -0., 5e-324, 1., 32., 128., float.fromhex("0x1.fffffffffffffp1023"))))
    run = subprocess.run([binary], pass_fds=pass_fds, input="".join(f"band {bits}\n" for bits in words),
                         capture_output=True, text=True, timeout=15, check=True)
    e = Q(1, 2**40)
    ambiguous = 0
    for bits, result in zip(words, run.stdout.splitlines(), strict=True):
        s = Q(floating(bits))
        if result != f"{int(s < 64-e)} {int(64+e < s)}":
            raise ValueError(f"incorrect 8 Å filter at {bits}")
        ambiguous += result == "0 0"
    if ambiguous != 193:
        raise ValueError("filter endpoints were not included")
    for v in (-1., math.inf, math.nan):
        bad = subprocess.run([binary], pass_fds=pass_fds, input=f"band {word(v)}\n", capture_output=True,
                             text=True, timeout=10)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError("invalid squared distance accepted")
    return dict(tested=len(words), uncertain=ambiguous)


def check(binary, *, pass_fds=()):
    rows = list(cases())
    run = subprocess.run([binary], pass_fds=pass_fds, input="".join(map(request, rows)), text=True, timeout=30,
                         capture_output=True, check=True)
    results = [verify(row, line) for row, line in zip(rows, run.stdout.splitlines(), strict=True)]
    if results[:2] != [(True, True), (False, True)]:
        raise ValueError("lost the two rounded-cutoff counterexamples")
    for v in (math.nan, math.inf, math.nextafter(1.0625, 0.), math.nextafter(2.5, math.inf)):
        result = subprocess.run([binary], pass_fds=pass_fds, input=request((0.,)*6+(v, 1.5)), text=True,
                                timeout=10, capture_output=True)
        if result.returncode != 2 or result.stdout:
            raise ValueError("invalid radius accepted")
    rounded = sum(r[1] for r in results)
    if rounded < 6151:
        raise ValueError("lost near-cutoff cancellation cases")
    return dict(rows=len(rows), admitted=sum(r[0] for r in results), filter=filter_edges(binary, pass_fds=pass_fds),
                rounded_cutoff_disagreements=rounded,
                corrected_cutoff_disagreements=sum((line != "outside") != r[0]
                    for line, r in zip(run.stdout.splitlines(), results, strict=True)))
