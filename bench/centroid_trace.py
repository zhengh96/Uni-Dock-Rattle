"""Validate the first observed centroid call for the reviewed 73af660 x86-64 build."""
from fractions import Fraction as Q
import math
from pathlib import Path
import re

from bench.check_alignment import floating, word
from bench.run import digest

ELF = "f5f00fb101c5126fd3f19b3d815cc8d6b27d6ea7cadfe23e3b8a72ee9fca4150"
LAYOUT = (("50acc", 13), ("50ad4", 2), ("50b0e", 1), ("50b54", 1),
          ("50b9d", 5), ("50be6", 4))


def exact(bits):
    x = floating(bits)
    if not math.isfinite(x):
        raise ValueError("nonfinite centroid observation")
    return Q(x)


def rounded(q):
    """Use exact rational operations and one binary64 rounding at each boundary."""
    try:
        return Q(float(q))
    except OverflowError as error:
        raise ValueError("out-of-range centroid observation") from error


def decode(text):
    rows = []
    for (address, length), row in zip(LAYOUT, text.splitlines(), strict=True):
        if not re.fullmatch(rf"reach {address}(?: [a-f0-9]{{16}}){{{length}}}", row):
            raise ValueError("unexpected centroid position or word format")
        rows.append([int(w, 16) for w in row.split()[2:]])
    return rows


def validate(text):
    rows = decode(text)
    count, one, denominator, *rest = rows[0]
    if not (0 < count <= 2**53 and one == word(1.) and denominator == word(count)):
        raise ValueError("invalid centroid division")
    sx, sy, sz, lx, ly, lz, hx, hy, hz, prior = map(exact, rest)
    inv = rounded(Q(1, count))
    means = [rounded(inv * s) for s in (sx, sy, sz)]
    slopes = []
    distance = Q(0)
    for x, lo, hi in zip(means, (lx, ly, lz), (hx, hy, hz), strict=True):
        if lo > hi:
            raise ValueError("reversed box")
        # Project onto the closed interval, then charge the magnitude
        # of the residual. The selected subgradient at equality is zero.
        residual = x - min(max(x, lo), hi)
        distance = rounded(distance + rounded(abs(residual)))
        slopes.append(10 * ((residual > 0) - (residual < 0)))
    energy = rounded(10 * distance)
    shares = [rounded(inv * g) for g in slopes]
    expected = ([inv, means[0]], [means[1]], [means[2]], [prior, energy, *slopes],
                [rounded(prior + energy), *shares])
    for (pc, _), seen, want in zip(LAYOUT[1:], rows[1:], expected, strict=True):
        if seen != list(map(word, want)):
            raise ValueError(f"centroid words disagree at {pc}")
    return {"count": count, "nonzero_shares": sum(x != 0 for x in shares)}


def check(binary, folder, reference):
    if digest(Path(binary)) != ELF:
        raise ValueError("centroid addresses require the reviewed executable")
    if digest(folder / "response") != digest(reference):
        raise ValueError("debugger changed the output")
    return validate((folder / "words").read_text())
