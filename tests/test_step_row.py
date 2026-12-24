"""Require one native return per accepted candidate in the entire row."""
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_each_hit_threads_the_score_local_point_and_attachment_field():
    assert "pub mod CartesianStepRow" in (ROOT / "Lib.antt").read_text()
    src = " ".join((ROOT / "CartesianStepRow.antt").read_text().split())
    trace = src.split("abbrev pub Trace ", 1)[1].split("pub reconstruct ", 1)[0]
    for token in ("T.Coordinates", "T.Displaced", "¬ T.Hit", "z ≡ s",
                  "X.Context", "X.Receipt", "X.Domain", "W.SideCheck",
                  "W.scatter", "h.updated", "inl", "inr"):
        assert token in trace
    for assumed in ("W.Calls", "T.Run", "N.search_gradient", "N.gradient_update", "D.CheckedFor"):
        assert assumed not in trace
    body = src.split("pub reconstruct ", 1)[1]
    assert "X.both" in body
    assert "T.Run" in body and "W.Calls" in body


def test_public_row_derives_the_whole_effect_on_all_three_axes():
    text = " ".join((ROOT / "CartesianStepRow.antt").read_text().split())
    declaration = text.split("pub row :", 1)[1]
    for token in ("I.row", "D.CallsFor", "D.external_batch", "T.traversal",
                  "T.visited", "T.expected", "E.uncertainty", "G.Coordinate",
                  "W.walk_correct", "W.local_fold", "W.writes", "Z.execute"):
        assert token in declaration


def test_the_public_row_uses_distinct_safe_candidates_and_the_same_ordered_score():
    text = " ".join((ROOT / "CartesianStepRow.antt").read_text().split())
    header, body = text.split("pub row :", 1)[1].split("row c extra ", 1)
    assert "(js : List" not in header
    for term in ("B.Scanned c", "B.Checked c i", "I.Distinct", "U.Safe", "K.ids",
                 "I.selected (R.narrow", "B.reference c", "full s (K.energies hits)"):
        assert term in header
    assert "U.contact_row" in body
    assert "energy.4" in body and "same.2" in body


def test_angle_decisions_and_returned_attachments_share_the_row_trace():
    text = " ".join((ROOT / "CartesianStepRow.antt").read_text().split())
    header, body = text.split("pub row :", 1)[1].split("row c extra ", 1)
    assert "A.Receipts m enabled replies extra ks log" in header
    assert "A.Decisions m a enabled replies extra ks log" in header
    assert "Roles m a replies routes ks log" in header
    assert "Selected m a enabled replies extra routes ks log" in header
    assert "A.gate_batch" in body and "select_all" in body
    assert "L.joined" in text and "L.Selected" in text
    assert "L.side h.side" in text
