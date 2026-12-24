"""Independent ordered-sum checks for signed pair energies after soft capping."""

from fractions import Fraction as Q
from itertools import permutations
import random
import struct
import subprocess


def rows():
    yield []
    yield [-0., 5e-324, -5e-324, 1., -128., 128.]
    yield [-5., -(2.**-54), 10.]
    yield [-5., 10., -(2.**-54)]
    yield [-128.] * 8191
    yield [128.] * 8191
    yield [10., -5., -(2.**-54)] * 2000
    yield from sorted(set(permutations((-5., 10., -2.**-54, 10., -5.))))
    rng = random.Random(314159)
    for length in range(1, 129):
        yield [rng.uniform(-128., 128.) for _ in range(length)]


def word(x):
    return struct.unpack(">Q", struct.pack(">d", x))[0]


def request(row):
    return " ".join(["sum", *(str(word(x)) for x in row)]) + "\n"


def verify(row, response):
    exact = Q(0)
    staged = 0.
    for u in row:
        if not -128. <= u <= 128.:
            raise ValueError("invalid probe input")
        staged += u*(10./(10.+u)) if u > 0. else u
        x = Q(u)
        exact += x*10/(10+x) if x > 0 else x
    if str(word(staged)) != response:
        raise ValueError(f"ordered sum mismatch on {len(row)} pair energies")
    error = abs(Q(staged) - exact)
    if error > len(row) * (Q(1, 1 << 31) + Q(1, 1 << 40)):
        raise ValueError("sum exceeds absolute error bound")
    return error


def check(binary):
    data = list(rows())
    probe = subprocess.run([binary], input="".join(map(request, data)), capture_output=True,
                           text=True, timeout=90)
    if probe.returncode:
        raise ValueError(f"ordered reduction protocol returned {probe.returncode}")
    answers = probe.stdout.splitlines()
    errors = [verify(row, answer) for row, answer in zip(data, answers, strict=True)]
    if answers[2] == answers[3]:
        raise ValueError("cancellation pair did not distinguish arithmetic order")
    for invalid in (request([128.00000000000003]), request([float("nan")]), request([0.] * 8192),
                    "sum oops\n"):
        run = subprocess.run([binary], input=invalid, capture_output=True, text=True, timeout=10)
        if run.returncode != 2 or run.stdout:
            raise ValueError("malformed sum row did not fail cleanly")
    return dict(cases=len(data), longest=max(map(len, data)), max_abs=float(max(errors)))
