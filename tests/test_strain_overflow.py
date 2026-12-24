"""Independent round-to-nearest-even overflow boundary for a supported torsion."""
from fractions import Fraction
import math
from pathlib import Path
import sys

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_first_overflow_is_at_an_attainable_midpoint():
    b = 2.**1023
    s = (1.5 - 1.5 * 2.**-27) * b
    h = (2**27 + 1) // 3 * 2.**-25
    midpoint = 2**1024 - 2**970
    assert 1 < h < 1.5 < math.pi / 2
    assert Fraction(s) * Fraction(h) == midpoint
    assert (s * .5) * h == b
    assert math.isinf(s * h)
    for share in [b, math.nextafter(s, 0.), s, math.nextafter(s, b*1.75), sys.float_info.max]:
        for height in [math.ulp(0.), 1., math.nextafter(h, 0.), h, math.nextafter(h, 2.), 1.5]:
            expected = Fraction(share) * Fraction(height) >= midpoint
            assert (((share * .5) * height) >= b) == expected
            assert math.isinf(share * height) == expected


def test_criterion_is_about_the_original_multiplication():
    assert "pub mod StrainOverflow" in (SRC / "Lib.antt").read_text().splitlines()
    source = " ".join((SRC / "StrainOverflow.antt").read_text().split())
    assert "pub guard :" in source
    assert "product share height ≡ inf false" in source
    assert "product (product share half) height" in source
    assert "fl_doubled" in source
    assert sum(".StrainOverflow." in row[1] for row in MUTATIONS) >= 3


def test_energy_is_bound_to_this_native_call():
    source = " ".join((SRC / "StrainRamp.antt").read_text().split())
    assert "pub selected :" in source and "pub safe :" in source
    assert "N.strain_ramp" in source
    assert "G.guard" in source and "G.select" in source
    assert "r.4" in source and "val r.2" in source
    assert "bit 1075" in source
    assert sum(".StrainRamp." in row[1] for row in MUTATIONS) >= 3


def test_midpoint_activates_the_actual_five_postconditions():
    s = 1.5 * 2.**1023
    h = 4. / 3.
    assert Fraction(s) * Fraction(h) == 2**1024 - 2**970
    assert math.isfinite(s * math.nextafter(h, 0.))
    assert (s * .5) * h == 2.**1023
    assert math.isfinite(s * (h / (math.pi / 2)))
    assert math.isfinite(s / (math.pi / 2))
    source = (SRC / "StrainRamp.antt").read_text()
    assert "pub midpoint :" in source
    assert "safe " in source.split("pub midpoint :")[1]
