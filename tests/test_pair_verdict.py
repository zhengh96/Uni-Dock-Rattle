"""Synthetic diagnostics are only for the gate's own failure handling."""
import pytest


def test_staged_dock_must_match_accepted_bytes(tmp_path):
    from scripts.native_pair import verify_release
    import hashlib

    dock = tmp_path / "libexec" / "dock"
    dock.parent.mkdir()
    dock.write_bytes(b"accepted test fixture")
    sha = hashlib.sha256(dock.read_bytes()).hexdigest()
    verify_release(tmp_path, sha)
    dock.write_bytes(b"rebuilt or substituted")
    with pytest.raises(ValueError, match="verdict"):
        verify_release(tmp_path, sha)


def test_actual_implementation_is_mutated_in_isolation(tmp_path):
    from scripts.native_pair import MUTANTS, ROOT, prepare
    assert {"energy", "derivative", "argument_two"} <= MUTANTS.keys()
    for name, case in MUTANTS.items():
        before, after = case.before, case.after
        source = ROOT / case.crate / "src/lib.rt"
        original = source.read_text()
        package = prepare(tmp_path, name)
        changed = (package / "src/lib.rt").read_text()
        assert original.count(before) == 1
        assert changed == original.replace(before, after)
        assert changed != original
        for path in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt"):
            assert (package / path).read_bytes() == (ROOT / case.crate / path).read_bytes()
        assert source.read_text() == original


def test_only_a_named_failed_goal_counts_as_implementation_rejection():
    from bench.pair_verdict import refused
    diagnostic = ("error: `gaussian_pair` has goals that its tactic doesn't prove\n"
                  "  --> build/native-X/derivative/gaussian/src/lib.rt:12:5\n"
                  "   |\n12 | pub fn gaussian_pair()\n   | ^\n"
                  "    goal returns-clause-derivative, line 24 : expected expression\n\n")
    assert refused(1, diagnostic, "derivative")
    assert not refused(0, diagnostic, "derivative")
    for error in ("no compiler", "missing input file gaussian_pair", "syntax error",
                  diagnostic.replace("gaussian_pair", "another"),
                  diagnostic.replace("goal returns-clause-derivative", "goal returns-clause-energy"),
                  diagnostic.replace("goal returns-clause-derivative", "goal returns-clause-derivative_extra"),
                  diagnostic.replace("goal returns-clause-derivative", "known derivative"),
                  diagnostic.replace("returns-clause-derivative", "derivative"),
                  diagnostic.replace("gaussian/src/", "unrelated/src/"),
                  diagnostic.replace("goal returns-clause-derivative", "goal returns-clause-energy") +
                  "Target //build/native-X/derivative/gaussian:gaussian failed to build",
                  diagnostic.partition("    goal")[0] + "\nerror: unrelated\n    goal returns-clause-derivative, line 1 : x",
                  "gaussian/src/lib.rt:1\n" + diagnostic.replace("gaussian/src/", "other/src/")):
        assert not refused(1, error, "derivative")


