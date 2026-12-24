"""Independent real response differences and counterexamples to wrong row assignments."""
from decimal import Decimal as D, localcontext
from pathlib import Path

import pytest


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def offset(a, b):
    return tuple(x-y for x, y in zip(a, b, strict=True))


def response(points, width):
    donor, hydrogen, acceptor = points
    left, right = offset(donor, hydrogen), offset(acceptor, hydrogen)
    cosine = dot(left, right) / (dot(left, left)*dot(right, right)).sqrt()
    return min(D(1), max(D(0), -cosine/width))


def predicted(points, width):
    donor, hydrogen, acceptor = points
    left, right = offset(donor, hydrogen), offset(acceptor, hydrogen)
    l, r = dot(left, left).sqrt(), dot(right, right).sqrt()
    u, v = tuple(x/l for x in left), tuple(x/r for x in right)
    c = dot(u, v)
    assert -width < c < 0
    gd = tuple(-(v[j]-c*u[j])/(width*l) for j in range(3))
    ga = tuple(-(u[j]-c*v[j])/(width*r) for j in range(3))
    return gd, tuple(-(gd[j]+ga[j]) for j in range(3)), ga


@pytest.mark.parametrize("atoms", [
    ((6, -7, 5), (4, -6, 3), (2, -3, 4)),
    ((1, 0, 0), (0, 0, 0), (-3, 4, 0)),
    ((0, 1, 0), (0, 0, 0), (3, -1, 1)),
])
def test_three_rows_and_simultaneous_motion(atoms):
    with localcontext() as ctx:
        ctx.prec = 90
        width = D(6899914909066481) / 2**53
        points = tuple(tuple(map(D, row)) for row in atoms)
        g = predicted(points, width)
        velocities = [tuple(tuple(int(i == s and j == t) for j in range(3)) for i in range(3))
                      for s in range(3) for t in range(3)]
        velocities.extend([((3, -4, 2), (1, 2, -7), (-2, 1, 5)), ((1, -2, 3),)*3])
        h = D("1e-24")
        for velocity in velocities:
            def probe(t):
                moved = [tuple(x+t*v for x, v in zip(row, speed, strict=True))
                         for row, speed in zip(points, velocity, strict=True)]
                return response(moved, width)
            derivative = (probe(h)-probe(-h))/(2*h)
            work = sum(dot(row, speed) for row, speed in zip(g, velocity, strict=True))
            assert abs(derivative-work) < D("1e-43")
        assert any(abs(t) > D(".01") for t in g[1])
        assert any(abs(t) > D(".01") for t in offset(g[0], g[2]))


def test_upper_kink_has_incompatible_one_sided_derivatives():
    with localcontext() as ctx:
        ctx.prec = 90
        h = D("1e-24")

        def probe(t):
            return response(((D(1), D(0), D(0)), (D(0),)*3, (t, D(1), D(0))), D("0.75"))

        assert probe(h) == probe(D(0)) == 0
        assert (probe(D(0))-probe(-h))/h < -1


def test_lower_kink_has_incompatible_one_sided_derivatives():
    with localcontext() as ctx:
        ctx.prec = 90
        h = D("1e-24")

        def probe(t):
            return response(((D(1), D(0), D(0)), (D(0),)*3, (t-3, D(4), D(0))), D("0.6"))

        assert probe(-h) == probe(D(0)) == 1
        assert abs((probe(h)-probe(D(0)))/h + D(16)/75) < D("1e-22")


def test_unequal_lengths_distinguish_both_projections_and_hydrogen_sign():
    with localcontext() as ctx:
        ctx.prec = 90
        points = ((D(1), D(0), D(0)), (D(0),)*3, (D(-3), D(0), D(4)))
        assert response(points, D("0.75")) == D("0.8")
        donor, hydrogen, acceptor = predicted(points, D("0.75"))
        assert donor[0] == 0
        assert abs(15*donor[2]+16) < D("1e-85")
        assert abs(375*acceptor[0]+64) < D("1e-85")
        assert abs(125*acceptor[2]+16) < D("1e-85")
        assert abs(375*hydrogen[2]-448) < D("1e-85")


def test_open_derivative_uses_the_geometric_chain():
    source = (Path(__file__).resolve().parents[1]/"analysis/src/ExplicitDifferential.antt").read_text()
    for name in ("pub explicit_slope :", "cosine_slope", "DerivAt-after", "clamp_inside",
                 "pub ramp_slope :", "pub pullback :", "pub ray_velocity :"):
        assert name in source
