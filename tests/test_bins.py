"""Exact coefficient controls independent of the compiled numerical probe."""
import math

import pytest

from bench.check_bins import verify


def line(sign, bins):
    return " ".join(map(str, [sign, *bins]))


@pytest.mark.parametrize("low", [0, 81, 82, 159])
def test_a_carry_cannot_hide_a_changed_pair_of_bins(low):
    row = (math.ulp(0.), 0., 0., 0., 0., 0.)
    bins = [0] * 161
    bins[0] = 1
    bins[82] = -(1 << 22)
    assert verify(row, line(1, bins)) == 1 << 22
    # Leave the exact polynomial, sign and all individual magnitude bounds intact.
    bins[low] += 1 << 26
    bins[low + 1] -= 1
    with pytest.raises(ValueError, match="coefficient"):
        verify(row, line(1, bins))


def test_strict_boundary_and_last_bin():
    assert verify((8., 0., 0., 0., 0., 0.), line(0, [0] * 161)) == 0
    large = 2. ** 1023
    bins = [0] * 161
    bins[82] = -(1 << 22)
    # (2^1023 - (-2^1023))^2 * 2^2148 = 2^(26*160+36).
    bins[-1] = 1 << 36
    assert verify((large, 0., 0., -large, 0., 0.), line(0, bins)) == 1 << 36


@pytest.mark.parametrize("count", [160, 162])
def test_fixed_width_is_exact(count):
    with pytest.raises(ValueError, match="count"):
        verify((8., 0., 0., 0., 0., 0.), line(0, [0] * count))
