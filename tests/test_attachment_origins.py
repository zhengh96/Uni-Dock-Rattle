"""Require finite neighbour provenance for the attachments in the external sweep."""
from pathlib import Path

from scripts.proof_audit import MUTATIONS


ROOT = Path(__file__).resolve().parents[1] / "roundoff/src"


def source():
    assert "pub mod AttachmentOrigins" in (ROOT / "Lib.antt").read_text().splitlines()
    return " ".join((ROOT / "AttachmentOrigins.antt").read_text().split())


def test_both_donor_paths_preserve_source_indices():
    s = source()
    for required in ("F.winner", "F.next", "I.Has", "ltb", "L.start", "L.output",
                     "L.compare true", "A.idle", "A.evaluated", "L.packet"):
        assert required in s
    assert "pub invalid_singleton" in s
    assert "pub nonempty" in s


def test_safe_sides_come_from_the_hit_journal_and_actual_ligand_length():
    s = source()
    declaration = s.split("pub bounded :", 1)[1].split("bounded c sites ", 1)[0]
    for token in ("B.Journals", "Q.Rows", "Ligs.mask sites", "W.cleared", "U.count sites",
                  "Checked", "Sources", "O.items", "B.actual_frames", "Targets"):
        assert token in declaration
    assert "K.make" in s and "L.side" in s
    assert "X.Roles" in s and "A.Receipts" in s
    assert "(n : ℕ)" not in declaration
    assert "(hits :" not in declaration


def test_direct_controls_cover_winners_and_the_source_limit():
    names = {m[1].split(".")[-1] for m in MUTATIONS
             if m[1].startswith("DockRoundoff.AttachmentOrigins.")}
    assert {"explicit", "contact", "batch", "bounded"} <= names


def test_the_ligand_graph_is_built_from_both_endpoints_of_the_checked_bonds():
    s = source()
    header, body = s.split("pub from_bonds :", 1)[1].split("from_bonds c sites ", 1)
    assert "Bonds (U.count sites) edges" in header
    assert "Checked" not in header and "(nb : Graph)" not in header
    assert "Targets (U.count sites) (graph edges)" in header
    assert "bounded" in body and "valid_graph" in body
    assert "pub two_sites" in s and "pub wrong_owner" in s
    assert any(m[1] == "DockRoundoff.AttachmentOrigins.valid_graph" for m in MUTATIONS)
