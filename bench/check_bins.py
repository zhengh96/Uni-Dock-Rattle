"""Check exact signed bins against independent Python integer arithmetic."""
import math
import random
import subprocess

from bench.check_alignment import floating, word


def cases():
    tiny = math.ulp(0.)
    large = float.fromhex("0x1.fffffffffffffp1023")
    yield (0., -0., 0., 0., 0., 0.)
    yield (large, large, large, -large, -large, -large)
    yield (large, 8., -large, large, tiny, -large)
    yield (large, 8., -large, large, -tiny, -large)
    yield (8., 0., 0., 0., 0., 0.)
    # Every finite exponent field. Exercise extreme mantissas and severe
    # cancellation simultaneously, including signed subnormals.
    rng = random.Random(18073)
    for e in range(2047):
        v = floating((e << 52) + (1 << 52) - 1)
        u = floating(e << 52)
        yield (v, -u, v, -v, u, v)
        yield (v, v, -v, v, v, -v)
        yield tuple(floating(rng.randrange(2047 << 52) | rng.getrandbits(1) << 63) for _ in range(6))


def scale(value):
    p, q = value.as_integer_ratio()
    return p * ((1 << 1074) // q)


def request(row):
    return "bins " + " ".join(str(word(v)) for v in row) + "\n"


def coefficients(left, right):
    """Subtract signed radix digits first, then convolve each axis with itself."""
    base = 1 << 26
    expected = [0] * 161
    offset, shift = divmod(2148 + 6, 26)
    expected[offset] = -(1 << shift)
    for x, y in zip(left, right, strict=True):
        axis = {}
        for value in (x, -y):
            magnitude = abs(value)
            index = 0
            while magnitude:
                magnitude, digit = divmod(magnitude, base)
                if digit:
                    axis[index] = axis.get(index, 0) + (digit if value > 0 else -digit)
                index += 1
        for i, u in axis.items():
            for j, v in axis.items():
                expected[i+j] += u*v
    return expected


def verify(row, line):
    sign, *bins = map(int, line.split())
    if len(bins) != 161 or max(map(abs, bins)) > (1 << 22) + 108*(1 << 52):
        raise ValueError("signed bin count or magnitude")
    left, right = list(map(scale, row[:3])), list(map(scale, row[3:]))
    exact = sum((x-y)**2 for x, y in zip(left, right, strict=True)) - (64 << 2148)
    if sum(b << (26*i) for i, b in enumerate(bins)) != exact or sign != int(exact < 0):
        raise ValueError(f"exact scaled polynomial or sign differs for {row!r}")
    for i, (actual, expected) in enumerate(zip(bins, coefficients(left, right), strict=True)):
        if actual != expected:
            raise ValueError(f"coefficient {i} differs for {row!r}: {actual} != {expected}")
    return max(map(abs, bins))


def check(binary):
    rows = list(cases())
    proc = subprocess.run([binary], input="".join(map(request, rows)), text=True,
                          capture_output=True, check=True, timeout=60)
    peak = max(verify(r, s) for r, s in zip(rows, proc.stdout.splitlines(), strict=True))
    for v in (math.nan, math.inf, -math.inf):
        bad = subprocess.run([binary], input=request((v,)*6), text=True, capture_output=True,
                             timeout=10)
        if bad.returncode != 2 or bad.stdout:
            raise ValueError("nonfinite coordinate admitted to integer decoding")
    return dict(rows=len(rows), max_bin=peak, exponent_fields=2047)
