"""Exact first-order coefficients versus the normalized-area formula."""

from fractions import Fraction
from itertools import product
from math import isqrt
from pathlib import Path

import pytest


def dot(x, y):
    return sum(a * b for a, b in zip(x, y, strict=True))


def quotient_slope(area, target, speed):
    # Match constant and linear coefficients in score(t) * denominator(t).
    linear = dot(area, target)
    numerator = linear**2, 2 * linear * dot(speed, target)
    denominator = dot(area, area), 2 * dot(area, speed)
    if denominator[0] == 0:
        raise ValueError("zero area")
    value = Fraction(numerator[0], denominator[0])
    return (numerator[1] - value * denominator[1]) / denominator[0]


def tangent(area, target, threshold=Fraction(1, 10**6)):
    square = dot(area, area)
    length = isqrt(square)
    assert length**2 == square
    if not 0 < threshold < length:
        raise ValueError("outside the strict active region")
    n = tuple(Fraction(x, length) for x in area)
    c = dot(n, target)
    return tuple(2 * c * (b - c * u) / length for b, u in zip(target, n, strict=True))


def test_all_axes_and_orientations():
    targets = [(1, 0, 0), (0, 1, 0), (0, 0, 1), (1, -3, 2)]
    areas = [(3, 4, 0), (0, -4, -3), (4, -3, 0), (2, 1, -2), (1, 0, 0)]
    for a, b, d in product(areas, targets, product((-1, 0, 1), repeat=3)):
        slope = quotient_slope(a, b, d)
        assert dot(tangent(a, b), d) == slope
        assert dot(tangent(a, b), a) == 0
        assert quotient_slope(tuple(-x for x in a), b, d) == -slope
        assert quotient_slope(tuple(2 * x for x in a), b, d) == slope / 2


def test_projection_and_length_are_both_needed():
    a, b, d = (3, 4, 0), (1, 0, 0), (0, 1, 0)
    slope = quotient_slope(a, b, d)
    # The linear coefficient of the denominator is 8, the numerator is 9.
    assert slope == Fraction(-9 * 8, 25**2) == dot(tangent(a, b), d)
    assert dot(b, d) == 0  # Omitting the tangential projection gives zero.
    wrong_inverse = -dot(a, b)**2 * 2 * dot(a, d) * Fraction(1, 5)**2
    assert wrong_inverse == Fraction(-72, 25) != slope
    assert quotient_slope((1, 1, 0), b, d) == Fraction(-1, 2)


def test_varying_prefactor_and_reversed_target():
    # The full path is t * (e1 · -e1)^2 / |e1|^2 = t.
    a, b, d = (1, 0, 0), (-1, 0, 0), (0, 0, 0)
    cosine = dot(a, b)
    assert cosine == -1
    energy_slope = Fraction(cosine**2, dot(a, a))
    assert energy_slope == 1
    assert dot(tangent(a, b), d) == quotient_slope(a, b, d) == 0


def test_domain_excludes_switch_and_zero():
    with pytest.raises(ValueError, match="zero area"):
        quotient_slope((0, 0, 0), (1, 0, 0), (0, 1, 0))
    for threshold in (1, 2):
        with pytest.raises(ValueError, match="strict active"):
            tangent((1, 0, 0), (1, 0, 0), threshold)


def test_real_proof_entry_points():
    path = Path(__file__).resolve().parents[1] / "analysis/src/RingNormal.antt"
    text = path.read_text()
    for name in ("projection", "perpendicular", "along", "weighted", "active", "witness"):
        assert f"pub {name} :" in text
    assert "DerivAt (score" in text
    assert "dot (tangent" in text
