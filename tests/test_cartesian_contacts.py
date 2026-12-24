"""Outer and intraligand summations must share the boundary state."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def source():
    assert "pub mod CartesianContacts" in (SRC / "Lib.antt").read_text().splitlines()
    return " ".join((SRC / "CartesianContacts.antt").read_text().split())


def test_join_carries_the_observed_score_the_running_field_and_their_bounds():
    text = source()
    for expression in ("model = c.model", "a.ligand", "O.terminal zero fs",
                       "W.run axis W.cleared", "S.expected", "S.sweep", "H.sweep",
                       "E.total (E.total 𝟘 es) rows", "E.uncertainty bound (E.uncertainty",
                       "O.words fs out ++ L.energies xs"):
        assert expression in text


def test_no_user_supplied_boundary_estimate_or_replayed_order():
    text = source()
    statement = text.split("pub no_inner :", 1)[1].split("no_inner c ", 1)[0]
    premises, conclusions = statement.split("→ R.Exactly", 1)
    for excluded in ("E.State", "F0.Matches", "T.Run", "D.Checked"):
        assert excluded not in premises
    for term in ("Typed.Checked", "Typed.tagged", "E.State", "F0.Matches", "T.expected", "H.expected", "Z.history",
                 "W.run", "E.final", "full zero"):
        assert term in conclusions


def test_boundary_control_sites():
    rows = [r for r in MUTATIONS if r[1].startswith("DockRoundoff.CartesianContacts.")]
    assert len(rows) >= 5
    for part in ("E.total", "L.energies", "H.expected", "Z.history"):
        assert any(part in r[2] for r in rows)
