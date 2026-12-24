"""Rational checks of the squared radius, retaining the two endpoints."""
from fractions import Fraction as Q
import math
from pathlib import Path

import pytest


FLOOR = 2.**-20
LIMIT = Q(1, 2**46)
ZERO = (0., 0., 0.)


def exact2(a, b):
    return sum((Q(x) - Q(y))**2 for x, y in zip(a, b, strict=True))


def radius(a, b):
    x, y, z = (i - j for i, j in zip(a, b, strict=True))
    return math.sqrt((x*x + y*y) + z*z)


@pytest.mark.parametrize("a,b", [
    ((FLOOR, 0., -0.), ZERO),
    ((1e-6, 2.**-538, -2.**-537), ZERO),
    ((1., 1., 0.), ZERO),
    ((1., 2., 3.), (2.**-54, -2.**-53, 2.**-52)),
    ((16384., -16384., 3.), (16384.-FLOOR, -16384., 3.)),
    ((math.nextafter(8., 0.), 0., 0.), ZERO),
    ((8., 0., 0.), (2.**-54, 0., 0.)),
])
def test_squared_radius_uses_the_exact_difference_and_the_stored_length(a, b):
    q = exact2(a, b)
    r = radius(a, b)
    assert max(map(abs, a+b)) <= 16384 and q < 64 and r >= FLOOR
    assert abs(q - Q(r)**2) <= LIMIT * Q(r)**2


def test_sqrt_two_refutes_a_half_ulp_relative_budget_for_the_square():
    a = (1., 1., 0.)
    rr = Q(radius(a, ZERO))**2
    q = exact2(a, ZERO)
    assert q == 2 and rr > q
    assert rr - q > rr / 2**53
    assert abs(q - Q(radius(a, ZERO))) > LIMIT * rr


def test_nonzero_and_zero_rounded_lengths_both_need_a_lower_guard():
    for x, expected in [(2.**-538, 0.), (9 * 2.**-540, 2.**-537)]:
        a = (x, 0., 0.)
        r = radius(a, ZERO)
        assert r == expected < FLOOR
        assert abs(exact2(a, ZERO) - Q(r)**2) > LIMIT * Q(r)**2


def test_public_obligation_preserves_both_points_and_the_generated_contract():
    path = Path(__file__).resolve().parents[1] / "roundoff/src/RayNorm.antt"
    source = path.read_text()
    statement = source.split("pub squared :", 1)[1].split("squared a b c u v w out", 1)[0]
    assert " ".join(statement.split()) == (
        "(a b c u v w : Float) (out : N.direction_ray_result) "
        "→ Coordinate a → Coordinate b → Coordinate c → Coordinate u → Coordinate v → Coordinate w "
        "→ exact2 a b c u v w < nat 64 → N.direction_ray a b c u v w out "
        "→ bit 20 ≤ val out.1 "
        "→ let q = exact2 a b c u v w in let r = val out.1 in abs (q - r * r) ≤ bit 46 * (r * r)"
    )
