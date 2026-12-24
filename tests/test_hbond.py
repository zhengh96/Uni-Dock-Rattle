"""Hydrogen-bond partials at represented distances and one-sided boundaries."""
from fractions import Fraction as Q
import math
from pathlib import Path

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def test_live_and_numeric_calls_use_the_same_total_hbond():
    lib = (ROOT / "physics/src/lib.rt").read_text()
    assert lib.count("pub fn add_hbond(") == 1
    before, after = lib.split("pub fn add_hbond(")
    assert before.rstrip().endswith("#[total]")
    contract, rest = after.split("{\n", 1)
    assert contract.count("ensures ") == 6
    for i, spec in enumerate((
            "response d specs.hbond_lo specs.zero",
            "slope d specs.hbond_lo specs.zero",
            "hbond_angular w result.0",
            "hbond_component result.2 direction",
            "hbond_energy e result.3",
            "hbond_radial s w result.1 direction")):
        assert f"specs.same result.{i} (specs.{spec})" in contract
    assert "descending(d, -0.7, 0.0)" in rest.split("\n}", 1)[0]
    assert "pub use physics::add_hbond;" in (ROOT / "numeric/src/main.rt").read_text()
    for path in ("physics/src/vina.rs", "numeric/src/driver.rs"):
        source = (ROOT / path).read_text()
        assert source.count("crate::pair_interaction(") == 1
        if path.startswith("numeric/"):
            assert (ROOT / path).read_text().count("crate::add_hbond(") == 1
        assert "weights.hbond *" not in source and "oracle" not in source
    assert "if bond && d < 0.0 {" in lib
    assert "add_hbond(d, k, direction, contacts.4, contacts.5)" in lib


def test_decimal_lower_threshold_changes_the_knot_partial():
    from bench.check_hbond import target
    decimal = Q(-7, 10)
    stored = Q(-.7)
    assert stored - decimal == Q(1, 22517998136852480)
    assert decimal < stored < 0
    assert target((-.7, 1., 1., 0., 0.))[1] == 0
    assert target((math.nextafter(-.7, 0.), 1., 1., 0., 0.))[1] == 1 / stored
    assert 1 / decimal == Q(-10, 7)


@pytest.mark.parametrize("d,expected", [
    (-.7, (1., 0., -.5, -.125, .875, 2.)),
    (-.35, (.5, -1.4285714285714286, -.25, -.0625, .9375, 2.1785714285714284)),
    (-0., (0., 0., -0., -0., 1., 2.)),
    (0., (0., 0., -0., -0., 1., 2.)),
])
def test_hbond_bits_and_corruption(d, expected):
    from bench.check_hbond import check
    row = d, -.5, .25, 1., 2.
    bits = list(map(word, expected))
    check(row, bits)
    for i in range(6):
        changed = bits.copy()
        changed[i] ^= 1
        with pytest.raises(ValueError):
            check(row, changed)


def test_zero_direction_preserves_nonzero_angular_partial():
    from bench.check_hbond import check
    check((-.35, -.5, 0., 1., 2.), list(map(word, (.5, -1.4285714285714286, -.25, -0., 1., 2.))))
