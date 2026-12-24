"""Real Gaussian identities and binary64 witnesses separating the evaluation orders."""
from decimal import Decimal as D, localcontext
import math
from pathlib import Path

import pytest


def reference(d, amplitude, variance):
    return amplitude * (-sum(x*x for x in d) / variance).exp()


@pytest.mark.parametrize("offset,amplitude,sigma", [
    ((1, -2, 3), -7, 2), ((-2, 1, 0), "0.125", "0.75"),
    ((0, 0, 0), 4, 3), ((3, 2, -1), 0, 2),
])
def test_real_orders_and_independent_coordinate_differences(offset, amplitude, sigma):
    with localcontext() as ctx:
        ctx.prec = 90
        d, a, s = tuple(map(D, offset)), D(amplitude), D(sigma)
        variance, step = s*s, D("1e-25")
        t = (-sum((x/s)**2 for x in d) / 4).exp()
        p, q = a*t, t/s
        assert abs(p*t*t*t - reference(d, a, variance)) < D("1e-85")
        for i, x in enumerate(d):
            def displaced(h):
                return reference(d[:i] + (x+h,) + d[i+1:], a, variance)
            slope = (displaced(step) - displaced(-step)) / (2*step)
            assert abs(-2*(x/s)*q*t*t*t*a - slope) < D("1e-47")
            for b in ((x*p)/s, (x/s)*p):
                for value in (-2*b*q*t*t, b*t*t*(-2*q)):
                    assert abs(value - slope) < D("1e-47")


def test_rounding_separates_the_two_products():
    x, s, a, t = 2.**-600, 2.**500, 2.**1000, math.exp(-1.)
    p, q = a*t, t/s
    assert (x/s)*p == 0.
    assert -2*((x*p)/s)*q*t*t < 0.


def test_rounding_separates_the_two_scale_orders():
    s, a, t = 2.**-250, 2.**776, math.exp(-1.)
    b, q = 2*(a*t), t/s
    assert math.isinf(-2*b*q*t*t)
    assert math.isfinite(b*t*t*(-2*q))


def test_exact_real_nonzero_factor_can_underflow():
    assert math.exp(-(55.**2)/4.) == 0.
    assert D("-756.25").exp() > 0


def test_joint_theorem_uses_real_derivatives():
    root = Path(__file__).resolve().parents[1]
    proof = (root / "analysis/src/GaussianAnchor.antt").read_text()
    for token in ("pub real_anchor :", "dot_slope", "DerivAt", "exp_deriv",
                  "exp-add", "inv_unique", "pub scale_order :", "pub product_order :"):
        assert token in proof


def test_wrong_expressions_change_the_real_specification():
    """Witnesses for the algebraic mutations, independent of machine guard reachability."""
    with localcontext() as ctx:
        ctx.prec = 90
        d = x, y, z = D(1), D(-2), D(3)
        a, s = D(-7), D(2)
        k, i = 1/(s*s), 1/s
        t = (-sum(u*u for u in d)*k/4).exp()
        p, q = a*t, t*i
        b = x*i*p
        e = reference(d, a, s*s)
        gx = -2*x*k*e
        witnesses = (
            ("precision", k, i),
            ("exponent", e, a*t**8),
            ("product_order", b, x*p),
            ("scale_order", gx, -2*b*t*t),
            ("scale_order", gx, b*t*(-2*q)),
            ("axis_order", gx, -2*(x*i)*q*t*t*t),
            ("value_order", e, a*t**3),
            ("along", gx, -gx),
            ("partials", -2*y*k*e, -2*z*k*e),
            ("ordinary_order", gx, -2*e*x),
        )
        proof = (Path(__file__).resolve().parents[1] / "analysis/src/GaussianAnchor.antt").read_text()
        for theorem, expected, altered in witnesses:
            assert proof.count(f"pub {theorem} :") == 1, theorem
            assert abs(expected-altered) > D("0.001"), theorem
