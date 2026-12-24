"""Cold native Rattle check with wrong implementations in isolated Bazel packages."""
import argparse
from dataclasses import dataclass
import hashlib
from pathlib import Path
import shutil
import subprocess
import tempfile

from bench import angle_response, cartesian_enumeration, check_contact, check_explicit_gradient
from bench import check_narrow, check_numeric, check_twist_projection, direction_witness, strain_panel
from bench.pair_verdict import refused, validate
from bench.run import digest, save
from scripts.native_actions import capture
from scripts.native_identity import identity, verify_bootstrap
from scripts.stage import stage_verified

ROOT = Path(__file__).resolve().parents[1]
TOOLCHAIN = ROOT.parent / "toolchain"


@dataclass(frozen=True)
class Mutation:
    crate: str
    function: str
    clause: str
    before: str
    after: str


PAIR_MUTANTS = {
    "argument_two": Mutation("gaussian", "gaussian_pair", "argument_two",
                             "let q = -0.25*far*far;", "let q = -0.5*far*far;"),
    "energy": Mutation("gaussian", "gaussian_pair", "energy", "g1+g2,", "g1-g2,"),
    "derivative": Mutation("gaussian", "gaussian_pair", "derivative", "- 0.5*far*g2", "+ 0.5*far*g2"),
    "contact_switch": Mutation("physics", "add_hydrophobic", "value",
                               "descending(d, 0.5, 1.5)", "descending(d, 0.5, 2.0)"),
    "wrong_aromatic": Mutation("physics", "add_hydrophobic", "aromatic_term",
                               "if aromatic { a * v }", "if aromatic { h * v }"),
    "lost_aromatic": Mutation("physics", "add_hydrophobic", "energy",
                              "e + factor * v", "e + h * v"),
    "contact_gradient": Mutation("physics", "add_hydrophobic", "radial",
                                 "s + factor * g", "s + factor * v"),
    "wrong_surface_root": Mutation("physics", "contact_surface", "separation",
                                   "let r = radius(s);", "let r = radius(p);"),
    "wrong_radii": Mutation("physics", "contact_surface", "radii",
                             "let sum = accumulate(p, q);", "let sum = accumulate(p, p);"),
    "separate_radii": Mutation("physics", "contact_surface", "gap",
                                "surface_gap(r, sum)", "surface_gap(surface_gap(r, p), q)"),
    "reassociate_distance": Mutation("physics", "displacement2", "d2_value",
                                      "x*x + y*y + z*z", "x*x + (y*y + z*z)"),
    "reverse_delta": Mutation("physics", "displacement2", "y_value",
                               "let y = b - v;", "let y = v - b;"),
    "internal_amplitude": Mutation("physics", "internal_gradient", "scaled_energy",
                            "let energy = intra * contacts.2.4;",
                            "let energy = contacts.2.4;"),
    "internal_derivative": Mutation("physics", "internal_gradient", "scaled_rate",
                            "let rate = intra * contacts.2.5;",
                            "let rate = intra * contacts.2.4;"),
    "internal_uncapped": Mutation("physics", "internal_gradient", "capped_rate",
                            "let capped = curl(energy, rate, 0.0);",
                            "let capped = curl(energy, contacts.2.5, 0.0);"),
    "internal_projection": Mutation("physics", "internal_gradient", "projection",
                            "radial_projection(r, capped.1, dx, dy, dz)",
                            "radial_projection(r, rate, dx, dy, dz)"),
    "internal_zero": Mutation("physics", "internal_gradient", "capped_angular",
                            "let capped = curl(energy, rate, 0.0);",
                            "let capped = curl(energy, rate, -0.0);"),
    "attached_radial": Mutation("physics", "gradient_update", "base",
                            "let base = if has_radial { old + radial } else { old };",
                            "let base = if has_radial { old + radial } else { radial };"),
    "direction_input": Mutation("physics", "gradient_update", "term",
                            "let term = angular * derivative;",
                            "let term = angular * radial;"),
    "missing_radial": Mutation("physics", "gradient_update", "total",
                            "(base, term, base + term)",
                            "(base, term, old + term)"),
    "idle_axis": Mutation("physics", "gradient_update", "total",
                            "(base, 0.0, base)",
                            "(base, 0.0, old)"),
    "axis_before_cap": Mutation("physics", "search_gradient", "axis_factor",
                                 "radial_projection(r, search.2.1, dx, dy, dz)",
                                 "radial_projection(r, search.1.1.7, dx, dy, dz)"),
    "axis_direction": Mutation("physics", "search_gradient", "axis_factor",
                                "radial_projection(r, search.2.1, dx, dy, dz)",
                                "radial_projection(r, search.2.2, dx, dy, dz)"),
    "axis_gap": Mutation("physics", "search_gradient", "axis_factor",
                          "radial_projection(r, search.2.1, dx, dy, dz)",
                          "radial_projection(d, search.2.1, dx, dy, dz)"),
    "axis_reversal": Mutation("physics", "search_gradient", "axis_z",
                               "radial_projection(r, search.2.1, dx, dy, dz)",
                               "radial_projection(r, search.2.1, dx, dy, -dz)"),
    "raw_to_pair": Mutation("physics", "search_pair", "pair_value",
                             "bond, r, f, p.1);", "bond, r, f, p.0);"),
    "before_electrostatic": Mutation("physics", "search_pair", "capped_energy",
                                      "curl(z.1.6, z.1.7, z.0.2.2)", "curl(z.0.2.4, z.1.7, z.0.2.2)"),
    "wrong_cap_rate": Mutation("physics", "search_pair", "capped_radial",
                                "curl(z.1.6, z.1.7, z.0.2.2)", "curl(z.1.6, z.0.2.5, z.0.2.2)"),
    "weighted_direction": Mutation("physics", "search_pair", "capped_angular",
                                    "curl(z.1.6, z.1.7, z.0.2.2)", "curl(z.1.6, z.1.7, z.0.2.3)"),
    "cap_reciprocal": Mutation("physics", "curl", "radial_value",
                                "let derivative = t * t;", "let derivative = t;"),
    "cap_negative": Mutation("physics", "curl", "energy_value",
                              "if energy > 0.0 {", "if energy < 0.0 {"),
    "product_raw": Mutation("physics", "charge_product", "raw",
                             "let p = x * y;",
                             "let p = x * x;"),
    "product_guard": Mutation("physics", "charge_product", "scaled",
                               "(p, p * if charged { scale } else { 1.0 })",
                               "(p, p * if charged { 1.0 } else { scale })"),
    "product_scale": Mutation("physics", "charge_product", "scaled",
                               "(p, p * if charged { scale } else { 1.0 })",
                               "(p, p * if charged { y } else { 1.0 })"),
    "product_order": Mutation("physics", "charge_product", "scaled",
                               "(p, p * if charged { scale } else { 1.0 })",
                               "(p, x * (y * if charged { scale } else { 1.0 }))"),
    "projection_ratio": Mutation("physics", "radial_projection", "factor",
                                 "let k = g / r;", "let k = r / g;"),
    "projection_permutation": Mutation("physics", "radial_projection", "x",
                                       "k, k * x, k * y, k * z", "k, k * y, k * x, k * z"),
    "projection_sign": Mutation("physics", "radial_projection", "y",
                                "k, k * x, k * y, k * z", "k, k * x, -k * y, k * z"),
    "projection_origin": Mutation("physics", "radial_projection", "z",
                                  "(0.0, 0.0, 0.0, 0.0)", "(0.0, 0.0, 0.0, z)"),
    "zero_charge_guard": Mutation("physics", "pair_interaction", "value",
                                  "if f != 0.0 && q != 0.0 {", "if f != 0.0 || q != 0.0 {"),
    "charged_energy_input": Mutation("physics", "pair_interaction", "energy",
                                     "r, f, q, contacts.2.4, contacts.2.5)", "r, f, q, contacts.1.4, contacts.2.5)"),
    "charged_partial_input": Mutation("physics", "pair_interaction", "radial",
                                      "r, f, q, contacts.2.4, contacts.2.5)", "r, f, q, contacts.2.4, contacts.1.5)"),
    "idle_partial": Mutation("physics", "pair_interaction", "radial",
                              "0.0, contacts.2.4, contacts.2.5)", "0.0, contacts.2.4, contacts.2.4)"),
    "elec_knot": Mutation("physics", "add_electrostatic", "value",
                          "descending(r, 6.0, 8.0)", "descending(r, 5.0, 8.0)"),
    "elec_charge": Mutation("physics", "add_electrostatic", "amplitude",
                            "(83.0 * w * q)", "(83.0 * w)"),
    "elec_clamp": Mutation("physics", "add_electrostatic", "decay",
                           "let z = if r < 1.0", "let z = if r <= 1.0"),
    "elec_sign": Mutation("physics", "add_electrostatic", "radial",
                          "s + a * (g - z)", "s + a * (g + z)"),
    "hbond_knot": Mutation("physics", "add_hbond", "value",
                           "descending(d, -0.7, 0.0)", "descending(d, -0.5, 0.0)"),
    "hbond_angular": Mutation("physics", "add_hbond", "angular",
                              "let angular = w * v;", "let angular = w * g;"),
    "hbond_direction": Mutation("physics", "add_hbond", "component",
                                "let term = angular * direction;", "let term = angular;"),
    "hbond_gradient": Mutation("physics", "add_hbond", "radial",
                               "s + w * g * direction", "s + w * g"),
    "swap_contact_base": Mutation("physics", "pair_contacts", "hydro_energy",
                                  "aromatic, base.1.1, base.1.2)", "aromatic, base.1.2, base.1.1)"),
    "wrong_bond_guard": Mutation("physics", "pair_contacts", "bond_value",
                                 "if bond && d < 0.0 {", "if bond && d < -0.5 {"),
    "wrong_partial_source": Mutation("physics", "pair_contacts", "radial",
                                     "k, direction, contacts.4, contacts.5)",
                                     "k, direction, contacts.4, contacts.4)"),
    "lost_base": Mutation("physics", "pair_contacts", "hydro_radial",
                          "0.0, 0.0, base.1.1, base.1.2)", "0.0, 0.0, base.1.1, 0.0)"),
    "lost_overlap": Mutation("physics", "add_repulsion", "component",
                             "let penalty = w * gap * gap;", "let penalty = w * gap;"),
    "wrong_overlap_slope": Mutation("physics", "add_repulsion", "radial",
                                   "s + 2.0 * w * gap", "s + w * gap"),
    "swapped_inputs": Mutation("physics", "pair_base", "energy",
                               "add_repulsion(d, w, g.6, g.7)", "add_repulsion(d, w, g.7, g.6)"),
    "wrong_weight": Mutation("physics", "pair_base", "component",
                             "add_repulsion(d, w, g.6, g.7)", "add_repulsion(d, a, g.6, g.7)"),
}


