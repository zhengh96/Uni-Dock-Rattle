"""Compare the geometric radius to correctly rounded square root by exact midpoints."""
from fractions import Fraction as Q
import math
import random
import struct
import subprocess

from bench.check_alignment import word


def cases():
    yield from (-0., 0., 5.e-324, 1., 1023.**2)
    for k in range(-1022, 20):
        p = 2.**k
        yield math.nextafter(p, 0.)
        yield p
        yield math.nextafter(p, math.inf)
    rng = random.Random(10071989)
    for _ in range(256):
        yield rng.random() * 1023.**2


def verify(x, bits):
    y = struct.unpack(">d", struct.pack(">Q", bits))[0]
    if not 0. <= y <= 1024.:
        raise ValueError("nonfinite or unbounded radius")
    if x == 0.:
        if word(x) != bits:
            raise ValueError("lost signed zero")
        return Q(0)
    low = (Q(math.nextafter(y, 0.)) + Q(y)) / 2
    high = (Q(y) + Q(math.nextafter(y, math.inf))) / 2
    if not low**2 <= Q(x) <= high**2 or bits % 2 and Q(x) in (low**2, high**2):
        raise ValueError("incorrect rounding at a midpoint")
    if not max(Q(y) - Q(1, 2**41), Q(0))**2 <= Q(x) <= (Q(y) + Q(1, 2**41))**2:
        raise ValueError("radius error exceeds bound")
    return high - Q(y)


def check(binary):
    xs = list(cases())
    request = "".join(f"radius {word(x)}\n" for x in xs)
    result = subprocess.run([binary], input=request, capture_output=True, text=True, timeout=90)
    if result.returncode:
        raise ValueError(f"radius protocol returned {result.returncode}")
    errors = [verify(x, int(row)) for x, row in zip(xs, result.stdout.splitlines(), strict=True)]
    for x in (-5.e-324, math.nextafter(1023.**2, math.inf), math.nan, math.inf):
        invalid = subprocess.run([binary], input=f"radius {word(x)}\n", capture_output=True,
                                 text=True, timeout=10)
        if invalid.returncode != 2 or invalid.stdout:
            raise ValueError("invalid radius input accepted")
    return dict(cases=len(xs), maximum_upper_half_gap=float(max(errors)))
