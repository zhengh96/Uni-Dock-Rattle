"""Continuous path and the stored-point native angular certificate."""
from fractions import Fraction as Q
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]/"roundoff/src"


def test_nonrigid_three_site_motion_and_rigid_shift():
    width = Q.from_float(0.76604444)
    u, v = (1, 2, 2), (-2, 3, -6)
    dot = lambda p, q: sum(a*b for a, b in zip(p, q, strict=True))
    n, l, r = dot(u, v), dot(u, u), dot(v, v)
    assert l == 9 and r == 49 and -width < Q(n, 21) < 0

    def slope(p, h, q):
        # Differentiate the unnormalized numerator and squared denominator.
        a, b = [tuple(t-s for t, s in zip(w, h, strict=True)) for w in (p, q)]
        dn = dot(a, v) + dot(u, b)
        half_ds = dot(a, u)*r + l*dot(b, v)
        return (n*half_ds - l*r*dn)/(21**3*width)

    p, h, q = (2, 3, -5), (1, -4, 2), (6, -2, -1)
    assert slope(h, h, h) == 0
    assert slope(p, h, q) != slope(p, (0, 0, 0), q)
    assert slope(p, h, q) != slope(q, h, p)
    assert slope(p, h, q) == slope((1, 7, -7), (0, 0, 0), (5, 2, -3))


def test_derivative_fixes_all_positions_and_no_assumed_path_cosine():
    src = (SOURCE/"RayPath.antt").read_text()
    sig = " ".join(src.split("pub derivative :", 1)[1].split("\n  derivative ", 1)[0].split())
    for role, coords in zip(("donor", "hydrogen", "acceptor"), ("a b c", "u v w", "x y z"), strict=True):
        assert f"{role} s h ≡ point {coords}" in sig
        assert f"Velocity {role} s h" in sig
    assert "E.explicit_slope" in src and "inv_unique" in src
    assert "DerivAt" in sig and "E.work (target a b c x y z u v w)" in sig
    assert "≡ cosine" not in sig
    assert "pub mod RayPath" in (SOURCE/"Lib.antt").read_text()