CHAIN_MUTANTS = {
    **PAIR_MUTANTS,
    "chain_xor": Mutation("kernel", "chain_origin", "value",
                          "seed.wrapping_add(key.wrapping_mul(4294967295))", "seed ^ key"),
}


EDGE_MUTANTS = {
    "closed_inner": Mutation("physics", "contact_edges", "inner",
                             "squared < 63.99999999999909", "squared <= 63.99999999999909"),
    "closed_outer": Mutation("physics", "contact_edges", "outer",
                             "64.00000000000091 < squared", "64.00000000000091 <= squared"),
}

THROUGH_EDGES = {**EDGE_MUTANTS, **CHAIN_MUTANTS}
THROUGH_ANGLE = {
    "angle_span": Mutation("physics", "explicit_angle", "weight",
                           "descending(c, -0.76604444, 0.0)", "descending(c, -0.75, 0.0)"),
    "angle_partial": Mutation("physics", "explicit_angle", "partial",
                              "(weight, partial)\n}", "(weight, -partial)\n}"),
    **THROUGH_EDGES,
}

THROUGH_DOT = {
    "reassociate_dot3": Mutation("physics", "dot3", "ordered",
                                "(a * x + b * y) + c * z", "a * x + (b * y + c * z)"),
    "exchange_axis": Mutation("physics", "dot3", "ordered",
                              "(a * x + b * y) + c * z", "(a * x + b * z) + c * y"),
    "direction_sign": Mutation("physics", "explicit_direction", "weight",
                               "(cosine, weight, partial)", "(cosine, -weight, partial)"),
    "direction_slope": Mutation("physics", "explicit_direction", "partial",
                                "(cosine, weight, partial)", "(cosine, weight, weight)"),
    **THROUGH_ANGLE,
}


