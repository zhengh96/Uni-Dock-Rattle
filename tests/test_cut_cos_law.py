"""Exact controls for the sign test and its factorial-scaled partial sums."""
from fractions import Fraction as F
from math import factorial
from pathlib import Path


def sign(x):
    return (x > 0) - (x < 0)


def test_exact_special_angles_include_equality_and_endpoints():
    # angle / pi, sin²(angle), cos(2 angle), taken from exact special values
    rows = [(0, 0, 1), (F(1, 6), F(1, 4), F(1, 2)),
            (F(1, 4), F(1, 2), 0), (F(1, 2), 1, -1)]
    for delta, sin2, _ in rows:
        for tau, _, cosine in rows:
            for scale in (F(1, 2**2148), 4, 2**2048):
                w, v = scale * sin2, scale * (1 - sin2)
                test = 2*w - (1 - cosine)*(w + v)
                assert sign(test) == sign(delta - tau)
                assert (test <= 0) == (delta <= tau)
    # Beyond pi/2, sin²(5pi/6) = sin²(pi/6) and the strict test fails.
    assert F(5, 6) > F(1, 6) and 2*1 - (1 - F(1, 2))*4 == 0


def residuals(w, v, tau, count):
    z = 2*tau
    r = 2*w
    for k in range(count + 1):
        if k:
            r = (2*k)*(2*k-1)*r + (-1)**k * z**(2*k) * (w+v)
        poly = sum(F((-1)**j, factorial(2*j)) * z**(2*j) for j in range(k + 1))
        assert r == factorial(2*k)*(2*w - (1-poly)*(w+v))
        yield r


def test_equality_on_a_lower_bound_depends_on_positive_tolerance():
    # W=1, V=3 means delta=pi/6. The first lower bound is exactly zero at tau=1/2.
    early = list(residuals(1, 3, F(1, 2), 10))
    assert early[:4] == [2, 0, 4, 116]
    assert early[1] == 0 and early[3] > 0  # lower equality certifies strictly active
    late = list(residuals(1, 3, F(11, 20), 10))
    assert late[1] < 0 and late[2] < 0  # upper bound now separates
    assert list(residuals(0, 1, 0, 8)) == [0]*9


def test_two_steps_raise_every_odd_lower_bound_after_rescaling():
    for tau in (F(1, 2**1074), F(1, 2), F(11, 20), F(3, 2)):
        values = list(residuals(1, 3, tau, 9))
        for k in (1, 3, 5, 7):
            p = (2*k+4)*(2*k+3)
            q = (2*k+2)*(2*k+1)
            gain = values[k+2] - p*q*values[k]
            assert gain == (p - (2*tau)**2)*(2*tau)**(2*k+2)*4 > 0
    src = Path("roundoff/src/CutCosLaw.antt").read_text()
    assert src.count("pub positive_tolerance :") == 1


def test_angle_targets():
    src = Path("roundoff/src/CutCosLaw.antt").read_text()
    for name in ("strict", "inactive", "boundary"):
        assert src.count(f"pub {name} :") == 1


def test_series_targets():
    src = Path("roundoff/src/CutCosLaw.antt").read_text()
    for name in ("alternating", "scaled_test", "envelope", "decide", "endpoints"):
        assert src.count(f"pub {name} :") == 1
