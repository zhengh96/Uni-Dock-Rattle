"""Translation covariance at stored intermediate gains and normals."""
from fractions import Fraction
from pathlib import Path

from scripts.proof_audit import MUTATIONS


def test_exact_zero_is_false_for_a_binary64_component():
    # Algebraic inputs to the component map, with a ties-to-even addition.
    # This is not a claim about attainability from a molecular frame.
    a, d = 1., 1.
    delta = 2.**-53 * a - 0. * d
    b, c = -(a + delta), delta - d
    assert sum(map(Fraction, (a, b, c, d))) == Fraction(1, 2**53)
    assert Fraction(a) + Fraction(b) + Fraction(c) + Fraction(d) != 0


def test_component_bounds_and_drift_are_checked_on_the_returned_words():
    root = Path("roundoff/src")
    assert "pub mod JacobianBalance" in (root / "Lib.antt").read_text().splitlines()
    code = (root / "JacobianBalance.antt").read_text()
    for use in ("N.dihedral_jacobian ", "pub drift :", "pub four_sites :", "same_finite ",
                "accurate ", "post.19", "bit 32", "pub nonzero :"):
        assert use in code
    assert sum(".JacobianBalance." in row[1] for row in MUTATIONS) >= 5


def test_four_point_cancellation_is_not_an_exact_invariant():
    from bench import jacobian_balance as probe
    import pytest

    for exponent in (0, 24):
        h = 2.**-exponent
        pair = probe.witness(exponent)
        assert pair.ligand.penalties[0][4] == 0
        x = [1./h, -1./h, (-1. + 2.**-53)/h, 1./h]
        assert probe.check_x(x, exponent) == Fraction(1, 2**(53-exponent))
        with pytest.raises(ValueError):
            probe.check_x([x[0], x[1], -x[3], x[3]], exponent)
        with pytest.raises(ValueError):
            probe.check_x([-a for a in x], exponent)
    with pytest.raises(ValueError):
        probe.witness(30)  # the native guard would skip this row
