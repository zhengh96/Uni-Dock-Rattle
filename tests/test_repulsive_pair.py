"""The production and diagnostic callers must share the contracted Rattle function."""
from pathlib import Path

import pytest

from bench.check_numeric import bits

ROOT = Path(__file__).resolve().parents[1]


def test_vina_and_numeric_use_the_repulsive_pair_contract():
    source = (ROOT / "physics/src/lib.rt").read_text()
    function = source.split("pub fn add_repulsion(", 1)
    assert len(function) == 2 and function[0].rstrip().endswith("#[total]")
    contract, body = function[1].split("{\n", 1)
    for name, clause in (("component", "result.0 (specs.repulsion d w)"),
                         ("energy", "result.1 (specs.rep_energy d w e)"),
                         ("radial", "result.2 (specs.rep_slope d w s)")):
        assert f"ensures {name} {{ specs.same {clause} }}" in contract
    code = (ROOT / "physics/src/vina.rs").read_text()
    assert code.count("crate::pair_interaction(") == 1
    lib = (ROOT / "physics/src/lib.rt").read_text()
    assert lib.count("let base = pair_base(d, a, b, w);") == 1
    assert "weights.repulsion * overlap" not in code
    assert (ROOT / "numeric/src/driver.rs").read_text().count("crate::add_repulsion(") == 1
    assert "pub use physics::add_repulsion;" in (ROOT / "numeric/src/main.rt").read_text()
    assert "oracle" not in body.split("\n}", 1)[0]


@pytest.mark.parametrize("row,values", [
    ((-2., .75, -3., 4.), (3., 0., 1.)),
    ((1., .75, -3., 4.), (0., -3., 4.)),
    ((-0., 1., -0., -0.), (0., 0., -0.)),
    ((-0., -1., -0., -0.), (-0., -0., 0.)),
    ((0., 1., -0., -0.), (0., 0., 0.)),
    ((-5e-324, 1., 0., 0.), (0., 0., -1e-323)),
    ((-6., -1., 4., 128.), (-36., -32., 140.)),
])
def test_component_energy_and_slope(row, values):
    from bench.check_repulsion import check
    words = tuple(map(bits, values))
    check(row, words)
    for i in range(3):
        altered = list(words)
        altered[i] ^= 1
        with pytest.raises(ValueError):
            check(row, tuple(altered))
