"""One measured packet must discharge the geometric candidate premise."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "roundoff/src"


def test_capture_takes_the_composed_call_without_assuming_its_constituents():
    assert "pub mod RaySampleNative" in (ROOT / "Lib.antt").read_text().splitlines()
    text = " ".join((ROOT / "RaySampleNative.antt").read_text().split())
    sig, body = text.split("pub capture :", 1)[1].split("capture d h a i r", 1)
    assert "N.explicit_sample d.0 d.1 d.2 h.0 h.1 h.2 a.0 a.1 a.2 r" in sig
    assert "C.Captured d h a (C.direction r.2 r.3, i)" in sig
    for extra in ("N.direction_ray", "N.explicit_direction", "N.explicit_tangent",
                  "C.Short", "C.Normal", "IsFinite", "val minimum"):
        assert extra not in sig
    assert "r.0" in body and "r.1" in body


def test_equality_stays_out_of_the_short_branch():
    import math
    cutoff = 1.e-6
    assert cutoff == 4722366482869645 / 2**72
    for x in (0., math.nextafter(cutoff, 0.), cutoff, math.nextafter(cutoff, 1.)):
        # Cartesian axes with one nonzero component, left and right.
        assert (math.sqrt(x*x) < cutoff) == (x < cutoff)
    assert 1. / (cutoff * .76604444) > 1.e6


def test_scan_takes_one_sample_per_list_entry_in_order():
    assert "pub mod RayScanNative" in (ROOT / "Lib.antt").read_text().splitlines()
    text = " ".join((ROOT / "RayScanNative.antt").read_text().split())
    header = text.split("pub scan :", 1)[1].split("scan d x a ks", 1)[0]
    for term in ("Runs ks", "Observed d x a ks", "F.Calls F.seed", "C.ids", "F.Maximum", "C.Chosen"):
        assert term in header
    assert "C.Log" not in header and "F.Finite" not in header
    assert "R.capture" in text and "C.choice" in text


def test_native_candidate_stream_reaches_the_first_cartesian_hit():
    src = " ".join((ROOT / "RayForward.antt").read_text().split())
    header, body = src.split("pub forward_samples :", 1)[1].split("forward_samples e ", 1)
    for arg in ("U.Observed (J.donor e) (J.positions e) (J.acceptor e)",
                "(j ∷ js) ≡ hydrogens k.0", "X.Receipt e old", "F.Calls F.seed",
                "Selected e z hydrogens (old e.axis)"):
        assert arg in header
    for premise in ("C.Log", "C.ids", "F.Finite", "J.MainCall", "C.Captured", "S.Valid", "S.Near"):
        assert premise not in header
    assert "U.ordered" in body and "forward_step e " in body


def test_each_new_proof_has_direct_negative_controls():
    from scripts.proof_audit import MUTATIONS
    from collections import Counter
    counts = Counter(name for _, name, _, _ in MUTATIONS)
    for module, theorem, n in [
        ("RaySampleNative", "tangent", 1), ("RaySampleNative", "lower", 1),
        ("RaySampleNative", "capture", 1), ("RayScanNative", "ordered", 2),
        ("RayScanNative", "member_domain", 1),
        ("RayScanNative", "scan", 1), ("RayForward", "forward_samples", 1),
    ]:
        assert counts[f"DockRoundoff.{module}.{theorem}"] >= n


def test_winner_geometry_domain_is_a_conclusion_not_a_premise():
    text = " ".join((ROOT / "RayForward.antt").read_text().split())
    block = text.split("Selected e z hydrogens old =", 1)[1].split("pub forward_samples :", 1)[0]
    for term in ("S.Valid h ×", "S.Near (J.donor e) h ×", "S.Near (J.acceptor e) h ×",
                 "S.Ramp (J.donor e) h (J.acceptor e) →", "J.Primary", "J.Answer"):
        assert term in block
    assert "U.member_domain" in text
