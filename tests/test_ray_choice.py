"""Use the winning candidate's hydrogen coordinate, direction and index together."""
from pathlib import Path


def test_selection_comes_from_comparisons_and_complete_candidate_data():
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    src = " ".join((root / "RayChoice.antt").read_text().split())
    assert "pub choice :" in src
    assert "F.explicit ps answers" in src
    assert "F.Calls F.seed ps answers" in src
    assert "F.Maximum F.seed ps z" in src
    assert "Captured d (x p.1) a p" in src
    assert "S.Calls d (x p.1) a left right angle g" in src
    assert "p.0 ≡ direction angle g" in src
    assert "z ≡ F.offer p" in src
    assert "pub mod RayChoice" in (root / "Lib.antt").read_text()


def test_scatter_uses_the_old_field_and_preserves_every_other_site():
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    src = " ".join((root / "RayScatter.antt").read_text().split())
    for text in (
        "H.attachment", "Z.at_site", "Z.frame",
        "W.SideCheck axis field a side",
        "R.side side ≡ some (j, d)",
        "(eq a zero ≡ true → next ≡ field)",
        "(k : ℕ) → k ≢ j → next k ≡ field k",
        "N.gradient_update (field j) zero a (d axis) false",
        "W.scatter axis field side",
    ):
        assert text in src
    assert "pub mod RayScatter" in (root / "Lib.antt").read_text()


def test_fused_hit_supplies_the_first_call_on_both_paths():
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    source = " ".join((root / "CartesianStep.antt").read_text().split())
    for part in ("N.cartesian_step", "B.step_contract", "D.external_batch",
                 "pub joint", "T.Run", "W.SideCheck", "W.Calls", "U.Domain"):
        assert part in source
    assert "pub mod CartesianStep" in (root / "Lib.antt").read_text()
    ray = " ".join((root / "RayForward.antt").read_text().split())
    header, body = ray.split("pub forward_step :", 1)[1].split("forward_step e ", 1)
    assert "X.Receipt e old" in header
    assert "D.CallsFor" in header
    assert "Proved e z hydrogens (old e.axis)" in header
    assert "X.joint" in body and "forward e hydrogens atoms" in body
    for assumed in ("J.MainCall", "N.search_gradient", "N.gradient_update",
                    "D.CheckedFor", "W.Calls e.axis (old e.axis)", "T.Run s "):
        assert assumed not in header


def test_choice_mutations_require_their_own_module_and_declaration():
    from collections import Counter
    from scripts.proof_audit import MUTATIONS

    required = {
        "RayAttachment": {"one": 5},
        "RayChoice": {"active": 1, "no_shortcut": 1, "member": 1, "exact_order": 2},
        "RayScatter": {"scatter": 5},
        "RayForward": {"forward": 3, "resolve": 1, "forward_step": 1},
        "GradientNativeBinding": {"step_contract": 4},
        "CartesianStep": {"both": 2, "joint": 2},
    }
    targets = Counter(row[1] for row in MUTATIONS)
    for module, declarations in required.items():
        for name, minimum in declarations.items():
            assert targets[f"DockRoundoff.{module}.{name}"] >= minimum


def test_forward_contact_takes_angular_payload_and_index_from_the_same_selection():
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    src = " ".join((root / "RayAttachment.antt").read_text().split())
    for text in (
        "pub attached :", "C.choice", "A.Forwarded", "R.ligand z", "F.winner F.seed ps",
        "N.displacement2", "N.contact_surface", "W.SideCheck",
        "T.scatter", "H.hit L.hydrogen", "W.scatter axis field",
        "T.Frame", "V.Corrected", "L.ideal L.hydrogen", "L.budget L.hydrogen",
    ):
        assert text in src
    assert "pub mod RayAttachment" in (root / "Lib.antt").read_text()


def test_typed_traversal_discharges_the_score_and_forwarding_premises():
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    src = " ".join((root / "RayForward.antt").read_text().split())
    for call in ("A.gate_batch", "H.same_hit", "T.strict_decision", "J.attached", "F.retained"):
        assert call in src
    sig = src.split("pub forward :", 1)[1].split("forward e ", 1)[0]
    for item in ("T.Run", "A.Receipts", "D.CheckedFor", "W.Calls", "R.Receipts",
                 "F.Calls", "C.Log", "F.Maximum", "Proved e z"):
        assert item in sig
    for item in ("J.Ready", "J.Applies", "A.Forwarded", "R.ligand", "J.Answer"):
        assert item not in sig
    assert "pub mod RayForward" in (root / "Lib.antt").read_text()


def test_a_losing_hydrogen_cannot_be_erased_by_asserting_zero():
    # If the first weight could be forged as zero the other index would win
    # with exactly the same final energy. Require a ray receipt on both arms.
    w = 0.6 / 0.76604444
    def first(values):
        return max(range(len(values)), key=values.__getitem__)
    assert first([w, w]) == 0
    assert first([0.0, w]) == 1
    assert 1.0**2 + 0.5**2 > 1.0e-6**2
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    src = " ".join((root / "RayChoice.antt").read_text().split())
    trace = src.split("Captured d h a p =", 1)[1].split("abbrev pub Log", 1)[0]
    arms = trace.index("Short l r")
    assert trace.index("N.direction_ray d.0 d.1 d.2 h.0 h.1 h.2 l") < arms
    assert trace.index("N.direction_ray a.0 a.1 a.2 h.0 h.1 h.2 r") < arms
    assert "Short l r × (p.0 ≡ F.constant zero)" in trace
    assert "eq angle.2 zero ≡ true → p.0 ≡ F.constant angle.1" in src
    assert "lt l.1 minimum ≡ true" in src and "lt r.1 minimum ≡ true" in src
    assert "pub no_shortcut" in src


def test_scan_is_bound_to_the_input_order_including_repeats():
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    trace = " ".join((root / "RayChoice.antt").read_text().split())
    proof = " ".join((root / "RayForward.antt").read_text().split())
    assert "ids (p ∷ ps) = p.1 ∷ ids ps" in trace
    assert "pub exact_order" in trace
    assert "C.ids ps ≡ hydrogens k.0" in proof
    assert "C.Member p.1 (hydrogens e.key.0)" in proof
    assert "C.member" in proof


def test_same_winning_packet_updates_the_donor_and_hydrogen():
    root = Path(__file__).resolve().parents[1] / "roundoff/src"
    proof = " ".join((root / "RayForward.antt").read_text().split())
    src = " ".join((root / "RayAttachment.antt").read_text().split())
    assert "J.Primary e p.1 old" in proof
    assert "updates.0" in proof
    assert "J.Answer e p.1" in proof
    for text in (
        "H.hit L.donor axis", "H.hit L.hydrogen axis",
        "V.Corrected (terms e) true old", "(h.updated axis).2",
        "L.ideal L.donor axis (S.reference d hpos a)", "L.budget L.donor",
        "W.Check true old", "ap (λ o. o.1 axis) exact",
    ):
        assert text in src