THROUGH_RAY = {
    "ray_origin": Mutation("physics", "direction_ray", "dx",
                           "let delta = displacement2(a, b, c, u, v, w);",
                           "let delta = displacement2(a, b, c, v, v, w);"),
    "ray_squared": Mutation("physics", "direction_ray", "length",
                            "let r = radius(delta.3);", "let r = delta.3;"),
    "ray_gain": Mutation("physics", "direction_ray", "inverse",
                         "radial_projection(r, 1.0, delta.0", "radial_projection(r, 2.0, delta.0"),
    "ray_permute": Mutation("physics", "direction_ray", "ux",
                            "1.0, delta.0, delta.1, delta.2", "1.0, delta.1, delta.0, delta.2"),
    **THROUGH_DOT,
}


THROUGH_ANCHOR = {
    "anchor_exponent": Mutation("physics", "narrow_gaussian", "quarter",
                                "let quarter = -0.25 *", "let quarter = -0.5 *"),
    "anchor_width": Mutation("physics", "narrow_gaussian", "factor",
                             "let q = t / sigma;", "let q = t / variance;"),
    "anchor_power": Mutation("physics", "narrow_gaussian", "value",
                             "p * t * t * t, gx, gy, gz", "p * t * t, gx, gy, gz"),
    "anchor_component": Mutation("physics", "narrow_gaussian", "gy",
                                 "let gy = gaussian_axis(v,", "let gy = gaussian_axis(u,"),
    **THROUGH_RAY,
}


