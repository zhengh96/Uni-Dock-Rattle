"""Independent exact witnesses for the clamped weight on the guarded ramp."""
from fractions import Fraction as Q
from pathlib import Path


WIDTH = Q.from_float(0.76604444)
MARGIN = Q(1, 2**32)
SLOPE = Q(-1.0 / float(WIDTH))


def clamped(t):
    return min(1, max(0, -t/WIDTH))


def stable(t, w, p):
    if t + MARGIN <= -WIDTH:
        return w == 1 and p == 0
    if MARGIN <= t:
        return w == 0 and p == 0
    if -WIDTH + MARGIN < t and t + MARGIN < 0:
        return abs(w + t/WIDTH) <= MARGIN and abs(p + 1/WIDTH) <= Q(1, 2**42)
    return True


def test_nonzero_weight_at_a_realizable_three_point_angle():
    # D=(1,0,0), H=0, A=(-3,4,0). Both lengths are exactly representable.
    assert WIDTH == Q(6899914909066481, 2**53)
    t = Q(-3, 5)
    rounded_cosine = -3.0 * (1.0 / 5.0)
    w = Q(-rounded_cosine / float(WIDTH))
    assert -WIDTH + MARGIN < t and t + MARGIN < 0
    assert stable(t, w, SLOPE)
    assert 0 < abs(w - clamped(t)) < MARGIN
    assert 0 < clamped(t) < 1 and abs(w - clamped(-t)) > MARGIN
    assert abs(SLOPE - clamped(t)) > MARGIN and abs(w + clamped(t)) > MARGIN
    assert not stable(t, 0, SLOPE)


def test_real_stable_allows_the_entire_error_budget():
    t = -WIDTH / 2
    for w in (Q(1, 2) - MARGIN, Q(1, 2) + MARGIN):
        assert Q(float(w)) == w and stable(t, w, SLOPE)
        assert abs(w - clamped(t)) == MARGIN


def test_equality_at_either_margin_is_unconstrained():
    for t, w in ((-WIDTH + MARGIN, 0), (-MARGIN, 1)):
        assert -WIDTH < t < 0
        assert stable(t, w, 0)
        assert abs(w - clamped(t)) > MARGIN


MUTATIONS = (
    ("transfer", "RealStable t w p → rat threshold + rat (bit 32) ≺ t",
     "RealStable t w p → rat threshold + rat (bit 32) ≤ t"),
    ("transfer", "≺ t → t + rat (bit 32) ≺ 𝟘 →\n    abs (real w - weight t)",
     "≺ t → t + rat (bit 32) ≤ 𝟘 →\n    abs (real w - weight t)"),
    ("transfer", "abs (real w - weight t) ≤ rat (bit 32)", "abs (real p - weight t) ≤ rat (bit 32)"),
    ("transfer", "abs (real w - weight t) ≤ rat (bit 32)", "abs (real w + weight t) ≤ rat (bit 32)"),
    ("transfer", "abs (real w - weight t) ≤ rat (bit 32)", "abs (real w - weight (neg t)) ≤ rat (bit 32)"),
    ("transfer", "abs (real w - weight t) ≤ rat (bit 32)", "abs (real w - weight t) ≤ rat (bit 33)"),
)


def test_transfer_targets_the_differentiated_function_without_extra_premises():
    src = Path(__file__).resolve().parents[1] / "roundoff/src/RayWeight.antt"
    text = src.read_text()
    assert "weight t = E.weight (rat G.width) P.width_positive t" in text
    sig = text.split("pub transfer :", 1)[1].split("\ntransfer ", 1)[0]
    assert " ".join(sig.split()) == (
        "(t : ℝ) (w p : Float) → RealStable t w p → rat threshold + rat (bit 32) ≺ t → "
        "t + rat (bit 32) ≺ 𝟘 → abs (real w - weight t) ≤ rat (bit 32)")
    for target, before, after in MUTATIONS:
        assert target == "transfer" and text.count(before) == 1 and before in sig and before != after
