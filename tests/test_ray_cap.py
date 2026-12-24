"""Exact rational controls for varying one direction weight in a fixed pair."""
from fractions import Fraction
from pathlib import Path


EPS = Fraction(1, 2**32)


def reference(energy, coefficient):
    if energy <= 0:
        return energy, coefficient
    # Differentiate 10 - 100/(10 + energy) on the positive branch.
    return 10 - 100 / (10 + energy), 100 * coefficient / (10 + energy) ** 2


def check(energy, coefficient, w, v):
    assert abs(w - v) <= EPS
    e = Fraction(energy)
    a = Fraction(coefficient)
    fixed = e - a * w
    z = fixed + a * v
    p, g = reference(e, a)
    q, h = reference(z, a)
    assert abs(g) <= abs(a) and abs(h) <= abs(a)
    assert abs(p - q) <= abs(a) * EPS
    assert abs(g - h) <= a**2 * EPS / 5
    return z, abs(p - q), abs(g - h)


def test_cold_branch_needs_the_coefficient_and_attains_the_partial_bound():
    z, energy_error, partial_error = check(-1, -2, 0, EPS)
    assert z == -1 - 2 * EPS and energy_error == 2 * EPS
    assert partial_error == 0 and reference(-1, -2)[1] == -2
    assert check(1, 0, EPS, 0) == (1, 0, 0)


def test_crossing_zero_requires_both_coefficient_factors():
    z, energy_error, change = check(-EPS / 2, 2, 0, EPS)
    assert z == 3 * EPS / 2
    assert change > 2 * EPS / 5
    assert check(z, 2, EPS, 0) == (-EPS / 2, energy_error, change)


def test_sensitivity_near_zero_and_positive_energy():
    z, _, change = check(0, -1, EPS, 0)
    assert z == EPS and change > EPS / 6
    z, energy_error, change = check(10, -1, 0, EPS)
    assert z > 0 and 0 < energy_error < EPS and change > 0


def test_unconditional_real_cap_claims():
    path = Path(__file__).resolve().parents[1] / "roundoff/src/RayCap.antt"
    source = path.read_text()
    expected = {
        "unit_partial": "(e a : ℝ) → abs (partial e a) ≤ abs a",
        "variation": (
            "(e a w v : ℝ) → abs (w - v) ≤ rat (bit 32) → let next = e + a * (v - w) in "
            "(abs (capped e - capped next) ≤ abs a * rat (bit 32)) × "
            "(abs (partial e a - partial next a) ≤ abs a * (rat (1 // 5) * (abs a * rat (bit 32))))"
        ),
    }
    for name, statement in expected.items():
        signature = source.split(f"pub {name} :", 1)[1].split(f"\n{name} ", 1)[0]
        assert " ".join(signature.split()) == statement
