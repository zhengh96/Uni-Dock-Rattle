"""Project the radial derivative without changing operation order at small separations."""
from pathlib import Path
import re

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def test_search_and_probe_call_the_same_total_projection():
    lib = (ROOT / "physics/src/lib.rt").read_text()
    before, after = lib.split("pub fn radial_projection(", 1)
    assert before.rstrip().endswith("#[total]")
    clauses = re.findall(r"ensures (\w+) \{ ([^{}]+) \}", after.split("\n{", 1)[0])
    assert clauses == [
        ("factor", "specs.same result.0 (specs.radial_factor r g)"),
        *((axis, f"specs.same result.{i} (specs.radial_axis r result.0 {axis})")
          for i, axis in enumerate("xyz", 1)),
    ]
    search = " ".join((ROOT / "physics/src/objective.rs").read_text().split())
    assert "crate::radial_projection(r, derivative, delta[0], delta[1], delta[2])" in search
    assert "derivative / r" not in search
    assert "let axes = radial_projection(r, search.2.1, dx, dy, dz);" in lib
    assert "crate::cartesian_step(" in search
    for i, axis in enumerate("xyz", 1):
        call = f"gradient_update(old_{axis}, hit.1.{i}, hit.0.2.2, tangent_{axis}, true)"
        assert lib.count(call) == 1
    assert "crate::internal_step(" in search
    assert "let pair = internal_gradient(" in lib
    assert "let left = (ix + pair.3.1, iy + pair.3.2, iz + pair.3.3);" in lib
    assert "let right = (base.0 - pair.3.1, base.1 - pair.3.2, base.2 - pair.3.3);" in lib
    assert "pub use physics::radial_projection;" in (ROOT / "numeric/src/main.rt").read_text()
    assert "crate::radial_projection(" in (ROOT / "numeric/src/driver.rs").read_text()


@pytest.mark.parametrize("row,expected", [
    ((-0., -12., -0., 0., 0.), (0., 0., 0., 0.)),
    ((0., 1., 5e-324, -5e-324, 0.), (0., 0., 0., 0.)),
    ((5., 1., 3., 4., 0.), (.2, .6000000000000001, .8, 0.)),
    ((5., -1., 0., 4., -3.), (-.2, -0., -.8, .6000000000000001)),
    ((2.**-537, 4096., 2.**-537, -2.**-536, 0.), (2.**549, 4096., -8192., 0.)),
    ((8., -5e-324, -1., 2., -0.), (-0., 0., -0., 0.)),
])
def test_exact_fields_at_the_origin_underflow_and_rounding_ties(row, expected):
    from bench.check_projection import check
    words = list(map(word, expected))
    check(row, words)
    for i in range(4):
        bad = words.copy()
        bad[i] ^= 1
        with pytest.raises(ValueError):
            check(row, bad)
    with pytest.raises(ValueError):
        check(row, words[:-1])


def test_large_factor_error_is_compatible_with_small_cartesian_errors():
    from fractions import Fraction as Q
    from bench.check_projection import MIN_RADIUS, check
    r = 3 * MIN_RADIUS
    k = 1 / r
    assert abs(Q(k) - 1/Q(r)) == Q(2**483, 3)
    scaled, error = check((r, 1., r, -r, MIN_RADIUS), list(map(word, (k, k*r, -k*r, k*MIN_RADIUS))))
    assert scaled == Q(1, 2**54)
    assert error == Q(1, 3*2**54)


def test_projection_returns_match_the_proved_terms_and_budgets():
    from fractions import Fraction as Q
    from bench.check_projection import MIN_RADIUS, SCALED, AXIS
    proof_dir = ROOT / "roundoff/src"
    assert "pub mod RadialProjection\n" in (proof_dir / "Lib.antt").read_text()
    proof = " ".join((proof_dir / "RadialProjection.antt").read_text().split())
    src = (ROOT / "physics/src/lib.rt").read_text()
    header = src.split("pub fn radial_projection(", 1)[1].split("\n{", 1)[0]
    terms = re.findall(r"ensures \w+ \{ ([^{}]+) \}", header)
    assert len(terms) == 4
    contract = " × ".join(term.replace("specs.", "") for term in terms)
    assert f"Contract r g x y z result = {contract} abbrev" in proof
    assert "→ Domain r g x y z → Contract r g x y z result → Guarantees r g x y z result" in proof
    assert "absℝ (real t.0 *ℝ real r -ℝ real g) ≤ℝ rat (bit 40)" in proof
    assert "absℝ (real y -ℝ real g *ℝ real x *ℝ rat (inv (val r))) ≤ℝ rat (bit 38)" in proof
    assert (MIN_RADIUS, SCALED, AXIS) == (Q(1, 2**537), Q(1, 2**40), Q(1, 2**38))