THROUGH_GRID_CAST = {
    "shift_guard": Mutation("physics", "grid_index", "allowed",
                            "scaled <= 4294967295.0", "shifted <= 4294967295.0"),
    "truncate_scaled": Mutation("physics", "grid_index", "tick",
                                "shifted as u32", "scaled as u32"),
    "cell_divisor": Mutation("kernel", "grid_cell", "index",
                             "(x / 2000001) as u16", "(x / 2000000) as u16"),
    "clipped_extent": Mutation("kernel", "clipped_window", "count",
                               "(center + 5).min(n as u32)", "(center + 4).min(n as u32)"),
    "grid_stride": Mutation("kernel", "grid_address", "address",
                            "i as u64 * ny as u64", "i as u64 * nz as u64"),
    **THROUGH_ANCHOR,
}


THROUGH_POCKET = {
    "pocket_lower_open": Mutation("physics", "pocket_axis", "inside",
                                  "low - 8.0 <= x", "low - 8.0 < x"),
    "pocket_upper_open": Mutation("physics", "pocket_axis", "inside",
                                  "x <= high + 8.0", "x < high + 8.0"),
    "pocket_reassociate": Mutation("physics", "pocket_axis", "inside",
                                   "low - 8.0 <= x", "low <= x + 8.0"),
    **THROUGH_GRID_CAST,
}


THROUGH_FLAGS = {
    "wall_sign": Mutation("physics", "wall_axis", "derivative",
                           "(prior + (lo - x), -slope)", "(prior + (lo - x), slope)"),
    "wall_history": Mutation("physics", "wall_axis", "subtotal",
                              "(prior + (x - hi), slope)", "(x - hi, slope)"),
    "wall_last": Mutation("physics", "box_wall", "energy",
                           "slope * third, gx, gy, gz", "slope * second, gx, gy, gz"),
    "hydro_repeat": Mutation("physics", "contact_flags", "hydro",
                             "left_hydro && right_hydro", "left_hydro && left_hydro"),
    "aromatic_slot": Mutation("physics", "contact_flags", "aromatic",
                              "left_aromatic && right_aromatic", "left_aromatic && right_hydro"),
    "donor_side": Mutation("physics", "contact_flags", "bond",
                           "(left_acceptor && right_donor)", "(left_donor && right_acceptor)"),
    **THROUGH_POCKET,
}

THROUGH_GATE = {
    "angle_closed": Mutation("physics", "angle_gate", "active",
                             "(enabled && bond) && r < radii", "(enabled && bond) && r <= radii"),
    "angle_ignore_bond": Mutation("physics", "angle_gate", "active",
                                  "(enabled && bond) && r < radii", "enabled && r < radii"),
    "angle_ignore_switch": Mutation("physics", "angle_gate", "active",
                                    "(enabled && bond) && r < radii", "bond && r < radii"),
    **THROUGH_FLAGS,
}

EXTRA_ANCHOR_WALL = {
    "anchor_rescale": Mutation("physics", "anchor_product", "value",
                               "x * p / sigma", "u * p"),
    "anchor_tail": Mutation("physics", "anchor_scale", "value",
                            "-2.0 * b * q * t * t", "b * t * t * (-2.0 * q)"),
    "wall_low_face": Mutation("physics", "wall_axis", "derivative",
                               "if x < lo { (prior + (lo - x), -slope) }", "if x <= lo { (prior + (lo - x), -slope) }"),
    "wall_high_face": Mutation("physics", "wall_axis", "derivative",
                                "if hi < x { (prior + (x - hi), slope) }", "if hi <= x { (prior + (x - hi), slope) }"),
    "wall_skip_y": Mutation("physics", "box_wall", "energy",
                             "wall_axis(z, lo_z, hi_z, slope, second)", "wall_axis(z, lo_z, hi_z, slope, first)"),
}

THROUGH_ROLES = {
    "prefer_tie": Mutation("physics", "prefer_direction", "replace",
                           "best < candidate", "best <= candidate"),
    "forward_either": Mutation("physics", "forward_donor", "eligible",
                               "\n    donor && acceptor\n", "\n    donor || acceptor\n"),
    "reverse_full": Mutation("physics", "reverse_donor", "evaluate",
                             "(donor && acceptor) && best < 1.0", "(donor && acceptor) && best <= 1.0"),
    "reverse_self": Mutation("physics", "reverse_donor", "evaluate",
                             "(donor && acceptor) && best < 1.0", "(donor && donor) && best < 1.0"),
    **THROUGH_GATE,
}

