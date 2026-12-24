"""Retain the short-ray counterexample and exercise both sides of the guard."""
from fractions import Fraction

from bench import check_ray
from bench.check_alignment import word


def test_square_underflow_can_break_the_direction_dot_bound():
    a = 2.**-537
    b = .625 * a
    row = (a, b, b, 0., 0., 0.)
    assert row in check_ray.cases()
    assert b*b == 0. and a*a == 5e-324
    axes = (1., .625, .625)
    assert sum(Fraction(x)**2 for x in axes) == Fraction(57, 32) > Fraction(3, 2)
    observed = tuple(map(word, (a, b, b, a*a, a, 1./a, *axes)))
    assert check_ray.check(row, observed)[2] is None


def test_applied_rays_are_checked_against_the_unit_length_domain():
    assert check_ray.norm2((1., 0., 0.)) == 1
    assert check_ray.norm2((1., .625, .625)) == Fraction(57, 32)
    assert check_ray.norm2((1., 2.**-30, 0.)) > 1
