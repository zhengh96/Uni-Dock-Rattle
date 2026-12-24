"""Coverage and denominator checks for the exploratory Gaussian grid."""
import math
import sys

import pytest

from bench import anchor_extremes
from bench.check_narrow import bits


def test_grid_covers_the_fractional_width_counterexample():
    rows = list(anchor_extremes.cases())
    assert len(rows) == 12 * 13 * 2 * 82
    assert (2.**1023, 9./16., math.ulp(0.), 0., 0.) in rows
    assert (-2.**1023, 9./16., math.ulp(0.), 0., 0.) in rows


def test_overflowing_axis_does_not_remove_its_finite_neighbors():
    m = math.ulp(0.)
    row = (sys.float_info.max, m, 2.**-538, m, 0.)
    # Two overflowing derivatives coexist with a finite energy and zero gz.
    ref = anchor_extremes.target(row)
    assert [math.isfinite(x) for x in ref] == [True, False, False, True]
    words = " ".join(str(bits(v)) for v in (*ref[:3], 1.))
    report, bad = anchor_extremes.compare([row], words)
    assert report["outside_binary64"] == report["checked_finite"] == 2
    assert report["failures"] == 1
    assert bad[0][:2] == [0, 3]
    with pytest.raises(ValueError):
        anchor_extremes.compare([row], words + " 0")
    with pytest.raises(ValueError):
        anchor_extremes.compare([row], "")