THROUGH_TANGENT = {
    "tangent_length": Mutation("physics", "explicit_tangent", "donor_gain",
                               "-1.0 / (0.76604444 * l)", "-1.0 / (0.76604444 * r)"),
    "tangent_pair": Mutation("physics", "explicit_tangent", "donor_y",
                             "p * (y - c * b)", "p * (y - c * a)"),
    "tangent_axial": Mutation("physics", "explicit_tangent", "acceptor_z",
                              "q * (d - c * z)", "q * (d + c * z)"),
    "tangent_balance": Mutation("physics", "explicit_tangent", "hydrogen_x",
                                "-1.0 * (donor.0 + acceptor.0)", "donor.0 + acceptor.0"),
    **THROUGH_ROLES,
}

THROUGH_STEP = {
    "step_drop_radial": Mutation("physics", "cartesian_step", "x_base",
                                 "old_x, hit.1.1, hit.0.2.2", "old_x, 0.0, hit.0.2.2"),
    "step_swap_radial": Mutation("physics", "cartesian_step", "y_base",
                                 "old_y, hit.1.2, hit.0.2.2", "old_y, hit.1.1, hit.0.2.2"),
    "step_wrong_partial": Mutation("physics", "cartesian_step", "z_term",
                                   "hit.0.2.2, tangent_z, true", "hit.0.2.1, tangent_z, true"),
    "step_repeat_axis": Mutation("physics", "cartesian_step", "z_base",
                                 "(hit, sx, sy, sz)", "(hit, sx, sy, sy)"),
    **THROUGH_TANGENT,
}


THROUGH_POSITION = {
    "step_flip_x": Mutation("physics", "cartesian_step", "step_axis_x",
                             "let dx = lx - rx;", "let dx = rx - lx;"),
    "step_repeat_y": Mutation("physics", "cartesian_step", "step_axis_y",
                               "let dy = ly - ry;", "let dy = lx - rx;"),
    "step_zero_z": Mutation("physics", "cartesian_step", "step_axis_z",
                             "let dz = lz - rz;", "let dz = 0.0;"),
    **THROUGH_STEP,
}

THROUGH_INTERNAL = {
    "intra_reverse_x": Mutation("physics", "internal_step", "pair_x",
                         "let vx = lx - rx;", "let vx = rx - lx;"),
    "intra_swap_y": Mutation("physics", "internal_step", "pair_y",
                         "let vy = ly - ry;", "let vy = lz - rz;"),
    "intra_zero_z": Mutation("physics", "internal_step", "pair_z",
                         "let vz = lz - rz;", "let vz = 0.0;"),
    "intra_raw": Mutation("physics", "internal_step", "score",
                         "prior + pair.2.0", "prior + pair.1.0"),
    "intra_reset": Mutation("physics", "internal_step", "left_y",
                         "iy + pair.3.2", "pair.3.2"),
    "intra_same_sign": Mutation("physics", "internal_step", "right_x",
                         "base.0 - pair.3.1", "base.0 + pair.3.1"),
    "intra_wrong_base": Mutation("physics", "internal_step", "right_z",
                         "base.2 - pair.3.3", "iz - pair.3.3"),
    "intra_no_alias": Mutation("physics", "internal_step", "right_y",
                         "let base = if same_site { left } else { (jx, jy, jz) };", "let base = (jx, jy, jz);"),
    **THROUGH_POSITION,
}

THROUGH_CENTROID = {
    "center_count": Mutation("physics", "centroid_step", "inverse",
                             "let inv = 1.0 / count;", "let inv = 1.0 / (count + 1.0);"),
    "center_divide": Mutation("physics", "centroid_step", "mean_x",
                              "inv * sx, inv * sy", "sx / count, inv * sy"),
    "center_repeat_z": Mutation("physics", "centroid_step", "mean_z",
                                "inv * sy, inv * sz", "inv * sy, inv * sy"),
    "center_wall": Mutation("physics", "centroid_step", "wall",
                            "box_wall(mean.0, mean.1, mean.2,", "box_wall(mean.0, mean.1, mean.0,"),
    "center_reset": Mutation("physics", "centroid_step", "score",
                             "accumulate(prior, wall.0)", "accumulate(0.0, wall.0)"),
    "center_share": Mutation("physics", "centroid_step", "share_y",
                             "inv * wall.2, inv * wall.3", "inv * wall.1, inv * wall.3"),
    **THROUGH_INTERNAL,
}

