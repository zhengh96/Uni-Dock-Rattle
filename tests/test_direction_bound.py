"""Exact rational witnesses for strict saturation of the angular switch."""
from fractions import Fraction as Q
import math
from pathlib import Path

from scripts.proof_audit import MUTATIONS


def test_existing_absolute_budget_alone_cannot_prove_saturation():
    over = math.nextafter(1., math.inf)
    assert 0 < Q(over) - 1 < Q(1, 2**42)
    assert over > 1. and not 1. < 1.


def test_stored_threshold_neighbors_and_signed_zero():
    knot = -0.76604444
    samples = [-2., math.nextafter(knot, -math.inf), knot,
               math.nextafter(knot, 0.), knot/2, math.nextafter(0., -1.), -0., 0., 2.]
    for c in samples:
        target = min(Q(1), max(Q(0), Q(c)/Q(knot)))
        actual = 1. if c <= knot else 0. if c >= 0. else (0.-c)/(0.-knot)
        assert Q(actual) == Q(float(target))
        assert 0 <= Q(actual) <= 1
    assert math.nextafter(knot, 0.) / knot < 1.


def test_explicit_direction_bounds_discharge_the_early_exit_premise():
    src = Path(__file__).resolve().parents[1] / "roundoff/src"
    assert "pub mod DirectionBound" in (src / "Lib.antt").read_text().splitlines()
    proof = (src / "DirectionBound.antt").read_text()
    for part in ("N.explicit_direction ", "fl_mono", "F.explicit ", "R.Safe ",
                 "pub explicit_safe :", "pub no_hydrogens :", "pub response_range :"):
        assert part in proof

    targets = [name for mod, name, old, _ in MUTATIONS if mod == "roundoff" and old in proof]
    assert sorted(targets) == [
        "candidate", "early_explicit", "explicit_safe", "no_hydrogens", "quotient",
        "response_range", "saturated",
    ]
