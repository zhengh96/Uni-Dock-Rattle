"""PEAKCONE01. Exact synthetic coordinates, no stored angle in the guard."""
from fractions import Fraction as F
import math
from pathlib import Path

import pytest

from tests.test_orientation_law import frame, dot, sub


H = F(4716158501352293, 2**52)
MUTATIONS = (
    ("strict_ordinate", "abs y < h * x", "abs y < ½ * h * x"),
    ("angle_bound", "abs (atan2 y x cut) < h", "abs (atan2 y x cut) < ½ * h"),
    ("angle_sign", "(𝟘 < t → 𝟘 < φ)", "(𝟘 < t → φ < 𝟘)"),
    ("stored_lower", "stored ≤ third", "rat (4716158501352294 // 4503599627370496) ≤ third"),
    ("central", "vertical A B C D < h * x", "volume A B C D * volume A B C D < h * x"),
)


def cone(points, tol):
    assert all(F(float(z)) == z for p in points for z in p)
    terms, raw, x = frame(*points)
    v = sub(points[2], points[1])
    q, t, h = dot(v, v), sum(terms), H - tol
    assert raw == q*t
    return q, x, t, (q > 0 and x > 0 and t != 0 and h > 0 and q*t*t < (h*x)**2)


def aligned(z, *, x=1, length=2):
    return (0, 1, 0), (0, 0, 0), (length, 0, 0), (length, x, z)


@pytest.mark.parametrize("sign", [-1, 1])
def test_strict_selection(sign):
    tol = H - F(1, 2)
    z = sign * F(3, 8)
    q, x, t, selected = cone(aligned(z), tol)
    assert selected and (q, x, t) == (4, 4, 2*z)
    # |Y|/X = 3/8, and atan(3/8) >= 3/8 - (3/8)^3/3 > 1/4.
    assert abs(z) - abs(z)**3/3 > (H - tol)/2
    assert not cone(aligned(sign * F(1, 2)), tol)[-1]
    assert not cone(aligned(z, x=-1), tol)[-1]
    assert not cone(aligned(0), tol)[-1]
    assert not cone(aligned(z), H)[-1]
    assert not cone(aligned(z), H+1)[-1]
    assert not cone(aligned(z, length=0), tol)[-1]


def test_oblique_axis_and_omitted_q():
    p = (1, -1, 0), (0, 0, 0), (1, 1, 0), (2, 0, F(1, 2))
    assert cone(p, H-F(1, 2)) == (2, 4, -1, True)
    q, x, t, selected = cone(aligned(1, length=4), H-F(1, 2))
    assert not selected and t*t < F(x, 2)**2 and q*t*t == x*x
    # The exact angle is pi/4, above the half-radian bound.


def test_stored_width_is_below_the_true_half_period():
    assert F(math.pi/3) == H
    # cos(3H/2) >= c by doubling a positive lower bound, rounding down
    # after each step. The next word is ruled out independently by Machin.
    x = 3*H/2
    scale = 2**128
    c = F(int(scale*(1 - (x/2**28)**2/2)), scale)
    for _ in range(28):
        assert c > 0
        c = F((scale*(2*c*c-1)) // 1, scale)
    assert c > 0

    def series(q, n):
        return sum(F((-1)**k, (2*k+1)*q**(2*k+1)) for k in range(n))

    low = 16*series(5, 16) - 4*series(239, 5)
    high = 16*series(5, 17) - 4*series(239, 4)
    assert 3*(H + F(1, 2**53)) < low < high < 3*(H + F(1, 2**52))


def test_proof_obligations():
    source = Path("roundoff/src/PeakCone.antt").read_text()
    for name, before, after in MUTATIONS:
        assert source.count(f"pub {name} :") == 1
        assert source.count(before) == 1 and after not in source
    assert source.count("pub central :") == 1
