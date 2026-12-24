"""A prepared occurrence may be missed but may never lose its journal slot."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def source():
    assert "pub mod InternalSweep" in (SRC / "Lib.antt").read_text().splitlines()
    return " ".join((SRC / "InternalSweep.antt").read_text().split())


def test_trace_supplies_the_actual_state_on_both_branches():
    body = source()
    for part in ("Trace [] = Unit", "Trace (k ∷ ks) = Entry × Trace ks",
                 "X.Receipt", "X.Context", "¬ T.Hit", "W.Fits", "D.Call",
                 "X.actual", "X.joint", "W.expected", "T.strict_decision"):
        assert part in body


def test_energy_and_stores_follow_the_same_reconstructed_journal():
    body = source()
    statement = body.split("pub sweep :", 1)[1].split("sweep t ", 1)[0]
    premise, result = statement.split("in T.Run", 1)
    for excluded in ("T.Run", "D.Calls", "D.Checked", "E.Local", "E.Add", "T.Journal"):
        assert excluded not in premise
    for required in ("D.Checked", "E.State", "E.final", "E.total", "E.uncertainty",
                     "F.Matches", "Z.history", "L.writes", "T.expected", "T.visited"):
        assert required in result
    for helper in ("L.internal", "D.typed_run", "T.traversal"):
        assert helper in body


def test_internal_sweep_controls():
    rows = [m for m in MUTATIONS if m[1].startswith("DockRoundoff.InternalSweep.")]
    assert len(rows) >= 7
    for slot in ("X.actual", "inl", "T.expected", "E.total", "W.expected"):
        assert any(slot in m[2] for m in rows)
