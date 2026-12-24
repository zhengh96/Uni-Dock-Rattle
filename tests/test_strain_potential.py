"""Synthetic dihedral paths. Recompute the actual potential at each perturbation."""
from fractions import Fraction
from math import atan2, cos, fsum, isclose, pi, remainder, sin
from pathlib import Path

import pytest

from scripts.proof_audit import MUTATIONS


# A=(0,1,h), B=0, C=(1,0,0), D=(1,y,z). Every row shares A.
# Each entry gives kind, share, tolerance, y and z.
ROWS = (
    (2, 2, 0, 0, 1),
    (0, 1, 0.125, -1, -1),
    (2, 20, 0, 0, 0),  # degenerate second normal
    (1, 3, 0.125, 0, 1),
    (0, 1, 0.125, 1, 0),
    (1, 1, 0.375, 1, 1),
    (2, 1, 0, 1, -1),
)


def actual(row, h):
    kind, share, tolerance, y, z = row
    if y*y + z*z < 1e-16:
        return 0.0
    theta = atan2(z - h*y, y + h*z)
    if kind == 2:
        return share * (1 - cos(theta)) / 2
    period = pi if kind == 0 else 2*pi/3
    distance = abs(remainder(theta, period))
    width = period/2 - tolerance
    return share * max(0.0, (distance - tolerance)/width if kind == 0 else 1 - distance/width)


def test_mixed_real_energies_and_slopes():
    # theta'(0) = -1 for every live frame. The second row folds at
    # -pi and has a positive residual. The fourth folds at 2*pi/3
    # and has a negative residual on the descending branch.
    b0, b1 = pi/2 - 0.125, pi/3 - 0.125
    values = (1, (pi/4 - 0.125)/b0, 0, 3*(1 - pi/6/b1), 0, 0, (1 - cos(pi/4))/2)
    slopes = (-1, -1/b0, 0, -3/b1, 0, 0, sin(pi/4)/2)
    weight = 1.5
    h = 2**-16
    for row, expected, slope in zip(ROWS, values, slopes, strict=True):
        assert isclose(actual(row, 0), expected, abs_tol=2**-49, rel_tol=0)
        observed = (actual(row, h) - actual(row, -h))/(2*h)
        assert isclose(observed, slope, abs_tol=2**-29, rel_tol=0)

    def total(h):
        return weight * fsum(actual(row, h) for row in ROWS)

    assert isclose(total(0), weight * fsum(values), abs_tol=2**-47, rel_tol=0)
    assert isclose((total(h) - total(-h))/(2*h), weight * fsum(slopes),
                   abs_tol=2**-27, rel_tol=0)
    assert abs(total(0) - total(h)) > h


@pytest.mark.parametrize("row,expected", [
    ((0, 1, 0.125, -1, 1), 1/(pi/2 - 0.125)),
    ((1, 3, 0.125, 0, -1), 3/(pi/3 - 0.125)),
])
def test_opposite_open_sides(row, expected):
    h = 2**-16
    assert isclose((actual(row, h) - actual(row, -h))/(2*h), expected,
                   abs_tol=2**-29, rel_tol=0)


def test_the_full_period_is_too_wide_for_a_fixed_center():
    theta = 3*pi/4
    assert theta < pi and abs(remainder(theta, pi)) < abs(theta)


def test_near_zero_cosine_needs_the_subtotal_error_budget():
    # theta = atan2(z, 1), share = 2. The exact value is
    # z^2 / (sqrt(1+z^2) * (sqrt(1+z^2) + 1)). Its denominator lies in (2,6).
    z = Fraction(1, 2**30)
    assert 1 < 1 + z*z < 4
    assert actual((2, 2, 0, 1, float(z)), 0) == 0
    # Weight 1, incoming score 0, final binary64 update 0 + 0.
    # Even the exact lower bound exceeds that addition's error allowance.
    assert z*z/6 > Fraction(1, 2**1075)


@pytest.mark.parametrize("row", [
    (0, 1, 0.125, 0, 1),  # half-period
    (1, 1, 0.125, 1, 0),  # zero residual
    (0, 1, pi/4, 1, 1),   # tolerance
])
def test_a_flat_host_choice_cannot_imply_a_two_sided_derivative(row):
    h = 2**-16
    left = (actual(row, 0) - actual(row, -h))/h
    right = (actual(row, h) - actual(row, 0))/h
    assert abs(left - right) > 1


def test_proof_and_direct_controls():
    src = Path(__file__).resolve().parents[1] / "roundoff" / "src"
    body = (src / "StrainPotential.antt").read_text()
    assert "pub mod StrainPotential" in (src / "Lib.antt").read_text()
    for name in ("nearest", "affine", "cosine_slope", "local", "row", "differentiate", "score", "total"):
        cases = [(before, after) for _, target, before, after in MUTATIONS
                 if target == "DockRoundoff.StrainPotential." + name]
        assert cases
        assert all(before != after and body.count(before) == 1 for before, after in cases)
