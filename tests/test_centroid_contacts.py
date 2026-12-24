"""The inner wall changes both loop boundary states in the same call."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_no_independent_inner_state_or_recount():
    assert "pub mod CentroidContacts" in (SRC / "Lib.antt").read_text().splitlines()
    text = " ".join((SRC / "CentroidContacts.antt").read_text().split())
    statement, proof = text.split("pub with_inner :")[1].split("with_inner c sites", 1)
    before, after = statement.split("→ R.Exactly")
    for excluded in ("F0.Matches", "E.State", "H.expected", "D.Checked", "Y.AtSites"):
        assert excluded not in before
    for term in ("J.Counted count ids", "J.Calls c.model", "N.Receipt count", "Y.Calls ids",
                 "H.Calls t a.ligand ks trace center.3", "Mask.mask sites"):
        assert term in before
    for term in ("O.words fs out ++ (center.2.0 ∷ L.energies xs)", "Y.AtSites",
                 "P.Subgradient", "J.target", "J.error", "E.State", "F0.Matches",
                 "Z.history", "Typed.Checked", "Typed.reference"):
        assert term in after
    for lemma in ("S.sweep", "J.ordered", "Y.distribute", "H.sweep", "Join.append"):
        assert lemma in proof


def test_centroid_controls_perturb_both_handoffs():
    items = [x[2] for x in MUTATIONS if "DockRoundoff.CentroidContacts." in x[1]]
    for expr in ("center.2.0", "center.3", "Y.final", "Y.expected", "J.error", "op.target", "op.cost"):
        assert any(expr in x for x in items)
