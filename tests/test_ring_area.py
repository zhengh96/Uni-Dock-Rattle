"""RINGAREA01. Exact differentiation by symmetric sampling of a quadratic."""
from fractions import Fraction
from pathlib import Path

import pytest


ZERO = (0, 0, 0)
BASIS = ((1, 0, 0), (0, 1, 0), (0, 0, 1))


def points(n):
    return [(0, 0, 0), (1, 0, 0), (2, 1, 0)] + [(2, 2, 0)] * (n - 5) + [(1, 3, 0), (0, 1, 0)]


def projected(q, t, center, closed):
    # Cyclic minors of consecutive vertices, no vertex gradients.
    centered = [tuple(p[k] - center[k] for k in range(3)) for p in q]
    return sum(t[k] * (a[k-2] * b[k-1] - a[k-1] * b[k-2])
               for a, b in zip(centered, centered[1:] + centered[:int(closed)])
               for k in range(3))


def slope(q, v, t, *, closed=True, drift=False, center_x=0):
    def evaluate(s):
        moved = [tuple(a + s*b for a, b in zip(p, u, strict=True))
                 for p, u in zip(q, v, strict=True)]
        c = ((s*s, 3*s + 2, -s) if drift else
             tuple(Fraction(sum(row), len(q)) for row in zip(*moved, strict=True)))
        return center_x*c[0] + projected(moved, t, c, closed)

    return (evaluate(1) - evaluate(-1)) * Fraction(1, 2)


def work(q, v, t, *, reverse=False, shared_x=0, first_only=False, drop_prev=False):
    total = 0
    for i, u in enumerate(v):
        prev, after = q[i-1], q[(i+1) % len(q)]
        if drop_prev and i == 0:
            prev = q[i]
        if reverse:
            prev, after = after, prev
        x, y, z = (a - b for a, b in zip(prev, after, strict=True))
        shared = shared_x if not first_only or i == 0 else 0
        total += (u[0] * (shared + t[1]*z - t[2]*y) + u[1] * (t[2]*x - t[0]*z)
                  + u[2] * (t[0]*y - t[1]*x))
    return total


@pytest.mark.parametrize("n,missing", [(5, Fraction(-6, 5)), (6, Fraction(-4, 3))])
def test_first_vertex_needs_both_edges_and_consistent_center(n, missing):
    q, v, t = points(n), [BASIS[0]] + [ZERO] * (n-1), BASIS[2]
    assert slope(q, v, t) == work(q, v, t) == -1
    assert slope(q, v, t, closed=False) == missing
    assert work(q, v, t, reverse=True) == 1
    wrong = [(Fraction(n-1, n), 0, 0)] + [ZERO] * (n-1)
    assert work(q, wrong, t) == Fraction(1-n, n) != -1


@pytest.mark.parametrize("n", [5, 6])
def test_every_coordinate_and_collective_motion(n):
    q = [(x, y, Fraction(i*i - 2*i, 3)) for i, (x, y, _) in enumerate(points(n))]
    t = (2, -3, 5)
    for i in range(n):
        for axis in BASIS:
            v = [ZERO] * n
            v[i] = axis
            assert slope(q, v, t) == work(q, v, t)
    v = [(i+1, i*i, 3-i) for i in range(n)]
    exact = slope(q, v, t)
    assert work(q, v, t) == slope(q, v, t, drift=True) == exact != 0
    assert slope(q[::-1], v[::-1], t) == -exact
    shared = [(1, 2, -3)] * n
    assert work(q, shared, t) == slope(q, shared, t) == 0


def test_machine_targets():
    source = Path("analysis/src/RingArea.antt").read_text()
    for name in ("chord", "centered", "pullback", "centroid_velocity", "combined",
                 "area_velocity", "dot_work", "assemble"):
        assert source.count(f"pub {name} :") == 1


@pytest.mark.parametrize("n", [5, 6])
def test_shared_and_area_on_the_same_vertex_motion(n):
    q, t = points(n), BASIS[2]
    single = [BASIS[0]] + [ZERO] * (n-1)
    translation = [BASIS[0]] * n
    for v, expected in ((single, Fraction(7-n, n)), (translation, 7)):
        exact = slope(q, v, t, center_x=7)
        assert exact == expected == work(q, v, t, shared_x=Fraction(7, n))
        assert exact != work(q, v, t, shared_x=7)
    assert work(q, translation, t, shared_x=Fraction(7, n), first_only=True) == Fraction(7, n)
    assert work(q, single, t, shared_x=Fraction(7, n), drop_prev=True) == Fraction(7, n)


@pytest.mark.parametrize("n", [5, 6])
def test_area_velocity_can_feed_an_arbitrary_covector(n):
    q = points(n)
    v = [BASIS[0]] + [ZERO] * (n-1)
    assert tuple(slope(q, v, e) for e in BASIS) == (0, 0, -1)
    v = [(i+2, 2-i, i*i) for i in range(n)]
    t = (2, 3, -5)
    velocity = tuple(slope(q, v, e) for e in BASIS)
    tilt = sum(t[i]*velocity[i] for i in range(3))
    assert tilt == work(q, v, t) != 0
    assert work(q, v, t, drop_prev=True) != work(q, v, t)
    bulk = Fraction(7*sum(u[0] for u in v), n)
    assert bulk + tilt == slope(q, v, t, center_x=7) == work(q, v, t, shared_x=Fraction(7, n))
    assert bulk - tilt != bulk + tilt
