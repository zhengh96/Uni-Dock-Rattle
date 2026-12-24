"""Check the single-axis reference on stored binary64 values and adverse guards."""
from fractions import Fraction
import math
from pathlib import Path
import sys

import pytest


def convert(a, origin):
    scaled = (a - origin) * 1_000_000.
    if not 0. <= scaled <= 2**32 - 1:
        return None
    return int(scaled + 0.5)


def exact(a, origin):
    return (Fraction(a) - Fraction(origin)) * 1_000_000


@pytest.mark.parametrize("a, origin", [
    (20_000., 19_991.), (2.**60 + 256., 2.**60), (-2.**60 + 256., -2.**60),
    (sys.float_info.max, sys.float_info.max), (-0., 0.), (math.ulp(0.), 0.),
    (1/128, 0.), (2.0000005, 0.), (18014398505/2**22, 0.),
])
def test_accepted_offsets(a, origin):
    tick = convert(a, origin)
    assert tick is not None and 0 <= tick < 2**32
    assert abs(tick - exact(a, origin)) <= Fraction(501, 1000)


def test_half_a_tick_is_false_even_without_overflow():
    a = 5e-7
    tick = convert(a, 0.)
    assert a * 1_000_000. == 0.5 and tick == 1
    assert Fraction(a) == Fraction(4722366482869645, 2**73)
    assert Fraction(1, 2) + Fraction(1, 2**80) < tick - exact(a, 0.) < Fraction(501, 1000)


def test_opposite_rounding_direction_and_large_translation():
    a = 1/128 - 2.**-35
    tick = convert(a, 0.)
    assert tick == 7812
    assert Fraction(499, 1000) < exact(a, 0.) - tick < Fraction(1, 2)
    assert convert(2.**60 + 256., 2.**60) == 256_000_000


def test_success_does_not_force_the_offset_below_4294_angstrom():
    assert convert(4294.5, 0.) == 4_294_500_000
    assert convert(1/128, 0.) == 7813
    assert int(1/128 * 1_000_000.) == 7812


def test_shifted_value_is_not_the_domain_guard():
    last = 18014398505/2**22
    assert last * 1_000_000. + 0.5 > 2**32 - 1
    assert convert(last, 0.) == 2**32 - 1
    assert convert(-2.**-21, 0.) is None
    assert int(-2.**-21 * 1_000_000. + 0.5) == 0


def test_finite_inputs_do_not_guarantee_finite_intermediates():
    large = sys.float_info.max
    assert convert(large, -large) is None
    assert convert(large, 0.) is None
    assert convert(8192., 0.) is None
    assert exact(8192., 0.) - (2**32 - 1) > 1


def test_guarded_theorem_uses_actual_call_results():
    path = Path(__file__).resolve().parents[1]/"roundoff/src/CartesianGridGuard.antt"
    source = path.read_text()
    signature = source.split("pub from_source :", 1)[1].split("from_source a o", 1)[0]
    assert "Coordinate" not in signature
    for key in ("IsFinite a", "IsFinite o", "N.shifted_tick a o s", "N.grid_index s.0 s.1 i",
                "i.0 ≡ true", "V.Truncated (shifted a o) i.1", "Accurate a o i.1"):
        assert key in signature
