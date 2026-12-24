"""Synthetic active rings. Differentiate the scalar independently of the host gradient."""
from decimal import Decimal as D, localcontext
from pathlib import Path

import pytest


def dot(a, b):
    return sum(x*y for x, y in zip(a, b, strict=True))


def cross(a, b):
    return tuple(a[i-2]*b[i-1] - a[i-1]*b[i-2] for i in range(3))


def minus(a, b):
    return tuple(x-y for x, y in zip(a, b, strict=True))


def norm(a):
    return dot(a, a).sqrt()


def ring(n, lifted=False):
    xy = [(0, 0), (1, 0), (2, 1)] + [(2, 2)] * (n-5) + [(1, 3), (0, 1)]
    return [(D(x), D(y), D(i*i - 3*i)/7 if lifted else D(0)) for i, (x, y) in enumerate(xy)]


def center(points):
    return tuple(sum(row)/len(points) for row in zip(*points, strict=True))


def energy(points, target, b, amp, slope, mid):
    # Uncentered minors telescope on a closed cycle. Use no normalized-area code.
    area = tuple(sum(p[k-2]*q[k-1] - p[k-1]*q[k-2]
                     for p, q in zip(points, points[1:] + points[:1], strict=True))
                 for k in range(3))
    radius = norm(minus(center(points), target))
    return amp*dot(area, b)**2 / (dot(area, area)*(1 + (slope*(radius-mid)).exp()))


def derivative(points, v, *params):
    def sample(h):
        moved = [tuple(x + h*u for x, u in zip(q, w, strict=True))
                 for q, w in zip(points, v, strict=True)]
        return energy(moved, *params)
    h = D("1e-24")
    return (sample(h) - sample(-h))/(2*h)


def rows(points, target, b, amp, slope, mid):
    # The branch-stable formula of Ring::add_gradient in decimal arithmetic.
    c = center(points)
    delta = minus(c, target)
    radius = norm(delta)
    local = [minus(p, c) for p in points]
    area = tuple(map(sum, zip(*(cross(local[i-1], p) for i, p in enumerate(local)), strict=True)))
    length = norm(area)
    if not radius or length <= D("1e-6"):
        raise ValueError("outside the strict active domain")
    n = tuple(x/length for x in area)
    cosine = dot(n, b)
    z = slope*(radius-mid)
    tail = (-abs(z)).exp()
    f = (tail if z >= 0 else 1)/(1+tail)
    force = -amp*slope*cosine**2*tail/(1+tail)**2
    shared = tuple(force*x/(len(points)*radius) for x in delta)
    tangent = tuple(2*amp*f*cosine*(y-cosine*x)/length for x, y in zip(n, b, strict=True))
    gradients = []
    for i in range(len(points)):
        chord = minus(points[i-1], points[(i+1) % len(points)])
        gradients.append(tuple(p+q for p, q in zip(shared, cross(tangent, chord), strict=True)))
    return gradients


def check(got, want):
    assert abs(got - want) < D("1e-36")


@pytest.mark.parametrize("count,area", [(5, 7), (6, 8)])
def test_both_terms_and_closure(count, area):
    with localcontext() as ctx:
        ctx.prec = 90
        p = ring(count)
        params = (minus(center(p), (1, 0, 0)), (D(".6"), 0, D(".8")), -20, 3, 1)
        g = rows(p, *params)
        check(energy(p, *params), D("-6.4"))
        v = [(1, 0, 1)] + [(0, 0, 0)] * (count-1)
        rate = derivative(p, v, *params)
        bulk, tilt = D("9.6")/count, -D("9.6")/area
        check(g[0][0], bulk)
        check(g[0][2], tilt)
        check(dot(g[0], v[0]), rate)
        check(rate, bulk + tilt)
        for wrong in (bulk, tilt, bulk - tilt, tilt - bulk, bulk*count + tilt,
                      bulk/D(".8") + tilt, bulk + tilt/2):
            assert abs(rate-wrong) > D(".01")
        check(derivative(p, [(1, 0, 0)]*count, *params), D("9.6"))
        check(sum(row[0] for row in g), D("9.6"))
        for u, w in zip(g, reversed(rows(p[::-1], *params)), strict=True):
            for x, y in zip(u, w, strict=True):
                check(x, y)


@pytest.mark.parametrize("count", [5, 6])
@pytest.mark.parametrize("slope", [3, -2])
def test_full_scalar_each_component(count, slope):
    with localcontext() as ctx:
        ctx.prec = 90
        p = ring(count, True)
        params = (minus(center(p), (2, -1, 1)), (D(".6"), 0, D(".8")), 7, slope, 1)
        for i, row in enumerate(rows(p, *params)):
            for axis, value in enumerate(row):
                v = [(0, 0, 0)]*count
                v[i] = tuple(int(j == axis) for j in range(3))
                check(value, derivative(p, v, *params))


def test_guard_boundaries():
    p = ring(5)
    gate = [(D(x)/2000, D(y)/2000, D(0)) for x, y in [(0, 0), (2, 0), (1, 1), (0, 2), (0, 1)]]
    assert sum(cross(gate[i-1], point)[2] for i, point in enumerate(gate)) == D("1e-6")
    for q, target in [(p, center(p)), ([p[0]]*5, (1, 0, 0)),
                      (gate, (1, 0, 0))]:
        with pytest.raises(ValueError, match="strict active"):
            rows(q, target, (0, 0, 1), -20, 3, 1)


def test_machine_targets():
    source = Path("analysis/src/RingPullback.antt").read_text()
    for name in ("tail", "sigmoid", "radial", "assembled", "active {ℓ}", "value", "order5", "order6"):
        assert source.count(f"pub {name} :") == 1


def test_stable_tail_keeps_value_and_sensitivity():
    with localcontext() as ctx:
        ctx.prec = 90
        z = D(2)
        u = (-z).exp()
        direct = D(1)/(1+z.exp())
        check(direct, u/(1+u))
        check(z.exp()*direct*direct, u/(1+u)**2)
        assert abs(direct - 1/(1+u)) > D(".7")
        assert abs(u/(1+u)**2 - u/(1+u)) > D(".01")


def test_nonunit_radius_separates_the_projection_denominator():
    with localcontext() as ctx:
        ctx.prec = 90
        p = ring(5)
        target = minus(center(p), (2, 0, 0))
        params = (target, (0, 0, 1), -20, 3, 2)
        rate = derivative(p, [(1, 0, 0)]*5, *params)
        check(rate, D(15))
        check(sum(row[0] for row in rows(p, *params)), D(15))
        assert abs(rate - 2*D(15)) > 14


def test_open_window_example():
    with localcontext() as ctx:
        ctx.prec = 90
        half = D(".5")
        uv = [(D(0), D(0)), (half, 0), (D(1), 0), (half, half), (D(0), 1)]
        p = [(-x, x, y) for x, y in uv]
        v = [(-x, 0, 0) for x, _ in uv]
        params = ((0, 0, 0), (1, 0, 0), 1, 1, 0)
        d = D(".41").sqrt()
        f = 1/(1 + d.exp())
        angle = -f/2
        radial = -f*(1-f)*D(".16")/(2*d)
        assert angle < radial < 0
        check(derivative(p, v, *params), angle + radial)
        check(sum(dot(g, u) for g, u in zip(rows(p, *params), v, strict=True)), angle + radial)
    assert "pub witness :" in Path("analysis/src/RingPullback.antt").read_text()
