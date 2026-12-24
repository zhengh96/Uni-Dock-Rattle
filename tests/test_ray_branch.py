"""Rational witnesses for carrying the represented-dot branch to real rays."""
from fractions import Fraction
from pathlib import Path


THRESHOLD = Fraction.from_float(-0.76604444)
GAIN = -1 / THRESHOLD
DOT_ERROR = Fraction(1, 2**46)
RAY_ERROR = Fraction(1, 2**33)
MARGIN = Fraction(1, 2**32)
SLOPE_ERROR = Fraction(1, 2**42)
WEIGHT_ERROR = Fraction(1, 2**41)


def stable(d, weight, slope):
    if d + DOT_ERROR <= THRESHOLD:
        return weight == 1 and slope == 0
    if d >= DOT_ERROR:
        return weight == slope == 0
    if THRESHOLD + DOT_ERROR < d and d + DOT_ERROR < 0:
        return abs(weight + d*GAIN) <= WEIGHT_ERROR and abs(slope + GAIN) <= SLOPE_ERROR
    return True  # Stable makes no promise in either transition band.


def test_exact_constants_and_both_closed_outer_margins():
    assert THRESHOLD == -Fraction(6899914909066481, 2**53)
    assert 1 < GAIN < Fraction(3, 2)
    assert RAY_ERROR + DOT_ERROR < MARGIN
    assert WEIGHT_ERROR + RAY_ERROR*GAIN < MARGIN
    for t, target in [(THRESHOLD-MARGIN, 1), (MARGIN, 0)]:
        for d in (t-RAY_ERROR, t+RAY_ERROR):
            assert stable(d, target, 0)
            assert not stable(d, 1-target, 0)


def test_ramp_needs_error_for_both_sources():
    for t in (THRESHOLD+MARGIN+DOT_ERROR, Fraction(-1, 2), -MARGIN-DOT_ERROR):
        for side in (-1, 1):
            d = t + side*RAY_ERROR
            # Round each exact rational target once to form a possible Float.
            w = Fraction.from_float(float(-d*GAIN))
            p = Fraction.from_float(float(-GAIN))
            assert stable(d, w, p) and not stable(d, w, -p)
            assert RAY_ERROR < abs(w+t*GAIN) < MARGIN
            assert abs(w-t*GAIN) > MARGIN
            assert abs(p+GAIN) <= SLOPE_ERROR < abs(p-GAIN)


def test_narrower_margins_can_select_a_plateau():
    for t, d, w in [(THRESHOLD+MARGIN/4, THRESHOLD-MARGIN/4, 1),
                    (-MARGIN/4, MARGIN/4, 0)]:
        assert THRESHOLD + MARGIN/8 < t < -MARGIN/8
        assert abs(t-d) == RAY_ERROR and stable(d, w, 0)
        assert GAIN > SLOPE_ERROR
    # Even equality at t=2^-33 allows d=0 where Stable has no conclusion.
    assert stable(0, 1, 0) and stable(0, 0, 0)


def test_a_larger_input_budget_breaks_the_outer_guarantee():
    t, d = MARGIN, -RAY_ERROR
    w = Fraction.from_float(float(-d*GAIN))
    p = Fraction.from_float(float(-GAIN))
    assert RAY_ERROR < abs(d-t) <= 2*MARGIN
    assert stable(d, w, p) and w != 0 and p != 0


MUTATIONS = (
    ("t + rat (bit 32) ≤ rat threshold → Flat w p Q.𝟙",
     "t + rat (bit 32) ≤ rat threshold → Flat w p Q.𝟘"),
    ("rat (bit 32) ≤ t → Flat w p Q.𝟘", "rat (bit 33) ≤ t → Flat w p Q.𝟘"),
    ("rat threshold + rat (bit 32) < t", "rat threshold + rat (bit 35) < t"),
    ("t + rat (bit 32) < 𝟘", "t + rat (bit 35) < 𝟘"),
    ("(abs (real w - (𝟘 - t) * rat gain) ≤ rat (bit 32))",
     "(abs (real w - (𝟘 - t) * rat gain) ≤ rat (bit 33))"),
    ("(abs (real w - (𝟘 - t) * rat gain) ≤ rat (bit 32))",
     "(abs (real w - (t - 𝟘) * rat gain) ≤ rat (bit 32))"),
    ("Within p (Q.neg gain) Switch.budget)", "Within p gain Switch.budget)"),
    ("abs (rat d - t) ≤ rat (bit 33) → Stable d w p",
     "abs (rat d - t) ≤ rat (bit 31) → Stable d w p"),
)


def test_mutations_target_real_branch_or_its_transfer():
    source = Path(__file__).resolve().parents[1] / "roundoff/src/RayBranch.antt"
    text = source.read_text()
    assert "pub transfer : (t : ℝ) (d : ℚ) (w p : Float)" in text
    for before, after in MUTATIONS:
        assert text.count(before) == 1 and before != after
