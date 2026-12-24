"""Exact synthetic controls for the chart used by the squared trans predicate."""
from fractions import Fraction
from pathlib import Path

import pytest


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def sub(a, b):
    return tuple(x-y for x, y in zip(a, b, strict=True))


def cross(a, b):
    return tuple(a[i]*b[j] - a[j]*b[i] for i, j in [(1, 2), (2, 0), (0, 1)])


def polar(a, b, c, d):
    u, v, w = sub(b, a), sub(c, b), sub(d, c)
    p, r = cross(u, v), cross(v, w)
    q = dot(v, v)
    x, y_times_length = dot(p, r), dot(cross(p, r), v)
    # A different signed triple product, taken about B.
    volume = dot(sub(a, b), cross(sub(d, b), v))
    assert y_times_length == q*volume
    if not q or not dot(p, p)*dot(r, r):
        raise ValueError("undefined planes")
    w2 = Fraction(y_times_length**2, q)
    assert w2 == q*volume**2
    assert w2 + x*x == dot(p, p)*dot(r, r)
    return x, volume, w2


def test_mirrors_on_nonunit_oblique_axis_and_cut():
    # An exact translation and a proper rotation scaled by five.
    def transform(x, y, z):
        return 7 + 3*x - 4*y, 1 + 4*x + 3*y, 9 + 5*z

    a, b, c = transform(0, 1, 0), transform(0, 0, 0), transform(2, 0, 0)
    for side in [-1, 1]:
        x, volume, w2 = polar(a, b, c, transform(2, -1, side))
        assert (x, volume) == (-2500, 250*side)
        assert w2 != volume**2
        assert w2 / (w2 + x*x) == Fraction(1, 2)  # |φ|=3π/4
        x, _, w2 = polar(a, b, c, transform(2, 0, side))
        assert x == 0 and w2 > 0  # δ=π/2
    assert polar(a, b, c, transform(2, -1, 0)) == (-2500, 0, 0)


def test_wrong_half_plane_and_collapsed_normals():
    a, b, c = (0, 1, 0), (0, 0, 0), (2, 0, 0)
    # δ=3π/4 and δ=π/4 have equal sine squares. At τ=π/4 the former is active.
    x, _, w2 = polar(a, b, c, (2, 1, 1))
    assert x > 0 and 2*w2 - (w2 + x*x) == 0
    for points in [(a, b, b, c), (b, b, c, a), (a, b, c, (3, 0, 0))]:
        with pytest.raises(ValueError, match="undefined planes"):
            polar(*points)


def test_ordinate_magnitude_and_strict_nonzero_offset():
    # q=4, X=-16 and Y=±12. A magnitude test that uses Y in place of |Y|
    # fails on the reflected point, even though W, V and δ stay unchanged.
    for side in (-1, 1):
        x, t, w = polar((0, 1, 0), (0, 0, 0), (2, 0, 0), (2, -4, 3*side))
        assert x == -16 and 2*t == 12*side
        assert w == 12**2 and x*x+w == 20**2
        assert 2*w > 0  # exact F at zero tolerance
        assert 2*w - Fraction(1, 2)*(w+x*x) > 0  # δ > π/6
    source = Path("roundoff/src/CutFrame.antt").read_text()
    assert "pub magnitude :" in source and "pub away_frame :" in source
    assert "pub endpoints :" in source


def test_cut_frame_has_both_charts_and_same_path():
    source = Path("roundoff/src/CutFrame.antt").read_text()
    for expected in ("pub frame :", "pub path :", "pub on_cut :", "atan2_polar",
                     "atan2_within", "π - abs", "signed_rise", "angle (ray B A)"):
        assert expected in source
