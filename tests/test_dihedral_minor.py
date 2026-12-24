"""Absolute rather than relative error is needed for a nearly parallel pair."""
from fractions import Fraction as Q
from pathlib import Path

from scripts.proof_audit import MUTATIONS


def test_binary64_cross_product_cancellation_from_exact_bond_differences():
    h = 2.**-27
    # B is the origin. A and C give the represented u and v without any subtraction error.
    a = (-(1. + h), -1.)
    c = (1., 1. - h)
    exact = Q(-a[0])*Q(c[1]) - Q(-a[1])*Q(c[0])
    assert exact == -Q(1, 2**54)
    assert (-a[0])*c[1] - (-a[1])*c[0] == 0.


def test_oriented_minor_is_bound_to_both_separately_rounded_products():
    src = Path("roundoff/src")
    assert "pub mod DihedralMinor" in (src / "Lib.antt").read_text().splitlines()
    code = (src / "DihedralMinor.antt").read_text()
    for used in ("pub cancellation :", "pub bond :", "pub determinant :", "sub_good ",
                 "mul_good ", "same_finite ", "minor a b c d", "bit 44"):
        assert used in code
    assert sum(".DihedralMinor." in v[1] for v in MUTATIONS) >= 4
