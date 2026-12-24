"""Independent controls for composing the three angular gradient rows."""
from fractions import Fraction as Q
from itertools import product
from pathlib import Path


def test_error_on_hydrogen_must_include_both_outer_rows():
    e, w, h = Q(1, 2**11), Q(1, 2**26), Q(1, 2**24)
    for d, a, rd, ra, rh in product((-e, e), (-e, e), (-w, w), (-w, w), (-h, h)):
        assert max(abs(d+rd), abs(a+ra)) <= e+w
        assert abs(rh-(d+a)) <= 2*e+h
    assert e+w < 2*e+h
    # A slope and its opposite may agree after summing, so all three
    # rows need to be checked with their original roles.
    assert (e, -e) != (-e, e) and e-e == 0


def test_hydrogen_sign_and_budget_on_a_valid_compose_column():
    # A witness for the abstract Axis and Gain inputs, not a direction_ray trace.
    r = Q(9, 2**23)
    k = -1 / (Q.from_float(0.76604444) * r)
    t = -Q(1, 2)
    c = t + Q(1, 2**32)
    u = Q(1, 2)
    stored, exact = (k * (u - z*u) for z in (c, t))
    d = Q.from_float(float(stored))
    h = -2*d
    assert Q.from_float(float(h)) == h
    assert abs(k) <= 1_500_000 and abs(d) <= 2**23 and abs(h) <= 2**24
    assert abs(d-stored) <= Q(1, 2**26) and abs(h+2*stored) <= Q(1, 2**24)
    bound = Q(1, 2**10) + Q(1, 2**24)
    assert Q(1, 2**12) + Q(1, 2**24) < abs(h+2*exact) <= bound < abs(h-2*exact)


def test_orthogonal_axis_components_keep_the_denominators_separate():
    # D-H=(1,0,0), A-H=(-3,0,4). On the ramp the D-x derivative vanishes.
    g = -1 / Q(6899914909066481, 2**53)
    c = -Q(3, 5)
    def slope(x, y):
        return g*(y-c*x), g*(x-c*y)/5
    assert slope(1, c) == (0, 16*g/125)
    assert slope(0, Q(4,5)) == (4*g/5, 12*g/125)
    assert abs(sum(slope(0, Q(4,5)))) > 1


def test_angular_rows_bind_the_signed_endpoints_and_their_negative_sum():
    text = (Path(__file__).resolve().parents[1]/"roundoff/src/RayRows.antt").read_text()
    scope = " ".join(text.split("abbrev pub Rows :",1)[1].split("pub compose :",1)[0].split())
    for expected in ("let D = gain l * (y - t * x)", "let A = gain r * (x - t * y)",
                     "abs (rat (val d) - D) ≤ rat (bit 11)",
                     "abs (rat (val h) + (D + A)) ≤ rat (bit 10)",
                     "abs (rat (val a) - A) ≤ rat (bit 11)"):
        assert expected in scope
    assert "Axis left right c u v d h a" in text
