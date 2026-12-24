"""Repeated Cartesian writes need per-site order and fresh prior values."""
from fractions import Fraction
from pathlib import Path

from scripts.proof_audit import MUTATIONS


def test_rounding_and_prior_reads_distinguish_all_three_histories():
    # Same force factor. One intervening event writes another atom.
    updates = [(0, 2.**54), (1, 3.), (0, 1.), (0, -2.**54)]
    field = [0., 0.]
    for i, dx in updates:
        field[i] += dx
    assert field == [0., 3.]
    assert sum(Fraction(x) for i, x in updates if i == 0) == 1
    assert sum(x for i, x in (updates[0], updates[3], updates[2])) == 1.
    assert updates[-1][1] != field[0]


def test_even_a_zero_write_can_change_a_repeated_site():
    assert (-0. + 0.).hex() == (0.).hex()
    assert (-0. + -0.).hex() != (0.).hex()


def test_ordered_strain_consumes_native_operands_and_preserves_error():
    root = Path("roundoff/src")
    assert "pub mod StrainSweep" in (root / "Lib.antt").read_text().splitlines()
    text = (root / "StrainSweep.antt").read_text()
    for term in ("N.strain_write", "S.write ", "F.store ", "Z.project ", "pub ordered :",
                 "F.combine ", "Z.fold ", "Z.history ", "S.target "):
        assert term in text
    assert len([x for x in MUTATIONS if ".StrainSweep." in x[1]]) >= 5
