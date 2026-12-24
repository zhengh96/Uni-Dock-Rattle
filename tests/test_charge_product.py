"""Verify product order, ligand-side gating and the domain of the pair correction."""
from pathlib import Path
import re

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def test_input_of_the_live_pair_is_the_total_charge_result():
    lib = (ROOT / "physics/src/lib.rt").read_text()
    header, rest = lib.split("pub fn charge_product(", 1)
    assert header.rstrip().endswith("#[total]")
    clauses = re.findall(r"ensures (\w+) \{ ([^{}]+) \}", rest.split("\n{", 1)[0])
    assert clauses == [
        ("raw", "specs.same result.0 (specs.charge_raw x y)"),
        ("scaled", "specs.same result.1 (specs.charge_scaled charged result.0 scale)"),
    ]
    site = " ".join((ROOT / "physics/src/topology.rs").read_text().split())
    assert "charges: crate::charge_product(self.charge, other.charge, charge_scale, self.charged).1" in site
    assert "self.charge * other.charge" not in site
    assert "pub use physics::charge_product;" in (ROOT / "numeric/src/main.rt").read_text()
    assert (ROOT / "numeric/src/driver.rs").read_text().count("crate::charge_product(") == 1
    assert "r, weights.elec, pair.charges)" in (ROOT / "physics/src/vina.rs").read_text()


@pytest.mark.parametrize("row,expected", [
    ((4., -4., -1., True), (-16., 16.)),
    ((4., -4., -1., False), (-16., -16.)),
    ((.125, 2., -.5, False), (.25, .25)),
    ((.125, 2., -.5, True), (.25, -.125)),
    ((-0., 4., -1., True), (-0., 0.)),
    ((5e-324, 2., .5, True), (1e-323, 5e-324)),
    ((-5e-324, .5, -1., True), (-0., 0.)),
    ((4., 4., -0., True), (16., -0.)),
])
def test_product_at_bounds_and_underflow(row, expected):
    from bench.check_charge_product import check
    terms = list(map(word, expected))
    check(row, terms)
    for i in range(2):
        for mask in (1, 1 << 63):
            bad = terms.copy()
            bad[i] ^= mask
            with pytest.raises(ValueError):
                check(row, bad)
    with pytest.raises(ValueError):
        check(row, terms[:1])
