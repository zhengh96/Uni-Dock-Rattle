"""Counterexamples to symmetric ulp and absolute-only exp checks."""
import math

import pytest

from bench.check_alignment import verify, word
from bench.check_numeric import gaussian_result


def test_upper_binade_edge_cannot_round_to_one():
    # exp(-9e)*(1+e) <= (1+e)/(1+9e) < 1-4e for e=2^-56.
    # The lower midpoint at 1 is 1-4e, not 1-8e.
    d = 3.*2.**-29
    p, z = -9.*2.**-56, d-3.
    q = -.25*z*z
    words = list(map(word, (p, q, math.nextafter(1., 0.), math.exp(q), 0., 0., 0., 0.)))
    gaussian_result(d, 0., 0., words)
    words[2] = word(1.)
    with pytest.raises(ValueError, match="near64"):
        gaussian_result(d, 0., 0., words)


@pytest.mark.parametrize("r,t", [(1., math.nextafter(1., 0.)), (1024., -0.), (1024., 5e-324)])
def test_zero_amplitude_does_not_mask_an_impossible_exponential(r, t):
    row = " ".join(str(word(x)) for x in (3.*(1.-r), t, 0.))
    with pytest.raises(ValueError, match="near64"):
        verify(r, 0., row)


def test_weighted_pair_can_be_internally_consistent_and_still_wrong():
    d = 3.*2.**-29
    q = -0.25*(d-3.)*(d-3.)
    for x in [math.nextafter(1., 0.), 1.]:
        words = tuple(map(word, (-4*d*d, q, x, math.exp(q), -x, 0., -x, 8*d*x)))
        if x < 1.:
            gaussian_result(d, -1., 0., words)
        else:
            with pytest.raises(ValueError, match="near64"):
                gaussian_result(d, -1., 0., words)


def test_first_normal_rounding_can_change_the_underflow_result():
    from fractions import Fraction as Q
    from bench.near64 import _twice
    q = (Q(1, 2) + Q(1, 2**55)) / 2**1074
    assert float(q) == 5e-324
    assert word(_twice(q)) == word(0.)


@pytest.mark.parametrize("t", [3., 0., -0., -709., -744., -746., -3069.])
def test_representative_real_values(t):
    from bench.near64 import verify_exp
    verify_exp(t, math.exp(t))
