"""Independent binary64 contact examples, including a rounded exterior point."""
from fractions import Fraction as Q
import math

from bench.contact_domain import RADII, check_bounds, evaluate


def test_exact_interior_rounds_above_64_but_not_above_radius_8():
    a = float.fromhex("0x1.6a09e667f3bcdp+2")
    t = 7 * 2.**-54
    q, s, r = evaluate((a, a, 0., t, t, 0.))
    assert (q - 64) * 2**46 == -Q(6925661896845871, 2305843009213693952)
    assert s == math.nextafter(64., math.inf)
    assert r == 8.

    # Raising s by one further ulp changes r. Here the exact contact is lost.
    q, s, r = evaluate((a, a, math.sqrt(2.**-47), t, t, 0.))
    assert q > 64 and s == 64. + 2 * math.ulp(64.)
    assert r == math.nextafter(8., math.inf)
    assert evaluate((8., 0., 0., 0., 0., 0.)) == (64, 64., 8.)


def test_nonzero_displacement_can_have_zero_radius_or_exceed_the_radius():
    least = 2.**-537
    q, s, r = evaluate((least/2, 0., 0., 0., 0., 0.))
    assert q > 0 and s == r == 0.
    x = 1.125 * least
    q, s, r = evaluate((x, 0., 0., 0., 0., 0.))
    assert q > Q(s) and s == math.ulp(0.)
    assert r == least < x < 2 * r


def test_rational_bounds_cover_all_three_axis_classes_and_atomic_radii():
    assert check_bounds() == 3**3
    assert len(RADII) == 21 and (min(RADII), max(RADII)) == (1.1, 2.3)
    assert (0. - (max(RADII) + max(RADII)), 8. - (min(RADII) + min(RADII))) == (-4.6, 5.8)
