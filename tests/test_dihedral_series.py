"""Independent ordered IDs paired with the same rows as the strain folds."""
from pathlib import Path
from scripts.proof_audit import MUTATIONS


def test_series_does_not_silently_shorten_the_reference():
    src = Path("roundoff/src")
    assert "pub mod DihedralSeries" in (src / "Lib.antt").read_text().splitlines()
    text = (src / "DihedralSeries.antt").read_text()
    for term in ("T.geometry x k", "T.transfer ", "T.measured ", "pub correspond :",
                 "D.Calls x ds", "Reference x keys (D.rows ds)",
                 "pub dropped_impossible :", "pub extra_impossible :"):
        assert term in text
    assert sum(".DihedralSeries." in v[1] for v in MUTATIONS) >= 5
