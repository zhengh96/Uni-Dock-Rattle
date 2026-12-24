"""The wall can support at the rounded center without supporting at the true one."""
from fractions import Fraction as Q
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_opposite_sides_need_twice_the_energy_allowance():
    # A singleton box, measured at p, true mean a. The support test is at y=p.
    for k in (20, 100, 1000):
        p, a = -Q(1, k), Q(1)
        d = a - p
        gap = 10 * abs(a) - 10 * (p - a) - 10 * abs(p)
        assert 19 * d < gap <= 20 * d
        assert gap == 20


def test_exact_mean_support_and_score_derive_from_existing_receipts():
    assert "pub mod CentroidTransfer" in (SRC / "Lib.antt").read_text().splitlines()
    text = " ".join((SRC / "CentroidContacts.antt").read_text().split())
    before, rest = text.split("→ R.Exactly", 1)
    after, proof = rest.split("with_inner c sites", 1)
    assert "V.Transferred" not in before and "V.Transferred" in after
    for anchor in ("V.finish", "central.1", "central.2", "result.7"):
        assert anchor in proof
    src = " ".join((SRC / "CentroidTransfer.antt").read_text().split())
    for term in ("E.total", "E.State", "P.Subgradient", "J.target", "J.error",
                 "C.radius", "C.ideal", "M.ten", "P.at_axis", "B.value"):
        assert term in src
    controls = [row[1].split(".")[-1] for row in MUTATIONS if ".CentroidTransfer." in row[1]]
    assert set(controls) >= {"shift", "transport", "finish"}