@pytest.mark.parametrize("name,fn,clause", [
    ("cut_side", "cut_ramp", "rate"),
    ("cut_plane", "cut_ramp", "rate"),
    ("cut_height", "cut_ramp", "height"),
    ("jac_axis", "dihedral_jacobian", "length"),
    ("jac_sign", "dihedral_jacobian", "head"),
    ("jac_tail", "dihedral_jacobian", "tail"),
    ("jac_dot", "dihedral_jacobian", "alpha"),
    ("jac_first", "dihedral_jacobian", "first_y"),
    ("jac_last", "dihedral_jacobian", "last_z"),
    ("jac_balance", "dihedral_jacobian", "delta_x"),
    ("jac_b", "dihedral_jacobian", "middle_b_z"),
    ("jac_c", "dihedral_jacobian", "middle_c_y"),
    ("frame_endpoint", "dihedral_frame", "u_z"),
    ("frame_axis", "dihedral_frame", "v_y"),
    ("frame_back", "dihedral_frame", "w_x"),
    ("frame_hand", "dihedral_frame", "normal_a_x"),
    ("frame_cross", "dihedral_frame", "normal_b_z"),
    ("frame_square", "dihedral_frame", "axis2"),
    ("frame_equal", "dihedral_frame", "skip"),
    ("frame_omit", "dihedral_frame", "skip"),
    ("sample_right_length", "explicit_sample", "acceptor_gain"),
    ("sample_origin", "explicit_sample", "right_z"),
    ("sample_minimum", "explicit_sample", "cosine"),
    ("sample_vectors", "explicit_sample", "cosine"),
    ("sample_flat", "explicit_sample", "donor_x"),
    ("peak_zero", "recover_peak", "rate"),
    ("peak_sign", "recover_peak", "rate"),
    ("peak_room", "recover_peak", "rate"),
    ("peak_stale", "recover_peak", "rate"),
    ("strain_half", "strain_ramp", "guard_word"),
    ("strain_subtotal", "strain_ramp", "energy"),
    ("strain_overflow", "strain_ramp", "energy"),
    ("strain_period", "strain_ramp", "width"),
    ("strain_mirror", "strain_ramp", "height"),
    ("strain_share", "strain_ramp", "energy"),
    ("strain_tip", "strain_ramp", "rate"),
    ("strain_flip", "strain_ramp", "rate"),
    ("ring_sign", "ring_write", "tilt"),
    ("ring_center", "ring_write", "delta"),
    ("ring_prior", "ring_write", "value"),
    ("strain_factor", "strain_write", "factor"),
    ("strain_jac", "strain_write", "dy"),
    ("strain_reset", "strain_write", "z"),
    ("strain_double", "strain_finish", "term"),
    ("strain_prior", "strain_finish", "score"),
    ("center_count", "centroid_step", "inverse"),
    ("center_divide", "centroid_step", "mean_x"),
    ("center_repeat_z", "centroid_step", "mean_z"),
    ("center_wall", "centroid_step", "wall"),
    ("center_reset", "centroid_step", "score"),
    ("center_share", "centroid_step", "share_y"),
    ("intra_reverse_x", "internal_step", "pair_x"),
    ("intra_swap_y", "internal_step", "pair_y"),
    ("intra_zero_z", "internal_step", "pair_z"),
    ("intra_raw", "internal_step", "score"),
    ("intra_reset", "internal_step", "left_y"),
    ("intra_same_sign", "internal_step", "right_x"),
    ("intra_wrong_base", "internal_step", "right_z"),
    ("intra_no_alias", "internal_step", "right_y"),
    ("step_drop_radial", "cartesian_step", "x_base"),
    ("step_swap_radial", "cartesian_step", "y_base"),
    ("step_wrong_partial", "cartesian_step", "z_term"),
    ("step_repeat_axis", "cartesian_step", "z_base"),
    ("step_flip_x", "cartesian_step", "step_axis_x"),
    ("step_repeat_y", "cartesian_step", "step_axis_y"),
    ("step_zero_z", "cartesian_step", "step_axis_z"),
    ("tangent_length", "explicit_tangent", "donor_gain"),
    ("tangent_pair", "explicit_tangent", "donor_y"),
    ("tangent_axial", "explicit_tangent", "acceptor_z"),
    ("tangent_balance", "explicit_tangent", "hydrogen_x"),
    ("ray_origin", "direction_ray", "dx"),
    ("ray_squared", "direction_ray", "length"),
    ("ray_gain", "direction_ray", "inverse"),
    ("ray_permute", "direction_ray", "ux"),
    ("reassociate_dot3", "dot3", "ordered"),
    ("exchange_axis", "dot3", "ordered"),
    ("direction_sign", "explicit_direction", "weight"),
    ("direction_slope", "explicit_direction", "partial"),
    ("angle_span", "explicit_angle", "weight"),
    ("angle_partial", "explicit_angle", "partial"),
    ("lost_overlap", "add_repulsion", "component"),
    ("contact_switch", "add_hydrophobic", "value"),
    ("wrong_aromatic", "add_hydrophobic", "aromatic_term"),
    ("lost_aromatic", "add_hydrophobic", "energy"),
    ("contact_gradient", "add_hydrophobic", "radial"),
    ("swap_contact_base", "pair_contacts", "hydro_energy"),
    ("wrong_bond_guard", "pair_contacts", "bond_value"),
    ("wrong_partial_source", "pair_contacts", "radial"),
    ("lost_base", "pair_contacts", "hydro_radial"),
    ("wrong_surface_root", "contact_surface", "separation"),
    ("wrong_radii", "contact_surface", "radii"),
    ("separate_radii", "contact_surface", "gap"),
    ("reassociate_distance", "displacement2", "d2_value"),
    ("reverse_delta", "displacement2", "y_value"),
    ("internal_amplitude", "internal_gradient", "scaled_energy"),
    ("internal_derivative", "internal_gradient", "scaled_rate"),
    ("internal_uncapped", "internal_gradient", "capped_rate"),
    ("internal_projection", "internal_gradient", "projection"),
    ("internal_zero", "internal_gradient", "capped_angular"),
    ("attached_radial", "gradient_update", "base"),
    ("direction_input", "gradient_update", "term"),
    ("missing_radial", "gradient_update", "total"),
    ("idle_axis", "gradient_update", "total"),
    ("axis_before_cap", "search_gradient", "axis_factor"),
    ("axis_direction", "search_gradient", "axis_factor"),
    ("axis_gap", "search_gradient", "axis_factor"),
    ("axis_reversal", "search_gradient", "axis_z"),
    ("raw_to_pair", "search_pair", "pair_value"),
    ("before_electrostatic", "search_pair", "capped_energy"),
    ("wrong_cap_rate", "search_pair", "capped_radial"),
    ("weighted_direction", "search_pair", "capped_angular"),
    ("cap_reciprocal", "curl", "radial_value"),
    ("cap_negative", "curl", "energy_value"),
    ("product_raw", "charge_product", "raw"),
    ("product_guard", "charge_product", "scaled"),
    ("product_scale", "charge_product", "scaled"),
    ("product_order", "charge_product", "scaled"),
    ("projection_ratio", "radial_projection", "factor"),
    ("projection_permutation", "radial_projection", "x"),
    ("projection_sign", "radial_projection", "y"),
    ("projection_origin", "radial_projection", "z"),
    ("zero_charge_guard", "pair_interaction", "value"),
    ("charged_energy_input", "pair_interaction", "energy"),
    ("charged_partial_input", "pair_interaction", "radial"),
    ("idle_partial", "pair_interaction", "radial"),
    ("elec_knot", "add_electrostatic", "value"),
    ("elec_charge", "add_electrostatic", "amplitude"),
    ("elec_clamp", "add_electrostatic", "decay"),
    ("elec_sign", "add_electrostatic", "radial"),
    ("hbond_knot", "add_hbond", "value"),
    ("hbond_angular", "add_hbond", "angular"),
    ("hbond_direction", "add_hbond", "component"),
    ("hbond_gradient", "add_hbond", "radial"),
    ("wrong_overlap_slope", "add_repulsion", "radial"),
    ("swapped_inputs", "pair_base", "energy"),
    ("wrong_weight", "pair_base", "component"),
])
def test_negative_controls_reach_the_composed_function(tmp_path, name, fn, clause):
    from scripts.native_pair import ROOT, prepare, rejected
    folder = prepare(tmp_path, name)
    assert folder.name == "physics"
    text = (ROOT / "physics/src/lib.rt").read_text()
    mutant = (folder / "src/lib.rt").read_text()
    diff = [(a, b) for a, b in zip(text.splitlines(), mutant.splitlines(), strict=True) if a != b]
    assert len(diff) == 1 and "ensures" not in diff[0][0]
    assert diff[0][0] in text.split(f"pub fn {fn}(", 1)[1].split("\n}", 1)[0]
    for file in ("BUILD.bazel", "specs/Lib.antt", "proofs/Lib.antt"):
        assert (folder / file).read_bytes() == (ROOT / "physics" / file).read_bytes()
    target = "returns" if clause == "value" else f"returns-clause-{clause}"
    log = (f"error: `{fn}` has goals that its tactic doesn't prove\n"
           f"  --> build/native-Y/{name}/physics/src/lib.rt:98:5\n"
           f"    goal {target}, line 113 : expected expression\n\n")
    assert rejected(name, 1, log)
    assert not rejected(name, 1, log.replace(fn, "unrelated"))
    assert not rejected(name, 1, log.replace("physics", "gaussian"))
    assert not rejected(name, 1, log.replace(target, "returns-clause-other"))
    wrong = "returns-clause-value" if clause == "value" else "returns"
    assert not rejected(name, 1, log.replace(target, wrong))
    assert not rejected(name, 0, log)


def test_pair_probe_checks_each_energy_and_slope_bit():
    from bench.pair_verdict import check_result
    from bench.check_numeric import bits
    import math
    d, a, b = 1., -0.5, 0.25
    x, y = math.exp(-4.), math.exp(-1.)
    words = list(map(bits, [-4., -1., x, y, a*x, b*y, a*x+b*y, -8.*a*x+b*y]))
    check_result((d,a,b), words)
    for i in range(8):
        mutated = words.copy()
        mutated[i] ^= 1 << 40
        with pytest.raises(ValueError):
            check_result((d,a,b), mutated)
