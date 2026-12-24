"""Eliminate later neighbors using exact dyadic distances, independently of the scan."""
from fractions import Fraction as Q
from itertools import permutations
from math import inf, nextafter, nan
import random
import subprocess

from bench.check_reduction import word


def oracle(radius, mask, poses):
    active = [True] * len(poses)
    threshold = len(mask) * Q(radius)**2
    coords = [tuple(Q(x) for k in mask for x in p[k]) for p in poses]
    for i, a in enumerate(coords):
        if active[i]:
            for j in range(i+1, len(poses)):
                if not active[j]:
                    continue
                if mask:
                    distance = sum((x-y)**2 for x, y in zip(a, coords[j], strict=True))
                    active[j] = distance >= threshold
                else:
                    active[j] = radius == 0
    return [i for i, live in enumerate(active) if live]


def cases():
    for positions in permutations((0., .75, 1.5, 2.25, 3.)):
        yield 1., [0], [[(x, 0., 0.)] for x in positions]
    for r in (0., 5e-324, 1e-200, .75, 1., 8., 9., 1e200):
        poses = [[(x, 0., 0.), (0., 1., 0.)] for x in
                 (r, 0., 5e-324, -5e-324, nextafter(r, inf), nextafter(r, 0.), r)]
        for indices in ([], [0], [1, 0], [0, 1, 0]):
            yield r, indices, poses
    rng = random.Random(314159)
    for _ in range(64):
        n = rng.randrange(1, 9)
        poses = [[tuple(rng.randrange(-6, 7)/8 for _ in range(3)) for _ in range(n)]
                 for _ in range(rng.randrange(1, 19))]
        yield rng.choice((.25, .625, 1., 1.25)), rng.choices(range(n), k=n+1), poses


def packet(radius, mask, poses):
    values = [word(radius), len(poses), len(poses[0]), len(mask), *mask,
              *(word(x) for p in poses for atom in p for x in atom)]
    return "clusters " + " ".join(map(str, values)) + "\n"


def evaluate(binary, rows):
    data = list(rows)
    result = subprocess.run([binary], input="".join(packet(*row) for row in data),
                            text=True, capture_output=True, timeout=60)
    if result.returncode:
        raise ValueError(f"clustering probe returned {result.returncode}")
    totals = dict(batches=len(data), poses=0, retained=0)
    for i, (row, line) in enumerate(zip(data, result.stdout.splitlines(), strict=True)):
        expected = oracle(*row)
        if list(map(int, line.split())) != expected:
            raise ValueError(f"wrong representative indices in case {i}, got {line}, expected {expected}")
        totals["poses"] += len(row[2])
        totals["retained"] += len(expected)
    return totals


def check(binary):
    totals = evaluate(binary, cases())
    p = [[(0., 0., 0.)]]
    for malformed in (packet(-1., [], p), packet(nan, [0], p), packet(1., [1], p),
                      packet(1., [], [[(inf, 0., 1.)]]), "clusters 0 0 1 0\n",
                      "clusters 0 2 1 1 0 0 0 0\n", "clusters 0 1 1 0 0 0 0 0\n"):
        bad = subprocess.run([binary], input=malformed, text=True, capture_output=True, timeout=10)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError("malformed clustering packet accepted")
    return totals
