"""Exact witnesses for the orientation laws, including synthetic CUT01 inputs."""
from fractions import Fraction as F
from pathlib import Path

import pytest


def sub(x, y):
    return tuple(a - b for a, b in zip(x, y, strict=True))


def cross(x, y):
    return (x[1]*y[2] - x[2]*y[1], x[2]*y[0] - x[0]*y[2], x[0]*y[1] - x[1]*y[0])


def dot(x, y):
    return sum(a*b for a, b in zip(x, y, strict=True))


def det(x, y, z):
    # Cofactor expansion, separate from the two-normal evaluation.
    return (x[0]*(y[1]*z[2] - y[2]*z[1]) - x[1]*(y[0]*z[2] - y[2]*z[0])
            + x[2]*(y[0]*z[1] - y[1]*z[0]))


def frame(a, b, c, d):
    u, v, w = sub(b, a), sub(c, b), sub(d, c)
    p, q = cross(u, v), cross(v, w)
    terms = (det(a, d, c), det(b, c, d), det(a, b, d), det(a, c, b))
    t = sum(terms)
    assert t == det(sub(a, b), sub(d, c), v) == dot(p, w)
    raw = dot(cross(p, q), v)
    assert raw == dot(v, v)*t
    assert dot(p, q)**2 + dot(v, v)*t**2 == dot(p, p)*dot(q, q)
    return terms, raw, dot(p, q)


def test_translation_requires_the_last_determinant():
    points = ((0, 1, 0), (1, 0, 0), (1, 0, 1), (0, 0, 0))
    terms, raw, x = frame(*points)
    assert (terms, raw, x) == ((0, 0, 0, 1), 1, 1)
    translated = [sub(p, points[1]) for p in points]
    assert frame(*translated) == ((1, 0, 0, 0), raw, x)


def test_orientation_and_nonunit_axis():
    a, b, c, d = (0, 1, 0), (0, 0, 0), (2, 0, 0), (2, 0, 1)
    terms, raw, x = frame(a, b, c, d)
    assert (sum(terms), raw, x) == (2, 8, 0)
    assert F(raw, 2) == 4  # y = |v| T. The sine here is +1.
    assert frame(d, b, c, a)[1:] == (-8, 0)


@pytest.mark.parametrize("side", [-1, 1])
def test_cut01_side_and_exact_cut(side):
    eps = F(1, 2**52)
    b, c = (0, 0, 0), (1, 0, 0)
    a, d = (0, 1 + eps, side), (1, -1, side*(eps/2 - 1))
    assert all(F(float(x)) == x for p in (a, d) for x in p)
    _, y, x = frame(a, b, c, d)
    assert x < 0 and y == side*(eps*eps - eps)/2
    assert frame((0, 1, side), b, c, (1, -1, -side))[1:] == (0, -2)
    assert frame(b, b, c, d)[1:] == (0, 0)  # degenerate, no signed angle


def test_orientation_law_targets():
    source = Path("roundoff/src/OrientationLaw.antt").read_text()
    for name in ("expansion", "rooted", "projected", "signed_rise", "away",
                 "sine_path", "on_cut", "radius2", "normalized"):
        assert source.count(f"pub {name} :") == 1
    # Keep each false conclusion independently targetable by the audit.
    for text in ("+ triple A C B ≡", "≡ triple (minus B A) (minus C B) (minus D C)",
                 "≡ dot v v * volume A B C D", "≡ volume A B C D * sqrt (axis2 B C)",
                 "Same (volume (A t z) (B t z) (C t z) (D t z))"):
        assert source.count(text) == 1