THROUGH_STRAIN = {
    "strain_half": Mutation("physics", "strain_ramp", "guard_word",
        "let half_product = (share * 0.5) * height;", "let half_product = share * height;"),
    "strain_subtotal": Mutation("physics", "strain_ramp", "energy",
        "8.98846567431158e307 <= half_product", "1.0 < height"),
    "strain_overflow": Mutation("physics", "strain_ramp", "energy",
        "share * (height / width)", "share * height / width"),
    "strain_period": Mutation("physics", "strain_ramp", "width",
        "let width = half - tolerance;", "let width = half + tolerance;"),
    "strain_mirror": Mutation("physics", "strain_ramp", "height",
        "else { width - dist };", "else { dist - width };"),
    "strain_share": Mutation("physics", "strain_ramp", "energy",
        "share * height / width", "height / width"),
    "strain_tip": Mutation("physics", "strain_ramp", "rate",
        "} else if width <= height {", "} else if width < height {"),
    "strain_flip": Mutation("physics", "strain_ramp", "rate",
        "if planar { share } else { -share }", "if planar { share } else { share }"),
    "strain_factor": Mutation("physics", "strain_write", "factor",
        "let factor = weight * rate;", "let factor = rate;"),
    "strain_jac": Mutation("physics", "strain_write", "dy",
        "let dy = factor * jy;", "let dy = factor * jx;"),
    "strain_reset": Mutation("physics", "strain_write", "z",
        "gx + dx, gy + dy, gz + dz", "gx + dx, gy + dy, dz"),
    "strain_double": Mutation("physics", "strain_finish", "term",
        "let weighted = weight * subtotal;", "let weighted = weight * weight * subtotal;"),
    "strain_prior": Mutation("physics", "strain_finish", "score",
        "(weighted, prior + weighted)", "(weighted, weighted)"),
    **THROUGH_CENTROID,
}

THROUGH_SAMPLE = {
    "sample_right_length": Mutation("physics", "explicit_sample", "acceptor_gain",
        "explicit_tangent(l.1, r.1, angle.0,",
        "explicit_tangent(l.1, l.1, angle.0,"),
    "sample_origin": Mutation("physics", "explicit_sample", "right_z",
        "direction_ray(ax, ay, az, hx, hy, hz)",
        "direction_ray(ax, ay, az, hx, hy, dz)"),
    "sample_minimum": Mutation("physics", "explicit_sample", "cosine",
        "l.1 < 1.0e-6 || r.1 < 1.0e-6",
        "l.1 < 1.0e-6 || r.1 <= 1.0e-6"),
    "sample_vectors": Mutation("physics", "explicit_sample", "cosine",
        "explicit_direction(u.1, u.2, u.3, v.1, v.2, v.3)",
        "explicit_direction(u.1, u.2, u.3, v.1, v.2, u.3)"),
    "sample_flat": Mutation("physics", "explicit_sample", "donor_x",
        "(0.0, 0.0, (0.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))",
        "(0.0, 0.0, (1.0, 0.0, 0.0), (0.0, 0.0, 0.0), (0.0, 0.0, 0.0))"),
    **THROUGH_STRAIN,
}

THROUGH_FRAME = {
    "frame_endpoint": Mutation("physics", "dihedral_frame", "u_z",
        "bz - az", "bz - ax"),
    "frame_axis": Mutation("physics", "dihedral_frame", "v_y",
        "cy - by", "cy - ay"),
    "frame_back": Mutation("physics", "dihedral_frame", "w_x",
        "dx - cx", "cx - dx"),
    "frame_hand": Mutation("physics", "dihedral_frame", "normal_a_x",
        "u.1 * v.2 - u.2 * v.1", "u.2 * v.1 - u.1 * v.2"),
    "frame_cross": Mutation("physics", "dihedral_frame", "normal_b_z",
        "v.0 * w.1 - v.1 * w.0", "v.0 * w.1 - v.1 * u.0"),
    "frame_square": Mutation("physics", "dihedral_frame", "axis2",
        "dot3(v.0, v.1, v.2, v.0, v.1, v.2)", "dot3(v.0, v.1, v.2, v.0, v.1, v.1)"),
    "frame_equal": Mutation("physics", "dihedral_frame", "skip",
        "v2 < 1.0e-16", "v2 <= 1.0e-16"),
    "frame_omit": Mutation("physics", "dihedral_frame", "skip",
        "a2 < 1.0e-16 || b2 < 1.0e-16", "a2 < 1.0e-16"),
    **THROUGH_SAMPLE,
}
THROUGH_WALL = {**THROUGH_FRAME, **EXTRA_ANCHOR_WALL}
THROUGH_JACOBIAN = {
    "jac_axis": Mutation("physics", "dihedral_jacobian", "length",
        "let length = radius(v2);", "let length = radius(a2);"),
    "jac_sign": Mutation("physics", "dihedral_jacobian", "head",
        "-length / a2", "length / a2"),
    "jac_tail": Mutation("physics", "dihedral_jacobian", "tail",
        "length / b2", "length / a2"),
    "jac_dot": Mutation("physics", "dihedral_jacobian", "alpha",
        "uv / v2", "wv / v2"),
    "jac_first": Mutation("physics", "dihedral_jacobian", "first_y",
        "head * ay", "head * az"),
    "jac_last": Mutation("physics", "dihedral_jacobian", "last_z",
        "tail * bz", "tail * az"),
    "jac_balance": Mutation("physics", "dihedral_jacobian", "delta_x",
        "alpha * first.0 - beta * last.0", "alpha * first.0 + beta * last.0"),
    "jac_b": Mutation("physics", "dihedral_jacobian", "middle_b_z",
        "-1.0 * (first.2 + delta.2)", "-1.0 * (first.2 + delta.1)"),
    "jac_c": Mutation("physics", "dihedral_jacobian", "middle_c_y",
        "delta.1 - last.1", "last.1 - delta.1"),
    **THROUGH_WALL,
}

