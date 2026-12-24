"""RINGGATE01. Compare the ordered binary64 path to exact squared lengths."""

from fractions import Fraction
from math import inf, nextafter, sqrt
from pathlib import Path


GATE = 1e-6
T = Fraction(4722366482869645, 2**72)
LOWER = nextafter(GATE, 0.0)
HIGHER = nextafter(GATE, inf)
BUDGET = Fraction(1, 2**38)


def norm(a, b, c):
    return sqrt((a * a + b * b) + c * c)


def exact2(words):
    return sum(Fraction(x)**2 for x in words)


def test_host_threshold_and_adjacent_words():
    assert Fraction(GATE) == T < Fraction(1, 10**6)
    for x in (LOWER, GATE, HIGHER):
        assert norm(x, 0.0, -0.0) == x
    assert [norm(x, 0.0, 0.0) < GATE for x in (LOWER, GATE, HIGHER)] == [True, False, False]
    assert norm(-0.0, -0.0, 0.0) < GATE
    assert norm(3.0, 4.0, 0.0) == 5.0 > GATE


def test_margin_free_converse_has_a_counterexample():
    cases = []
    for k in range(65):
        words = LOWER, k * 2.0**-50, 0.0
        r, q = Fraction(norm(*words)), exact2(words)
        assert (r - BUDGET)**2 <= q <= (r + BUDGET)**2
        if q < T**2 and r == T:
            cases.append(k)
    assert cases == list(range(12, 24))


def test_rounded_up_vector_from_six_distinct_positions():
    # Follow-up construction after seeing the k=16 equality.
    u = (0.0, 0.0, 1.0)
    v = (2.0**-48, -LOWER / 4, 0.0)
    w = tuple((b - a) / 2 for a, b in zip(u, v, strict=True))
    points = [u, v, w] + [tuple(-x for x in p) for p in (u, v, w)]
    assert len(set(points)) == 6
    center = [0.0] * 3
    for p in points:
        center = [a + b for a, b in zip(center, p, strict=True)]
    center = [x * (1.0 / 6) for x in center]
    assert center == [0.0] * 3
    area = [0.0] * 3
    exact = [Fraction(0)] * 3
    for left, right in zip(points, points[1:] + points[:1], strict=True):
        a = [x - y for x, y in zip(left, center, strict=True)]
        b = [x - y for x, y in zip(right, center, strict=True)]
        for i in range(3):
            j, k = (i + 1) % 3, (i + 2) % 3
            area[i] += a[j] * b[k] - a[k] * b[j]
            exact[i] += (Fraction(left[j]) * Fraction(right[k])
                         - Fraction(left[k]) * Fraction(right[j]))
            assert Fraction(area[i]) == exact[i]
    assert area == [LOWER, 2.0**-46, 0.0]
    assert exact2(exact) < T**2
    assert norm(*area) == GATE


def test_exact_decisions_with_margin():
    for x in (0.0, 2.0**-1074, 2.0**-21, 2.0**-19, 7.0, 1022.0):
        words = x, -0.0, 0.0
        r, q = Fraction(norm(*words)), exact2(words)
        assert q <= 1044484
        assert max(0, r - BUDGET)**2 <= q <= (r + BUDGET)**2
        if q < (T - BUDGET)**2:
            assert r < T
        if (T + BUDGET)**2 <= q:
            assert T <= r


def test_one_active_result_does_not_certify_the_window():
    # On (-1,1) the first component 2T(1+t) equals 2T at zero.
    assert Fraction(norm(2 * GATE, 0.0, 0.0)) > T + BUDGET
    assert 2 * T * (1 - Fraction(3, 4)) < T


def test_shear_has_margin_and_distinguishes_target_from_normal():
    # RingPullback.shear restricted to (1/2,3/2) has area (1,y,0).
    half = Fraction(1, 2)
    remaining = Fraction(norm(1.0, 1.0, 0.0)) - T - BUDGET
    assert remaining > 0 and remaining**2 > 3 * half**2
    # a=1, slope=0. Differentiate (b_x + b_y*y)^2 / (2*(1+y^2)) at y=1.
    def rate(b):
        dot = b[0] + b[1]
        return Fraction(2 * dot * b[1] - dot**2, 4)

    assert rate((1, 0, 0)) == -Fraction(1, 4)
    assert rate((0, 0, 0)) == 0


def test_machine_entry_points():
    text = Path("roundoff/src/RingGate.antt").read_text()
    for target in ("length_error", "transfer", "interval {κ}", "active {ℓ}", "equality", "rounded_up"):
        assert f"pub {target} :" in text
    assert "P.active x width threshold" in text
