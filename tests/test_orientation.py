"""Exact rational differences against the development orientation adapter."""
from fractions import Fraction as Q
import hashlib
from itertools import permutations
import math
import os
from pathlib import Path
import random
import struct
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
ZERO = (0., 0., 0.)
TINY = math.ulp(0.)
MAX = sys.float_info.max


@pytest.fixture(scope="module", params=["preview"] + (["native"] if "ORIENTATION_PROBE" in os.environ else []))
def probe(request, tmp_path_factory):
    if request.param == "native":
        exe = Path(os.environ["ORIENTATION_PROBE"]).resolve(strict=True)
        assert hashlib.sha256(exe.read_bytes()).hexdigest() == os.environ["ORIENTATION_SHA256"]
        return exe
    directory = tmp_path_factory.mktemp("orientation")
    subprocess.run([sys.executable, "-B", "scripts/dev_dialect.py", directory], cwd=ROOT, check=True)
    exe = directory / "probe"
    subprocess.run(["rustc", "--edition=2024", "-C", "overflow-checks=yes", "bench/orientation.rs",
                    "-o", exe], cwd=ROOT, check=True, env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(directory)))
    return exe


def word(x):
    return int.from_bytes(struct.pack(">d", x), "big")


def scalar(bits):
    return struct.unpack(">d", bits.to_bytes(8, "big"))[0]


def exact(points):
    a, b, c, d = (tuple(map(Q, point)) for point in points)
    # Form differences first and evaluate the scalar triple product directly.
    return sum(((a[j]-b[j])*(d[k]-c[k]) - (a[k]-b[k])*(d[j]-c[j])) * (c[i]-b[i])
               for i, j, k in ((0, 1, 2), (1, 2, 0), (2, 0, 1)))


def expected(points):
    if not all(math.isfinite(v) for p in points for v in p):
        return "invalid"
    value = exact(points)
    if not value:
        return "0 0 0"
    # The reduced denominator is a power of two. Convert only the normalized
    # fraction to float, leaving CPython to round an exact rational in [1,2).
    e = abs(value.numerator).bit_length() - value.denominator.bit_length()
    m = float(abs(value) / Q(2)**e)
    if m == 2:
        m, e = 1., e + 1
    return f"{1 if value > 0 else -1} {word(m)} {e}"


def compare(probe, cases):
    cases = list(cases)
    text = "".join(" ".join(str(word(v)) for p in points for v in p) + "\n" for points in cases)
    run = subprocess.run([probe], input=text, text=True, capture_output=True, timeout=30, check=True)
    lines = run.stdout.splitlines()
    assert len(lines) == len(cases) > 0
    for points, got in zip(cases, lines, strict=True):
        assert got == expected(points), points


def test_cut01(probe):
    cases = []
    for s in (1, -1):
        for d in (2.**-52, 0.):
            for t in ((0., d/2, 2*d, 2.**-20) if d else (0.,)):
                row = ((0., 1+d, s), ZERO, (1., 0., 0.), (1., -1., s*(t-1)))
                assert exact(row) == s*(Q(t)-Q(d)+Q(t)*Q(d))
                if d and t == d/2:
                    assert (1+d)*(s*(t-1)) + s == 0.
                    assert exact(row) == s*(-Q(1, 2**53)+Q(1, 2**105))
                cases.append(row)
    compare(probe, cases)


def test_permutations_and_exact_translations(probe):
    base = ((0., 1., 0.), ZERO, (1., 0., 0.), (1., 0., 1.))
    assert exact(base) == 1
    cases = []
    for shift in (ZERO, (2.**52, -2.**52, 2.**50), (-1., 3., -7.)):
        moved = tuple(tuple(x+y for x, y in zip(p, shift, strict=True)) for p in base)
        assert exact(moved) == 1
        cases.extend(permutations(moved))
    compare(probe, cases)


def test_full_range_and_cancellation(probe):
    m = MAX
    tetra = ((m, m, m), (-m, m, -m), (m, -m, -m), (-m, -m, m))
    assert abs(exact(tetra)) == 16 * Q(m)**3
    cases = list(permutations(tetra))
    # Individual products contain MAX**2 * TINY. All but TINY**3 cancels.
    almost_flat = ((m, m, TINY), (m, m, 0.), (0., TINY, 0.), (TINY, 2*TINY, 0.))
    assert exact(almost_flat) == Q(TINY)**3
    cases.extend(permutations(almost_flat))
    cases.extend([(ZERO,)*4, ((-0., -0., -0.),)*4,
                  (tetra[0], tetra[1], tetra[2], tetra[1]),
                  ((m, TINY, 0.), (m, 0., 0.), (0., m, 0.), (m, 0., TINY))])
    for h in (TINY, sys.float_info.min, 1., m):
        for s in (-h, h):
            case = ((0., s, 0.), ZERO, (h, 0., 0.), (0., 0., h))
            assert exact(case) == Q(s)*Q(h)**2
            cases.append(case)
    for y in (1e-16, math.nextafter(1e-16, 0.), math.nextafter(1e-16, 1.)):
        cases.append(((0., y, 0.), ZERO, (1., 0., 0.), (1., 0., 1.)))
    compare(probe, cases)


def test_nearest_even_sticky_and_exponent_carry(probe):
    cases = []
    # At one half ulp, perturb the determinant by less than 2^-1073.
    for k, z, rounded in [(2.**-53, 0., 1.), (3*2.**-53, 0., 1.+2.**-51),
                          (2.**-53, TINY, 1.), (2.**-53, -TINY, 1.+2.**-52),
                          (-2.**-54, 0., 1.)]:
        row = ((0., 1., z), (0., -k, 0.), (1., -k, 0.), (1., 1., 1.))
        assert exact(row) == (1+Q(k))*(1-Q(z))
        assert expected(row) == f"1 {word(rounded)} 0"
        cases.extend((row, (row[3], row[1], row[2], row[0])))
    compare(probe, cases)


def test_every_finite_exponent_and_mixed_scales(probe):
    rng = random.Random(0xC0701)
    cases = []
    for exponent in range(2047):
        x = scalar((exponent << 52) | rng.getrandbits(52))
        cases.append(((0., x, 0.), ZERO, (1., 0., 0.), (0., 0., -1.)))
    def number():
        return scalar((rng.getrandbits(1) << 63) | (rng.randrange(2047) << 52) | rng.getrandbits(52))
    cases.extend(tuple(tuple(number() for _ in range(3)) for _ in range(4)) for _ in range(256))
    compare(probe, cases)


def test_nonfinite_in_every_slot_even_when_coplanar(probe):
    cases = []
    for x in (math.inf, -math.inf, math.nan, scalar(0xfff0000000000001)):
        for i in range(12):
            values = [0.] * 12
            values[i] = x
            cases.append(tuple(tuple(values[k:k+3]) for k in range(0, 12, 3)))
    compare(probe, cases)


@pytest.mark.parametrize("row", ["0 " * 11, "0 " * 13, "0 " * 11 + str(1 << 64)])
def test_protocol_rejects_incomplete_or_invalid_words(probe, row):
    run = subprocess.run([probe], input=row+"\n", text=True, capture_output=True, timeout=10)
    assert run.returncode == 2 and not run.stdout
