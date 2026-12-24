"""Bind the outer-loop statement to the source frames and checked project."""
from pathlib import Path
import pytest

from scripts.proof_audit import MUTATIONS

ROOT = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_same_raw_frames_supply_wall_updates_and_contacts():
    assert "pub mod CartesianOuter" in (ROOT / "Lib.antt").read_text().splitlines()
    src = (ROOT / "CartesianOuter.antt").read_text()
    title = src.split("pub external :", 1)[1].split("\nexternal ", 1)[0]
    for term in ("B.Journals", "B.Scanned", "B.Reached", "B.Runs", "B.actual_frames",
                 "Calls c zero fs out", "J.Ready (blocks fs out extra)",
                 "J.Layout", "K.ids", "K.searches", "K.energies", "K.outputs",
                 "R.Exactly", "S.Linked", "F.Gradients", "J.Projection", "E.Fits", "E.State"):
        assert term in title
    for component in ("sites : List U.Input", "L.mask sites", "L.Aligned c.model 0 sites",
                      "L.Cover c.model sites (L.indices fs)"):
        assert component in title
    for independent in ("ls : List Bool", "R.Valid", "R.Logs", "R.Grid", "O.Triple", "F.Calls", "List W.Block"):
        assert independent not in title


@pytest.mark.parametrize("name", ["align_calls", "align_blocks", "align_words", "align_end",
                                  "align_events", "align_items", "align_terms", "external"])
def test_directed_changes_cover_the_composition(name):
    src = (ROOT / "CartesianOuter.antt").read_text()
    controls = [(a, b) for project, target, a, b in MUTATIONS
                if project == "roundoff" and target == name and a in src]
    assert len(controls) == 1
    a, b = controls[0]
    assert src.count(a) == 1 and a != b


@pytest.mark.parametrize("name", [
    "present", "included", "frame_ids", "DockRoundoff.CartesianLigandRows.covered",
])
def test_ligand_rows_cannot_be_disabled_or_relabelled(name):
    source = (ROOT / "CartesianLigandRows.antt").read_text()
    controls = [(a, b) for project, target, a, b in MUTATIONS
                if project == "roundoff" and target == name and a in source]
    assert len(controls) == 1
    a, b = controls[0]
    assert source.count(a) == 1 and a != b
