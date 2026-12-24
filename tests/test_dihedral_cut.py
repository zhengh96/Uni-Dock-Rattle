from fractions import Fraction as Q
import math

import pytest

from bench.dihedral_cut import D, geometries, reference, rounded, classify


def test_design_and_regular_domain():
    cases = list(geometries())
    assert len(cases) == len(set(cases)) == 10
    for d, s, t in cases:
        x, y, dz = reference(d, s, t, 1)[:3]
        assert x < -1 and dz < 0
        assert y == s * (Q(t) - Q(d) + Q(t)*Q(d))
        assert dz == -1 / (1 + (1 - Q(t))**2)


def test_nonzero_exact_opposite_branches_share_both_rounded_arguments():
    negative = reference(D, 1, D/2, 1)
    positive = reference(D, -1, D/2, 1)
    assert negative[1] == -Q(1, 2**53) + Q(1, 2**105) == -positive[1]
    assert rounded(D, 1, D/2) == rounded(D, -1, D/2) == ((-2.).hex(), (0.).hex())
    assert negative[3] == positive[3] and negative[3] > 0
    assert negative[4] == -positive[4] < -.23


@pytest.mark.parametrize("s", [-1, 1])
@pytest.mark.parametrize("kind", [0, 1, 2])
def test_zero_convention_and_reflection(s, kind):
    x, y, dz, energy, field = reference(0., s, 0., kind)
    assert (x, y, dz) == (-2, 0, Q(-1, 2))
    assert energy == (0.5 if kind == 2 else 0.) and field == 0.
    a = reference(D, s, 2.**-20, kind)
    b = reference(D, -s, 2.**-20, kind)
    assert a[3] == b[3] and a[4] == -b[4] != 0.
    assert math.copysign(1., a[4]) == (-s if kind == 2 else s)


def test_alarm_distinguishes_smooth_reversals_from_cut_selection():
    assert classify(1., -1., False) == "reversed"
    assert classify(1., 0., False) == "shifted"
    assert classify(0., 1., True) == "cut-nonzero"
    assert classify(0., 1e-16, True) == "within"
    assert classify(0., 1e-16, False) == "within"
    with pytest.raises(ValueError):
        classify(0., math.nan, False)

def test_report_separates_sign_from_absolute_error():
    from bench.dihedral_cut import reversal

    assert reversal(6.9e-18, -1.5e-17)
    assert reversal(-1., 1.)
    assert not reversal(-0., 1.) and not reversal(1., -0.)
    # A product-based check would lose this sign difference.
    x = math.ulp(0.)
    assert x*(-x) == 0. and reversal(x, -x)
    with pytest.raises(ValueError):
        reversal(math.nan, x)
