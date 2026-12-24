"""Retain ordered words as well as real errors in the search-gradient probe."""
import pytest

from bench.check_alignment import word


def test_axes_use_the_capped_rate_and_the_actual_displacement():
    from bench.check_search_gradient import check_axes
    row = (0.,)*8 + (False,)*3 + (1., 1., 1., 1., 1., False)
    delta = (-2., 1., .5)
    t = 10./93.
    g = -166.*(t*t)
    ans = [word(u) for u in (g, -2*g, g, g*.5)]
    assert check_axes(row, delta, g, ans) < 1e-14
    for i in range(4):
        for mask in (1, 1 << 63):
            changed = ans.copy()
            changed[i] ^= mask
            with pytest.raises(ValueError):
                check_axes(row, delta, g, changed)
    # A locally consistent projection with an uncapped slope fails the real target.
    with pytest.raises(ValueError, match="composed"):
        check_axes(row, delta, -166., [word(u) for u in (-166., 332., -166., -83.)])


def test_no_division_at_a_zero_radius():
    from bench.check_search_gradient import check_axes
    row = (0.,)*8 + (False,)*3 + (-0., 1., 1., 1., 1., False)
    delta = (5e-324, -0., 0.)
    assert check_axes(row, delta, 0., [0]*4) == 0
    with pytest.raises(ValueError):
        check_axes(row, delta, 0., [0, word(-0.), 0, 0])


def test_gradient_invalid_requests_exercise_shared_weights_and_charges():
    from bench.check_search_gradient import invalid, request
    bad = set(invalid())
    row = (0.,)*8 + (False,)*3 + (1., 1., 1., 1., 1., False)
    for index, value in [(3, 1.25), (13, 4.05), (14, -4.05), (15, 1.2)]:
        changed = row[:index] + (value,) + row[index+1:]
        assert request(changed, (0.,)*3) in bad
