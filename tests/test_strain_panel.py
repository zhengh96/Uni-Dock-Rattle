"""Exact geometry of an isolated four-carbon RD3 torsional penalty."""
import math
import sys

import pytest


def test_tilted_mirrors_and_quarter_turn_tips():
    from bench.strain_panel import reference

    positive = reference(1, 1, 1, 1.)
    negative = reference(1, -1, 1, 1.)
    assert positive[0] == negative[0] == .125
    assert positive[3] == -negative[3] == 1.5 / math.pi
    assert positive[11] == negative[11] == .75 / math.pi
    assert positive[12] == -negative[12] == -.75 / math.pi
    assert reference(0, 1, 0, 1.) == (.5,) + (0.,) * 12
    assert reference(1, 0, 1, 1.) == (.5,) + (0.,) * 12


def test_overflow_reference_and_faults():
    from bench.strain_panel import check, reference

    result = reference(.25, 1, 0, sys.float_info.max)
    assert all(math.isfinite(x) for x in result)
    assert .4 < result[0] / sys.float_info.max < .45
    check(result, result)
    for i in range(13):
        altered = list(result)
        altered[i] = 1. if result[i] == 0. else -result[i]
        with pytest.raises(ValueError):
            check(result, altered)
    for x in (math.inf, math.nan):
        with pytest.raises(ValueError):
            check(result, (x,) + result[1:])
