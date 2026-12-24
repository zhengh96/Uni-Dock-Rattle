"""Energy per signed alignment row. Distances and amplitudes are binary64 inputs."""
from decimal import Decimal as D, localcontext
from fractions import Fraction as Q
import math
import random
import struct
import subprocess

from bench.near64 import verify_exp


def word(x):
    return struct.unpack(">Q", struct.pack(">d", x))[0]


def floating(bits):
    return struct.unpack(">d", struct.pack(">Q", bits))[0]


def cases():
    for r in (-0., 0., 5e-324, math.nextafter(1., 0.), 1., math.nextafter(1., 2.),
              8., 236., 237., 248., 249., 250., 1024.):
        for a in (0., -0., 5e-324, -1., 0.03, 30., -4096., 4096.):
            yield r, a
    rng = random.Random(7319)
    for scale in (1., 2., 30., 1024.):
        for _ in range(256):
            yield rng.random()*scale, rng.uniform(-4096., 4096.)


def verify(r, a, row):
    bits = tuple(map(int, row.split()))
    x, t, e = map(floating, bits)
    if not 0. <= t <= 32. or not math.isfinite(e):
        raise ValueError("outside alignment domain")
    if (bits[0], bits[2]) != (word(3.*(1.-r)), word(a/(1.+t))):
        raise ValueError("changed exponent or division order")
    verify_exp(x, t)
    argument = abs(Q(x) - 3*(1-Q(r)))
    division = abs(Q(e) - Q(a)/(1+Q(t)))
    with localcontext() as ctx:
        ctx.prec = 90
        actual = (D(3)*(1-D(r))).exp()
        exp = abs(D(t) - actual)
        energy = abs(D(e) - D(a)/(1+actual))
        if (argument > Q(1, 1 << 39) or division > Q(1, 1 << 34)
                or exp > D(2)**-34 or energy > D(2)**-21):
            raise ValueError("alignment discrepancy")
    return tuple(map(float, (argument, division, exp, energy)))


def check(binary):
    data = list(cases())
    request = "".join(f"align {word(r)} {word(a)}\n" for r, a in data)
    result = subprocess.run([binary], input=request, capture_output=True, text=True, timeout=90)
    if result.returncode:
        raise ValueError(f"alignment protocol returned {result.returncode}")
    errors = [verify(*inputs, row) for inputs, row in zip(data, result.stdout.splitlines(), strict=True)]
    for r, a in ((-5e-324, 0.), (math.nextafter(1024., math.inf), 0.), (0., math.inf),
                 (0., math.nextafter(4096., math.inf)), (math.nan, 1.)):
        invalid = subprocess.run([binary], input=f"align {word(r)} {word(a)}\n",
                                 capture_output=True, text=True, timeout=10)
        if invalid.returncode != 2 or invalid.stdout:
            raise ValueError("invalid alignment inputs accepted")
    return dict(cases=len(data), maxima=dict(zip(("argument", "division", "exp", "energy"),
                                                 map(max, zip(*errors)), strict=True)))
