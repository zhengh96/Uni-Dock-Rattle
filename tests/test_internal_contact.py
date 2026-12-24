"""The analytic internal target and all writes must use the same receipt."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def source():
    assert "pub mod InternalContact" in (SRC / "Lib.antt").read_text().splitlines()
    return " ".join((SRC / "InternalContact.antt").read_text().split())


def test_reference_has_no_dependency_on_pair_output():
    text = source()
    target = text.split("abbrev pub target :", 1)[1].split("abbrev pub Receipt", 1)[0]
    for item in ("C.energy", "C.radial", "T.partial", "G.pick", "B.projected", "bit 28"):
        assert item in target
    assert "internal_step_result" not in target and ".out" not in target


def test_one_native_result_supplies_all_three_axes_and_score():
    text = source()
    signature = text.split("pub joint :", 1)[1].split("joint e ", 1)[0]
    premises, result = signature.split("→ R.Run", 1)
    for term in ("Receipt", "Context", "W.Fits", "E.Room"):
        assert term in premises
    for term in ("E.Estimate", "N.internal_gradient", "E.Add", "I.Guarantees"):
        assert term not in premises
    for term in ("G.Coordinate", "E.State", "F.Matches", "Z.internal", "W.expected"):
        assert term in result
    for term in ("R.strict_decision", "Geo.geometry_outputs", "Bridge.internal_step_contract",
                 "P.internal_from_source", "W.transfer", "E.preserve", "B.apart"):
        assert term in text


def test_joint_control_sites_are_unambiguous():
    cases = [r for r in MUTATIONS if r[1].startswith("DockRoundoff.InternalContact.")]
    assert len(cases) >= 6
    for word in ("G.second", "p.w", "eqb", "C.radial", "bit 28", "E.loss"):
        assert any(word in r[2] for r in cases)


def test_bound_control_must_drop_a_nonzero_term():
    # A larger majorant can still be a valid bound. Drop the term entirely.
    assert ("roundoff", "DockRoundoff.InternalContact.joint",
            "E.State e.out.1 (E.advance bound e.out.0.2.0)",
            "E.State e.out.1 (E.advance bound zero)") in MUTATIONS
