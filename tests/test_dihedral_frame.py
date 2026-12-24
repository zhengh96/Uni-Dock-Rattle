"""Degeneracy depends on rounded squares, with equality on the active side."""
from fractions import Fraction
import math

import pytest


@pytest.mark.parametrize("arm", ("left", "axis", "right"))
def test_borderline_dihedral_hits_each_guard_independently(arm):
    from bench.strain_panel import borderline

    c = Fraction(1e-16)
    for label, exact_sign, stored_sign in (
        ("below", -1, -1), ("tie-low", -1, 0), ("tie-high", 1, 0), ("above", 1, 1),
    ):
        case, expected = borderline(arm, label)
        coords = [a.xyz for a in case.ligand.atoms]
        y, z = coords[{"left": 0, "axis": 2, "right": 3}[arm]][1:]
        exact = Fraction(y)**2 + Fraction(z)**2
        rounded = y*y + z*z
        assert (exact > c) - (exact < c) == exact_sign
        assert (rounded > c) - (rounded < c) == stored_sign
        assert expected == (0. if stored_sign < 0 else {"left": .05, "axis": .5, "right": .1}[arm])
        assert all(math.isfinite(x) for point in coords for x in point)


def test_asymmetric_frame_checks_the_order_of_both_normals():
    from bench.strain_panel import oriented_frame

    case, energy, first, last = oriented_frame()
    assert case.ligand.size == 4
    assert .25 < energy < .5
    assert first[0] < 0. < last[0]
    assert math.isclose(first[1] / first[0], -10.)
    assert math.isclose(last[2] / last[0], -5/19)


def test_stored_equality_can_keep_an_exactly_short_axis():
    from pathlib import Path
    from scripts.proof_audit import MUTATIONS

    y, z = math.nextafter(6e-9, 0.), 8e-9
    assert Fraction(y)**2 + Fraction(z)**2 < Fraction(1e-16)
    assert y*y + z*z == 1e-16
    src = Path("roundoff/src")
    assert "pub mod DihedralGuard" in (src / "Lib.antt").read_text().splitlines()
    code = (src / "DihedralGuard.antt").read_text()
    for use in ("N.dihedral_frame ", "val_strict ", "pub classify :", "pub schedule :",
                "R.active ", "R.skipped", "R.finish "):
        assert use in code
    assert sum(".DihedralGuard." in v[1] for v in MUTATIONS) >= 5