THROUGH_PEAK = {
    "peak_zero": Mutation("physics", "recover_peak", "rate",
        "height == width && 0.0 < dist", "height == width && 0.0 <= dist"),
    "peak_sign": Mutation("physics", "recover_peak", "rate",
        "let numerator = if positive { -share } else { share };", "let numerator = if positive { share } else { -share };"),
    "peak_room": Mutation("physics", "recover_peak", "rate",
        "share <= 1.1235582092889474e307 * width", "share <= 1.1235582092889474e307"),
    "peak_stale": Mutation("physics", "recover_peak", "rate",
        "numerator / width", "prior"),
    "ring_sign": Mutation("physics", "ring_write", "tilt",
        "let tilt = u * q - v * p;", "let tilt = v * p - u * q;"),
    "ring_center": Mutation("physics", "ring_write", "delta",
        "let delta = shared + tilt;", "let delta = tilt;"),
    "ring_prior": Mutation("physics", "ring_write", "value",
        "(tilt, delta, old + delta)", "(tilt, delta, delta)"),
    "cut_side": Mutation("physics", "cut_ramp", "rate",
        "let signed_share = if positive { -share } else { share };",
        "let signed_share = if positive { share } else { -share };"),
    "cut_plane": Mutation("physics", "cut_ramp", "rate",
        "if coplanar || (0.0 < tolerance", "if offset == 0.0 || (0.0 < tolerance"),
    "cut_height": Mutation("physics", "cut_ramp", "height",
        "let rise = offset - tolerance;", "let rise = offset + tolerance;"),
    **THROUGH_JACOBIAN,
}

MUTANTS = {
    **THROUGH_PEAK,
    "rotor_axis": Mutation("physics", "rotor_split", "separated",
        "(left_free && right_free)", "right_free"),
    "rotor_same": Mutation("physics", "rotor_split", "separated",
        "{ !right_mobile }", "{ right_mobile }"),
}


def target_label(package):
    target = "contact" if package.name == "kernel" else package.name
    return f"//{package}:{target}"


def rejected(name, status, log):
    case = MUTANTS[name]
    return refused(status, log, case.clause, case.crate, case.function)


def mutation_record(name, status, log):
    data = log.read_bytes()
    if not rejected(name, status, data.decode()):
        raise ValueError(f"missing direct rejection of {name}, see {log}")
    return dict(exit_code=status, sha256=hashlib.sha256(data).hexdigest())


def mutation_summary(out, records):
    if records.keys() != MUTANTS.keys():
        raise ValueError("incomplete native mutation checks")
    for name, record in records.items():
        if record != mutation_record(name, record["exit_code"], out / f"{name}.log"):
            raise ValueError(f"diagnostic changed after {name} was checked")
    return dict(mutations={name: row["sha256"] for name, row in records.items()},
                exit_codes={name: row["exit_code"] for name, row in records.items()})


def prepare(out, name):
    case = MUTANTS[name]
    package = out / name / case.crate
    shutil.copytree(ROOT / case.crate, package)
    file = package / "src/lib.rt"
    text = file.read_text()
    before, after = case.before, case.after
    if text.count(before) != 1:
        raise ValueError(f"ambiguous implementation mutant {name}")
    file.write_text(text.replace(before, after))
    return package


def build_command(cache, *, distdir, diagnostic):
    build = ["bazel", "--batch", "--ignore_all_rc_files", "--host_jvm_args=-Xmx700m",
             "--host_jvm_args=-XX:ActiveProcessorCount=2", f"--output_base={cache}",
             "build", "--jobs=1", "--color=no", "--symlink_prefix=/",
             "--@rules_rust//rust/toolchain/channel=nightly", "--incompatible_strict_action_env",
             "--sandbox_default_allow_network=false", "--local_resources=memory=8500",
             "--define=checked=off", "--keep_going"]
    if distdir:
        build.append("--distdir=" + str(distdir.resolve(strict=True)))
    label = diagnostic or "@rattle//:bootstrapped"
    build.append(f"--@rattle//bazel:rattle={label}")
    return build


