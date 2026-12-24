"""Independent binary64 examples for the one-axis ring write contract."""

from fractions import Fraction
from itertools import product
from math import copysign, isfinite
from pathlib import Path
from sys import float_info


def evaluate(old, shared, u, v, p, q):
    minor = u * q - v * p
    delta = shared + minor
    return minor, delta, old + delta


def reference(words):
    old, shared, u, v, p, q = map(Fraction, words)
    terms = old, shared, u * q, -(v * p)
    return sum(terms), sum(map(abs, terms))


def test_result_words_and_wrong_products():
    words = 7.0, -3.0, 2.0, 3.0, 5.0, 11.0
    old, shared, u, v, p, q = words
    minor, delta, z = evaluate(*words)
    assert (minor, delta, z) == (7, 4, 11)
    target, _ = reference(words)
    assert z == target
    assert delta != target
    assert old + shared + (u * p - v * q) != target
    assert old + shared + (v * q - u * p) != target


def test_nonzero_exact_gradient_disappears_at_product_tie():
    words = -3.0, 3.0, 1.0 + 2.0**-27, 1.0, 1.0, 1.0 - 2.0**-27
    target, _ = reference(words)
    assert target == -Fraction(1, 2**54)
    assert evaluate(*words) == (0.0, 3.0, 0.0)


def test_reassociation_changes_update():
    half = 2.0**-53
    words = -1.0, 1.0, 1.0, 0.0, 0.0, half
    assert evaluate(*words) == (half, 1.0, 0.0)
    assert (words[0] + words[1]) + half == reference(words)[0] == half


def test_underflow_zero_sign_and_overflow_exclusion():
    tiny = 2.0**-1074
    words = -0.0, -0.0, -tiny, 0.0, 0.0, 0.5
    assert all(x == 0 and copysign(1.0, x) < 0 for x in evaluate(*words))
    target, magnitude = reference(words)
    assert target == -Fraction(1, 2**1075)
    assert abs(target) > magnitude / 2**50
    large = 0.0, 0.0, float_info.max, float_info.max, 2.0, 2.0
    assert reference(large)[0] == 0
    assert reference(large)[1] > 2**1000
    assert not isfinite(evaluate(*large)[2])


def test_component_budget_on_fixed_scales():
    # Includes products far smaller than the smallest positive subnormal.
    scales = (0.0, 2.0**-1074, -2.0**-100, 1.0, -(1.0 + 2.0**-52), 2.0**498)
    for a, b, c, d in product(scales, repeat=4):
        words = a, -b, c, d, a, b
        target, magnitude = reference(words)
        assert magnitude <= 2**1000
        out = evaluate(*words)
        assert all(map(isfinite, out))
        assert abs(Fraction(out[2]) - target) <= magnitude / 2**50 + Fraction(1, 2**1071)


def test_contract_surface_and_witnesses():
    path = Path(__file__).resolve().parents[1] / "roundoff/src/RingWrite.antt"
    src = " ".join(path.read_text().split())
    assert ("same z.0 (minor u v p q) × same z.1 (accumulate shared z.0) × "
            "same z.2 (accumulate old z.1)") in src
    assert "Domain old shared u v p q → N.ring_write old shared u v p q z → Exact" in src
    for name in ("ring_write_error", "asymmetric", "cancellation", "tie", "underflow"):
        assert f"pub {name} :" in src
