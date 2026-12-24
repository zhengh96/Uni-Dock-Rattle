"""Exact one-axis distances expose ties on both ends of the H-bond ramp."""
from collections import Counter
from fractions import Fraction as Q
import math
from pathlib import Path

import pytest

from scripts.proof_audit import MUTATIONS


LOWER = Q(-0.7)
EPS = Q(1, 2**37)


def slope(x):
    return 1 / LOWER if LOWER < x < 0 else 0


@pytest.mark.parametrize("r,a,b,knot", [
    (math.nextafter(1.5, math.inf), 1.1, math.nextafter(1.1, 0.), LOWER),
    (3., 1.5, math.nextafter(1.5, math.inf), Q(0)),
])
def test_tie_can_lose_the_entire_ramp_slope(r, a, b, knot):
    exact = Q(r) - Q(a) - Q(b)
    rounded = Q(math.sqrt(r*r) - (a+b))
    assert 0 < r < 8 and all(17/16 <= p <= 5/2 for p in (a, b))
    assert rounded == knot
    assert abs(exact - rounded) == Q(1, 2**52) < EPS
    assert slope(rounded) == 0 and abs(slope(exact)) > 1


def test_margin_equality_only_guarantees_the_closed_side():
    assert slope(LOWER + EPS) != slope(LOWER)
    assert slope(-EPS) != slope(0)
    assert slope(LOWER - EPS) == slope(LOWER)
    assert slope(EPS) == slope(0)


def test_witness_mutants_remove_the_jump_at_the_same_rounded_gap():
    for r, a, b, knot in (
        (math.nextafter(1.5, math.inf), 1.1, 1.1, LOWER),
        (3., math.nextafter(1.5, 0.), math.nextafter(1.5, math.inf), Q(0)),
    ):
        assert Q(r) - Q(a) - Q(b) == knot
        assert Q(math.sqrt(r*r) - (a+b)) == knot
        assert slope(knot) == 0


def test_margin_uses_real_geometry_and_the_returned_slope():
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    entry = (root / "Lib.antt").read_text().splitlines()
    assert "pub mod HbondMargin" in entry
    assert "pub mod HbondMarginExamples" in entry
    source = (root / "HbondMargin.antt").read_text()
    for name in ("surface_error", "distance_envelope", "hbond_return",
                 "N.displacement2 ", "N.contact_surface ", "H.Contract surface.2",
                 "pub radial_from_geometry :", "pub stable :", "pub expanded :"):
        assert name in source


def test_negative_audit_covers_both_knots_and_the_return_chain():
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    sources = [p.read_text() for p in root.glob("HbondMargin*.antt")]
    targets = Counter(t for m, t, before, _ in MUTATIONS
                      if m == "roundoff" and any(before in s for s in sources))
    assert targets >= Counter(stable=2, expanded=1, return_errors=1,
                              radial_from_geometry=1, lower_tie=1, upper_tie=1)
    for target, radius in (("lower_tie", "lower_radius"), ("upper_tie", "three_halves")):
        assert any(t == target and before.startswith(radius + " = ")
                   for _, t, before, _ in MUTATIONS)
