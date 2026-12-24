"""Independent controls for the boundary of the single-contact theorem."""
from fractions import Fraction as Q
from math import sqrt


WIDTH = Q.from_float(0.76604444)
MARGIN = Q(1, 2**32)


def test_equal_response_is_insufficient_to_choose_the_hydrogen():
    # D and A are at x = -1 and +1. H moves along y.
    def response(y):
        t = (y*y - 1) / (y*y + 1)
        assert -WIDTH + MARGIN < t < -MARGIN
        return -t/WIDTH, -4*y / ((1+y*y)**2 * WIDTH)

    first, second = response(Q(1, 2)), response(Q(-1, 2))
    assert first[0] == second[0] == Q(3, 5)/WIDTH
    assert first[1] == -second[1] == -Q(32, 25)/WIDTH
    assert first[1] != second[1]
    # Each choice also has the same pair energy at a fixed D-A distance.
    # Both have zero attached contribution when the coefficient is zero.
    for k in (Q(-1, 2), Q(0)):
        assert k * first[0] == k * second[0]
        assert (k * first[1] == k * second[1]) == (k == 0)


def test_angular_margin_cannot_certify_the_distance_branch():
    # D at the origin, A at (x,y,0), H at (3/4,3/8,0). Compare
    # binary64 gap at the lower endpoint with exact squared distances.
    x, y = 1.5 + 2.0**-52, 2.0**-30
    radii = Q(1.1) * 2
    boundary = Q(-0.7)
    assert Q(x) == radii + boundary
    r = sqrt(x*x + y*y)
    assert r == x and Q(r - (1.1 + 1.1)) == boundary
    exact2 = Q(x)**2 + Q(y)**2
    assert (radii + boundary)**2 < exact2 < radii**2

    # Bound the exact negative cosine using rational squares only.
    hx, hy = Q(3, 4), Q(3, 8)
    ax, ay = Q(x)-hx, Q(y)-hy
    dot = -hx*ax - hy*ay
    cos2 = dot**2 / ((hx**2 + hy**2)*(ax**2 + ay**2))
    assert dot < 0 and Q(599, 1000)**2 < cos2 < Q(601, 1000)**2
    assert MARGIN < Q(599, 1000) < Q(601, 1000) < WIDTH - MARGIN
    # Hbond.gradient returns 0 at equality. For k = -1/2 the exact
    # uncapped radial term is positive. With all other weights zero
    # the energy is negative and the cap derivative is one.
    slope2 = cos2 / (2*WIDTH*boundary)**2
    assert Q(55, 100)**2 < slope2 < Q(57, 100)**2
