"""Adversarial examples for the exact direction of a represented ray."""
from decimal import Decimal, localcontext
from fractions import Fraction
from pathlib import Path

import pytest


@pytest.mark.parametrize("point,origin", [
    ((1.0, -1.0, 3.0), (-2.0, -5.0, 3.0)),
    ((1.e-6, 2.0**-23, -2.0**-27), (2.0**-80, 0., 0.)),
    ((16384., -16384., 0.), (16383.5, -16383.75, 0.875)),
])
def test_true_axes_are_distinguishable(point, origin):
    with localcontext() as ctx:
        ctx.prec = 100
        dx = [Fraction(a)-Fraction(b) for a,b in zip(point, origin, strict=True)]
        q = sum(x*x for x in dx)
        t = (Decimal(q.numerator) / Decimal(q.denominator)).sqrt()
        assert 2**-20 < t < 8
        v = [Decimal(x.numerator) / Decimal(x.denominator) / t for x in dx]
        direction = [Decimal.from_float(float(x)) for x in v]
        assert all(abs(u-x) < Decimal(2)**-36 for u,x in zip(direction,v,strict=True))
        for i in range(3):
            assert abs(direction[(i+1)%3]-v[i]) > Decimal(2)**-36


def test_one_receipt_binds_all_true_axes_without_external_unit_hypotheses():
    src = Path(__file__).resolve().parents[1] / "roundoff/src"
    text = (src / "RayTransfer.antt").read_text()
    decl = " ".join(text.split("pub normalized :",1)[1].split("\nnormalized ",1)[0].split())
    assert decl.startswith("(a b c u v w : Float) (out : N.direction_ray_result) "
                           "→ Coordinate a → Coordinate b → Coordinate c → Coordinate u → Coordinate v → Coordinate w "
                           "→ exact2 a b c u v w <ᵣ nat 64 → N.direction_ray a b c u v w out "
                           "→ bit 20 ≤ᵣ val out.1 → let q = exact2 a b c u v w in ")
    assert decl.count("→") == 10
    assert "abs (sqrt (rat q) - rat (val out.1)) ≤ rat (bit 46 *ᵣ val out.1)" in decl
    for i, (x,y) in enumerate(zip("abc", "uvw", strict=True), 1):
        assert f"abs (rat (val out.2.{i}) - axis q (val {x} -ᵣ val {y})) ≤ rat (bit 36)" in decl
    assert "axis q x = rat x * inv_sqrt q" in text
    assert "pub mod RayTransfer" in (src / "Lib.antt").read_text()
