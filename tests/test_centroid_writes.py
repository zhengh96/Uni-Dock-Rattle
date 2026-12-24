"""Require exactly one addition per active index, preserving all earlier contributions."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS

SRC = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_field_is_derived_from_the_same_mask_and_reciprocal():
    assert "pub mod CentroidWrites" in (SRC / "Lib.antt").read_text().splitlines()
    text = " ".join((SRC / "CentroidWrites.antt").read_text().split())
    for term in ("I.Live 0 mask j", "I.index_complete", "I.index_sound", "I.indices_distinct",
                 "E.preserve", "F.store", "F.combine", "C.ideal count", "C.radius",
                 "N.Shares", "O.at_axis", "Z.frame", "Z.at_site"):
        assert term in text
    assert "pub active" in text and "pub untouched" in text


def test_perturb_selected_dormant_and_error_conclusions():
    cases = [r[2] for r in MUTATIONS if "DockRoundoff.CentroidWrites." in r[1]]
    for term in ("accumulate", "I.Live", "F.combine", "C.ideal", "C.radius"):
        assert any(term in x for x in cases)
