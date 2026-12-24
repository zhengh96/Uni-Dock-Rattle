from fractions import Fraction

import pytest

from bench import check_dot3
from bench.check_explicit_angle import SPAN, target


@pytest.mark.parametrize("row, tie", [
    ((0.5, -2.**-55, -0.5, 1., 1., 1.), 0.),
    ((-float(SPAN), 2.**-55, 0., 1., 1., 1.), -float(SPAN)),
])
def test_real_interior_can_round_to_the_flat_side(row, tie):
    assert row in check_dot3.cases()
    exact = sum(Fraction(a) * Fraction(b) for a, b in zip(row[:3], row[3:], strict=True))
    rounded = row[0]*row[3] + row[1]*row[4] + row[2]*row[5]
    assert rounded == tie and -SPAN < exact < 0
    assert abs(exact - Fraction(tie)) == Fraction(1, 2**55)
    assert target(exact)[1] < 0 and target(rounded)[1] == 0
    assert check_dot3.check_margin(exact, *map(float, target(rounded))) == "uncertain"


@pytest.mark.parametrize("value, name", [
    (-SPAN - Fraction(1, 2**46), "low"), (Fraction(1, 2**46), "high"),
    (-SPAN + Fraction(1, 2**46), "uncertain"), (-Fraction(1, 2**46), "uncertain"),
    (-SPAN/2, "ramp"),
])
def test_margin_ties_and_branch_errors(value, name):
    weight, slope = map(float, target(value))
    assert check_dot3.check_margin(value, weight, slope) == name
    if name != "uncertain":
        with pytest.raises(ValueError):
            check_dot3.check_margin(value, weight, slope + 1.)
        with pytest.raises(ValueError):
            check_dot3.check_margin(value, weight + 1., slope)
