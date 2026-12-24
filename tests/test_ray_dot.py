"""Exact rational witnesses for the real dot product perturbation."""
from fractions import Fraction
from itertools import product
from pathlib import Path


E = Fraction(1, 2**36)


def dot(left, right):
    return sum(a*x for a, x in zip(left, right, strict=True))


def test_component_box_includes_the_quadratic_error():
    # Arbitrary component bounds, without an ideal unit-vector premise.
    limit = 3 * (2*E + E*E)
    extremes = set()
    for values in product((-1, 1), repeat=6):
        baseline = dot(values[:3], values[3:])
        stored = tuple(n*(1+E) for n in values)
        error = dot(stored[:3], stored[3:]) - baseline
        assert abs(error) <= limit
        if abs(error) == limit:
            extremes.add(error)
    assert extremes == {-limit, limit}
    assert 2*E < (1+E)**2 - 1
    assert Fraction(1, 2**34) < limit <= Fraction(1, 2**33)


def test_unit_rays_allow_opposite_signs_and_cancellation():
    a, b = Fraction(3, 5), Fraction(4, 5)
    left, right = (a, b, 0), (-b, a, 0)
    assert dot(left, left) == dot(right, right) == 1
    assert dot(left, right) == 0
    for sign in (-1, 1):
        stored = (a-sign*E, b+sign*E, E)
        other = (-b+sign*E, a+sign*E, -E)
        error = dot(stored, other)
        assert error == sign*2*(a+b)*E - E*E
        assert 0 < sign*error < 8*E


def test_wrong_component_assignments_are_observable():
    i, j, k = (1, 0, 0), (0, 1, 0), (0, 0, 1)
    assert dot(i, i) == dot(k, k) == 1
    assert dot(i, j) == dot((0, 0, 0), k) == 0
    assert dot((-1, 0, 0), i) == -1  # wrong sign of a

    # Duplicate Y's magnitude guard. The error in c is amplified by Z.
    assert dot((0, 0, E), (0, 0, 16)) > 8*E
    # Duplicate y's closeness guard. The ideal right vector is i.
    assert dot(k, (1, 0, 1)) - dot(k, i) > 8*E


MUTATIONS = (
    ("dot_term", "≤ e + e + e * e", "≤ e + e"),
    ("perturb", "abs Y ≤ 𝟙 → abs Z ≤ 𝟙", "abs Y ≤ 𝟙 → abs Y ≤ 𝟙"),
    ("perturb", "abs (a - A) ≤ rat (bit 36)", "abs (a + A) ≤ rat (bit 36)"),
    ("perturb", "abs (z - Z) ≤ rat (bit 36)", "abs (y - Y) ≤ rat (bit 36)"),
    ("perturb", "a * x + b * y + c * z", "a * y + b * x + c * z"),
    ("perturb", "(A * X + B * Y + C * Z)", "(A * X + B * Y)"),
    ("perturb", "(A * X + B * Y + C * Z)) ≤ rat (bit 33)",
                "(A * X + B * Y + C * Z)) ≤ rat (bit 34)"),
)


def test_direct_mutations_address_the_intended_declarations():
    source = Path(__file__).resolve().parents[1] / "roundoff/src/RayDot.antt"
    text = source.read_text()
    assert "pub perturb : (a b c x y z A B C X Y Z : ℝ)" in text
    for name, before, after in MUTATIONS:
        statement = text.split(name + " :", 1)[1].split("\n" + name + " ", 1)[0]
        assert text.count(before) == 1 and before in statement and before != after
