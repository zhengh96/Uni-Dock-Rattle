"""Independent rationals and rounded controls for the local zero-tolerance ramp."""
from fractions import Fraction as F
import math
from pathlib import Path

import pytest


TINY = math.ulp(0.0)


def nearest(x):
    return F(float(x))


def model(offset, positive, coplanar, half, share):
    # Round the product before division. The side comes from a separate input.
    if coplanar:
        return F(0), F(0)
    height, width, scale = map(F, (offset, half, share))
    e = nearest(nearest(scale * height) / width)
    r = nearest((-scale if positive else scale) / width)
    return e, r


@pytest.mark.parametrize("side", [-1, 1])
def test_same_zero_offset_three_distinct_outcomes(side):
    # A=(0,2,0), B=0, C=(1,0,0), D=(1,-2,z). x=-4, y=2z.
    # The exact angular offset is atan(|z|/2), strictly below half an ulp of zero.
    z = F(side * TINY)
    assert abs(z) / 2 == F(1, 2**1075)
    assert nearest(abs(z) / 2) == 0
    assert model(0.0, z > 0, False, 1.5, 3) == (0, -2 * side)
    assert model(0.0, z > 0, True, 1.5, 3) == (0, 0)


def test_nonzero_share_needs_an_upper_bound_on_width():
    assert model(0, False, False, 1.75, TINY)[1] == F(TINY)
    assert model(0, True, False, 1.75, TINY)[1] == -F(TINY)
    # Outside the theorem, ties to even can erase the direction.
    assert model(0, True, False, 2, TINY)[1] == 0
    assert model(0, True, False, 1, 0)[1] == 0


def test_nonzero_energy_and_nonexact_division():
    e, r = model(0.5, True, False, 1.75, 1.5)
    assert 0 < abs(e - F(3, 7)) <= F(1, 2**27)
    assert 0 < abs(r + F(6, 7)) <= F(1, 2**28)
    assert model(0.5, True, True, 1.75, 1.5) == (0, 0)
    assert model(1.75, False, False, 1.75, 2**24) == (2**24, nearest(2**24 / F(7, 4)))
    assert model(0.5, True, False, 1.5, 3) == (1, -2)


def test_two_roundings_matter_even_with_zero_tolerance():
    e, r = model(0.5, False, False, 1.25, 3 * TINY)
    assert e == r == F(2 * TINY)
    assert nearest(F(3 * TINY) * F(1, 2) / F(5, 4)) == F(TINY)


def test_cut_rate_proof_targets():
    src = Path("roundoff/src/CutRate.antt").read_text()
    for lemma in ("coplanar", "directed", "energy", "tiny", "zero_offset",
                  "last_step", "nonzero", "double_round"):
        assert src.count(f"pub {lemma} :") == 1
    assert "N.cut_ramp d side false h t s r" in src
