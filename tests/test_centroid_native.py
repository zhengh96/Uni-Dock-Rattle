"""The generated centroid return must justify both the score and the shares."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_one_receipt_controls_all_three_means_shares_and_the_prior():
    assert "pub mod CentroidNative" in (SRC / "Lib.antt").read_text().splitlines()
    text = " ".join((SRC / "CentroidNative.antt").read_text().split())
    assert "N.centroid_step count sum.0 sum.1 sum.2 lo.0 lo.1 lo.2 hi.0 hi.1 hi.2 A.slope prior out" in text
    body = text.split("pub joint :", 1)[1]
    statement, proof = body.split("joint count ", 1)
    for conclusion in ("C.Inverse", "Means", "O.Subgradient", "O.Components",
                       "Shares", "E.State out.3", "accumulate prior out.2.0"):
        assert conclusion in statement.split("let op =", 1)[1]
    for lemma in ("C.reciprocal", "O.verified", "E.preserve"):
        assert lemma in proof
    for forbidden in ("O.Receipt", "O.Subgradient", "Shares", "Means", "E.State out.3"):
        assert forbidden not in statement.split("let op =", 1)[0]


def test_interventions_cover_each_bridge():
    cases = [item for item in MUTATIONS if "DockRoundoff.CentroidNative." in item[1]]
    for field in ("sum.", "out.1", "out.2", "out.3", "out.4", "prior", "op.cost"):
        assert any(field in old for _, _, old, new in cases)