def check_programs(out, *, release):
    save(validate(out / "pair_probe"), out / "numeric.json")
    if release:
        check_contact.check(out / "contact_probe")
        save(check_numeric.check(out / "numeric_probe"), out / "integrated.json")
        save(check_explicit_gradient.validate(out / "numeric_probe"), out / "explicit-gradient.json")
        save(cartesian_enumeration.check(out / "enum_probe"), out / "cartesian.json")
        save(angle_response.check(out / "enum_probe"), out / "angle-response.json")
        save(direction_witness.check(out / "enum_probe"), out / "direction-witness.json")
        save(strain_panel.evaluate(out / "enum_probe"), out / "strain.json")
        save(check_narrow.check(out / "anchor_probe"), out / "anchors.json")
        save(check_twist_projection.validate(out / "projection_probe"), out / "twist.json")


def verify_release(release, expected):
    if digest(release / "libexec/dock") != expected:
        raise ValueError("staged docking executable differs from the Rattle verdict")


def run(args):
    if args.stage2 and args.release:
        raise ValueError("a diagnostic compiler cannot stage a release")
    versions = dict(line.split("=", 1) for line in (ROOT / "versions.env").read_text().splitlines())
    project = identity(ROOT, toolchain=False)
    toolchain = identity(TOOLCHAIN, toolchain=True)
    if toolchain["revision"] != versions["RATTLE_REV"]:
        raise ValueError("incorrect Rattle revision")
    compiler_root = TOOLCHAIN / "rattle/build"
    compiler = compiler_root / ("stage2/rattle" if args.stage2 else "rattle")
    if not compiler.is_file():
        raise FileNotFoundError(compiler)
    compiler_sha = digest(compiler) if args.stage2 else verify_bootstrap(TOOLCHAIN)
    (ROOT / "build").mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(dir=ROOT / "build", prefix="native-"))
    print(out, flush=True)
    label = out.relative_to(ROOT)
    cache = Path(tempfile.mkdtemp(prefix="pair-bazel-"))
    diagnostic = None
    if args.stage2:
        # Use Bazel's compiler label flag without replacing the official build.
        folder = out / "compiler"
        folder.mkdir()
        shutil.copy2(compiler, folder / "driver")
        (folder / "BUILD.bazel").write_text(
            'genrule(name="stage2", srcs=["driver"], outs=["rattle"], cmd="cp $< $@", '
            'executable=True, visibility=["//visibility:public"])\n')
        diagnostic = f"//{label}/compiler:stage2"
    build = build_command(cache, distdir=args.distdir, diagnostic=diagnostic)
    targets = ["//gaussian:gaussian", "//pair_probe:pair_probe", "//dock:dock"]
    if args.release:
        targets.extend(["//probe:contact_probe", "//numeric:numeric_probe", "//fixed:fixed_probe",
                        "//enum_probe:enum_probe", "//anchor_probe:anchor_probe",
                        "//projection_probe:projection_probe"])
    command = [*build, f"--execution_log_json_file={out}/actions.json", *targets]
    job = dict(source=project["revision"], source_sha256=project["sha256"],
               toolchain=toolchain["revision"], toolchain_sha256=toolchain["sha256"], compiler=compiler_sha,
               diagnostic_stage2=args.stage2, command=command)
    save(job, out / "job.json")
    with (out / "compile.log").open("x") as log:
        result = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    if result.returncode:
        raise RuntimeError(f"native build failed, see {out}/compile.log")
    files = capture(ROOT, cache / "execroot/_main", out, compiler_sha, release=bool(args.release))
    save(files, out / "hashes.json")
    check_programs(out, release=bool(args.release))
    records = {}
    for name in MUTANTS:
        folder = prepare(out, name)
        log = out / f"{name}.log"
        with log.open("x") as stream:
            bad = subprocess.run([*build, target_label(folder.relative_to(ROOT))],
                                 cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
        records[name] = mutation_record(name, bad.returncode, log)
    current = digest(compiler) if args.stage2 else verify_bootstrap(TOOLCHAIN)
    if (current != compiler_sha or identity(ROOT, toolchain=False) != project
            or identity(TOOLCHAIN, toolchain=True) != toolchain):
        raise ValueError("compiler, toolchain or project changed during the build")
    for name, expected in files.items():
        if digest(out / Path(name).name) != expected:
            raise ValueError(f"changed captured output {name}")
    summary = mutation_summary(out, records)
    if args.release:
        stage_verified(args.release, out / "dock", files["dock/dock.verdict"])
        verify_release(args.release, files["dock/dock.verdict"])
    save(dict(artifacts=files, log=digest(out / "actions.json"), **summary),
         out / "native.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--distdir", type=Path)
    parser.add_argument("--release", type=Path, help="stage this build and check the copied executable")
    parser.add_argument("--stage2", action="store_true", help="diagnostic only, no release credit")
    run(parser.parse_args())
