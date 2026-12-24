"""Exercise the verified executable on extreme and adversarial coordinates."""
import argparse
from fractions import Fraction
import math
from pathlib import Path
import random
import subprocess


TICKS = 10**6
MAX_WORD = 2**32 - 1


def expected(row):
    a, b = row[:3], row[3:6]
    within = int(sum((x - y) ** 2 for x, y in zip(a, b)) < (8 * TICKS) ** 2)
    cell = a[0] // (8 * TICKS + 1)
    d = Fraction(row[6] - row[7], TICKS)
    repulsion = min(d, 0) ** 2
    hydrophobic = min(1, max(0, Fraction(3, 2) - d))
    hydrogen = min(1, max(0, -d / Fraction(7, 10)))
    width = 2 * TICKS + 1
    center = a[0] // width
    gap = []
    for x, y in zip(a, b):
        left = (y // width) * width
        right = left + width - 1
        gap.append(min(8 * TICKS + 1, max(0, left - x - 2, x - right - 2)))
    keep = int(sum(g*g for g in gap) < (8 * TICKS + 1)**2)
    return (within, max(0, cell - 1), cell + 1, int(repulsion * TICKS**2),
            int(hydrophobic * TICKS), int(hydrogen * 700000),
            max(0, center - 4), center + 4, *gap, keep)


def vectors(seed):
    rng = random.Random(seed)
    for radius in (0, 700000, 3500000, MAX_WORD - 1500000, MAX_WORD):
        for delta in (-700000, 0, 500000, 1500000):
            for shift in (-1, 0, 1):
                r = min(MAX_WORD, max(0, radius + delta + shift))
                for dx in (0, 7999999, 8000000, 8000001, MAX_WORD):
                    yield (dx, 0, 0, 0, 0, 0, r, radius)
                    yield (MAX_WORD, MAX_WORD, MAX_WORD, dx, dx, dx, r, radius)
    for _ in range(2000):
        # Sample one tick either side of the spherical boundary, including grid seams.
        x = rng.randrange(8000000)
        y = rng.randrange(math.isqrt(8000000**2 - x**2) + 1)
        z = math.isqrt(8000000**2 - x**2 - y**2)
        a = [rng.randrange(2, 535) * 8000001 + rng.choice([-1, 0, 1]) for _ in range(3)]
        b = [v + rng.choice([-1, 1]) * w for v, w in zip(a, (x, y, z + rng.choice([-1, 0, 1])))]
        yield (*a, *b, rng.randrange(8000001), rng.randrange(4600001))


def compare_origins(rows, lines):
    for (seed, key), line in zip(rows, lines, strict=True):
        expected = (seed + key * (2**32 - 1)) % 2**64
        if line != str(expected):
            raise ValueError(f"wrong chain origin for {seed}, {key}")


def check_origins(binary):
    edges = (0, 1, 2, 2**32 - 2, 2**32 - 1, 2**32, 2**63, 2**64 - 2, 2**64 - 1)
    rows = [(s, k) for s in edges for k in edges]
    rng = random.Random(24981)
    rows.extend((rng.getrandbits(64), rng.getrandbits(64)) for _ in range(4096))
    payload = "".join(f"origin {s} {k}\n" for s, k in rows)
    run = subprocess.run([binary], input=payload, text=True, capture_output=True,
                         timeout=30, check=True)
    compare_origins(rows, run.stdout.splitlines())
    for bad in ("origin 0", "origin -1 0", f"origin 1 {2**64}", "origin 0 0 1"):
        run = subprocess.run([binary], input=bad + "\n", text=True, capture_output=True, timeout=5)
        if run.returncode != 2 or run.stdout:
            raise ValueError("malformed chain coordinates accepted")
    print(f"{len(rows)} chain origins and 4 invalid inputs passed")


def check(binary):
    check_origins(binary)
    cases = list(vectors(12345))
    request = "".join(" ".join(map(str, row)) + "\n" for row in cases)
    run = subprocess.run([binary], input=request, capture_output=True, check=True,
                         text=True, timeout=60)
    for row, line in zip(cases, run.stdout.splitlines(), strict=True):
        result = tuple(map(int, line.split()))
        if result != expected(row):
            raise ValueError(f"{row}: expected {expected(row)}, received {result}")
    for bad in ("12 3\n", "1 2 3 4 5 6 7 4294967296\n", "1 2 3 4 5 6 7 8 9\n"):
        run = subprocess.run([binary], input=bad, capture_output=True, text=True, timeout=5)
        if run.returncode != 2 or run.stdout:
            raise ValueError(f"bad input not rejected cleanly: {bad!r}")
    print(f"{len(cases)} numerical vectors and 3 invalid inputs passed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("binary", type=Path)
    check(parser.parse_args().binary.resolve(strict=True))
