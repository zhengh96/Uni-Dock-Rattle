"""The intraligand return must support a single ordered global field."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def source():
    assert "pub mod InternalWrites" in (SRC / "Lib.antt").read_text().splitlines()
    return " ".join((SRC / "InternalWrites.antt").read_text().split())


def test_subtraction_uses_its_own_rounded_operation_and_loss():
    proof = source()
    for phrase in ("sub_good", "same_finite", "fl_error", "E.lift", "p.0 - term.0",
                   "p.1 + term.1 + rat (E.loss", "E.Room"):
        assert phrase in proof


def test_two_stores_share_the_native_projected_word_and_history():
    proof = source()
    for phrase in ("Z.internal g i j x", "F.Matches", "F.store", "E.preserve",
                   "same right (diff (choose (eqb j i) left (g j)) x)",
                   "Z.store (Z.store g i left) j right", "F.put", "next j"):
        assert phrase in proof
    signature = proof.split("pub transfer :", 1)[1].split("transfer g ", 1)[0]
    assert "i ≢ j" not in signature
    assert "≡ Z.internal" in signature


def test_signed_store_control_sites():
    controls = [r for r in MUTATIONS if r[1].startswith("DockRoundoff.InternalWrites.")]
    assert len(controls) >= 5
    for word in ("E.loss", "F.put", "choose", "term.0", "term.1"):
        assert any(word in item[2] for item in controls)
