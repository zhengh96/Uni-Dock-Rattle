"""Independent exact reference for two roundings in the binary64 subnormal range."""
from fractions import Fraction
from pathlib import Path
from struct import pack, unpack

import pytest


M = Fraction(1, 2**1074)


def word(x):
    return unpack(">Q", pack(">d", x))[0]


def nearest(units):
    floor, rem = divmod(units.numerator, units.denominator)
    return floor + int(2*rem > units.denominator or
                       (2*rem == units.denominator and floor % 2 == 1))


def check(units):
    exact = units * M
    subtotal = nearest(units)
    single = nearest(units / 2)
    staged = nearest(Fraction(subtotal, 2))
    assert word(float(exact)) == subtotal
    assert word(float(exact / 2)) == single
    assert word(0.5 * float(exact)) == staged
    assert abs(staged - units / 2) <= Fraction(3, 4)
    assert abs(staged - single) <= 1
    return subtotal, single, staged


def test_interior_and_both_excluded_endpoints():
    lo, hi = Fraction(16021061, 2), Fraction(8010531)
    assert check(lo) == (8010530, 4005265, 4005265)
    assert check(hi) == (8010531, 4005266, 4005266)
    for x in [lo + M, Fraction(32042123, 4), hi - M]:
        assert check(x) == (8010531, 4005265, 4005266)


@pytest.mark.parametrize("base", [0, 8010528, 2**52 - 4])
def test_both_directions_and_approach_to_three_quarters(base):
    for i in range(65):
        check(Fraction(base) + Fraction(i, 16))
    for offset, direction in [(Fraction(3, 2) - M, -1), (Fraction(5, 2) + M, 1)]:
        x = base + offset
        _, single, staged = check(x)
        assert staged - single == direction
        assert abs(staged - x / 2) == Fraction(3, 4) - M / 2


def test_proof_targets_the_stored_half_weight_and_the_two_distinct_words():
    proof = (Path(__file__).parents[1] / "roundoff/src/HalfSubtotal.antt").read_text()
    for name in ("bound", "window", "witness"):
        assert f"pub {name} :" in proof
    assert "N.strain_finish" in proof and "round_rat binary64" in proof
    for bits in (word(0.5), 8010531, 4005265, 4005266):
        assert f"of_bits binary64 {bits}" in proof
