"""Same stored contact with a continuously variable direction weight."""
from fractions import Fraction as Q
from itertools import product
from pathlib import Path


def test_affine_energy_and_radial_weight_transfer():
    # Independent scalar switch, with the flat derivative convention at knots.
    lo = Q.from_float(-0.7)
    for enabled, gap, coefficient in product((False, True), (lo-1, lo, lo/3, Q(0), Q(1)), (-1, 1)):
        strength = coefficient*max(0, min(1, gap/lo)) if enabled else 0
        slope = coefficient/lo if enabled and lo < gap < 0 else 0
        w, v = Q(1, 3), Q(1, 3) - Q(1, 2**32)
        base_e, base_b = Q(-2, 3), Q(7, 5)
        e, b = base_e + strength*w, base_b + slope*w
        assert e + strength*(v-w) == base_e + strength*v
        assert b + slope*(v-w) == base_b + slope*v
        if enabled and gap == lo/3:
            assert e != base_e + strength*v
            assert b != base_b + slope*v
            assert b + strength*(v-w) != base_b + slope*v
        else:
            assert b == base_b


def test_both_branches_share_the_pair_and_the_weight():
    source = Path(__file__).resolve().parents[1]/"roundoff/src"
    text = (source/"RayPair.antt").read_text()
    assert "pub aligned :" in text
    assert "C.energy" in text and "C.radial" in text
    assert "Q.energy_per_charge r f" in text and "Q.radial_per_charge r f" in text
    assert "C.directional d k bond" in text and "H.gradient (val d)" in text
    assert "pub mod RayPair" in (source/"Lib.antt").read_text()
