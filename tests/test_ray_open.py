"""Exact witnesses for the binary64 zero test implied by RealStable."""
from fractions import Fraction
import math
from pathlib import Path


THRESHOLD = Fraction.from_float(-0.76604444)
MARGIN = Fraction(1, 2**32)
GAIN = -1 / THRESHOLD
ERROR = Fraction(1, 2**42)


def stable(t, weight, partial):
    if t + MARGIN <= THRESHOLD:
        return weight == 1 and partial == 0
    if MARGIN <= t:
        return weight == 0 and partial == 0
    if THRESHOLD + MARGIN < t and t + MARGIN < 0:
        return abs(weight+t*GAIN) <= MARGIN and abs(partial+GAIN) <= ERROR
    return True


def test_interior_is_inhabited_and_excludes_both_signed_zeros():
    delta = Fraction(1, 2**60)
    for t in [THRESHOLD+MARGIN+delta, Fraction(-3, 4), THRESHOLD/2, -MARGIN-delta]:
        w = Fraction.from_float(float(-t*GAIN))
        p = Fraction.from_float(float(-GAIN))
        assert THRESHOLD + MARGIN < t < -MARGIN and abs(t) <= 1
        assert stable(t, w, p) and p < 0
        for zero in (0., -0.):
            assert not stable(t, w, Fraction.from_float(zero))
    assert abs(Fraction(-3, 4)) > Fraction(1, 2)
    assert -GAIN + ERROR < 0


def test_plateau_margins_allow_negative_zero():
    for t, w in [(THRESHOLD-MARGIN, 1.), (MARGIN, 0.)]:
        for p in (-0., 0.):
            assert stable(t, w, p) and p == 0.
        assert not stable(t, w, 1.)
    assert math.copysign(1., -0.) != math.copysign(1., 0.)
    assert stable(THRESHOLD-MARGIN, 1., 0.)


def test_uncovered_boundaries_do_not_decide_the_guard():
    for t in (THRESHOLD, THRESHOLD+MARGIN, -MARGIN, 0):
        assert stable(t, 0, 0) and stable(t, 0, 1)


MUTATIONS = (
    ("active", "→ (rat threshold + rat (bit 32)) < t → (t + rat (bit 32)) < 𝟘",
               "→ (rat threshold + rat (bit 32)) ≤ t → (t + rat (bit 32)) < 𝟘"),
    ("active", "→ (rat threshold + rat (bit 32)) < t → (t + rat (bit 32)) < 𝟘",
               "→ (rat threshold + rat (bit 32)) < t → (t + rat (bit 32)) ≤ 𝟘"),
    ("active", "(abs t ≤ 𝟙) × (eq p zero ≡ false)", "(abs t ≤ rat (bit 1)) × (eq p zero ≡ false)"),
    ("active", "(abs t ≤ 𝟙) × (eq p zero ≡ false)", "(abs t ≤ 𝟙) × (eq p zero ≡ true)"),
    ("full", "t + rat (bit 32) ≤ rat threshold → eq p zero ≡ true",
             "t + rat (bit 32) ≤ rat threshold → eq w zero ≡ true"),
    ("full", "t + rat (bit 32) ≤ rat threshold → eq p zero ≡ true",
             "t ≤ rat threshold → eq p zero ≡ true"),
    ("empty", "rat (bit 32) ≤ t → eq p zero ≡ true", "𝟘 ≤ t → eq p zero ≡ true"),
    ("empty", "rat (bit 32) ≤ t → eq p zero ≡ true", "rat (bit 32) ≤ t → p ≡ zero"),
)


def test_mutation_sites_are_in_the_decision_signatures():
    text = (Path(__file__).resolve().parents[1] / "roundoff/src/RayOpen.antt").read_text()
    for name, before, after in MUTATIONS:
        signature = text.split(f"pub {name} :", 1)[1].split(f"\n{name} ", 1)[0]
        assert text.count(before) == 1 and before in signature and before != after
