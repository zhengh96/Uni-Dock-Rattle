"""Recover the reference gradient from the same geometry and fused postconditions."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS


SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def source():
    assert "pub mod CartesianFieldSource" in (SRC / "Lib.antt").read_text().splitlines()
    return " ".join((SRC / "CartesianFieldSource.antt").read_text().split())


def test_hit_references_include_capped_charge_and_signed_component():
    s = source()
    for term in ("S.ideal", "G.angular", "B.projected", "G.pick", "T.strict_decision",
                 "P.update_from_source", "X.both", "G.coordinate", "m.direction k",
                 "l.charge r.charge m.scale l.charged"):
        assert term in s


def test_recover_both_bounds_from_trace_without_receiving_them():
    s = source()
    statement = s.split("pub derive :", 1)[1].split("derive axis ", 1)[0]
    assert "Y.Trace" in statement and "F.Accurate" in statement
    assert "F.Accurate" not in statement.rsplit("→", 1)[0]
    assert "F.row" in s
    assert "V.scatter" in s and "inl idle" in s and "inr (u, out)" in s
    assert "F.Direction" in s


def test_discriminating_controls_for_charge_axis_and_payload():
    variants = [row for row in MUTATIONS if row[1].startswith("DockRoundoff.CartesianFieldSource.")]
    for token in ("l.charge r.charge", "G.pick", "m.direction k", "u.2", "target axis"):
        assert any(token in row[2] for row in variants)
