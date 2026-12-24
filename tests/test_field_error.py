"""Bound ordered errors without resetting the running gradient at a hit."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS


SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def proof():
    assert "pub mod CartesianFieldError" in (SRC / "Lib.antt").read_text().splitlines()
    return " ".join((SRC / "CartesianFieldError.antt").read_text().split())


def test_updates_keep_incoming_error_and_account_for_skipped_terms():
    s = proof()
    assert "U.transfer" in s and "V.read_update" in s
    assert "prior.1 + U.propagated" in s
    assert "V.skipped" in s and "abs (t * real" in s
    assert "V.called" in s and "V.absent" in s


def test_each_step_uses_the_same_derivative_and_both_states_then_charges_the_store():
    s = proof()
    for term in ("V.walk", "V.commit", "E.preserve", "E.loss", "E.Room",
                 "V.radial", "V.angular", "V.scatter", "V.Calls", "U.radial_error"):
        assert term in s
    declaration = s.split("pub row :", 1)[1].split("row axis ", 1)[0]
    assert "X.Trace" in declaration
    assert "V.Calls" not in declaration
    assert "X.reconstruct" in s


def test_error_controls_probe_surviving_terms():
    variants = [row for row in MUTATIONS if row[1].startswith("DockRoundoff.CartesianFieldError.")]
    assert any("U.propagated" in row[2] for row in variants)
    assert any("E.loss" in row[2] for row in variants)
    assert any("abs (t * real" in row[2] for row in variants)
