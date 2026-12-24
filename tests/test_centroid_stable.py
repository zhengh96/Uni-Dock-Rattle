"""A certified face interval suffices for zero supporting-plane slack."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_inclusive_margin_is_a_support_claim():
    # x+d=lo with a on the face. Zero is the execution's equality slope,
    # but the left derivative is also an exact supporting slope there.
    x, d, lo, hi, a = -1, 1, 0, 2, 0
    assert x + d <= lo and abs(x-a) <= d
    for v in range(-3, 5):
        assert -10 * (v - a) <= 10 * max(0, lo-v, v-hi)
    # A one-sided check at the center alone admits an unsound transfer.
    assert x <= lo and -10 * (0 - 1) > 10 * max(0, lo, -hi)


def test_stable_transfer_follows_from_the_same_centroid_trace():
    assert "pub mod CentroidStable" in (SRC / "Lib.antt").read_text().splitlines()
    source = " ".join((SRC / "CentroidStable.antt").read_text().split())
    assert "V.Approx lo hi a g 𝟘" in source
    for lemma in ("M.below", "M.above", "M.inside"):
        assert lemma in source
    before, after = " ".join((SRC / "CentroidContacts.antt").read_text().split()).split("→ R.Exactly", 1)
    assert "Stable" not in before.split("pub with_inner :")[1]
    assert ".Stable" in after and ".stable" in after
    assert sum(".CentroidStable." in row[1] for row in MUTATIONS) >= 4
