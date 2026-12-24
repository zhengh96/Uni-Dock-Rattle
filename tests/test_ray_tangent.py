"""Guarded composition from D,H,A to all native explicit angular derivatives."""
from pathlib import Path


def test_tangent_is_concluded_for_the_same_two_rays_and_guard():
    repo = Path(__file__).resolve().parents[1]
    source = (repo/"roundoff/src/RayTangent.antt").read_text()
    stmt = " ".join(source.split("pub gradient :", 1)[1].split("\ngradient ",1)[0].split())
    for point, side in (("a b c","left"), ("x y z","right")):
        assert f"N.direction_ray {point} u v w {side}" in stmt
        assert f"exact2 {point} u v w <ᵣ nat 64" in stmt
        assert f"val minimum ≤ᵣ val {side}.1" in stmt
    assert stmt.count("Coordinate ") == 9
    assert "N.explicit_direction p.1 p.2 p.3 q.1 q.2 q.3 out" in stmt
    assert "rat threshold + rat (bit 32) < t → t + rat (bit 32) < 𝟘 → (eq out.2 zero ≡ false) ×" in stmt
    assert "N.explicit_tangent left.1 right.1 out.0 p.1 p.2 p.3 q.1 q.2 q.3 g" in stmt
    assert stmt.count("Rows l r t") == 3
    for i, (d,a,h) in enumerate(zip("abc","xyz","uvw",strict=True)):
        assert (f"Rows l r t (axis l (val {d} -ᵣ val {h})) (axis r (val {a} -ᵣ val {h})) "
                f"g.2.{i} g.3.{i} g.4.{i}") in stmt
    assert "pub mod RayTangent" in (repo/"roundoff/src/Lib.antt").read_text()
