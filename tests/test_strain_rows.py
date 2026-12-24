"""One joint stream of energy and Cartesian writes for each torsional penalty."""
from pathlib import Path
import math

import pytest
from scripts.proof_audit import MUTATIONS


def test_subnormal_rate_separates_the_two_product_orders():
    d = math.ulp(0.)
    assert (.5*d)*2 == 0. and .5*(d*2) == d


def test_two_active_dihedrals_share_three_sites_across_a_degenerate_row():
    from bench.strain_panel import check, shared, reference

    case, want = shared()
    assert [row[3] for row in case.ligand.penalties] == [3, 5, 4]
    assert len(want) == 19
    a = reference(1, 1, 0, .5)
    b = reference(1, -1, 2, .75)
    assert want[0] == a[0] + b[0]
    assert want[10:] == (*a[10:], *b[10:], 0., 0., 0.)
    for i in (3, 6, 8, 9):
        assert want[i] == a[i] + b[i]
        for stale in (a[i], b[i]):
            with pytest.raises(ValueError, match=f"field {i},"):
                check(want, [*want[:i], stale, *want[i+1:]])


def test_joint_rows_require_one_subtotal_and_four_ordered_updates():
    src = Path("roundoff/src")
    assert "pub mod StrainRows" in (src / "Lib.antt").read_text().splitlines()
    text = (src / "StrainRows.antt").read_text()
    for use in ("pub unpack :", "pub finish :", "S.finish ", "X.ordered ", "E.from_zero ",
                "E.Add ", "N.strain_finish ", "E.advance ", "X.Call "):
        assert use in text
    assert len([row for row in MUTATIONS if ".StrainRows." in row[1]]) >= 6


def test_reassociation_loses_the_middle_force_even_with_three_valid_rows():
    from bench.strain_panel import order_case, check_order

    big = 2.**53
    for swap, ends, predicted, wrong in ((False, [3, 4, 5], 0., 1.), (True, [3, 5, 4], 1., 0.)):
        case = order_case(swap)
        assert [p[3] for p in case.ligand.penalties] == ends
        # Analytical B_z for cosines at signed quarter turns with unit axis.
        increments = [math.copysign(.25*p[-1], case.ligand.atoms[p[3]].xyz[2])
                      for p in case.ligand.penalties]
        assert sorted(increments) == [-big, 1., big]
        assert math.fsum(increments) == 1.
        assert (increments[0] + increments[1]) + increments[2] == predicted
        words = [0.] * 19
        words[6] = predicted
        check_order(swap, words)
        for altered in (wrong, -0., math.nan):
            words[6] = altered
            with pytest.raises(ValueError, match="B_z"):
                check_order(swap, words)
