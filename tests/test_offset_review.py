"""Independent analytic checks for isolated near-cut dihedrals."""

import math
import sys

import pytest


@pytest.mark.parametrize("sign", [-1, 1])
def test_positive_tolerance_is_not_the_rounded_atan_comparison(sign):
    from bench.offset_review import cases, oracle

    rows = cases()
    drop = rows[f"drop-{sign}"]
    rise = rows[f"rise-{sign}"]
    assert drop.tau == math.radians(8.537736462515938e-7)
    assert rise.tau == math.radians(1.38738217515884e-6)
    assert math.atan(abs(drop.z)) == drop.tau
    assert math.atan(abs(rise.z)) == rise.tau
    assert sign * oracle(drop)[-1] == pytest.approx(1/math.pi)
    assert oracle(rise) == (0.,)*13


def test_intermediate_overflow_has_a_finite_target_on_every_axis():
    from bench.offset_review import cases, oracle

    rows = cases()
    assert oracle(rows["false-overflow"]) == (0.,)*13
    real = oracle(rows["weight-overflow"])
    assert all(math.isfinite(x) for x in real)
    assert real[-1] == pytest.approx(sys.float_info.max * (2/math.pi))
    assert real[3] == -real[6] and real[12] == -real[9]


def test_smallest_coordinate_can_make_representable_energy():
    from bench.offset_review import cases, oracle

    row = cases()["underflow"]
    assert row.z / row.h == 0.
    assert 2e-16 < oracle(row)[0] < 4e-16


def test_gate_crossing_does_not_change_real_dz():
    from bench.offset_review import cases, oracle

    rows = cases()
    inner, outer = rows["plane"], rows["adjacent"]
    assert math.nextafter(inner.a, 0.) == outer.a
    assert oracle(inner)[-1] == oracle(outer)[-1] != 0.
