"""Independent synthetic witnesses for the signed-dihedral branch cut."""
from fractions import Fraction
import math
from pathlib import Path

import pytest


@pytest.mark.parametrize("s", (1., -1.))
def test_axis_projection_does_not_preserve_the_side(s):
    # The positive x axis makes the oriented y,z-plane determinant exact.
    ay, az = 1. + 2.**-52, s
    dy, dz = -1., s * (-1. + 2.**-53)
    a, b, c, d = map(Fraction, (ay, az, dy, dz))
    exact_x, exact_y = a*c + b*d, a*d - b*c
    assert exact_x == -2 - Fraction(1, 2**53)
    assert exact_y == Fraction(-int(s) * (2**52-1), 2**105)
    assert exact_y != 0
    # Rounding just the two products first erases the sign.
    rounded = ay*dz - az*dy
    assert rounded.hex() == "0x0.0p+0"
    assert ay*dy + az*dz == -2.
    assert math.atan2(rounded, -2.) == math.pi


def test_positive_pi_enters_the_interior():
    period = 2. * math.pi / 3.
    h = period * 0.5
    assert math.pi / period == 1.5
    # This positive half-integer rounds away from zero in Rust.
    x = math.pi - 2. * period
    assert x < 0.
    assert h - abs(x) == 2.**-52
    assert 0. < abs(x) < h
    assert 1. / h > 0.
    assert Fraction(math.pi) - 2 * (2 * Fraction(math.pi) / 3) == -Fraction(math.pi) / 3
    assert Fraction(h) - abs(Fraction(x)) == Fraction(1, 2**52)


def test_formal_entry():
    source = Path(__file__).resolve().parents[1] / "roundoff/src/AngleCertificate.antt"
    text = source.read_text()
    for name in ("exact_sides", "native_projection", "folded", "at_half", "nonzero", "through_cut"):
        assert f"pub {name} :" in text

def test_signed_cut_witness_registered():
    from scripts.proof_audit import MUTATIONS

    root = Path(__file__).resolve().parents[1] / "roundoff" / "src"
    assert "pub mod AngleCertificate" in (root / "Lib.antt").read_text().splitlines()
    witnesses = [row for row in MUTATIONS if row[1].startswith("DockRoundoff.AngleCertificate.")]
    assert len(set(witnesses)) == len(witnesses) == 9
