"""An angle receipt must use both directions with the same hydrogen."""
from fractions import Fraction
from pathlib import Path


def test_crossed_axes_and_separate_hydrogens_can_change_the_switch():
    # Two exactly antiparallel (3,4,0) rays. Replacing one origin moves
    # its ray onto the other side. Interchanging y and z gives -9/25.
    h = (1, 1, 1)
    d, a = (4, 5, 1), (-2, -3, 1)
    def delta(p, o):
        return tuple(x-y for x,y in zip(p, o, strict=True))
    def dot(p, q):
        return sum(x*y for x,y in zip(p, q, strict=True))
    left, right = delta(d,h), delta(a,h)
    assert dot(left,right) == -25
    assert dot(left,delta(a, (-5,-7,1))) == 25
    crossed = (right[0], right[2], right[1])
    assert Fraction(dot(left,crossed),25) == Fraction(-9,25) > Fraction(-.76604444)


def test_source_receipts_determine_ideal_cosine_and_direction_output():
    src = Path(__file__).resolve().parents[1] / "roundoff/src"
    text = (src / "RayCosine.antt").read_text()
    statement = " ".join(text.split("pub switch_from_coordinates :",1)[1]
                         .split("\nswitch_from_coordinates ",1)[0].split())
    for point, side in (("a b c","left"), ("x y z","right")):
        assert f"exact2 {point} u v w <ᵣ nat 64" in statement
        assert f"N.direction_ray {point} u v w {side}" in statement
        assert f"val minimum ≤ᵣ val {side}.1" in statement
    assert "N.explicit_direction p.1 p.2 p.3 q.1 q.2 q.3 out" in statement
    assert "let t = cosine a b c x y z u v w" in statement
    assert "abs (rat (val out.0) - t) ≤ rat (bit 32)" in statement
    assert "RealStable t out.1 out.2" in statement
    assert statement.count("→") == 17
    assert "pub mod RayCosine" in (src / "Lib.antt").read_text()
