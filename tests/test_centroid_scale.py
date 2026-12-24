"""The centroid is an ordered reduction followed by one rounded inverse."""
from fractions import Fraction
import math
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_rounded_mean_can_change_the_closed_wall_branch():
    n = 3
    stored_sum = 5.0
    face = float.fromhex("0x1.aaaaaaaaaaaaap+0")
    exact = Fraction(5, 3)
    assert (1.0 / n) * stored_sum == face
    assert stored_sum / n == math.nextafter(face, math.inf)
    assert exact - Fraction(face) == Fraction(1, 3 * 2**51)
    assert 10 * max(exact - Fraction(face), 0) > 0
    # The two energies are close but the mathematical pullbacks differ by 10/3.
    selected = 10 * (((1.0 / n) * stored_sum) > face)
    assert selected == 0 and 10 * (exact > face) == 10


def test_inverse_and_product_use_the_observed_words():
    assert "pub mod CentroidScale" in (SRC / "Lib.antt").read_text().splitlines()
    text = " ".join((SRC / "CentroidScale.antt").read_text().split())
    for phrase in ("same i (quotient unit count)", "same y (product i x)",
                   "abs (val i - ideal count)", "abs (val y - ideal count * val x)",
                   "bit 51 * abs (val x) + bit 1075", "div_val", "mul_good",
                   "same_finite", "pub face_crossing"):
        assert phrase in text


def test_controls_change_the_count_product_target_and_error():
    sites = [m[2] for m in MUTATIONS if m[1].startswith("DockRoundoff.CentroidScale.")]
    for change in ("ideal count", "product i x", "bit 1075", "bit 52"):
        assert any(change in text for text in sites)
