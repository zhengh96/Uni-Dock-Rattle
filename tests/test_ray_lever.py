"""Exact perturbation witnesses for one explicit D-H-A tangent component."""
from fractions import Fraction
from itertools import product
from pathlib import Path


P = 1_500_000
G = Fraction(1, 2**24)
C = Fraction(1, 2**32)
E = Fraction(1, 2**36)
LIMIT = Fraction(1, 2**11)


def error(p, k, c, t, u, v, x, y):
    return p * (v - c*u) - k * (y - t*x)


def test_all_signed_corners_include_reinforcing_terms():
    bound = P * (2*E + C + C*E) + 2*G
    assert bound < LIMIT
    extrema = set()
    for signs in product((-1, 1), repeat=8):
        a, b, t, d, x, y, i, j = signs
        p = a * P
        delta = error(p, p-b*G, t+d*C, t, x+i*E, y+j*E, x, y)
        assert abs(delta) <= bound
        if abs(delta) == bound:
            extrema.add(delta)
    assert extrema == {-bound, bound}


def test_ramp_axis_order_and_projection_sign():
    # Unit rays (1,0,0) and (-3/5,4/5,0) at equal radii of one angstrom.
    t = Fraction(-3, 5)
    k = -1 / Fraction.from_float(0.76604444)
    assert error(k, k, t, t, 1, t, 1, t) == 0
    assert abs(error(k, k, t, t, t, 1, 1, t)) > LIMIT
    assert abs(error(k, k, -t, t, 1, t, 1, t)) > LIMIT


def test_weaker_hypotheses_and_tighter_target_have_witnesses():
    # x=1, y=t makes the ideal lever zero. Changing only c changes the residual.
    t = Fraction(-3, 5)
    def cosine_error(p, dc):
        return abs(error(p, p, t+dc, t, 1, t, 1, t))
    assert LIMIT/2 < cosine_error(-P, C) < LIMIT
    assert cosine_error(-(2**23), C) > LIMIT
    assert cosine_error(-P, 4*C) > LIMIT
    assert abs(error(-P, -P, t, t, 1+128*E, t, 1, t)) > LIMIT
    assert abs(error(-P, -P, t, t, 1, t+128*E, 1, t)) > LIMIT
    assert abs(error(-1, -1+2*LIMIT, 0, 0, 0, 1, 0, 1)) > LIMIT


MUTATIONS = (
    ("perturb", "abs p ≤ rat (nat 1500000)", "abs p ≤ rat (nat 8388608)"),
    ("perturb", "abs (p - k) ≤ rat (bit 24)", "abs (p - k) ≤ rat (bit 9)"),
    ("perturb", "abs (c - t) ≤ rat (bit 32)", "abs (c - t) ≤ rat (bit 30)"),
    ("perturb", "abs (u - x) ≤ rat (bit 36)", "abs (u - x) ≤ rat (bit 29)"),
    ("perturb", "abs (v - y) ≤ rat (bit 36)", "abs (v - y) ≤ rat (bit 29)"),
    ("perturb", "p * (v - c * u)", "p * (u - c * v)"),
    ("perturb", "p * (v - c * u)", "p * (v + c * u)"),
    ("perturb", "≤ rat (bit 11)", "≤ rat (bit 12)"),
)


def test_direct_mutations_use_the_public_signature():
    source = Path(__file__).resolve().parents[1] / "roundoff/src/RayLever.antt"
    text = source.read_text()
    statement = text.split("pub perturb :", 1)[1].split("\nperturb ", 1)[0]
    assert statement.strip().startswith("(p k c t u v x y : ℝ)")
    assert statement.count("→") == 9
    assert "abs t ≤ 𝟙" in statement and "abs x ≤ 𝟙" in statement and "abs y ≤ 𝟙" in statement
    assert "abs (p * (v - c * u) - k * (y - t * x)) ≤ rat (bit 11)" in statement
    for name, before, after in MUTATIONS:
        assert name == "perturb" and text.count(before) == 1 and before in statement and before != after
