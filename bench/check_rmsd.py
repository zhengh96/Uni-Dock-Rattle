"""Compare the production clustering predicate with rational squared differences."""

from fractions import Fraction as Q
import math
import random
import subprocess

from bench.check_reduction import word


def cases():
    yield 1., [(math.nextafter(1., 0.), 2.**-26 - 2.**-55, 0., 0., 0., 0.)]
    for r in (2.**-500, 0.125, 1., 7.875, 8.):
        for exponent in (55, 110, 750, 1074):
            h = 2.**-exponent
            for count in (1, 4, 13):
                row = (r, 0., 0., 0., 0., 0.)
                for shift in (-h, h):
                    yield r, [row]*(count-1) + [(r, 0., 0., shift, 0., 0.)]
                if count > 1:
                    yield r, [(r, 0., 0., h, 0., 0.), (r, 0., 0., -h, 0., 0.)] + [row]*(count-2)
    # Exact tie spread over four terms, with the entire contribution in one.
    for x in (math.nextafter(2., 0.), 2., math.nextafter(2., math.inf)):
        for i in range(4):
            pairs = [(0.,)*6]*4
            pairs[i] = (0., x, 0., 0., 0., 0.)
            yield 1., pairs
    for r in (2.**-500, 2.**-25, 0.1, 1., 2., 7.9, 8.):
        for x in (0., math.nextafter(r, 0.), r, math.nextafter(r, math.inf)):
            yield r, [(x, 0., 0., 0., 0., 0.)] * 7
    yield 8., [(0., 0., 0., 1., 1., 1.)] * 8192
    rng = random.Random(41910)
    for _ in range(256):
        r = rng.uniform(0.1, 8.)
        pairs = []
        for _ in range(rng.randint(1, 64)):
            x = tuple(rng.uniform(-16000., 16000.) for _ in range(3))
            pairs.append(x + tuple(a + rng.uniform(-r, r) for a in x))
        yield r, pairs
    # RE-002-UDR-01. D > 64 exactly, but the rounded sum is 64 - 2^-47.
    offset = -float.fromhex("0x1.fffffffffffffp-52")
    yield 8., [(4., float.fromhex("0x1.bb67ae8584caap+2"), 0., offset, offset, 0.)]


def oracle(r, pairs):
    exact, total = Q(), 0.
    for a, b, c, u, v, w in pairs:
        x, y, z = a-u, b-v, c-w
        total += x*x + y*y + z*z
        exact += (Q(a)-Q(u))**2 + (Q(b)-Q(v))**2 + (Q(c)-Q(w))**2
    n = len(pairs)
    reference = Q(r)**2 * n
    threshold = r*r*n
    margin = n * (Q(1, 131072) + Q(1, 2**31)) + Q(1, 2**31)
    if exact + margin > 2**20 or abs(Q(total)-exact) > margin - Q(1, 2**31):
        raise ValueError("invalid budget or distance error")
    if abs(Q(threshold)-reference) > Q(1, 2**31):
        raise ValueError("threshold approximation exceeds budget")
    certified = abs(reference-exact) > margin
    decision = total < threshold
    changed = decision != (exact < reference)
    if certified and changed:
        raise ValueError("decision changed outside the ambiguity interval")
    return (int(exact < reference), word(threshold)), certified, changed


def packet(r, pairs):
    data = [word(r), *(word(x) for row in pairs for x in row)]
    return "rmsd " + " ".join(map(str, data)) + "\n"


def check(binary):
    data = list(cases())
    commands = "".join(packet(*x) for x in data)
    result = subprocess.run([binary], input=commands, text=True, capture_output=True, timeout=30)
    if result.returncode:
        raise ValueError(f"RMSD probe returned {result.returncode}")
    stats = dict(rows=len(data), outside=0, rounded_disagreements=0, exact_disagreements=0)
    for row, line in zip(data, result.stdout.splitlines(), strict=True):
        expected, certified, changed = oracle(*row)
        answer, threshold = map(int, line.split())
        if threshold != expected[1]:
            raise ValueError("RMSD probe returned an inconsistent rounded threshold")
        stats["exact_disagreements"] += int(answer != expected[0])
        stats["outside"] += int(certified)
        stats["rounded_disagreements"] += int(changed)
    if stats["exact_disagreements"]:
        raise ValueError(f"RMSD disagrees with exact arithmetic: {stats}")
    if not stats["outside"] or not stats["rounded_disagreements"]:
        raise ValueError("missing unambiguous or near-boundary adversarial case")
    for r, pairs in ((0., [(1.,)*6]), (9., [(0.,)*6]), (1., []), (1., [(1.,)*5]),
                     (1., [(1.,)*6, (math.nan,)*6]), (1., [(16385.,)*6]), (1., [(0.,)*6]*8193)):
        bad = subprocess.run([binary], input=packet(r, pairs), text=True, capture_output=True, timeout=10)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError("malformed RMSD packet accepted")
    return stats
