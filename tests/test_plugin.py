import math

import pytest

from bench.bias_plugin import recompute


def test_zalign_counts_repeated_and_interleaved_anchors():
    xyz = [(1., 0., 0.), (0., 1., 0.)]
    rows = [(0,0.,0.,0.,1.), (1,0.,0.,0.,-2.), (0,0.,0.,0.,3.)]
    total, bound = recompute(xyz, [6,1], rows)
    assert total == pytest.approx(17.97)
    assert bound == pytest.approx(.0005 + .75 * math.sqrt(3) * .00005 * 36.06)
    assert recompute(xyz, [6,1], sorted(rows)) == (total, bound)
    for bad in ([], [(-1,0.,0.,0.,1.)], [(0,0.,0.,0.,math.nan)]):
        with pytest.raises(ValueError):
            recompute(xyz, [6,1], bad)


def test_interleaving_diagnostic_retains_the_whole_last_run_per_atom():
    from bench.bias_rows import final_runs
    rows = [(3, "a"), (4, "b"), (3, "c"), (3, "d"), (21, "e")]
    assert sorted(final_runs(rows)) == sorted(rows[1:])
    assert sorted(final_runs(sorted(rows))) == sorted(rows)
