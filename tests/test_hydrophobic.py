"""The diagnostic program and the hot path must call the same Rattle kernel."""
from pathlib import Path

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def test_contact_is_routed_through_a_single_total_kernel():
    lib = (ROOT / "physics/src/lib.rt").read_text()
    assert lib.count("pub fn add_hydrophobic(") == 1
    before, after = lib.split("pub fn add_hydrophobic(")
    assert before.rstrip().endswith("#[total]")
    contract, rest = after.split("{\n", 1)
    assert contract.count("ensures ") == 6
    for i, expression in enumerate((
            "response d specs.hydro_lo specs.hydro_hi",
            "slope d specs.hydro_lo specs.hydro_hi",
            "hydro_component h result.0",
            "aromatic_component aromatic a result.0",
            "hydro_total aromatic h a e result.0",
            "hydro_total aromatic h a s result.1")):
        assert f"specs.same result.{i} (specs.{expression})" in contract
    assert "descending(d, 0.5, 1.5)" in rest.split("\n}", 1)[0]
    for path in ("physics/src/vina.rs", "numeric/src/driver.rs"):
        text = (ROOT / path).read_text()
        assert text.count("crate::pair_interaction(") == 1
        if path.startswith("numeric/"):
            assert (ROOT / path).read_text().count("crate::add_hydrophobic(") == 1
        assert "weights.hydrophobic *" not in text and "oracle" not in text
    assert "pub use physics::add_hydrophobic;" in (ROOT / "numeric/src/main.rt").read_text()


@pytest.mark.parametrize("d,aromatic,expected", [
    (.5, True, (1., 0., -.5, .25, .75, 2.)),
    (1., True, (.5, -1., -.25, .125, .875, 2.25)),
    (1., False, (.5, -1., -.25, 0., .75, 2.5)),
    (1.5, False, (0., 0., -0., 0., 1., 2.)),
    (1.5, True, (0., 0., -0., 0., 1., 2.)),
])
def test_frozen_outputs_and_each_single_bit_counterexample(d, aromatic, expected):
    from bench.check_hydrophobic import check

    row = d, -.5, .25, aromatic, 1., 2.
    words = list(map(word, expected))
    check(row, words)
    for i in range(6):
        bad = words.copy()
        bad[i] ^= 1
        with pytest.raises(ValueError):
            check(row, bad)
