"""Energy, slope and radius branch conventions for the optional charge term."""
import math
from pathlib import Path
import re

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def test_optional_charge_path_is_a_shared_total_kernel():
    lib = (ROOT / "physics/src/lib.rt").read_text()
    assert lib.count("pub fn add_electrostatic(") == 1
    before, after = lib.split("pub fn add_electrostatic(")
    assert before.rstrip().endswith("#[total]")
    contract = after.split("\n{", 1)[0]
    assert re.findall(r"ensures (\w+)", contract) == [
        "value", "slope", "clamped", "amplitude", "decay", "component", "energy", "radial"
    ]
    for name in ("physics/src/vina.rs", "numeric/src/driver.rs"):
        body = (ROOT / name).read_text()
        assert body.count("crate::pair_interaction(") == 1
        if name.startswith("numeric/"):
            assert body.count("crate::add_electrostatic(") == 1
        assert "83.0 *" not in body and "descending(r, 6.0, 8.0)" not in body
    code = " ".join((ROOT / "physics/src/vina.rs").read_text().split())
    assert "r, weights.elec, pair.charges)" in code
    assert "if f != 0.0 && q != 0.0 {" in lib
    assert "add_electrostatic(r, f, q, contacts.2.4, contacts.2.5)" in lib
    assert "pub use physics::add_electrostatic;" in (ROOT / "numeric/src/main.rt").read_text()


@pytest.mark.parametrize("r,expected", [
    (0., (1., 0., 1., 83., 0., 83., 83., 0.)),
    (math.nextafter(1., 0.), (1., 0., 1., 83., 0., 83., 83., 0.)),
    (1., (1., 0., 1., 83., 2., 83., 83., -166.)),
    (2., (1., 0., 2., 20.75, 1., 20.75, 20.75, -20.75)),
    (6., (1., 0., 6., 83./36, 1./3, 83./36, 83./36, -(83./36)*(1./3))),
    (7., (.5, -.5, 7., 83./49, 1./7, 83./98, 83./98, (83./49)*(-.5-1./7))),
    (8., (0., 0., 8., 83./64, 0., 0., 0., 0.)),
])
def test_frozen_charge_outputs_and_single_bit_changes(r, expected):
    from bench.check_electrostatic import check
    row = r, 1., 1., 0., 0.
    words = list(map(word, expected))
    check(row, words)
    for i in range(8):
        changed = words.copy()
        changed[i] ^= 1
        with pytest.raises(ValueError):
            check(row, changed)


def test_attractive_charge_sign_and_nonzero_incoming_partial():
    from bench.check_electrostatic import check
    check((1., .5, -2., 1., 2.), list(map(word, (1., 0., 1., -83., 2., -83., -82., 168.))))


def test_charge_return_contract_and_individual_error_budgets():
    from fractions import Fraction
    from bench.check_electrostatic import BUDGETS
    root = ROOT / "roundoff/src"
    for name in ("Electrostatic", "ElectrostaticMix"):
        assert f"pub mod {name}\n" in (root / "Lib.antt").read_text()
    source = (ROOT / "physics/src/lib.rt").read_text()
    header = source.split("pub fn add_electrostatic(", 1)[1].split("\n{", 1)[0]
    clauses = re.findall(r"ensures\s+\w+\s+\{\s*([^{}]+?)\s*\}", header)
    assert len(clauses) == 8
    proof = " ".join((root / "Electrostatic.antt").read_text().split())
    expected = " × ".join(c.replace("specs.", "") for c in clauses)
    assert f"Contract r w q e s result = {expected} abbrev" in proof
    assert ("→ Contract r w q e s result → Exact r w q e s result × Errors r w q e s result"
            " electrostatic_return r w q e s result") in proof
    errors = proof.split("Errors r w q e s t =", 1)[1].split("lift :", 1)[0]
    assert "(real t.2 ≡ rat (clamped u))" in errors
    assert re.findall(r"absℝ \(real t\.(\d).*?rat \(bit (\d+)\)", errors) == [
        ("0", "42"), ("1", "42"), ("3", "36"), ("4", "40"), ("5", "31"), ("6", "31"), ("7", "29")
    ]
    assert BUDGETS == tuple(Fraction(1, 2**n) if n else 0 for n in (42, 42, 0, 36, 40, 31, 31, 29))
