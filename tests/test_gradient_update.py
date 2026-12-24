"""Each site receives the radial contribution before any angular chain term."""
from pathlib import Path
import re

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def test_live_intermediate_values_and_attached_site():
    lib = (ROOT / "physics/src/lib.rt").read_text()
    before, after = lib.split("pub fn gradient_update(")
    assert before.rstrip().endswith("#[total]")
    assert re.findall(r"ensures (\w+) \{ ([^{}]+) \}", after.split("\n{", 1)[0]) == [
        ("base", "specs.same result.0 (specs.step_radial has_radial old radial)"),
        ("term", "specs.same result.1 (specs.step_direction angular derivative)"),
        ("total", "specs.same result.2 (specs.step_sum angular result.0 result.1)"),
    ]
    objective = " ".join((ROOT / "physics/src/objective.rs").read_text().split())
    assert "crate::gradient_update(" in objective
    assert "local = [sx.2, sy.2, sz.2];" in objective
    assert "g[k] = update_attachment(g[k], angular, derivative);" in objective
    for i in range(3):
        assert f"crate::gradient_update(old[{i}], 0.0, angular, derivative[{i}], false).2" in objective
    assert "crate::search_gradient(" not in objective
    assert "crate::cartesian_step(" in objective
    assert "pub use physics::gradient_update;" in (ROOT / "numeric/src/main.rt").read_text()
    assert "crate::gradient_update(" in (ROOT / "numeric/src/driver.rs").read_text()


@pytest.mark.parametrize("row,expected", [
    ((-0., 0., -0., 1., False), (-0., 0., -0.)),
    ((-0., 0., -0., 1., True), (0., 0., 0.)),
    ((7., -8., -2., 3., False), (7., -6., 1.)),
    ((7., -8., -2., 3., True), (-1., -6., -7.)),
    ((1., 2.**-53, -1., 1., True), (1., -1., 0.)),
    ((-0., -0., -5e-324, .5, True), (-0., -0., -0.)),
])
def test_signed_zero_and_nonassociative_handoffs(row, expected):
    from bench.check_gradient_update import check
    words = list(map(word, expected))
    check(row, words)
    for i in range(3):
        for mask in (1, 1 << 63):
            altered = words.copy()
            altered[i] ^= mask
            with pytest.raises(ValueError):
                check(row, altered)


def test_two_addition_allowances_do_not_cover_the_product():
    from fractions import Fraction as Q
    from bench.check_gradient_update import TIES, check
    large = 2.**30
    product = 2.**24 + 2.**-23
    observed = tuple(map(word, (large, product, large+2.**24)))
    assert check(TIES, observed) == Q(1, 2**22) + Q(31, 2**80)
