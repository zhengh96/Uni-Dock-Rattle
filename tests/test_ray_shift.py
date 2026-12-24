"""A weighted explicit angle changes the cap and the radial slope together."""
from fractions import Fraction as Q
from itertools import product
from pathlib import Path


M = Q(1, 2**32)
D = Q(1, 2**11) + Q(1, 2**26)
SOURCE = Path(__file__).resolve().parents[1]/"roundoff/src"


def multiplier(e):
    return (Q(10)/(10+max(e, 0)))**2


def test_exact_affine_contact_at_both_sides_of_cap():
    # Independent derivative of 10 E/(10+E) above zero and E below.
    # Only the direction weight changes. Keep the radial location fixed.
    for e, a, b, c, distance in product((-1, -M/2, 0, M/2, 1, 10),
                                        (-1, 0, 1), (-2, 0, 3), (-5, 0, 7), (-M, M)):
        f = e + a*distance
        after = (b+c*distance)*multiplier(f)
        before = b*multiplier(e)
        assert abs(after-before) <= abs(c)*M + abs(b)*abs(a)*M/5
        assert abs(a*multiplier(f)-a*multiplier(e)) <= abs(a)**2*M/5
    # At zero a move into positive energy changes even a constant radial input.
    assert multiplier(M) != multiplier(0)
    assert multiplier(-M) == multiplier(0)
    # A vanishing angular coefficient need not imply zero radial change.
    assert abs((1+M)*multiplier(-1)-multiplier(-1)) == M


def test_each_gradient_cost_can_be_necessary_in_isolation():
    # Existing update residual, changed radial projection, changed angular
    # multiplier times the stored derivative, exact multiplier times drift.
    for on, r, da, drift, local in product((False, True), (Q(0), M), (Q(0), M),
                                          (Q(0), D), (Q(0), M)):
        d, target_a = Q(2), Q(3, 4)
        stored = (r if on else 0) + (target_a+da)*d + local
        goal = target_a*(d-drift)
        parts = (local, r if on else 0, da*abs(d), abs(target_a)*drift)
        assert abs(stored-goal) == sum(parts)
        for term in parts:
            if term:
                assert abs(stored-goal) > sum(parts)-term
    # Charging only the stored multiplier for the derivative drift misses
    # the cross term even with a zero stored update.
    assert M*(2+D) > M*2


def test_reference_propagates_to_ordered_update():
    text = (SOURCE/"RayShift.antt").read_text()
    assert "pub radial_change :" in text and "sensitivity" in text
    assert "pub adjust :" in text
    assert "abs (real d)" in text and "abs exact_angle" in text
    assert "pub mod RayShift" in (SOURCE/"Lib.antt").read_text()
