"""Check the interface of the joint energy and gradient error theorem."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS


SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def source():
    assert "pub mod CartesianFieldSweep" in (SRC / "Lib.antt").read_text().splitlines()
    return " ".join((SRC / "CartesianFieldSweep.antt").read_text().split())


def test_summary_uses_one_external_trace_and_no_incoming_gradient_estimates():
    s = source()
    declaration = s.split("pub sweep :", 1)[1].split("sweep c sites ", 1)[0]
    for term in ("Q.Rows", "W.cleared", "O.Calls", "O.events", "E.Fits",
                 "R.Exactly", "F.Gradients", "E.State", "F0.Matches", "W.run"):
        assert term in declaration
    assert "F0.Matches" not in declaration.split("R.Exactly", 1)[0]
    assert "Q.sweep" in s


def test_row_and_destination_follow_the_same_ligand():
    s = source()
    for term in ("D.row c i", "F.gradients out i", "S.row", "S.references",
                 "F0.finish", "Q.advance", "V.walk", "F0.Space", "S.Directions"):
        assert term in s


def test_interventions_distinguish_carry_and_initialization():
    variants = [row for row in MUTATIONS if row[1].startswith("DockRoundoff.CartesianFieldSweep.")]
    for token in ("F0.finish", "F.gradients out i", "W.run", "E.State", "Q.advance"):
        assert any(token in row[2] for row in variants)


def test_nonzero_wall_witness_uses_the_joint_theorem_and_a_masked_prefix():
    example = " ".join((SRC / "CartesianFieldExample.antt").read_text().split())
    assert "pub mod CartesianFieldExample" in (SRC / "Lib.antt").read_text().splitlines()
    assert "F.sweep" in example and "M.slope" in example
    assert "pub masked" in example and "≡ [ 1 ]" in example
    assert "V.cleared" in example and "X.Matches" in example
    assert any(v[1] == "DockRoundoff.CartesianFieldExample.masked" for v in MUTATIONS)
