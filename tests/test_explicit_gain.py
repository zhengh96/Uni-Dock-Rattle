"""Exact-rational oracles for the explicit tangent gain at stored ray lengths."""
from fractions import Fraction as Q
import math
from pathlib import Path

import pytest


WIDTH = Q(6899914909066481, 2**53)
FLOOR = Q(99, 100_000_000)


def rounded(r):
    return -1.0 / (0.76604444 * r)


def ideal(r):
    return -1 / (WIDTH * Q(r))


def test_stored_cutoff_is_below_the_nominal_decimal():
    assert Q(0.76604444) == WIDTH
    assert FLOOR < Q(1e-6) < Q(1, 1_000_000)
    assert Q(1e-6) == Q(4722366482869645, 2**72)


@pytest.mark.parametrize("r", [
    math.nextafter(float(FLOOR), math.inf), math.nextafter(1e-6, 0.),
    1e-6, math.nextafter(1e-6, math.inf), 1/1024, 1., 1.5, 65536.,
])
def test_gain_against_exact_stored_inputs(r):
    assert FLOOR <= Q(r) <= 65536
    assert -1_500_000 <= rounded(r) < 0
    assert abs(Q(rounded(r)) - ideal(r)) <= Q(1, 2**29)


def test_rounding_order_and_false_tightening():
    r = 4722366482869647 / 2**72
    assert rounded(r) != (-1. / 0.76604444) / r
    r = 4722366482869663 / 2**72
    err = abs(Q(rounded(r)) - ideal(r))
    assert Q(1, 2**33) < err < Q(1, 2**29)


def test_small_lengths_break_the_unconditional_size_bound():
    assert abs(rounded(1e-6)) > 1_300_000
    assert abs(rounded(2.**-21)) > 1_500_000


def test_denominator_and_intermediate_mutation_witnesses():
    assert WIDTH != Q(76604444, 100_000_000)
    assert Q(3, 4_000_000) < WIDTH * Q(1e-6) < Q(1, 1_000_000)
    # The inverse lemma is over two rational numbers satisfying Stable.
    x = Q(3, 4_000_000)
    y = x * (1 + Q(1, 2**52))
    assert y >= Q(73, 100_000_000) and abs(y-x) <= y / 2**52
    assert Q(1, 2**33) < abs(1/x-1/y) < Q(1, 2**31)
    # The divide lemma has a binary64 denominator.
    d = 25 / 2**25
    assert Q(d) >= Q(73, 100_000_000)
    assert 1_300_000 < 1/Q(d) <= 1_400_000
    assert abs(-1./d) > 1_300_000


def test_gain_contract_and_stored_width():
    source = (Path(__file__).resolve().parents[1]/"roundoff/src/ExplicitGain.antt").read_text()
    signature = " ".join(source.split("pub gain :", 1)[1].split("gain r k", 1)[0].split())
    assert signature == (
        "(r k : Float) → Bounded r (nat 65536) → 99 // 100000000 ≤ val r → "
        "same k (tangent_gain r) → Bounded k (nat 1500000) × "
        "(abs (val k - ideal (val r)) ≤ bit 29)"
    )
    assert "width = 6899914909066481 // 9007199254740992" in source
    assert "ideal r = neg 𝟙 / (width * r)" in source
