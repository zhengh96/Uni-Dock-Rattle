"""Check the public native return and path theorem name the same target."""
from pathlib import Path


def test_analytical_carries_bounded_native_rows_and_the_same_derivative():
    root = Path(__file__).resolve().parents[1]/"roundoff/src"
    text = (root/"RayCertificate.antt").read_text()
    sig = " ".join(text.split("pub analytical :",1)[1].split("\n  analytical ",1)[0].split())
    assert sig.count("Coordinate ") == 9
    assert sig.count("N.direction_ray ") == 2
    assert "N.explicit_direction" in sig and "N.explicit_tangent" in sig
    assert "eq out.2 zero ≡ false" in sig
    assert "Bounds g ref" in sig and "E.work ref pd ph pa" in sig
    assert "let ref = P.target a b c x y z u v w in" in sig
    assert "DerivAt" in sig and "P.derivative" in text
    for i in range(3):
        assert f"Finite g.2.{i} g.3.{i} g.4.{i}" in sig
    assert "pub mod RayCertificate" in (root/"Lib.antt").read_text()
