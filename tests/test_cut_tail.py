"""Exact truncation witnesses for the scaled positive-height test."""

from fractions import Fraction as F
from math import factorial


def poly(k, w, v, z):
    return 2*w + (w+v)*sum((-1)**i*z**(2*i)/factorial(2*i) for i in range(1,k+1))


def test_scaled_next_term_at_both_parities():
    for z in (F(1, 2**1073), F(1, 8), F(1), F(3)):
        for w, v in [(1, 3), (1, 1), (2**100, 2**101), (F(1, 2**2200), F(1, 2**2200))]:
            for k in range(1, 9):
                q = (2*k+1)*(2*k+2)
                r = factorial(2*k)*poly(k, w, v, z)
                next_term = z**(2*k+2)*(w+v)
                endpoint = factorial(2*k)*poly(k+1, w, v, z)
                assert q*(endpoint-r) == (-1)**(k+1)*next_term
                if 2**64*next_term < q*r:
                    assert r > 0 and 2**64*abs(endpoint-r) < r


def test_dropping_the_radius_falsely_certifies_small_error():
    w, v, z = 2**100, 2**101, F(1)
    r = 2*poly(1, w, v, z)
    assert 2**64*z**4 < 12*r < 2**64*z**4*(w+v)
    # The odd lower polynomial already violates the proposed budget.
    assert 2**64*(2*poly(3, w, v, z)-r) > r
