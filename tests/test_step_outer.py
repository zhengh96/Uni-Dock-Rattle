"""External composition from the actual per-hit receipt shape."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS


ROOT = Path(__file__).resolve().parents[1] / "roundoff/src"


def source():
    assert "pub mod CartesianStepOuter" in (ROOT / "Lib.antt").read_text().splitlines()
    return " ".join((ROOT / "CartesianStepOuter.antt").read_text().split())


def test_the_ligand_sweep_carries_fields_through_all_rows_even_empty_ones():
    text = source()
    inputs = text.split("abbrev pub Rows :", 1)[1].split("abbrev pub Decisions :", 1)[0]
    for token in ("D.row c i", "logs.0.0", "F.gradients out i", "X.Trace",
                  "D.CallsFor", "A.Receipts", "X.Roles", "advance", "ids logs.1"):
        assert token in inputs
    for assumed in ("B.Runs", "W.Valid", "J.Ready", "A.Decisions", "X.Selected"):
        assert assumed not in inputs
    assert "W.apply_block axis (g axis)" in text
    for proof in ("X.reconstruct", "D.external_batch", "A.gate_batch", "X.select_all"):
        assert proof in text


def test_outer_result_binds_the_wall_score_and_projection_without_parallel_logs():
    header, body = source().split("pub sweep :", 1)[1].split("sweep c sites ", 1)
    for assumed in ("J.Ready", "B.Runs", "D.Calls ", "W.Valid", "B.Logs", "R.Logs"):
        assert assumed not in header
    for token in ("B.Journals", "L.mask sites", "B.actual_frames", "Rows", "W.cleared",
                  "O.Calls c zero", "Decisions", "R.Exactly", "J.Projection",
                  "K.searches", "K.energies", "S.Linked", "E.State", "E.Fits"):
        assert token in header
    assert "O.external" in body and "rebuild" in body


def test_controls_target_direct_failures_at_the_sweep_boundary():
    controls = [m for m in MUTATIONS if m[1].startswith("DockRoundoff.CartesianStepOuter.")]
    # Identify each changed operand independently of the manifest order.
    expected = {
        "rebuild": (
            ("W.apply_block", "(g axis)", "W.cleared"),
            ("W.apply_block", "i) hs)", "i) [])"),
            ("W.apply_block", "W.ligand i", "W.ligand 0"),
            ("X.Trace", "logs.0.0", "zero"),
            ("X.Trace", "F.gradients out i", "F.gradients out 0"),
            ("A.Receipts", "ks logs.0.1", "[] tt"),
            ("X.Roles", "ks logs.0.1", "[] tt"),
        ),
        "sweep": (
            ("J.Projection", "J.Projection bs", "((axis : G.Coordinate) (j : ℕ) → "
             "W.run axis W.cleared bs j ≡ zero)"),
            ("let z", "O.terminal zero fs", "O.terminal zero []"),
            ("K.energies", "O.terms fs", "O.terms []"),
        ),
    }
    remaining = controls.copy()
    for lemma, edits in expected.items():
        for prefix, old, new in edits:
            matches = [row for row in remaining if row[0] == "roundoff"
                       and row[1] == f"DockRoundoff.CartesianStepOuter.{lemma}"
                       and row[2].startswith(prefix) and row[2].count(old) == 1
                       and row[3] == row[2].replace(old, new)]
            assert len(matches) == 1, (lemma, old, new)
            remaining.remove(matches[0])
    assert not remaining
    assert "pub nonzero_wall" in source()
