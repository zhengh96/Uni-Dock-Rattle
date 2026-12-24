"""Stored-input bounds for the D, H and A components of an explicit hydrogen."""
from fractions import Fraction as Q
from itertools import product
import math
from pathlib import Path


def test_same_contract_feeds_all_three_axes():
    text = (Path(__file__).parents[1] / "roundoff/src/ExplicitTangent.antt").read_text()
    assert "N.explicit_tangent l r c a b d x y z t" in text
    for i, (u, v) in enumerate(zip("abd", "xyz", strict=True)):
        assert f"Axis l r c {u} {v} t.2.{i} t.3.{i} t.4.{i}" in text
    assert "Bounded h (nat 16777216)" in text
    assert "gain l t.0" in text and "gain r t.1" in text


def test_componentwise_bounds_include_cancellation_and_opposite_extremes():
    # Use the full theorem box, including tuples that are not unit vectors.
    width = 0.76604444
    low = math.nextafter(0.99e-6, math.inf)
    for l, r, c, u, v in product((low, 2., 65536.), (low, 5., 65536.),
                                 (-1., -0.6, -2.**-1074, 0., 1.),
                                 (-2., -0., 1., 2.), (-2., 0., 1., 2.)):
        d = -1. / (width * l) * (v - c * u)
        a = -1. / (width * r) * (u - c * v)
        h = -(d + a)
        p = -(Q(v) - Q(c) * Q(u)) / (Q(width) * Q(l))
        q = -(Q(u) - Q(c) * Q(v)) / (Q(width) * Q(r))
        assert max(abs(Q(d) - p), abs(Q(a) - q)) <= Q(1, 2**26)
        assert abs(Q(h) + p + q) <= Q(1, 2**24)
        assert max(abs(d), abs(a)) <= 2**23
        assert abs(h) <= 2**24


def test_guards_and_rounded_outputs_share_the_same_ray_pair():
    text = (Path(__file__).parents[1] / "roundoff/src/ExplicitRays.antt").read_text()
    for part in ("N.direction_ray a b c u v w left", "N.direction_ray x y z u v w right",
                 "val minimum ≤ val left.1", "val minimum ≤ val right.1",
                 "N.explicit_direction p.1 p.2 p.3 q.1 q.2 q.3 out", "eq out.2 zero ≡ false",
                 "N.explicit_tangent left.1 right.1 out.0", "three_rows left.1 right.1 out.0",
                 "Axis left.1 right.1 out.0 p.3 q.3 t.2.2 t.3.2 t.4.2"):
        assert part in text
