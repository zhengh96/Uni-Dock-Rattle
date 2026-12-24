"""Exercise the extracted implementation contract and both fold witnesses."""
from fractions import Fraction
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


def test_energy_fold_is_part_of_checked_module():
    source = ROOT / "roundoff/src"
    entry = (source / "Lib.antt").read_text().splitlines()
    for name in ("CartesianEnergy", "CartesianExamples", "CartesianPairs", "CartesianTraversal",
                 "CartesianIndices", "CartesianRows",
                 "CartesianGridAxis", "CartesianGridSafe", "CartesianGridRows",
                 "CartesianGridClip", "CartesianGridLayout", "CartesianGridBuild",
                 "CartesianGridHits", "CartesianGridLoops", "CartesianGridPush",
                 "CartesianGridOrder", "CartesianGridBatch",
                 "CartesianGridRoute", "CartesianGridFallback", "CartesianGridObserved",
                 "CartesianGridMask", "CartesianGridRouteExamples", "CartesianGridRead",
                 "CartesianGridCast", "CartesianGridCastExamples", "CartesianGridConcrete",
                 "CartesianGridSource", "CartesianPocketMask", "CartesianRoster",
                 "CartesianRosterBatch", "CartesianContactFlags",
                 "CartesianWrites",
                 "CartesianWriteback", "CartesianWriteRows", "CartesianWriteExamples",
                 "CartesianJournal", "CartesianJoint", "CartesianInternalJournal",
                 "CartesianReceipts",
                 "CartesianStitch", "CartesianStitchRows", "CartesianStitchHost",
                 "CartesianStitchObjective", "CartesianStitchExamples",
                 "CartesianWallMath", "CartesianWallArithmetic", "CartesianWallAxis",
                 "CartesianWallBox", "CartesianWallOperand", "CartesianWallRows",
                 "CartesianWallJoint", "CartesianWallJointExamples", "CartesianWallExamples"):
        assert f"pub mod {name}" in entry
    fold = (source / "CartesianEnergy.antt").read_text()
    assert "Add s term next = N.accumulate s term next" in fold
    assert "abbrev pub Calls " in fold


def test_internal_journal_preserves_orientation_before_projection():
    from scripts.proof_audit import MUTATIONS

    # With x=1 and x=3 a swap keeps the squared distance but reverses dx.
    text = (ROOT / "roundoff/src/CartesianInternalJournal.antt").read_text()
    claim = text.split("pub ligand_sites :", 1)[1].split("ligand_sites t i j =", 1)[0]
    for side, site in (("l", "p"), ("r", "q")):
        for axis in "xyz":
            assert f"(entry.{side}{axis} ≡ {site}.{axis})" in claim
    for axis in "xyz":
        assert any(name == "ligand_sites" and f"l{axis} = q.{axis}" in after
                   and f"r{axis} = p.{axis}" in after for _, name, _, after in MUTATIONS)


def test_wall_call_mutations_cover_tuple_order_and_the_incoming_row_sum():
    from scripts.proof_audit import MUTATIONS

    expected = {
        ("verified", "word = out.1"),
        ("axes", "C.pick axis out.1 out.3 out.2"),
        ("connect", "N.accumulate s (out i).1 logs.0.0"),
        ("connect", "Calls logs.0.0 m g xs ys logs.1 lo hi out"),
        ("inner_call", "N.accumulate s out.3 log.0"),
    }
    for goal, wrong in expected:
        assert any(module == "roundoff" and target == goal and wrong in after
                   for module, target, _, after in MUTATIONS)


def test_three_half_ulp_wall_distances_exclude_an_overly_tight_bound():
    x = 16384.0
    hi = -16384.0 + 2.0**-39
    exact = 30 * (Fraction(x) - Fraction(hi))
    rounded = 10 * sum([x - hi] * 3)
    assert rounded == 983040.0
    error = Fraction(rounded) - exact
    assert Fraction(1, 2**35) < error == Fraction(30, 2**39) < Fraction(1, 2**31)


