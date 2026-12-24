"""A correctly scaled sum can still be on the wrong side of a face."""
from fractions import Fraction
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_cancellation_at_a_closed_face():
    tiny = 2.**-54
    s = (1. + tiny) - 1.
    assert s == 0. and (1. - 1.) + tiny > 0.
    exact = (Fraction(1) + Fraction(tiny) - 1) / 3
    assert exact > 0 and Fraction(s) / 3 == 0
    assert 10 * exact == Fraction(5, 3 * 2**53)


def test_mask_drives_the_count_and_ordered_reduction():
    assert "pub mod CentroidSum" in (SRC / "Lib.antt").read_text().splitlines()
    text = " ".join((SRC / "CentroidSum.antt").read_text().split())
    for phrase in ("I.indices 0", "I.indices_distinct", "val count ≡ nat (T.length ids)",
                   "F.point m i", "E.preserve", "E.start", "full zero", "C.size",
                   "N.joint", "pub cancellation"):
        assert phrase in text


def test_sum_controls():
    rows = [m[2] for m in MUTATIONS if "DockRoundoff.CentroidSum." in m[1]]
    for part in ("F.point", "E.loss", "nat (T.length", "C.ideal", "I.indices"):
        assert any(part in row for row in rows)