def test_one_receipt_and_one_journal_supply_both_wall_projections():
    source = ROOT / "roundoff/src"
    assert "pub mod CartesianWallJoint" in (source / "Lib.antt").read_text().splitlines()
    module = (source / "CartesianWallJoint.antt").read_text()
    statement = module.split("pub joint_rows :", 1)[1].split("\njoint_rows ", 1)[0]
    assert statement.count("R.Logs") == statement.count("F.Returns") == 1
    assert "X.Walls" not in statement and "J.Wall" not in statement
    for proof in ("F.connect", "X.linked_rows", "S.result", "J.joint"):
        assert proof in module
    assert "pub mod CartesianWallJointExamples" in (source / "Lib.antt").read_text().splitlines()
    examples = (source / "CartesianWallJointExamples.antt").read_text()
    for witness in ("rounded_corner", "empty_neighbours", "detached_gradient"):
        assert f"pub {witness} :" in examples


@pytest.mark.parametrize(("goal", "wrong"), [
    ("box_wall", "rat (bit 35)"),
    ("ties", "(zero, neg B.slope, zero, zero)"),
    ("joint_rows", "logs (λ i axis. zero) extra"),
])
def test_wall_numerical_and_composition_mutations(goal, wrong):
    from scripts.proof_audit import MUTATIONS

    assert any(module == "roundoff" and target == goal and wrong in after
               for module, target, _, after in MUTATIONS)


def test_roster_batch_preserves_the_original_journals_and_has_direct_controls():
    from scripts.proof_audit import MUTATIONS

    module = (ROOT / "roundoff/src/CartesianRosterBatch.antt").read_text()
    for target, expected in (("prepared_row", 2), ("import_rows", 3), ("exact_batch", 1)):
        assert f"pub {target} :" in module
        sites = [(before, after) for project, name, before, after in MUTATIONS
                 if project == "roundoff" and name == target and before in module]
        assert len(sites) == expected
        assert all(module.count(before) == 1 and before != after for before, after in sites)
    assert "T.Run" in module and "R.Valid" in module and "R.Exactly" in module
    assert "subst T.Journal" in module


def test_cartesian_contact_flags_use_the_total_kernel_and_both_pair_paths():
    from scripts.dev_dialect import functions

    physics = ROOT / "physics/src"
    body = functions((physics / "lib.rt").read_text())
    assert body.count("pub fn contact_flags(") == 1
    assert (physics / "topology.rs").read_text().count("crate::contact_flags(") == 1
    assert (physics / "objective.rs").read_text().count(
        "let (hydro, aromatic, bond) = a.contact_flags(b);"
    ) == 2


def test_contact_flag_controls_cover_each_output_and_both_roles():
    from scripts.proof_audit import MUTATIONS

    module = (ROOT / "roundoff/src/CartesianContactFlags.antt").read_text()
    targets = [name for project, name, before, _ in MUTATIONS
               if project == "roundoff" and before in module]
    assert targets.count("classification") == 3
    for theorem in ("exchange", "dual_once", "receptor_pair", "ligand_pair"):
        assert targets.count(theorem) == 1


def test_pocket_mask_binds_native_axes_and_original_positions():
    from scripts.proof_audit import MUTATIONS

    score = (ROOT / "physics/src/score.rs").read_text()
    assert "(0..3).all(|j| crate::pocket_axis(self.low[j], self.high[j], x[j]))" in score
    module = (ROOT / "roundoff/src/CartesianPocketMask.antt").read_text()
    assert module.count("N.pocket_axis p.low.") == 3
    assert "M.heavy (returned 0 kinds rs) ≡ I.indices 0 (M.mask (atoms m p 0 kinds))" in module
    for target in ("pocket_closed", "point_bound", "bound", "roster_bound"):
        variants = [(before, after) for project, name, before, after in MUTATIONS
                    if project == "roundoff" and name == target and before in module]
        assert variants
        assert all(module.count(before) == 1 and before != after for before, after in variants)


def test_angle_dispatch_uses_the_same_represented_distance_in_search_and_rescoring():
    physics = ROOT / "physics/src"
    search = (physics / "objective.rs").read_text()
    score = (physics / "score.rs").read_text()
    assert search.count("if crate::angle_gate(self.angular, bond, r, radii) {") == 1
    assert score.count("if crate::angle_gate(angular, pair.hbond, r, pair.radii) {") == 1
    assert search.count("angle(a, x[i], x, b, q, &rec.xyz)") == 1
    assert score.count("angle(a, x[i], x, b, rec.xyz[j], &rec.xyz).weight") == 1
