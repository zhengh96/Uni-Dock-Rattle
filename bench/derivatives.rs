//! Unverified development preview of the Rattle function bodies.
include!("cartesian_terms.rs");
include!(concat!(env!("UNIDOCK_DEV_DIALECT"), "/kernels.rs"));
#[path = "../physics/src/rmsd.rs"]
pub mod rmsd;
#[path = "../physics/src/cutoff.rs"]
pub mod cutoff;

#[test]
fn contact_carry_is_wide_and_rounds_negative_values_down() {
    let b = 67_108_864_i64;
    let values = [i64::MIN, i64::MIN + 1, -b - 1, -b, -b + 1, -1,
                  0, 1, b - 1, b, b + 1, i64::MAX - 1, i64::MAX];
    for c in values {
        for x in values {
            let sum = i128::from(c) + i128::from(x);
            assert_eq!(i128::from(carry26(c, x)), sum.div_euclid(i128::from(b)),
                       "incoming {c}, coefficient {x}");
        }
    }
}

#[test]
fn signed_polynomial_uses_every_digit_in_little_endian_order() {
    assert!(!negative_bins(&[]));
    assert!(negative_bins(&[-1]));
    assert!(!negative_bins(&[67_108_864, -1]));
    assert!(negative_bins(&[67_108_863, -1]));
    assert!(!negative_bins(&[-1, 67_108_863]));
    assert!(!negative_bins(&[i64::MAX, i64::MAX]));
    assert!(negative_bins(&[i64::MIN, i64::MIN]));
}

#[test]
fn contact_carry_keeps_a_single_low_bit_through_large_cancellations() {
    for i in 0..160 {
        for sign in [-1_i64, 1] {
            for low in [-1, 0, 1] {
                let mut bins = [0_i64; 161];
                bins[i] = sign * 67_108_864;
                bins[i + 1] = -sign;
                bins[0] += low;
                assert_eq!(cutoff::negative(&bins), low < 0, "index {i}, sign {sign}, low {low}");
            }
        }
    }
}

#[test]
fn ring_write_preserves_the_stored_addition_order() {
    let (tilt, delta, value) = ring_write(17., -2., 3., 5., 7., 11.);
    assert_eq!((tilt, delta, value), (-2., -4., 13.));
    // Rounding the shared contribution before updating the field loses one.
    let big = (1_u64 << 53) as f64;
    assert_eq!(ring_write(-big, big, 1., 0., 0., 1.).2.to_bits(), 0);
    assert_eq!(ring_write(-0., -0., -0., 0., 1., 1.).2.to_bits(), (-0.0_f64).to_bits());
    // The first product rounds to one before subtracting the second.
    let h = 1.0 / ((1_u64 << 28) as f64);
    assert_eq!(ring_write(0., 0., 1. + h, 1., 1., 1. - h).0.to_bits(), 0);
}

#[test]
fn intraligand_step_preserves_both_signed_writes_and_the_score() {
    // Nonzero priors, unequal components, repeated destination, and signed zero.
    let mut g = [[3., -2., 1.], [4., 5., 6.], [-7., 8., -9.]];
    let xyz = [[2., -1., 0.5], [0., 0., 0.], [0.5, 0.25, -0.75]];
    let mut prior = 0.75;
    for (i, j) in [(0, 1), (2, 1), (0, 2)] {
        let [lx, ly, lz] = xyz[i];
        let [rx, ry, rz] = xyz[j];
        let (dx, dy, dz, d2) = displacement2(lx, ly, lz, rx, ry, rz);
        let (r, _, d) = contact_surface(d2, 1.9, 1.9);
        let (_, _, energy, axes) = internal_gradient(d, -0.03, -0.005, 0.84, -0.03, -0.58,
            true, false, false, 0.5, r, dx, dy, dz);
        let [ix, iy, iz] = g[i];
        let [jx, jy, jz] = g[j];
        let (_, score, left, right) = internal_step(d, -0.03, -0.005, 0.84, -0.03, -0.58,
            true, false, false, 0.5, r, lx, ly, lz, rx, ry, rz, prior, ix, iy, iz, jx, jy, jz, false);
        prior += energy.0;
        assert_eq!(score.to_bits(), prior.to_bits());
        for (k, value) in [axes.1, axes.2, axes.3].into_iter().enumerate() {
            assert_ne!(value, 0.);
            g[i][k] += value;
            g[j][k] -= value;
        }
        assert_eq!([left.0, left.1, left.2].map(f64::to_bits), g[i].map(f64::to_bits));
        assert_eq!([right.0, right.1, right.2].map(f64::to_bits), g[j].map(f64::to_bits));
    }
    for alias in [false, true] {
        let (_, energy, left, right) = internal_step(-3.8, 0., 0., 0.84, 0., 0.,
            false, false, false, 0.5, 0., 0., 0., 0., 0., 0., 0., 0., -0., -0., -0., -0., -0., -0., alias);
        assert!(energy > 0.);
        assert_eq!([left.0, left.1, left.2].map(f64::to_bits), [0; 3]);
        assert_eq!([right.0, right.1, right.2].map(f64::to_bits),
                   [if alias { 0 } else { (-0.0f64).to_bits() }; 3]);
    }
}

#[test]
fn isolated_repulsion_has_nonzero_energy_and_balanced_y_writes() {
    // Two radius-2 sites at displacement (0, 2, 0). Only repulsion is on.
    // Scaling by 1/2 gives 2 and -2 before the positive cap.
    let (_, score, left, right) = internal_step(-2., 0., 0., 1., 0., 0.,
        false, false, false, 0.5, 2., 0., 2., 0., 0., 0., 0.,
        0., 0., 0., 0., 0., 0., 0., false);
    assert!((score - 5. / 3.).abs() < 1e-15);
    assert!((left.1 + 25. / 18.).abs() < 1e-15);
    assert!((right.1 - 25. / 18.).abs() < 1e-15);
    assert_eq!([left.0, left.2, right.0, right.2], [0.; 4]);
}

#[test]
fn centroid_preserves_the_reciprocal_rounding_at_a_wall() {
    // Multiplication by RN(1/3) lands exactly on the upper face.
    // Dividing 5 by 3 instead would select a nonzero derivative.
    let face = f64::from_bits(0x3ffaaaaaaaaaaaaa);
    assert!(5.0 / 3.0 > face);
    let (inv, mean, wall, score, share) = centroid_step(3., 5., -12., 21.,
        -1., -2., -3., face, 2., 4., 10., -7.5);
    assert_eq!(inv, 1.0 / 3.0);
    assert_eq!(mean, (face, -4., 7.));
    assert_eq!(wall, (50., 0., -10., 10.));
    assert_eq!(score, 42.5);
    assert_eq!(share, (0., -10. * inv, 10. * inv));
}

#[test]
fn rounded_centroid_sum_can_hide_an_exact_wall_violation() {
    let rec = "1 0 0 0 0  20 0 0 6 0 2 0 0";
    let batch = cartesian_batch(rec, "3 0 0 0 0  1 0 0 6 0 2 0 0  0 0 0 6 0 2 0 0  -1 0 0 6 0 2 0 0");
    let mut obj = isolated_cartesian(&batch);
    obj.inner = Some(score::Pocket { low: [-2.; 3], high: [0., 2., 2.] });
    let tiny = 2.0_f64.powi(-54);
    let mut x = [[1., 0., 0.], [tiny, 0., 0.], [-1., 0., 0.]];
    let mut g = [[-1.; 3]; 3];
    assert_eq!(obj.cartesian(&x, &mut g), 0.);
    assert_eq!(g, [[0.; 3]; 3]);
    x.swap(1, 2);
    assert_eq!(obj.cartesian(&x, &mut g), 10. * (tiny * (1. / 3.)));
    assert_eq!(g, [[10. * (1. / 3.), 0., 0.]; 3]);
}

#[test]
fn configured_inner_wall_skips_an_empty_heavy_mask() {
    let batch = cartesian_batch("1 0 0 0 0  20 0 0 6 0 2 0 0", "1 0 0 0 0  2 0 0 1 0 0 0 0");
    let mut obj = isolated_cartesian(&batch);
    // Neither the origin nor the only (masked) atom lies in this box.
    obj.inner = Some(score::Pocket { low: [3.; 3], high: [4.; 3] });
    let mut g = [[-100.; 3]];
    assert_eq!(obj.cartesian(&[[2., 0., 0.]], &mut g).to_bits(), 0);
    assert_eq!(g, [[0.; 3]]);
}

#[test]
fn inner_wall_is_a_separate_transition_before_internal_contacts() {
    let rec = "1 0 0 0 0  20 0 0 6 0 2 0 0";
    let batch = cartesian_batch(rec, "1 0 0 0 0  2 0 0 6 0 2 0 0");
    let mut object = isolated_cartesian(&batch);
    let point = [[2., 0., 0.]];
    let mut gradient = [[-100.; 3]];
    assert_eq!(object.cartesian(&point, &mut gradient), 0.);
    assert_eq!(gradient, [[0.; 3]]);
    object.inner = Some(score::Pocket { low: [-1.; 3], high: [1.; 3] });
    assert_eq!(object.cartesian(&point, &mut gradient), 10.);
    assert_eq!(gradient, [[10., 0., 0.]]);

    // A masked atom shifts neither the centroid nor the denominator.
    let multi = cartesian_batch(rec, "3 0 0 0 0  2 0 0 6 0 2 0 0  -3 0 0 1 0 0 0 0  3 0 0 6 0 2 0 0");
    let mut pair = isolated_cartesian(&multi);
    pair.inner = Some(score::Pocket { low: [-1.; 3], high: [1.; 3] });
    let mut g = [[-100.; 3]; 3];
    assert_eq!(pair.cartesian(&[[2., 0., 0.], [-3., 0., 0.], [3., 0., 0.]], &mut g), 15.);
    assert_eq!(g, [[5., 0., 0.], [0.; 3], [5., 0., 0.]]);
}

#[test]
fn explicit_sample_checks_both_minima_before_using_the_gains() {
    let cutoff = 1e-6_f64;
    let below = f64::from_bits(cutoff.to_bits() - 1);
    let zeros = (0., 0., (0., 0., 0.), (0., 0., 0.), (0., 0., 0.));
    for (x, y) in [(below, 1.), (1., below), (0., 1.), (1., 0.)] {
        let (_, _, a, g) = explicit_sample(x, 0., 0., 0., 0., 0., -y, 0., 0.);
        assert_eq!(a, (0., 0., 0.));
        assert_eq!(g, zeros);
    }
    for (x, y) in [(cutoff, 1.), (1., cutoff), (cutoff, cutoff)] {
        let (_, _, a, g) = explicit_sample(x, 0., 0., 0., 0., 0., -y, 0., 0.);
        assert_eq!((a.1, a.2), (1., 0.));
        assert_eq!(g, zeros);
    }
    let (_, _, a, g) = explicit_sample(1., 0., 0., 0., 0., 0., 0., 1., 0.);
    assert_eq!((a.1, a.2), (0., 0.));
    assert_eq!(g, zeros);
}

#[test]
fn tangent_rows_balance_the_same_axis_and_keep_the_two_lengths() {
    // Distinct ray lengths and nonzero off-axis components, in the open ramp.
    let (l, r) = (2.0_f64, 5.0_f64);
    let u = [1., 0., 0.];
    let v = [-0.6, 0.48, 0.64];
    let (p, q, d, h, a) = explicit_tangent(l, r, -0.6, u[0], u[1], u[2], v[0], v[1], v[2]);
    assert_eq!((p, q), (-1.0 / (0.76604444 * l), -1.0 / (0.76604444 * r)));
    let actual = geometry::explicit([l, 0., 0.], [0.; 3], [-3., 2.4, 3.2]);
    let rows = [[d.0, d.1, d.2], [h.0, h.1, h.2], [a.0, a.1, a.2]];
    for i in 0..3 {
        let gd = p * (v[i] - (-0.6) * u[i]);
        let ga = q * (u[i] - (-0.6) * v[i]);
        for (j, expected) in [gd, -(gd + ga), ga].iter().enumerate() {
            assert_eq!(rows[j][i].to_bits(), expected.to_bits());
            assert!((actual.gradient[j][i] - expected).abs() < 1e-15);
        }
    }
}

#[test]
fn dot3_retains_the_order_at_a_direction_switch() {
    // Reassociation gives zero instead of a small negative cosine.
    let tiny = -2.0_f64.powi(-55);
    let (c, weight, partial) = explicit_direction(0.5, -0.5, tiny, 1., 1., 1.);
    assert_eq!(c.to_bits(), tiny.to_bits());
    assert_eq!(weight, -tiny / 0.76604444);
    assert_eq!(partial, -1.0 / 0.76604444);
    assert_eq!(dot3(-0., -0., -0., 1., 1., 1.).to_bits(), (-0.0_f64).to_bits());
    assert_eq!(dot3(1., 2., 3., -4., 5., 6.), 24.);
}

#[test]
fn explicit_angle_uses_the_flat_derivative_at_both_ties() {
    let width = 0.76604444_f64;
    for x in [-2., -1., (-width).next_down(), -width, (-width).next_up(),
              -0.5, -f64::from_bits(1), -0., 0., f64::from_bits(1), 1., 2.] {
        let expected = if x >= 0. { (0., 0.) } else if x <= -width { (1., 0.) }
                       else { (-x / width, -1. / width) };
        let (weight, partial) = explicit_angle(x);
        assert_eq!(weight.to_bits(), expected.0.to_bits());
        assert_eq!(partial.to_bits(), expected.1.to_bits());
    }
}

#[test]
fn box_wall_respects_closed_faces_and_l1_distance() {
    let low = [-3.0_f64, 2.0, 1.5];
    let high = [4.0_f64, 2.0, 5.0];
    for slope in [1., 10., 1.0e6] {
        for x in [-3.0_f64.next_up(), -3., 0., 4., 4.0_f64.next_up()] {
            for y in [1., 2., 3.] {
                for z in [1., 1.5, 3., 5., 6.] {
                    let (e, a, b, c) = box_wall(x, y, z, -3., 2., 1.5, 4., 2., 5., slope);
                    let mut expected = 0.0_f64;
                    for (i, value) in [x, y, z].into_iter().enumerate() {
                        let d = value - value.clamp(low[i], high[i]);
                        expected += d.abs();
                        let g = if d == 0. { 0. } else { slope * d.signum() };
                        assert_eq!([a,b,c][i].to_bits(), g.to_bits());
                    }
                    assert_eq!(e.to_bits(), (slope * expected).to_bits());
                }
            }
        }
    }
    // Skipping both branches preserves the incoming sign bit.
    assert_eq!(wall_axis(0., 0., 0., 10., -0.).0.to_bits(), (-0.0_f64).to_bits());
    // Reordering the two half-ulp corrections would change the result.
    let tiny = 2.0_f64.powi(-53);
    assert_eq!(box_wall(1., tiny, tiny, 0., 0., 0., 0., 0., 0., 10.).0, 10.);
}

#[test]
fn grid_address_and_window_follow_enumeration() {
    let mut index = 0_u64;
    for i in 0..3 {
        for j in 0..5 {
            for k in 0..7 {
                assert_eq!(grid_address(i, j, k, 5, 7), index);
                index += 1;
            }
        }
    }
    let max = u16::MAX;
    assert_eq!(grid_address(max, max, max, max, max), 281466386907135);
    for x in [0, 2_000_000, 2_000_001, 8_000_004, 10_000_005, u32::MAX] {
        let c = x / 2_000_001;
        assert_eq!(u32::from(grid_cell(x)), c);
        for n in [0, 1, 4, 5, 8, 9, 10, 2148, 65535] {
            let (lo, count) = clipped_window(x, n);
            let explicit: Vec<u32> = (0..u32::from(n)).filter(|&k| k.abs_diff(c) <= 4).collect();
            assert_eq!((lo..lo + count).map(u32::from).collect::<Vec<_>>(), explicit);
            assert!(count <= 9);
        }
    }
}

#[test]
fn gaussian_does_not_square_away_a_quarter_variance() {
    let x = 2.0_f64.powi(-538);
    let (e, g) = gaussian_anchor_case(1., f64::from_bits(1), [x, 0., 0.]);
    let expected = (-0.25_f64).exp();
    close(e, expected, 5. * f64::EPSILON);
    close(g[0] / 2.0_f64.powi(537), -expected, 6. * f64::EPSILON);
    assert_eq!([g[1], g[2]], [0.; 2]);
}

#[test]
fn gaussian_underflow_of_energy_does_not_erase_a_representable_force() {
    let sigma = 2.0_f64.powi(-537);
    let (e, g) = gaussian_anchor_case(1., f64::from_bits(1), [28.*sigma, 0., 0.]);
    assert_eq!(e, 0.);
    let half = (-392.0_f64).exp();
    let expected = -56. * (half / sigma) * half;
    close(g[0] / expected, 1., 8. * f64::EPSILON);
    assert_eq!([g[1], g[2]], [0.; 2]);
}

#[test]
fn gaussian_smallest_normal_variance_has_a_nonzero_tail_gradient() {
    let sigma = 2.0_f64.powi(-511);
    let (e, g) = gaussian_anchor_case(1., f64::MIN_POSITIVE, [28.*sigma, 0., 0.]);
    assert_eq!(e, 0.);
    let half = (-392.0_f64).exp();
    close(g[0] / (-56. * (half / sigma) * half), 1., 8. * f64::EPSILON);
}

#[test]
fn gaussian_subnormal_amplitude_retains_the_gradient() {
    let sigma = 2.0_f64.powi(-537);
    let m = f64::from_bits(1);
    let (e, g) = gaussian_anchor_case(m, m, [2.*sigma, 0., 0.]);
    assert_eq!(e, 0.);
    close(g[0] / (-4. * sigma * (-4.0_f64).exp()), 1., 8. * f64::EPSILON);
}

#[test]
fn gaussian_tail_does_not_round_away_six_subnormal_units() {
    let m = f64::from_bits(1);
    let amplitude = f64::from_bits(0x6109673f56ac64bf);
    let (_, g) = gaussian_anchor_case(amplitude, m, [38.5 * 2.0_f64.powi(-537), 0., 0.]);
    assert_eq!(g[0] / m, -362.);
}

#[test]
fn gaussian_fractional_width_preserves_a_subnormal_offset() {
    let m = f64::from_bits(1);
    let a = 2.0_f64.powi(1023);
    let (_, g) = gaussian_anchor_case(a, 9. / 16., [m, 0., 0.]);
    close(g[0] / (-2.0_f64.powi(-50) * (16. / 9.)), 1., 8. * f64::EPSILON);
    // With a small weight, x * p would itself round back to m.
    let (_, h) = gaussian_anchor_case(1.4, m, [m, 0., 0.]);
    close(h[0], -2.8, 8. * f64::EPSILON);
}

#[test]
fn gaussian_wide_anchor_preserves_the_small_transverse_force() {
    let a = 2.0_f64.powi(1022);
    let (e, g) = gaussian_anchor_case(a, a, [2.0_f64.powi(-600), 2.0_f64.powi(512), 0.]);
    let attenuation = (-4.0_f64).exp();
    close(e / a, attenuation, 8. * f64::EPSILON);
    close(g[0] / (-2.0_f64.powi(-599) * attenuation), 1., 8. * f64::EPSILON);
    close(g[1] / (-2.0_f64.powi(513) * attenuation), 1., 8. * f64::EPSILON);
    assert_eq!(g[2], 0.);
}

fn gaussian_anchor_case(k: f64, width_squared: f64, p: [f64; 3]) -> (f64, [f64; 3]) {
    use objective::{Anchor, Bias};
    let batch = gradient_fixture();
    let item = &batch.inputs[0];
    let row = Anchor { atom: 0, target: [0.; 3], strength: 1., width_squared };
    let mut x = item.xyz.clone();
    x[0] = p;
    let mut g = vec![[0.; 3]; x.len()];
    let e = Bias::Gaussian(k).accumulate(&[row], &item.ligand, &x, &mut g);
    assert!(g[1..].iter().all(|&v| v == [0.; 3]));
    (e, g[0])
}

#[test]
fn gaussian_zero_weight_keeps_subnormal_displacement_inactive() {
    let m = f64::from_bits(1);
    assert_eq!(gaussian_anchor_case(0., m, [m, 0., 0.]), (0., [0.; 3]));
}

#[test]
fn gaussian_coincident_anchor_has_zero_gradient_at_positive_width() {
    assert_eq!(gaussian_anchor_case(1., f64::from_bits(1), [0.; 3]), (1., [0.; 3]));
}

#[test]
fn gaussian_subnormal_displacements_do_not_become_coincidence() {
    // r² rounds to zero. The exact exponent is -2m and exp(-2m) rounds to 1.
    let m = f64::from_bits(1);
    assert_eq!(gaussian_anchor_case(1., m, [m, -m, 0.]), (1., [-2., 2., 0.]));
}

#[test]
fn gaussian_finite_axis_survives_overflowing_scalar_slope() {
    // r²/w² = 2^-14 exactly. Both dE/dx and its square are representable.
    let width_squared = f64::from_bits(1 << 48); // 2^-1026
    let (e, g) = gaussian_anchor_case(1., width_squared, [2.0_f64.powi(-520), 0., 0.]);
    let expected = (-2.0_f64.powi(-14)).exp();
    close(e, expected, 4. * f64::EPSILON);
    close(g[0] / 2.0_f64.powi(507), -expected, 4. * f64::EPSILON);
    assert_eq!([g[1], g[2]], [0.; 2]);
    assert!((g[0] * g[0]).is_finite());
}

#[test]
fn role_and_maximum_selection_preserve_the_first_tie() {
    let ordered = [0., f64::from_bits(1), 0.25, 0.5, 1.0_f64.next_down(), 1.0];
    for (i, &old) in ordered.iter().enumerate() {
        for (j, &incoming) in ordered.iter().enumerate() {
            assert_eq!(prefer_direction(old, incoming), i < j);
        }
        for bits in 0..4 {
            let donor = bits & 1 != 0;
            let acceptor = bits & 2 != 0;
            assert_eq!(forward_donor(donor, acceptor), bits == 3);
            assert_eq!(reverse_donor(donor, acceptor, old), bits == 3 && i + 1 < ordered.len());
        }
    }
    assert!(!prefer_direction(-0., 0.));
    assert!(!prefer_direction(0., -0.));
}

#[test]
fn a_first_hydrogen_at_index_zero_receives_the_tied_gradient() {
    let rec = "1 0 0 0 0  3.375 0 0 8 0 10 0 0";
    let h0 = "0.75 0.75 0 1 0 0 0 0";
    let h1 = "0.75 -0.75 0 1 0 0 0 0";
    let n = "0 0 0 7 0 5 0 0";
    let c = "-1.375 0 0 6 0 2 0 0";
    let mut result = Vec::new();
    for ligand in [format!("4 3 0 0 0  {h0} {n} {h1} {c}  1 0 1 2 1 3"),
                   format!("4 3 0 0 0  {n} {h0} {h1} {c}  0 1 0 2 0 3")] {
        let batch = cartesian_batch(rec, &ligand);
        let mut obj = isolated_cartesian(&batch);
        obj.weights.hbond = SEARCH.hbond;
        let mut gradient = [[0.; 3]; 4];
        let energy = obj.cartesian(&batch.inputs[0].xyz, &mut gradient);
        result.push((energy, gradient));
    }
    assert!(result[0].0 < 0.);
    assert_ne!(result[0].1[0], [0.; 3]);
    assert_eq!(result[0].1[2], [0.; 3]);
    result[0].1.swap(0, 1);
    assert_eq!(result[0], result[1]);
}

#[test]
fn equal_direction_weights_keep_derivatives_on_the_first_hydrogen_and_role() {
    let batch = cartesian_batch(
        "2 1 0 0 0  3 0 0 7 0 7 0 0  2 1 0 1 0 0 0 0  0 1",
        "2 1 0 0 0  0 0 0 7 0 7 0 0  1 1 0 1 0 0 0 0  0 1");
    let mut l = batch.inputs[0].ligand.sites[0].clone();
    let r = &batch.receptor.sites[0];
    let mut x = [[0., 0., 0.], [1., 1., 0.], [1., -1., 0.]];
    let y = &batch.receptor.xyz;
    assert!(!l.rotatable && !r.rotatable);
    // Supply two equivalent explicit candidates in opposite orders.
    for (first, second) in [(1, 2), (2, 1)] {
        l.hydrogens = vec![first, second];
        let result = score::angle(&l, x[0], &x, r, y[0], y);
        let chosen = explicit(x[0], x[first], y[0]);
        assert!(0. < result.weight && result.weight < 1.);
        assert_eq!(result.weight, explicit(y[0], y[1], x[0]).value);
        assert_eq!(result.ligand_gradient, chosen.gradient[0]);
        assert_ne!(chosen.gradient[1], [0.; 3]);
        assert_eq!(result.attached, Some((first, chosen.gradient[1])));
    }
    x[1] = [-1., 0., 0.];
    l.hydrogens = vec![1];
    let (zero, index) = score::donor_direction(&l, x[0], &x, y[0]);
    assert_eq!((zero.value, index), (0., None));
    let result = score::angle(&l, x[0], &x, r, y[0], y);
    assert_eq!(result.attached, None);
    assert_eq!(result.ligand_gradient, explicit(y[0], y[1], x[0]).gradient[2]);
}

#[test]
fn equal_hydrogens_route_the_selected_gradient_to_the_actual_atom() {
    // The carbon keeps the donor planar. Both explicit rays have cosine -3/5.
    // At the tie the maximum has no unique gradient. Check its selected branch.
    let donor = "4 3 0 0 0  0 0.5 0 1 0 0 0 0  -1 0 0 7 0 5 0 0
                 0 -0.5 0 1 0 0 0 0  -2 0 0 6 0 2 0 0  1 0 1 2 1 3";
    let acceptor = "1 0 0 0 0  1 0 0 8 0 10 0 0";
    let width = 0.76604444;
    for forward in [true, false] {
        let mut batch = if forward { cartesian_batch(acceptor, donor) }
                        else { cartesian_batch(donor, acceptor) };
        let (i, j) = if forward { (1, 0) } else { (0, 1) };
        let mut tied = None;
        for (first, sign) in [(0, 1.), (2, -1.)] {
            // Ligand parsing sorts hydrogen IDs. Reverse the prepared scan only.
            let d = if forward { &mut batch.inputs[0].ligand.sites[i] }
                    else { &mut batch.receptor.sites[j] };
            assert!(!d.rotatable);
            if first == 2 { d.hydrogens.reverse(); }
            assert_eq!(d.hydrogens, [first, 2-first]);
            let x = &batch.inputs[0].xyz;
            let y = &batch.receptor.xyz;
            let l = &batch.inputs[0].ligand.sites[i];
            let r = &batch.receptor.sites[j];
            let (ray, k) = if forward { score::donor_direction(l, x[i], x, y[j]) }
                           else { score::donor_direction(r, y[j], y, x[i]) };
            assert_eq!(k, Some(first));
            let angle = score::angle(l, x[i], x, r, y[j], y);
            assert_eq!(angle.weight.to_bits(), ray.value.to_bits());
            assert_eq!(angle.weight.to_bits(), *tied.get_or_insert(angle.weight.to_bits()));
            close(angle.weight, 0.6/width, 2e-15);
            let dx = if forward { -0.32 } else { 0.32 };
            close(angle.ligand_gradient[0], dx/width, 2e-15);
            close(angle.ligand_gradient[1], sign*0.64/width, 2e-15);
            assert_eq!(angle.ligand_gradient[2], 0.);
            close(ray.gradient[1][1], -sign*1.28/width, 2e-15);
            assert_eq!(angle.attached, forward.then_some((first, ray.gradient[1])));

            // Flat radial ramp. Positive energy also rescales the gradient by curl².
            let mut obj = isolated_cartesian(&batch);
            for strength in [-1., 0., 1.] {
                obj.weights.hbond = strength*width;
                let curl = if strength > 0. { 50./53. } else { 1. };
                let f = strength*curl*curl;
                let mut g = [[0.; 3]; 4];
                g[i] = [f*dx, f*sign*0.64, 0.];
                if forward { g[first] = [0., -f*sign*1.28, 0.]; }
                check_cartesian(&obj, x, strength*0.6*curl, &g[..x.len()]);
            }
        }
    }
}

#[test]
fn angle_dispatch_requires_a_strict_overlap_and_both_switches() {
    // Compare the ordered words of nonnegative finite values independently.
    for sum in [2.125_f64, 3.0, 3.5, 5.0] {
        for r in [0., sum.next_down(), sum, sum.next_up(), 7.99] {
            for switches in 0..4 {
                let expected = switches == 3 && r.to_bits() < sum.to_bits();
                assert_eq!(angle_gate(switches & 1 != 0, switches & 2 != 0, r, sum), expected);
            }
        }
    }
    let (r, radii, gap) = contact_surface(9., 1.5, 1.5_f64.next_up());
    assert_eq!(gap, 0.);
    assert!(!angle_gate(true, true, r, radii));
    assert!(angle_gate(true, true, r, radii.next_up()));
}

#[test]
fn surface_rounds_the_radii_sum_before_subtracting() {
    let p = 1.5_f64;
    let q = p.next_up();
    let (r, sum, gap) = contact_surface(9.0, p, q);
    assert_eq!([r, sum, gap].map(f64::to_bits), [3.0, 3.0, 0.0].map(f64::to_bits));
    assert!(!below(r, sum));
    assert!(below((r - p) - q, 0.0));
    let (_, _, open) = contact_surface(9.0, p, q.next_up());
    assert_eq!(open.to_bits(), (-2.0 * f64::EPSILON).to_bits());
}

#[test]
fn contact_surface_preserves_extreme_squared_displacements() {
    let tiny = f64::from_bits(1);
    let upper = 64.0_f64.next_up();
    for (s, expected) in [(0.0, 0.0), (tiny, f64::from_bits(486 << 52)),
                          (upper, 8.0), (upper.next_up(), 8.0_f64.next_up())] {
        let (r, sum, gap) = contact_surface(s, 1.5, 2.0);
        assert_eq!(r.to_bits(), expected.to_bits());
        assert_eq!(sum, 3.5);
        assert_eq!(gap.to_bits(), (expected - 3.5).to_bits());
    }
}

#[test]
fn unordered_squared_distance_does_not_enter_the_exact_fallback() {
    let p = [0.0; 3];
    assert!(!cutoff::inside(p, p, f64::NAN));
}
#[path = "../physics/src/forcefield.rs"]
pub mod forcefield;
#[path = "../physics/src/grid.rs"]
pub mod grid;
#[path = "../physics/src/hydrogen.rs"]
pub mod hydrogen;
#[path = "../physics/src/score.rs"]
pub mod score;
#[path = "../physics/src/input.rs"]
pub mod input;
#[path = "../physics/src/objective.rs"]
pub mod objective;
#[path = "../physics/src/pipeline.rs"]
pub mod pipeline;
#[path = "../physics/src/pose.rs"]
pub mod pose;
#[path = "../physics/src/minimize.rs"]
pub mod minimize;
#[path = "../physics/src/search.rs"]
pub mod search;

#[path = "../physics/src/geometry.rs"]
mod geometry;
#[path = "../physics/src/vina.rs"]
mod vina;
#[path = "../physics/src/topology.rs"]
pub mod topology;
#[path = "../physics/src/torsion.rs"]
pub mod torsion;

use geometry::{add, cone, cross, dot, explicit, length, scale, sub, Direction, Point};
use vina::{evaluate, Pair, Weights, RESCORE, SEARCH, STANDARD};

#[test]
fn distinct_weight_sets() {
    assert_eq!((SEARCH.intra, SEARCH.torsion_strain), (0.5, 0.5));
    assert_eq!((RESCORE.polar_env, RESCORE.elec_charged_scale), (-0.398679, 1.0));
    assert_eq!((STANDARD.hbond, STANDARD.intra), (-0.587439, 1.0));
}

fn close(x: f64, y: f64, tol: f64) {
    assert!((x-y).abs() < tol, "observed {x}, expected {y}, tolerance {tol}");
}

fn direction_gradients(f: fn(Point, Point, Point) -> Direction, p: [Point; 3]) {
    let w = f(p[0], p[1], p[2]);
    assert!(w.value > 0.0 && w.value < 1.0);
    let mut torque = [0.0; 3];
    let mut net = [0.0; 3];
    for i in 0..3 {
        torque = add(torque, cross(p[i], w.gradient[i]));
        net = add(net, w.gradient[i]);
        for axis in 0..3 {
            let at = |h: f64| {
                let mut q = p;
                q[i][axis] += h;
                f(q[0], q[1], q[2]).value
            };
            let h = 2.0e-6;
            close(w.gradient[i][axis], (at(h) - at(-h)) / (2.0*h), 2.0e-9);
        }
    }
    close(length(torque), 0.0, 1.0e-12);
    close(length(net), 0.0, 1.0e-12);
}

#[test]
fn all_angular_components_and_invariances() {
    let d = [0.2, -0.1, 0.3];
    let x = [1.2, -0.1, 0.3];
    for k in 0..40 {
        let theta = (k as f64) * 0.17;
        direction_gradients(explicit, [d, x, [1.6, 1.2*theta.cos()-0.1, 1.2*theta.sin()+0.3]]);
        direction_gradients(cone, [d, x, [1.6, 2.2*theta.cos()-0.1, 2.2*theta.sin()+0.3]]);
    }
}

#[test]
fn cone_matches_explicit_optimal_azimuth() {
    let d = [0.0; 3];
    let x = [1.1, 0.0, 0.0];
    let cb = -0.33380686_f64;
    let sb = (1.0 - cb*cb).sqrt();
    for k in 0..=120 {
        let angle = 0.026 * (k as f64);
        let a = [2.7*angle.cos(), 2.7*angle.sin(), 0.0];
        let best = cone(d, x, a).value;
        close(best, explicit(d, [cb, sb, 0.0], a).value, 2.0e-14);
        for step in 0..100 {
            let theta = 0.063 * (step as f64);
            let h = [cb, sb*theta.cos(), sb*theta.sin()];
            assert!(explicit(d, h, a).value <= best + 2.0e-14);
        }
    }
}

#[test]
fn polar_cone_pullback_and_collinearity() {
    let beta = (-0.33380686_f64).acos();
    let mut live = 0;
    let mut flat = 0;
    for r in [0.3, 1.05, 1.7, 2.1, 2.8, 3.4, 7.9] {
        for j in 1..180 {
            let angle = std::f64::consts::PI * j as f64 / 180.0;
            let (s,c) = (angle - beta).sin_cos();
            let h = (r*c - 1.0).hypot(r*s);
            let value = (r*c - 1.0)/(0.76604444*h);
            let (y,x) = angle.sin_cos();
            let unit = [x,y,0.0];
            let test = cone([0.0; 3], [1.0,0.0,0.0], scale(r,unit));
            close(test.value, value.clamp(0.0,1.0), 1e-13);
            if value <= 0.0 || value >= 1.0 {
                assert_eq!(test.gradient, [[0.0; 3]; 3]);
                flat += 1;
            } else {
                let fact = 1.0 / (0.76604444*h.powi(3));
                close(dot(test.gradient[2], unit), fact*r*s*s, 2e-12);
                close(dot(test.gradient[2], [-r*y,r*x,0.0]), fact*r*r*(c-r)*s, 2e-12);
                live += 1;
            }
        }
    }
    assert!(live > 100 && flat > 100);
    let axial = cone([0.0; 3], [1.0,0.0,0.0], [-3.4,0.0,0.0]);
    assert!(axial.value > 0.0 && axial.value < 1.0);
    assert_eq!(axial.gradient[1], [0.0; 3]);
    assert_eq!(axial.gradient[2][1..], [0.0; 2]);
}

#[test]
fn piecewise_radial_and_partial_derivatives() {
    let weights = Weights { elec: 0.21, arom_contact: -0.03, ..STANDARD };
    for t in 0..4 {
        let pair = Pair {
            radii: 3.5, hydrophobic: t % 2 == 1, hbond: t % 2 == 0,
            aromatic: t == 3, charges: if t < 2 { -0.46 } else { 0.31 },
        };
        for k in 0..800 {
            let r = 0.004 + 0.01*(k as f64);
            let v = evaluate(pair, weights, r, 0.63);
            let at = |h: f64| evaluate(pair, weights, r+h, 0.63).energy;
            let h = 1.0e-5;
            let diff = (at(-2.0*h)-8.0*at(-h)+8.0*at(h)-at(2.0*h))/(12.0*h);
            close(v.radial, diff, 1.0e-9);
            close(v.angular, evaluate(pair, weights, r, 1.0).energy -
                  evaluate(pair, weights, r, 0.0).energy, 1.0e-13);
        }
        close(evaluate(pair, weights, 8.0, 0.63).energy, 0.0, 1.0e-20);
    }
}

#[test]
fn h_y_counterexample_and_control() {
    let d = [0.0; 3];
    let pair = Pair { radii: 3.5, hydrophobic: false, hbond: true, aromatic: false, charges: 0.0 };
    for (a, expected) in [([1.6, 1.2, 0.0], -0.91193554), ([2.15, 2.1, 0.0], -0.744966388)] {
        let r = dot(sub(a, d), sub(a, d)).sqrt();
        let direction = |y: f64| explicit(d, [1.0, y, 0.0], a);
        let interaction = |y: f64| evaluate(pair, SEARCH, r, direction(y).value);
        let energy = |y: f64| {
            let u = interaction(y).energy;
            if u > 0.0 { 10.0 - 100.0 / (10.0 + u) } else { u }
        };
        let g = (1.0 - energy(0.0).max(0.0)/10.0).powi(2) *
                interaction(0.0).angular * direction(0.0).gradient[1][1];
        let fd = (energy(0.00001)-energy(-0.00001))/0.00002;
        println!("H_y analytic {g:.10}, finite difference {fd:.10}");
        close(g, fd, 1.0e-9);
        close(g, expected, 1.0e-6);
    }
}

#[test]
fn both_explicit_rays_use_the_strict_minimum() {
    let guard = 1.0e-6_f64;
    let far = [1., 0., 0.];
    let origin = [0.; 3];
    for (t, expected) in [(guard.next_down(), 0.), (guard, 1.), (guard.next_up(), 1.)] {
        let short = [-t, 0., 0.];
        for (donor, acceptor) in [(short, far), (far, short)] {
            let dir = explicit(donor, origin, acceptor);
            assert_eq!(dir.value, expected);
            assert_eq!(dir.gradient, [[0.; 3]; 3]);
        }
    }
}

#[test]
fn degenerate_geometry_and_saturated_limits() {
    let d = [0.0; 3];
    let h = [1.0, 0.0, 0.0];
    let a = [2.8, 0.0, 0.0];
    for w in [explicit(d, d, a), explicit(d, h, h), cone(d, d, a), cone(d, h, d),
              explicit(d, h, [1.0, 1.0, 0.0])] {
        assert_eq!(w.value, 0.0);
        assert_eq!(w.gradient, [[0.0; 3]; 3]);
    }
    let w = explicit(d, h, a);
    assert_eq!(w.value, 1.0);
    assert_eq!(w.gradient, [[0.0; 3]; 3]);
    assert_eq!(length(scale(2.0, h)), 2.0);
}

#[test]
fn threefold_rate_survives_rounded_peak_without_overflow() {
    let half = std::f64::consts::PI / 3.;
    let d = 2_f64.powi(-60);
    let p = torsion::Penalty { atoms: [0,1,2,3], kind: 1, tolerance: 0., share: 1. };
    assert_eq!(half - d, half);
    for sign in [-1., 1.] {
        assert_eq!(torsion::potential(p, sign*d), (1., -sign/half));
        assert_eq!(torsion::potential(p, sign*f64::from_bits(1)), (1., -sign/half));
        assert_eq!(torsion::potential(p, sign*0.), (1., 0.));
        let xyz = [[0.,1.,0.], [0.,0.,0.], [1.,0.,0.], [1.,1.,sign*d]];
        let mut g = [[0.; 3]; 4];
        assert_eq!(torsion::strain(&[p], &xyz, Some(&mut g), 0.5), 1.);
        assert_eq!(g[3][2], -sign*0.5/half);
        assert_eq!(g[3][1], d*0.5/half);
    }
    let near = torsion::Penalty { tolerance: f64::from_bits(half.to_bits()-1), ..p };
    let tiny = 2_f64.powi(-120);
    let width = half - near.tolerance;
    assert_eq!(width - tiny, width);
    let limit = 2_f64.powi(1020)*width;
    for share in [limit, f64::from_bits(limit.to_bits()+1), 2_f64.powi(1023)] {
        let (energy, rate) = torsion::potential(torsion::Penalty {share, ..near}, tiny);
        assert_eq!(energy, share);
        assert_eq!(rate, if share <= limit { -share/width } else { 0. });
    }
}

#[test]
fn threefold_corrected_stores_commit_together_or_keep_the_old_rate() {
    let half = std::f64::consts::PI / 3.;
    let p = torsion::Penalty { atoms: [0,1,2,3], kind: 1,
        tolerance: f64::from_bits(half.to_bits()-1), share: 2_f64.powi(968) };
    let apply = |left, right, sign, weight, field: &mut [[f64;3];4]| {
        let z = sign * right * 2_f64.powi(-120);
        let xyz = [[0.,left,0.], [0.,0.,0.], [1.,0.,0.], [1.,right,z]];
        assert_eq!(torsion::strain(&[p], &xyz, Some(field), weight), p.share);
    };
    for sign in [-1., 1.] {
        for (left, right) in [(1./32.,1.), (1.,1./32.)] {
            let mut field = [[7.;3];4];
            apply(left, right, sign, 0.5, &mut field);
            assert_eq!(field, [[7.;3];4]);
        }
        let mut prior = [[7.;3];4];
        prior[3][2] = -sign*f64::MAX;
        let mut field = prior;
        apply(1., 1., sign, 0.5, &mut field);
        assert_eq!(field, prior);
        let mut safe = [[0.;3];4];
        apply(1./16., 1., sign, 0.5, &mut safe);
        assert_eq!(safe[0][2], sign*2_f64.powi(1023));
        assert_eq!(safe[3][2], -sign*2_f64.powi(1019));
        let mut repeated = [[0.;3];4];
        for _ in 0..32 { apply(1., 1., sign, 0.5, &mut repeated); }
        assert_eq!(repeated[0][2], sign*31.*2_f64.powi(1019));
        assert_eq!(repeated[3][2], -sign*31.*2_f64.powi(1019));
    }
}

#[test]
fn threefold_recovery_must_agree_with_the_stored_geometry() {
    // PEAKDIR01, frame 3. The plane and its two nearest y neighbors
    // all give the same rounded atan2 sign. Only one has that exact sign.
    let e = 3. * 2_f64.powi(-30);
    let u = [-0.625 + 3.*e, 1.25 - e, 0.625 + e];
    let v = [0.875 - 2.*e, 0.75 + 3.*e, 0.875 + 5.*e];
    let d: [f64;3] = std::array::from_fn(|i| 2.*v[i] - u[i]);
    let p = torsion::Penalty { atoms: [0,1,2,3], kind: 1, tolerance: 0., share: 1. };
    for (y, side) in [(d[1],0), (d[1].next_up(),1), (d[1].next_down(),-1)] {
        let xyz = [u.map(|x| -x), [0.;3], v, [d[0],y,d[2]]];
        assert_eq!(cutoff::orientation(xyz[0],xyz[1],xyz[2],xyz[3]).unwrap().0, side);
        let mut g = [[0.;3];4];
        let mut total = 0.;
        let (_, rate, _) = torsion::strain_row(p, &xyz, Some(&mut g), 0.5, &mut total).unwrap();
        assert_eq!(total, 1.);
        if side == 0 {
            assert_eq!(rate.to_bits(), 0);
            assert_eq!(g, [[0.;3];4]);
        } else {
            assert_eq!(rate, -f64::from(side)/(std::f64::consts::PI/3.));
            assert!(g[3][2]*f64::from(side) > 0.1);
        }
    }
}

fn check_peak_sequence(peak_first: bool, left: f64, keep_peak: bool) {
    use std::f64::consts::PI;
    use torsion::{Penalty, strain};
    let d = 2_f64.powi(-60);
    let xyz = [[0., left, 0.], [0.; 3], [1., 0., 0.], [1., 1., d]];
    // The first width loses d, the second retains it. Both rates are
    // -2^1020 after recovery. The last ordinary row has the opposite rate.
    let h = PI / 3.;
    let peak = Penalty { atoms: [0,1,2,3], kind: 1, tolerance: h - 1., share: 2_f64.powi(1020) };
    let ramp = Penalty { tolerance: h - 2_f64.powi(-10), share: 2_f64.powi(1010), ..peak };
    let cancel = Penalty { kind: 0, tolerance: 0., share: (PI / 2.) * peak.share, ..peak };
    let rows = if peak_first { [peak, ramp, cancel] } else { [ramp, peak, cancel] };
    let mut prefix = [[0.; 3]; 4];
    let mut final_field = prefix;
    let subtotal = strain(&rows[..2], &xyz, Some(&mut prefix), 0.5);
    let total = strain(&rows, &xyz, Some(&mut final_field), 0.5);
    let ramp_energy = ramp.share * (1. - 2_f64.powi(-50));
    assert_eq!(subtotal, peak.share + ramp_energy);
    assert_eq!(total, subtotal + 2_f64.powi(960));
    // At this frame the A/B z derivatives are -1/left and +1/left.
    // The C/D writes check that a rollback covers the whole recovered row.
    let field = |rows: f64| {
        let s = rows * 2_f64.powi(1019);
        [[0., 0., s / left], [0., 0., -s / left], [0., -d*s, s], [0., d*s, -s]]
    };
    let retained = if keep_peak { 1. } else { 0. };
    assert_eq!((prefix, final_field), (field(1. + retained), field(retained)));
}

#[test]
fn threefold_recovery_before_an_overflowing_ordinary_write() {
    check_peak_sequence(true, 1./16., false);
}

#[test]
fn threefold_recovery_after_an_ordinary_write_must_roll_back_all_sites() {
    check_peak_sequence(false, 1./16., false);
}

#[test]
fn threefold_finite_sequences_retain_the_correction_in_both_orders() {
    for peak_first in [false, true] {
        check_peak_sequence(peak_first, 1./8., true);
    }
}

#[test]
fn large_strain_share_has_finite_ramp_energy() {
    // Exact ratio 5/6. The two individually representable results must
    // not depend on an intermediate 1.25 * MAX being representable.
    let (_, _, e, rate, _) = strain_ramp(1.25, false, 1.5, 0., f64::MAX, true);
    assert!(e.is_finite());
    assert!((e / f64::MAX - 5. / 6.).abs() < 2e-16);
    assert_eq!(rate, f64::MAX / 1.5);
    let p = torsion::Penalty { atoms: [0, 1, 2, 3], kind: 0, tolerance: 0., share: f64::MAX };
    let (energy, derivative) = torsion::potential(p, 1.25);
    assert!(energy.is_finite() && derivative.is_finite());
    assert!((energy / f64::MAX - 2.5 / std::f64::consts::PI).abs() < 2e-16);
}

#[test]
fn finite_strain_product_preserves_rounded_subtotal() {
    let d = f64::EPSILON;
    let b = f64::from_bits(0x7fe0000000000000);
    let (_, _, term, _, _) = strain_ramp(1.25, false, 1.25 + 4. * d, 0., (1. + 10. * d) * b, true);
    // Multiplication first rounds the product to (1.25 + 12d) B.
    // Division first adds one ulp to the term and overflows the sum.
    assert_eq!(term, (1. + 6. * d) * b);
    assert_eq!(accumulate((1. - 7.5 * d) * b, term), (2. - 2. * d) * b);
}

#[test]
fn strain_wells_cusps_and_mirrors() {
    // Full period 4, tolerance 1/2, width 3/2 and share 3.
    for (dist, negative, planar, expected) in [
        (0., false, true, (0., 0.)), (0., true, false, (3., 0.)),
        (0.5, false, true, (0., 0.)), (1.5, true, false, (0., 0.)),
        (1., false, true, (1., 2.)), (1., true, true, (1., -2.)),
        (1., false, false, (1., -2.)), (1., true, false, (1., 2.)),
        (2., false, true, (3., 0.)), (2., true, false, (0., 0.)),
    ] {
        let (width, height, e, rate, check) = strain_ramp(dist, negative, 2., 0.5, 3., planar);
        assert_eq!(width, 1.5);
        assert_eq!(height, if planar { dist - 0.5 } else { 1.5 - dist });
        assert_eq!(check, 1.5 * height);
        assert_eq!((e, rate), expected);
    }
    // A positive represented distance can still round to the top plateau.
    let d = 2.0f64.powi(-55);
    assert_eq!(strain_ramp(d, false, 2., 0.5, 3., false), (1.5, 1.5, 3., 0., 2.25));
}

#[test]
fn strain_subtotal_is_distinct_from_weighting_every_row() {
    let prior = 1.0;
    let term = 2.0f64.powi(-52);
    let pair = accumulate(term, term);
    let (weighted, total) = strain_finish(prior, 0.5, pair);
    assert_eq!(weighted, term);
    assert_eq!(total.to_bits(), 1.0f64.to_bits() + 1);
    assert_eq!(accumulate(accumulate(prior, term * 0.5), term * 0.5), prior);

    let (factor, dx, dy, dz, x, y, z) = strain_write(0.5, -3., 4., -2., 8., 1., -5., 3.);
    assert_eq!((factor, dx, dy, dz), (-1.5, -6., 3., -12.));
    assert_eq!((x, y, z), (-5., -2., -9.));
}

#[test]
fn dihedral_frame_obeys_site_order_and_strict_thresholds() {
    let (u, v, w, a, b, squares, skip) = dihedral_frame(
        1., 2., 3., 3., 5., 7., 2., 7., 10., 6., 4., 15.);
    assert_eq!(u, (2., 3., 4.));
    assert_eq!(v, (-1., 2., 3.));
    assert_eq!(w, (4., -3., 5.));
    assert_eq!(a, (1., -10., 7.));
    assert_eq!(b, (19., 17., -5.));
    assert_eq!(squares, (14., 150., 675.));
    assert!(!skip);
    let q = [[1., 2., 3.], [3., 5., 7.], [2., 7., 10.], [6., 4., 15.]];
    let (phi, _) = torsion::dihedral(q).unwrap();
    close(phi, (69. * 14_f64.sqrt()).atan2(-186.), 1e-14);

    // The square sum at scale one rounds exactly to the stored threshold.
    // Each setup keeps the other two arms of the guard inactive.
    for scale in [0.5, 1., 2.] {
        let (y, z) = (6e-9 * scale, 8e-9 * scale);
        let left = dihedral_frame(0., y, z, 0., 0., 0., 1., 0., 0., 1., 0., 1.);
        let right = dihedral_frame(0., 1., 0., 0., 0., 0., 1., 0., 0., 1., y, z);
        let axis = dihedral_frame(3., 0., 0., 0., 0., 0., 0., y, z, 3., y, z);
        for (q, skipped) in [(axis.5.0, axis.6), (left.5.1, left.6), (right.5.2, right.6)] {
            assert_eq!(q, 1e-16 * scale * scale);
            assert_eq!(skipped, scale < 1.);
        }
        for sites in [
            [[0., y, z], [0.; 3], [1., 0., 0.], [1., 0., 1.]],
            [[0., 1., 0.], [0.; 3], [1., 0., 0.], [1., y, z]],
            [[3., 0., 0.], [0.; 3], [0., y, z], [3., y, z]],
        ] {
            assert_eq!(torsion::dihedral(sites).is_none(), scale < 1.);
        }
    }
}

#[test]
fn dihedral_jacobian_matches_projected_rays_in_every_coordinate() {
    use geometry::{cross, dot, scale, sub};
    // Independent angle from the two rays projected off the central axis.
    let angle = |q: [[f64; 3]; 4]| {
        let v = sub(q[2], q[1]);
        let n = scale(1.0 / dot(v, v).sqrt(), v);
        let reject = |r| sub(r, scale(dot(r, n), n));
        let p = reject(sub(q[0], q[1]));
        let r = reject(sub(q[3], q[2]));
        dot(n, cross(p, r)).atan2(dot(p, r))
    };
    let q = [[1., 2., 3.], [3., 5., 7.], [2., 7., 10.], [6., 4., 15.]];
    let (l, head, tail, alpha, beta, first, last, _, mid_b, mid_c) =
        dihedral_jacobian(14., 150., 675., 16., 5., 1., -10., 7., 19., 17., -5.);
    assert_eq!((l, head, tail, alpha, beta),
               (14_f64.sqrt(), -l/150., l/675., 16./14., 5./14.));
    let (phi, jac) = torsion::dihedral(q).unwrap();
    close(phi, angle(q), 1e-14);
    for (j, row) in [first, mid_b, mid_c, last].into_iter().enumerate() {
        for (axis, value) in [row.0, row.1, row.2].into_iter().enumerate() {
            assert_eq!(value.to_bits(), jac[j][axis].to_bits());
            for h in [1e-5, 5e-6] {
                let mut plus = q;
                let mut minus = q;
                plus[j][axis] += h;
                minus[j][axis] -= h;
                close(value, (angle(plus) - angle(minus)) / (2. * h), 2e-9);
            }
        }
    }
}

#[test]
fn strain_periodicity_and_cartesian_components() {
    use torsion::{dihedral, potential, strain, Penalty};
    let xyz = [[0.2, 1.4, 0.3], [0.1, 0.3, 0.4], [1.1, 0.6, 0.4], [0.9, 1.8, 1.5]];
    let phi = dihedral(xyz).unwrap().0;
    assert!(dihedral([[0.0; 3]; 4]).is_none());
    for kind in 0..3 {
        let p = Penalty { atoms: [0,1,2,3], kind, tolerance: 0.12, share: 0.5 };
        let period = std::f64::consts::PI * [1.0, 2.0/3.0, 2.0][kind as usize];
        close(potential(p, phi).0, potential(p, phi+period).0, 1.0e-14);
        let mut gradient = [[0.0; 3]; 4];
        let factor = 0.43;
        let e = strain(&[p], &xyz, Some(&mut gradient), factor);
        close(e, potential(p, phi).0, 1.0e-14);
        assert!(length(gradient[0]) > 0.001);
        for i in 0..4 {
            for j in 0..3 {
                let at = |h: f64| {
                    let mut x = xyz;
                    x[i][j] += h;
                    factor * strain(&[p], &x, None, factor)
                };
                close(gradient[i][j], (at(1.0e-6)-at(-1.0e-6))/2.0e-6, 3.0e-9);
            }
        }
    }
}

#[test]
fn exclusions_and_rigid_axis() {
    use topology::{Atom, neighbors, internal_pairs, sites, Torsion};
    let carbon = Atom { element: 6, kind: 2, formal: 0, partial: 0.0, aromatic: false };
    assert!(neighbors(2, &[(0, 1), (1, 0)]).is_err());
    assert!(neighbors(2, &[(0, 2)]).is_err());
    let nb = neighbors(7, &[(0,1), (1,2), (2,3), (3,4), (4,5), (5,6)]).unwrap();
    let s = sites(&[carbon; 7], &[[0.0; 3]; 7], &nb, topology::Environment::Ligand).unwrap();
    let t = Torsion { atoms: [1,2,3,4], start: 0.0, ranges: vec![], mobile: vec![3,4,5,6] };
    assert!(t.in_search(&s));
    assert_eq!(internal_pairs(&s, &[], &nb, &[]).unwrap().len(), 0);
    assert_eq!(internal_pairs(&s, &[t], &nb, &[]).unwrap(),
               [(0,4), (0,5), (0,6), (1,5), (1,6)]);
}

#[test]
fn charge_groups_and_hydrogen_unification() {
    use topology::{Atom, neighbors, sites};
    let carbon = Atom { element: 6, kind: 3, formal: 0, partial: 0.1, aromatic: false };
    let o = Atom { element: 8, kind: 10, formal: 0, partial: -0.6, aromatic: false };
    let h = Atom { element: 1, kind: 0, formal: 0, partial: 0.1, aromatic: false };
    let nb = neighbors(4, &[(0,1), (0,2), (0,3)]).unwrap();
    let s = sites(&[carbon, o, Atom { formal: -1, ..o }, h],
                  &[[0.0; 3]; 4], &nb, topology::Environment::Ligand).unwrap();
    assert!(s[1].charged && s[2].charged && !s[1].polar);
    assert_eq!(s[0].charge, 0.2);
    close(s.iter().map(|v| v.charge).sum(), -1.0, 1e-12);
}

#[test]
fn ligand_cone_axis_is_independent_of_bond_table_order() {
    use topology::{Atom, neighbors, sites, Environment};
    let c = Atom { element: 6, kind: 3, partial: 0.0, formal: 0, aromatic: false };
    let n = Atom { element: 7, kind: 5, formal: 1, ..c };
    let h = Atom { element: 1, kind: 0, ..c };
    let atoms = [n, c, c, h, h, c];
    let x = [[0.0; 3], [1.534,0.0,0.0], [0.0,1.526,0.0], [0.0,0.0,1.0],
             [0.0,0.0,-1.0], [1.3,0.0,0.0]];
    let mut bonds = [(0,1), (0,2), (0,3), (0,4)];
    for _ in 0..2 {
        let nb = neighbors(6, &bonds).unwrap();
        let s = sites(&atoms, &x, &nb, Environment::Ligand).unwrap();
        assert_eq!(s[0].antecedent, Some(2));
        assert_eq!(s[0].hydrogens, [3,4]);
        bonds.reverse();
    }
}

#[test]
fn grid_checks_scaled_word_before_the_half_tick_shift() {
    let edge = 4294.96729475;
    let (scaled, shifted) = shifted_tick(edge, 0.0);
    assert!(scaled <= u32::MAX as f64 && shifted > u32::MAX as f64);
    assert_eq!(shifted as u32, u32::MAX);
    let pocket = score::Pocket { low: [8.0; 3], high: [edge - 8.0, 9.0, 9.0] };
    let xyz = [[edge, 8.0, 8.0]];
    let g = grid::Grid::build(pocket, &xyz, &[0]).unwrap();
    assert_eq!(g.lookup(xyz[0]), Some(&[0][..]));
    assert_eq!(g.lookup([4294.96729525, 8.0, 8.0]), None);
}

#[test]
fn grid_volume_of_two_to_the_32_falls_back_before_allocation() {
    // Every endpoint fits in u32 ticks. A 32-bit cell product would wrap to zero.
    let pocket = score::Pocket { low: [0.0; 3], high: [4080.0, 4080.0, 2032.0] };
    assert_eq!([4_096_000_000, 4_096_000_000, 2_048_000_000].map(|x| grid_cell(x) + 1),
               [2048, 2048, 1024]);
    assert!(grid::Grid::build(pocket, &[], &[]).is_none());
}

#[test]
fn grid_candidate_changes_before_the_strict_cutoff() {
    let pocket = score::Pocket { low: [8.; 3], high: [9.; 3] };
    let query = [2. + 2.0_f64.powi(-20), 8., 8.];
    let site = [10. + 2.0_f64.powi(-17), 8., 8.];
    // The correct query tick is 2_000_001. Truncating before adding
    // half a tick changes the query cell from 1 to 0, beyond the window.
    let grid = grid::Grid::build(pocket, &[site], &[0]).unwrap();
    assert_eq!(grid.lookup(query), Some(&[0_usize][..]));
    assert_eq!(grid.lookup([2., 8., 8.]), Some(&[][..]));
    let delta = sub(query, site);
    assert!(!cutoff::inside(query, site, dot(delta, delta)));
}

#[test]
fn noncubic_grid_keeps_long_axis_candidates_and_contact() {
    // Shape (11,16,9). The query's y cell 11 is beyond the last x cell.
    // Receptor 1 reaches the padded raster but only 2 is within 8 angstrom.
    let batch = input::parse("RD3 8 8 8 13 24 9 1
        3 0 0 0 0
        4.000002 23 8 6 0 2 0 0
        4.000004 23 8 6 0 2 0 0
        12.5 22 8 6 0 2 0 0
        1 1 0 0 0 0 12.5 23 8 6 0 2 0 0 0 0 0").unwrap();
    let rec = &batch.receptor;
    let xyz = &batch.inputs[0].xyz;
    assert_eq!(rec.heavy, [0, 1, 2]);
    let search = objective::Search { weights: SEARCH, ..isolated_cartesian(&batch) };
    let mut visits = Vec::new();
    let mut routes = Vec::new();
    search.cartesian_observed(xyz, &mut [[f64::NAN; 3]],
        |internal, i, j| visits.push((internal, i, j)), |i, indexed, _, _| routes.push((i, indexed)));
    assert_eq!(routes, [(0, true)]);
    assert_eq!(visits, [(false, 0, 2)]);
    assert_eq!(rec.grid.as_ref().unwrap().lookup(xyz[0]), Some(&[1, 2][..]));
    assert_eq!(rec.candidates(xyz[0]), &[1, 2]);
}

#[test]
fn grid_row_distinguishes_missing_endpoint_from_successful_empty_bucket() {
    let pocket = score::Pocket { low: [8.; 3], high: [9.; 3] };
    let xyz = vec![[10. + 2.0_f64.powi(-17), 8., 8.]];
    let heavy = vec![0];
    let grid = grid::Grid::build(pocket, &xyz, &heavy);
    // candidate_row reads only the grid and the original roster.
    let mut rec = score::Receptor { sites: vec![], xyz, heavy, pocket, grid };
    let q = [2., 8., 8.];
    assert_eq!(rec.candidate_row(q), (&[][..], true));
    assert_eq!(rec.candidate_row([-1., 8., 8.]), (&[0][..], false));
    assert_eq!(rec.candidate_row(q), (&[][..], true));
    rec.grid = None;
    assert_eq!(rec.candidate_row(q), (&[0][..], false));
    assert!(grid::Grid::build(pocket, &rec.xyz, &[1]).is_none());
    assert!(grid::Grid::build(pocket, &rec.xyz, &[0, 1]).is_none());
    // Only one axis overflows. A saturated endpoint would fit in the
    // allocation limit, so the volume guard cannot mask a missed check.
    let wide = score::Pocket { low: [8.; 3], high: [4300., 9., 9.] };
    assert!(grid::Grid::build(wide, &rec.xyz, &rec.heavy).is_none());
}

#[test]
fn contact_flags_exhaust_all_site_markings() {
    // The low two bits are independent hydrophobic and aromatic marks.
    // The high two encode none, donor, acceptor or both. The role table
    // lists compatible ordered pairs without using the kernel expression.
    let carbon = "1 0 0 0 0  0 0 0 6 0 2 0 0";
    let mut inter = cartesian_batch("1 0 0 0 0  2 0 0 6 0 2 0 0", carbon);
    let mut intra = cartesian_batch("1 0 0 0 0  20 0 0 6 0 2 0 0",
        "2 0 0 0 0  0 0 0 6 0 2 0 0  2 0 0 6 0 2 0 0");
    intra.inputs[0].ligand.pairs = vec![(0, 1)];
    let template = inter.receptor.sites[0].clone();
    let marked = |bits: u8| {
        let mut site = template.clone();
        site.hydrophobic = bits & 1 != 0;
        site.aromatic = bits & 2 != 0;
        site.donor = bits & 4 != 0;
        site.acceptor = bits & 8 != 0;
        site
    };
    let mut counts = [0; 3];
    for l in 0..16 {
        for r in 0..16 {
            let x = marked(l);
            let y = marked(r);
            let bond = matches!((l >> 2, r >> 2), (1, 2 | 3) | (2, 1 | 3) | (3, 1 | 2 | 3));
            let expected = (l & r & 1 != 0, l & r & 2 != 0, bond);
            let actual = x.contact_flags(&y);
            assert_eq!(actual, expected, "left={l}, right={r}");
            assert_eq!(y.contact_flags(&x), expected, "reversed left={l}, right={r}");
            let pair = x.interaction(&y, 1.);
            assert_eq!((pair.hydrophobic, pair.aromatic, pair.hbond), expected);
            counts[0] += u32::from(actual.0);
            counts[1] += u32::from(actual.1);
            counts[2] += u32::from(actual.2);

            // At 2 Å both switches are flat at one. Distinct negative weights
            // isolate both contributions without curl or an angular correction.
            inter.inputs[0].ligand.sites[0] = x.clone();
            inter.receptor.sites[0] = y.clone();
            intra.inputs[0].ligand.sites[0] = x;
            intra.inputs[0].ligand.sites[1] = y;
            let target = -f64::from(u8::from(expected.0) + 2 * u8::from(bond));
            for (internal, fixture) in [(false, &inter), (true, &intra)] {
                let mut obj = isolated_cartesian(fixture);
                obj.angular = false;
                obj.weights.hydrophobic = -1.;
                obj.weights.hbond = -2.;
                obj.weights.intra = 1.;
                let xyz = &fixture.inputs[0].xyz;
                let mut gradient = vec![[f64::NAN; 3]; xyz.len()];
                let mut visits = Vec::new();
                let energy = obj.cartesian_observed(xyz, &mut gradient,
                    |inside, i, j| visits.push((inside, i, j)), |_, _, _, _| {});
                assert_eq!(visits, [(internal, 0, usize::from(internal))]);
                assert_eq!(energy, target, "left={l}, right={r}, internal={internal}");
                assert_eq!(gradient, vec![[0.; 3]; xyz.len()]);
            }
        }
    }
    assert_eq!(counts, [64, 64, 112]);
}

#[test]
fn pocket_axis_agrees_with_the_original_closed_interval() {
    for (low, high) in [
        (8.0_f64, 9.0), (-10., -8.), (-8., 8.),
        (2.0_f64.powi(-51), 2.0_f64.powi(-50)),
        (-16384., 16384.), (-f64::MAX, f64::MAX),
        (f64::NAN, 1.), (0., f64::NAN), (20., -20.),
    ] {
        let lo = low - 8.;
        let hi = high + 8.;
        for v in [lo.next_down(), lo, lo.next_up(), hi.next_down(), hi, hi.next_up(),
                  -0., 0., -f64::from_bits(1), f64::from_bits(1),
                  f64::NEG_INFINITY, f64::INFINITY, f64::NAN] {
            assert_eq!(pocket_axis(low, high, v), lo <= v && v <= hi,
                       "low={low:?}, high={high:?}, x={v:?}");
        }
    }
    // The lower bound rounds down to -8. Moving the 8 across <= excludes this point.
    let small = 2.0_f64.powi(-51);
    assert!(pocket_axis(small, 1., -8.));
    assert!(small > -8.0 + 8.0);
}

#[test]
fn pocket_membership_matches_the_previous_three_axis_filter() {
    let pocket = score::Pocket { low: [8., -3., -11.], high: [9., 4., -8.] };
    let mut point = [1., 0., -1.];
    for axis in 0..3 {
        let lo = pocket.low[axis] - 8.;
        let hi = pocket.high[axis] + 8.;
        let other = point[axis];
        for value in [lo.next_down(), lo, lo.next_up(), hi.next_down(), hi, hi.next_up(),
                      -0., 0., f64::NAN] {
            point[axis] = value;
            let expected = (0..3).all(|j| pocket.low[j]-8.0 <= point[j] && point[j] <= pocket.high[j]+8.0);
            assert_eq!(pocket.contains_receptor(point), expected, "{point:?}");
        }
        point[axis] = other;
    }
}

#[test]
fn pocket_roster_preserves_original_indices_and_distinct_coincident_atoms() {
    // The fixture's unpadded pocket is [-4,4]^3. One hydrogen and one
    // carbon just outside the upper plane must not enter the heavy list.
    let rec = "5 0 0 0 0  0 0 0 1 0 0 0 0  12.000000000000002 0 0 6 0 2 0 0  \
               12 0 0 6 0 2 0 0   12 0 0 6 0 2 0 0   -12 0 0 6 0 2 0 0";
    let batch = cartesian_batch(rec, "1 0 0 0 0  4 0 0 6 0 2 0 0");
    let receptor = batch.receptor;
    assert_eq!(receptor.heavy, [2, 3, 4]);
    assert_eq!(receptor.candidate_row([12., 0., 0.]), (&[2, 3][..], true));
    assert_eq!(receptor.candidate_row([-12., 0., 0.]), (&[4][..], true));
    // A missing query returns the full original roster, including the last ID.
    let (ids, hit) = receptor.candidate_row([-13., 0., 0.]);
    assert!(!hit);
    assert_eq!(ids, &[2, 3, 4]);
    assert!(ids.iter().all(|&j| j < receptor.xyz.len() && j < receptor.sites.len()));
}

#[test]
fn grid_cutoff_ties_across_four_cells() {
    let pocket = score::Pocket { low: [8.; 3], high: [9.; 3] };
    let query = [10., 8., 8.];
    let xyz = [2.0f64.next_down(), 2., 2.0f64.next_up()].map(|x| [x, 8., 8.]);
    let grid = grid::Grid::build(pocket, &xyz, &[0, 1, 2]).unwrap();
    let ids = grid.lookup(query).expect("exercise a real grid row");
    assert_eq!(ids, &[0, 1, 2]);
    // The exact x distances straddle 8. All subtract to the same rounded 8.
    for &i in ids {
        let v = sub(query, xyz[i]);
        let d2 = dot(v, v);
        assert_eq!(d2, 64.);
        assert_eq!(cutoff::inside(query, xyz[i], d2), i == 2);
    }
}

#[test]
fn grid_tick_checks_before_the_shift_and_casts_after_it() {
    let a = 18014398505.0 / 4194304.0;
    let (u, z) = shifted_tick(a, 0.);
    assert!(z > 4294967295.);
    assert_eq!(grid_index(u, z), (true, u32::MAX));
    let (u, z) = shifted_tick(1.0 / 128., 0.);
    assert_eq!(grid_index(u, z), (true, 7813));
    assert_eq!(grid_index(-0., 0.5), (true, 0));
    for value in [-f64::from_bits(1), f64::NAN, f64::INFINITY, 4294967295.0f64.next_up()] {
        assert!(!grid_index(value, value + 0.5).0);
    }
}

#[test]
fn ordered_grid_on_cutoffs_rounding_boundaries_and_repeated_atoms() {
    let mut xyz = Vec::new();
    for i in 0..16 {
        let x = (i as f64) * 4.0 * 2.000001;
        for eps in [-0.00000050001, -0.0000005, -1e-12, 0.0, 1e-12, 0.0000005, 0.00000050001] {
            for j in 0..3 {
                let mut p = [42.25; 3];
                p[j] = (x + eps).max(0.0);
                xyz.push(p);
            }
        }
    }
    let pocket = score::Pocket { low: [8.0; 3], high: [120.0; 3] };
    let mut ids: Vec<_> = (0..xyz.len()).rev().collect();
    ids.extend([30, 66, 30, 6]);
    let grid = grid::Grid::build(pocket, &xyz, &ids).unwrap();
    let mut reduced = false;
    for &x in &xyz {
        for d in [0.0, 7.999999999999999, 8.0, 8.000000000000002, 4.62] {
            for axis in 0..3 {
                let mut p = x;
                p[axis] += d;
                let narrow = |c: &[usize]| c.iter().copied().filter(|&i| {
                    let dx = sub(xyz[i], p);
                    dot(dx, dx) < 64.0
                }).collect::<Vec<_>>();
                let list = grid.lookup(p).unwrap_or(&ids);
                reduced |= list.len() < ids.len();
                assert_eq!(narrow(list), narrow(&ids));
            }
        }
    }
    assert!(reduced);
    assert!(grid.lookup([-1.0; 3]).is_none());
    assert!(grid.lookup([f64::INFINITY; 3]).is_none());
    assert!(grid::Grid::build(score::Pocket { high: [5000.0; 3], ..pocket }, &xyz, &ids).is_none());
}

const GRADIENT_INPUT: &str = "RD3 -4 -4 -4 4 4 4 1
        4 1 0 0 0
        1.6 1.2 0 8 -0.3 10 0 0
        2.28 -1.77 -0.1 7 -0.2 5 0 0
        2.24 -0.83 0.2 1 0.2 0 0 0
        -1.22 2.63 1.66 6 0.3 2 0 1
        1 2
        1
        7 5 1 0 1
        0 0 0 7 -0.2 5 0 0
        1 0 0 1 0.1 0 0 0
        -0.41 0.23 1.11 6 0.1 2 0 1
        -0.55 -1.3 1.04 8 -0.3 11 0 0
        -1.32 -1.77 0.76 1 0.3 0 0 0
        0.44 -1.33 2.71 8 -0.2 10 0 0
        0.2 1.05 4.53 6 0.2 2 0 1
        0 1 0 2 2 3 3 4 2 5
        1 0 2 3 0.12 4 2 3 4 5 1 -1 1
        1 0 2 3 2 0 1
        3 1
        0 -0.3 0.3 0.2 -0.4 1
        1 1.1 0.23 0.5 0.53 0.7
        0 0.2 0.5 0.23 0.55 1.2
        5 0 2 3 5 6 0.2 -0.3 1.4 0.2 0.7 0.8 1.3
        0";

fn gradient_fixture() -> input::Batch {
    input::parse(GRADIENT_INPUT).unwrap()
}

#[test]
fn ordinary_search_keeps_only_one_winner_per_chain() {
    // No merging or truncation. Seven randomized chains must supply seven poses.
    for workers in [1, 3] {
        let request = format!(
            "DOCK3 {workers} 77237 7 10 2 0 1 0 0 1000000 20 20 0 0 0 no 30 3 1 0 0 0 0 0\n{GRADIENT_INPUT}"
        );
        let mut out = Vec::new();
        pipeline::run(&request, &mut out).unwrap();
        assert_eq!(std::str::from_utf8(&out).unwrap().lines().next(), Some("poses 0 7"));
    }
}

fn hydroxyl(aromatic: bool) -> input::Batch {
    input::parse(&format!("RD3 -4 -4 -4 4 4 4 1
        1 0 0 0 0
        0.92 2.6 0 8 -0.3 10 0 0
        1
        5 4 0 0 0
        -1.4 0 0 6 0 2 0 {}
        0 0 0 8 -0.1 11 0 0
        0.32 -0.91 0 1 0.1 0 0 0
        -2.15 1.21 0 6 0 2 0 1
        -3.24 1.21 0 1 0 0 0 0
        0 1 1 2 0 3 3 4
        0 0 0", aromatic as usize)).unwrap()
}

#[test]
fn cavity_shell_uses_only_the_supplied_coordinate_pair() {
    let origin = [0.0; 3];
    assert_eq!(cutoff::shell(origin, origin), -11);
    assert_eq!(cutoff::shell([3.5, 0.0, 0.0], origin), 1);
    assert_eq!(cutoff::shell([8.0, 0.0, 0.0], origin), 0);
}

#[test]
fn cavity_counts_the_exact_inner_and_outer_spheres() {
    use objective::{Bias, Search, RING};
    use score::{Pocket, Receptor};
    let batch = hydroxyl(false);
    let lig = &batch.inputs[0].ligand;
    let pocket = Pocket { low: [-12.0;3], high: [12.0;3] };
    let tiny = f64::from_bits(1);
    let mut observed = Vec::new();
    for shift in [tiny, 0.0, -tiny] {
        let mut rec = Receptor { sites: vec![lig.sites[0].clone()], xyz: vec![[shift,0.0,0.0]],
            heavy: vec![0], pocket, grid: None };
        rec.grid = grid::Grid::build(pocket, &rec.xyz, &rec.heavy);
        let grid = rec.grid.as_ref().expect("small pocket must exercise the grid");
        for probe in [[3.5, 0.0, 0.0], [8.0, 0.0, 0.0]] {
            assert!(grid.lookup(probe).is_some());
        }
        let obj = Search { rec: &rec, lig, weights: SEARCH, angular: false, inner: None,
            anchors: &[], rings: &[], ring_weights: RING, bias: Bias::Off };
        observed.push((obj.cavity_score([3.5,0.0,0.0]), obj.cavity_score([8.,0.,0.])));
    }
    assert_eq!(observed, [(-11,1), (1,0), (1,0)]);
}

#[test]
fn strict_contact_survives_both_rounding_directions() {
    use score::{Ligand, Pocket, Receptor, rescore};
    use objective::{Bias, Search, RING};
    let atom = hydroxyl(false).inputs[0].ligand.sites[0].clone();
    let z = f64::from_bits(2.0f64.powi(-51).to_bits()-1);
    for (p,q,hit) in [
        ([8.0,0.0,0.0], [2.0f64.powi(-53),0.0,0.0], true),
        ([4.0,48.0f64.sqrt(),0.0], [-z,-z,0.0], false),
        ([8.0,0.0,0.0], [0.0;3], false),
        ([8.0,0.0,0.0], [f64::from_bits(1),0.0,0.0], true),
    ] {
        for intra in [false, true] {
            let pocket = Pocket { low: [-12.0;3], high: [12.0;3] };
            let mut rec = Receptor { sites: vec![atom.clone()], xyz: vec![q],
                heavy: if intra { vec![] } else { vec![0] }, pocket, grid: None };
            rec.grid = grid::Grid::build(pocket, &rec.xyz, &rec.heavy);
            let lig = Ligand { sites: vec![atom.clone(); if intra { 2 } else { 1 }],
                pairs: if intra { vec![(0,1)] } else { vec![] }, penalties: vec![], torsion_count: 0 };
            let xyz = if intra { vec![p,q] } else { vec![p] };
            let energies = rescore(&rec, &lig, &xyz, STANDARD, false);
            let obj = Search { rec: &rec, lig: &lig, weights: SEARCH, angular: false, inner: None,
                               anchors: &[], rings: &[], ring_weights: RING, bias: Bias::Off };
            let mut g = vec![[0.0;3]; xyz.len()];
            let energy = obj.cartesian(&xyz, &mut g);
            assert_eq!(energies.score() < 0., hit, "rescore {p:?} {q:?} {intra}");
            assert_eq!(energy < 0., hit, "search {p:?} {q:?} {intra}");
            assert_eq!(dot(g[0],g[0]) > 0., hit);
        }
    }
}

#[test]
fn phenol_flip_preserves_heavy_atoms_and_bonds_and_rejects_clashes() {
    let batch = hydroxyl(true);
    let item = &batch.inputs[0];
    let mut x = item.xyz.clone();
    let a = batch.receptor.xyz[0];
    assert_eq!(explicit(x[1], x[2], a).value, 0.0);
    assert_eq!(hydrogen::place(item, &batch.receptor, &mut x), 1);
    assert_eq!(explicit(x[1], x[2], a).value, 1.0);
    for j in [0,1,3,4] { assert_eq!(x[j], item.xyz[j]); }
    close(length(x[2]), length(item.xyz[2]), 1e-14);
    close(x[2][0], 0.32, 1e-14);
    assert_eq!(hydrogen::place(item, &batch.receptor, &mut x), 0);
    let mut clash = item.xyz.clone();
    clash[4] = x[2];
    assert_eq!(hydrogen::place(item, &batch.receptor, &mut clash), 0);
    assert_eq!(clash[2], item.xyz[2]);
    let locked = hydroxyl(false);
    let mol = &locked.inputs[0];
    assert_eq!(hydrogen::place(mol, &locked.receptor, &mut mol.xyz.clone()), 0);
}

#[test]
fn hydroxyl_turn_follows_azimuth_and_excludes_shared_hydrogen() {
    let mut batch = input::parse("RD3 -4 -4 -4 4 4 4 1
        1 0 0 0 0
        0.92 0 2.6 8 -0.3 10 0 0
        1
        3 2 0 0 0
        -1.4 0 0 6 0 2 0 0
        0 0 0 8 -0.1 11 0 0
        0.32 -0.91 0 1 0.1 0 0 0
        0 1 1 2
        0 0 0").unwrap();
    let item = &mut batch.inputs[0];
    let mut x = item.xyz.clone();
    assert_eq!(hydrogen::place(item, &batch.receptor, &mut x), 1);
    close(length(sub(x[2], [0.32,0.0,0.91])), 0.0, 1e-14);
    item.neighbors[2].push(0);
    assert_eq!(hydrogen::place(item, &batch.receptor, &mut item.xyz.clone()), 0);
}

#[test]
fn chain_prefixes_keep_the_lowest_evaluated_pose() {
    use objective::{Search, Bias, RING};
    use search::{Local, Schedule};
    use pose::Pose;
    let batch = gradient_fixture();
    let item = &batch.inputs[0];
    assert_eq!(item.rotations.len(), 1);
    assert_eq!(item.rotations[0].ranges, vec![(-1.0, 1.0)]);
    let obj = Search { rec: &batch.receptor, lig: &item.ligand, anchors: &item.anchors,
        weights: SEARCH, angular: true, inner: None, rings: &item.rings, ring_weights: RING,
        bias: Bias::Off };
    let base = Pose::initial(&item.xyz, &item.rotations);
    let mut g = vec![[0.0; 3]; item.xyz.len()];
    for randomize in [true, false] {
        for local_steps in [0, 5] {
            for index in 0..4 {
                let mut lowest = if randomize { f64::INFINITY } else { obj.cartesian(&base.xyz, &mut g) };
                for steps in 1..=10 {
                    let cfg = Schedule { seed: 77237, chains: 4, steps, local_steps,
                        refine: 0, randomize, fixed: false, rmsd: 1.0, energy_range: 5.0,
                        pool: 4, write: 3 };
                    let state = obj.chain(&base, &item.rotations, &cfg, index, 0,
                                          &mut Local::new(&base, false)).unwrap();
                    assert!(state.energy.is_finite() && state.energy <= lowest,
                        "randomize={randomize}, local={local_steps}, chain={index}, steps={steps}, energy={:?}, previous={lowest:?}", state.energy);
                    assert_eq!(state.chain, index);
                    let excess = (state.pose.angles[0].abs() - 1.0).max(0.0);
                    let replay = obj.cartesian(&state.pose.xyz, &mut g) + 5.0 * excess * excess;
                    assert_eq!(state.energy, replay);
                    lowest = state.energy;
                }
            }
        }
    }
}

#[test]
fn zero_step_preserves_all_input_coordinates() {
    let batch = gradient_fixture();
    let item = &batch.inputs[0];
    let initial = pose::Pose::initial(&item.xyz, &item.rotations);
    let mut trial = initial.clone();
    trial.trial(&initial, &item.rotations, false, &vec![0.0; 6 + item.rotations.len()]).unwrap();
    for (a,b) in trial.xyz.iter().zip(&initial.xyz) {
        for j in 0..3 { assert_eq!(a[j].to_bits(), b[j].to_bits(), "{} vs {}", a[j], b[j]); }
    }
}

#[test]
fn empty_heavy_atom_mask_uses_the_cpu_zero_distance_convention() {
    use objective::{Bias, Search, RING};
    use pose::Pose;
    use search::{Local, Schedule, State};
    let batch = gradient_fixture();
    let item = &batch.inputs[0];
    let obj = Search { rec: &batch.receptor, lig: &item.ligand, anchors: &item.anchors,
        weights: SEARCH, angular: true, inner: None, rings: &item.rings, ring_weights: RING,
        bias: Bias::Off };
    let base = Pose::initial(&item.xyz, &item.rotations);
    for (radius, mask, expected) in [
        (1., &[][..], 1), (f64::from_bits(1), &[], 1), (0., &[], 2), (1., &[0], 2)
    ] {
        let cfg = Schedule { seed: 1, chains: 2, steps: 0, local_steps: 0, refine: 0,
            randomize: false, fixed: false, rmsd: radius, energy_range: 5., pool: 2, write: 2 };
        let mut second = base.clone();
        second.xyz[0][0] += 2.;
        let states = vec![State { pose: second, energy: 1., chain: 1 },
                          State { pose: base.clone(), energy: 0., chain: 0 }];
        let result = obj.shortlist(states, &cfg, &item.rotations, mask,
                                   &mut Local::new(&base, false)).unwrap();
        assert_eq!(result.len(), expected);
        assert_eq!(result[0].chain, 0);
    }
}

#[test]
fn exact_rmsd_distinguishes_rounding_from_ties() {
    let x = 1.0 - 2.0_f64.powi(-53);
    let y = 2.0_f64.powi(-26) - 2.0_f64.powi(-55);
    assert_eq!(x*x + y*y, 1.0);
    let at = rmsd::Cutoff::new(1.0, &[0]);
    assert!(at.similar(&[[x, y, 0.]], &[[0.; 3]]));
    assert!(!at.similar(&[[1., 0., 0.]], &[[0.; 3]]));
    let tiny = f64::from_bits(1);
    for r in [tiny, 1., 8., 9., f64::MAX] {
        let test = rmsd::Cutoff::new(r, &[1, 0, 0]);
        let lhs = [[r, 0., 0.]; 2];
        assert!(test.similar(&lhs, &[[tiny, 0., 0.], [0.; 3]]));
        assert!(!test.similar(&lhs, &[[-tiny, 0., 0.], [0.; 3]]));
        assert!(!test.similar(&lhs, &[[0.; 3]; 2]));
    }
    let far = rmsd::Cutoff::new(1.0, &[0, 1]);
    assert!(!far.similar(&[[0.; 3], [2., 0., 0.]], &[[0.; 3]; 2]));
    assert!(!at.similar(&[[f64::NAN; 3]], &[[0.; 3]]));
}

// Each (x, energy) is the sole winner of its chain. Worker partitions can
// present these states in a different order before the priority sort.
fn assert_greedy_selection(winners: &[(f64, f64)], mask: &[usize], rmsd: f64,
                           limit: usize, expected: &[usize]) {
    use objective::{Bias, Search, RING};
    use pose::Pose;
    use search::{Local, Schedule, State};
    let batch = gradient_fixture();
    let item = &batch.inputs[0];
    let obj = Search { rec: &batch.receptor, lig: &item.ligand, anchors: &item.anchors,
        weights: SEARCH, angular: true, inner: None, rings: &item.rings, ring_weights: RING,
        bias: Bias::Off };
    let base = Pose::initial(&item.xyz, &item.rotations);
    let cfg = Schedule { seed: 1, chains: winners.len(), steps: 0, local_steps: 0, refine: 0,
        randomize: false, fixed: false, rmsd, energy_range: 8., pool: limit, write: limit };
    for reverse in [false, true] {
        let mut states: Vec<_> = winners.iter().enumerate().map(|(chain, &(x, energy))| {
            let mut pose = base.clone();
            pose.xyz[0] = [x, 0., 0.];
            State { pose, chain, energy }
        }).collect();
        if reverse { states.reverse(); }
        let selected = obj.shortlist(states, &cfg, &item.rotations, mask,
                                     &mut Local::new(&base, false)).unwrap();
        let chains: Vec<_> = selected.iter().map(|s| s.chain).collect();
        assert_eq!(chains, expected, "winners={winners:?} reverse={reverse}");
    }
}

#[test]
fn greedy_three_chain_boundary_preserves_the_last_slot() {
    let tiny = f64::from_bits(1);
    for (offset, last) in [(tiny, 2), (0., 1), (-tiny, 1)] {
        // Only the positive offset moves chain 1 strictly inside the radius.
        assert_eq!(1.0 - offset, 1.0);
        let winners = [(offset, 0.), (1., 1.), (3., 2.)];
        assert_greedy_selection(&winners, &[0], 1., 2, &[0, last]);
    }
}

#[test]
fn greedy_scan_checks_every_retained_representative_and_ignores_rejected_poses() {
    // 4.75 is rejected by 4 and cannot exclude 5.5. The distance to 6.5 is a tie.
    let winners = [(0., 0.), (4., 1.), (4.75, 2.), (5.5, 3.), (0.5, 4.), (6.5, 5.)];
    assert_greedy_selection(&winners, &[0], 1., 6, &[0, 1, 3, 5]);
    assert_greedy_selection(&winners, &[], 0., 6, &[0, 1, 2, 3, 4, 5]);
    assert_greedy_selection(&winners, &[], 1., 6, &[0]);
}

#[test]
fn greedy_priority_uses_total_energy_order_then_chain_index() {
    // Both negative zeros sort before the positive zero. Chain 1 wins their tie.
    let winners = [(0., 0.), (0.5, -0.), (0.25, -0.)];
    assert_greedy_selection(&winners, &[0], 1., 3, &[1]);
}

#[test]
fn shortlist_uses_strict_rmsd_even_when_the_squared_limit_underflows() {
    use objective::{Search, Bias, RING};
    use search::{Local, Schedule, State};
    use pose::Pose;
    let batch = gradient_fixture();
    let item = &batch.inputs[0];
    let obj = Search { rec: &batch.receptor, lig: &item.ligand, anchors: &item.anchors,
        weights: SEARCH, angular: true, inner: None, rings: &item.rings, ring_weights: RING,
        bias: Bias::Off };
    let retained = |rmsd, separation| {
        let schedule = Schedule { seed: 1, chains: 2, steps: 0, local_steps: 0,
            refine: 0, randomize: false, fixed: false, rmsd, energy_range: 5.0,
            pool: 2, write: 2 };
        let mut left = Pose::initial(&item.xyz, &item.rotations);
        let mut right = Pose::initial(&item.xyz, &item.rotations);
        left.xyz[0] = [0.0; 3];
        right.xyz[0] = [separation, 0.0, 0.0];
        let mut local = Local::new(&left, false);
        let states = vec![State { pose: right, energy: 1.0, chain: 1 },
                          State { pose: left, energy: 0.0, chain: 0 }];
        let hits = obj.shortlist(states, &schedule, &item.rotations, &[0], &mut local).unwrap();
        hits.iter().map(|s| s.chain).collect::<Vec<_>>()
    };
    assert_eq!(retained(0.0, 0.0), [0, 1]);
    assert_eq!(retained(1.0, 1.0), [0, 1]);
    assert_eq!(retained(1.0, f64::from_bits(1.0_f64.to_bits()-1)), [0]);
    assert_eq!(retained(1e-200, 0.0), [0]);
    assert_eq!(retained(1e-200, 0.5e-200), [0]);
    assert_eq!(retained(1e-200, 1e-200), [0, 1]);
    assert_eq!(retained(1e-200, 2e-200), [0, 1]);
    assert_eq!(retained(f64::from_bits(1), 0.0), [0]);
    assert_eq!(retained(f64::from_bits(1), f64::from_bits(1)), [0, 1]);
    assert_eq!(retained(1e200, 0.5e200), [0]);
    assert_eq!(retained(1e200, 1e200), [0, 1]);
}

#[test]
fn origin_window_includes_wrapped_seeds_and_ligand_offsets() {
    let mut origins = std::collections::BTreeSet::new();
    let base = u64::MAX - 1;
    for d in [0, 1, 2, 4294967294] {
        for i in [0, 1, 2, 4294967295] {
            let key = base.wrapping_add(i);
            let seed = u64::MAX.wrapping_add(d);
            assert!(origins.insert(chain_origin(seed, key)));
        }
    }
    assert_eq!(chain_origin(0, 1), chain_origin(4294967295, 0));
    assert_eq!(chain_origin(0, 0), chain_origin(1, 4294967297));
}

#[test]
fn adjacent_seeds_do_not_permute_the_fixed_torsion_ensemble() {
    use objective::{Search, Bias, RING};
    use search::{Local, Schedule};
    use pose::Pose;
    let batch = gradient_fixture();
    let item = &batch.inputs[0];
    assert!(!item.rotations.is_empty());
    let obj = Search { rec: &batch.receptor, lig: &item.ligand, anchors: &item.anchors,
        weights: SEARCH, angular: true, inner: None, rings: &item.rings, ring_weights: RING,
        bias: Bias::Off };
    let base = Pose::initial(&item.xyz, &item.rotations);
    let ensemble = |seed, workers| {
        let cfg = Schedule { seed, chains: 4, steps: 0, local_steps: 0,
            refine: 0, randomize: true, fixed: true, rmsd: 0.0, energy_range: 5.0,
            pool: 4, write: 4 };
        let mut local = Local::new(&base, true);
        let states = obj.chains(&base, &item.rotations, &cfg, 0, workers, &mut local).unwrap();
        let mut xyz: Vec<Vec<u64>> = states.iter().map(|s|
            s.pose.xyz.iter().flatten().copied().map(f64::to_bits).collect()).collect();
        xyz.sort();
        xyz.dedup();
        assert_eq!(xyz.len(), cfg.chains);
        xyz
    };
    for seed in [0_u64, 42, u64::MAX - 1] {
        let first = ensemble(seed, 1);
        assert_eq!(first, ensemble(seed, 3));
        let other = ensemble(seed + 1, 2);
        let repeats = other.iter().filter(|p| first.contains(p)).count();
        assert_eq!(repeats, 0, "identical fixed torsion starts for seeds {seed} and {}", seed + 1);
    }
}

#[test]
fn uneven_parallel_chains_are_bitwise_reproducible() {
    use objective::{Search, Bias, RING};
    use search::{Local, Schedule};
    use pose::Pose;
    let batch = gradient_fixture();
    let item = &batch.inputs[0];
    let schedule = Schedule { seed: 20261219, chains: 7, steps: 3, local_steps: 5,
        refine: 2, randomize: true, fixed: false, rmsd: 1.0, energy_range: 5.0,
        pool: 4, write: 3 };
    let obj = Search { rec: &batch.receptor, lig: &item.ligand, anchors: &item.anchors,
        weights: SEARCH, angular: true, inner: None, rings: &item.rings, ring_weights: RING,
        bias: Bias::Off };
    let base = Pose::initial(&item.xyz, &item.rotations);
    let run = |workers| {
        let mut local = Local::new(&base, false);
        let mut states = obj.chains(&base, &item.rotations, &schedule, 212, workers, &mut local)?;
        states.sort_by_key(|s| s.chain);
        let mut values = Vec::new();
        for (i, s) in states.iter().enumerate() {
            assert_eq!(s.chain, i);
            values.push(s.energy.to_bits());
            for x in &s.pose.xyz {
                for v in x { values.push(v.to_bits()); }
            }
        }
        assert_eq!(states.len(), schedule.chains);
        Some(values)
    };
    let reference = run(1).unwrap();
    for n in [2, 3, 7] { assert_eq!(run(n).unwrap(), reference); }
    assert!(run(0).is_none());
    assert!(run(8).is_none());
}

#[test]
fn environment_weights_affect_reranking_only() {
    use objective::{Search, Bias, RING};
    let batch = gradient_fixture();
    let item = &batch.inputs[0];
    let mut obj = Search { rec: &batch.receptor, lig: &item.ligand, anchors: &item.anchors,
        weights: SEARCH, angular: true, inner: None, rings: &item.rings, ring_weights: RING,
        bias: Bias::Off };
    let mut g = vec![[0.0;3]; item.xyz.len()];
    let energy = obj.cartesian(&item.xyz, &mut g);
    let mut expected = g.clone();
    obj.weights.arom_contact = 4.0;
    obj.weights.polar_env = -3.5;
    assert_eq!(obj.cartesian(&item.xyz, &mut expected), energy);
    assert_eq!(expected, g);
    let score = |w| score::rescore(obj.rec, obj.lig, &item.xyz, w, true);
    let terms = score(obj.weights);
    assert!(terms.aromatic > 0.0);
    close(terms.score() - score(SEARCH).score(),
          4.0 * terms.aromatic - 3.5 * terms.polar, 1e-10);
}

#[test]
fn complementary_polar_neighbors_have_unit_burial_and_proportional_shares() {
    use score::{Ligand, Pocket, Receptor};
    let mut carbon = hydroxyl(false).inputs[0].ligand.sites[0].clone();
    carbon.kind = 2;
    let mut other = carbon.clone();
    other.kind = 1;
    let receptor = Receptor {
        sites: vec![carbon.clone(), carbon.clone(), other, carbon.clone()],
        xyz: vec![[4., 0., 0.], [-6., 0., 0.], [0., 5., 0.], [0., 0., 8.]],
        heavy: vec![0,1,2,3], grid: None, pocket: Pocket { low: [-10.;3], high: [10.;3] },
    };
    let weights = Weights { gauss1: 0., gauss2: 0., repulsion: 0., hydrophobic: 0.,
                            hbond: 0., polar_env: -3.5, ..vina::STANDARD };
    // At distances 4 and 6 the logistic weights sum to one. A different
    // site kind and a carbon exactly at the open cutoff add no burial.
    for polar in [true, false] {
        let mut atom = carbon.clone();
        atom.polar = polar;
        let ligand = Ligand { sites: vec![atom], pairs: vec![], penalties: vec![], torsion_count: 0 };
        let x = [[0.;3]];
        let full = score::rescore(&receptor, &ligand, &x, weights, false);
        let rank = score::ranking(&receptor, &ligand, &x, weights, false);
        let label = score::summary(&receptor, &ligand, &x, weights, false);
        let energy = if polar { -3.5 * (1.0 - (-1.0_f64 / 6.).exp()) } else { 0. };
        close(full.burial, if polar { 1. } else { 0. }, 1e-15);
        for measured in [full.score(), rank.score(), label.score(), full.atoms[0][8]] {
            close(measured, energy, 1e-14);
        }
        let far = energy / (1. + 2.0_f64.exp());
        for (detail, share) in full.receptor_atoms.iter().zip([energy - far, far, 0., 0.]) {
            close(detail[8], share, 1e-14);
            close(detail[0], share, 1e-14);
        }
    }
}

#[test]
fn summary_matches_full_rescoring_without_atom_buffers() {
    let mut batch = gradient_fixture();
    let item = &mut batch.inputs[0];
    item.ligand.pairs = vec![(0,5),(3,6)];
    for angular in [false, true] {
        for w in [vina::STANDARD, vina::RESCORE, Weights { elec: 0.8, polar_env: -3.5,
                                                           arom_contact: 4., ..vina::RESCORE }] {
            for shift in [0., 0.125, -12., 35.] {
                let mut x = item.xyz.clone();
                x[0][0] += shift;
                let full = score::rescore(&batch.receptor, &item.ligand, &x, w, angular);
                let compact = score::summary(&batch.receptor, &item.ligand, &x, w, angular);
                assert_eq!((compact.atoms.capacity(), compact.receptor_atoms.capacity()), (0,0));
                assert_eq!(full.atoms.len(), x.len());
                assert_eq!(full.receptor_atoms.len(), batch.receptor.xyz.len());
                let fields = |s: &score::Totals| [s.score(), s.intra, s.inter, s.penalty, s.torsion,
                    s.polar, s.aromatic, s.burial, s.saturation, s.electrostatic[0], s.electrostatic[1]]
                    .map(f64::to_bits);
                assert_eq!(fields(&full), fields(&compact));
                assert_eq!(full.heavy.len(), compact.heavy.len());
                for (a,b) in full.heavy.iter().zip(&compact.heavy) {
                    assert_eq!(a.map(f64::to_bits), b.map(f64::to_bits));
                }
                assert_eq!(full.class_count, compact.class_count);
                let rank = score::ranking(&batch.receptor, &item.ligand, &x, w, angular);
                assert_eq!(rank.score().to_bits(), full.score().to_bits());
                assert_eq!([rank.intra, rank.inter, rank.penalty].map(f64::to_bits),
                           [full.intra, full.inter, full.penalty].map(f64::to_bits));
                assert_eq!(std::mem::size_of_val(&rank), 3 * std::mem::size_of::<f64>());
            }
        }
    }
}

#[test]
fn cartesian_gradient_including_hydrogens_walls_pairs_and_bias() {
    use objective::{Search, Bias, RING};
    let mut batch = gradient_fixture();
    let item = &mut batch.inputs[0];
    item.ligand.pairs = vec![(0,5),(3,6)];
    let x = &item.xyz;
    for bias in [Bias::Off, Bias::Gaussian(0.6), Bias::Alignment(0.4)] {
        for angular in [false, true] {
            let obj = Search {
                rec: &batch.receptor, lig: &item.ligand, anchors: &item.anchors, bias,
                weights: Weights { elec: 0.16, ..SEARCH }, angular,
                rings: &item.rings, ring_weights: RING,
                inner: Some(score::Pocket { low: [-0.1; 3], high: [0.15; 3] }),
            };
            let mut g = vec![[f64::NAN; 3]; x.len()];
            let e = obj.cartesian(x, &mut g);
            assert!(e.is_finite());
            for i in 0..x.len() {
                for axis in 0..3 {
                    let at = |h: f64| {
                        let mut y = x.clone();
                        y[i][axis] += h;
                        obj.cartesian(&y, &mut vec![[0.0; 3]; x.len()])
                    };
                    let h = 2.0e-6;
                    close(g[i][axis], (at(h) - at(-h)) / (2.0*h), 3e-8);
                }
            }
        }
    }
}

#[test]
fn interleaved_anchors_preserve_every_energy_and_force_contribution() {
    use objective::Bias;
    let batch = gradient_fixture();
    let f = &batch.inputs[0];
    let rows = &f.anchors;
    assert_eq!([rows[0].atom, rows[1].atom, rows[2].atom], [0, 1, 0]);
    for bias in [Bias::Alignment(0.3), Bias::Gaussian(0.3)] {
        let independent = |x: &[Point]| -> f64 {
            rows.iter().map(|row| {
                let d = length(sub(x[row.atom], row.target));
                let amplitude = 0.3 * row.strength;
                match bias {
                    Bias::Alignment(_) => {
                        let w = if row.atom == 1 { 0.1 } else { 30.0 };
                        amplitude * w / (1.0 + (3.0 - 3.0*d).exp())
                    }
                    Bias::Gaussian(_) => amplitude / (d*d / row.width_squared).exp(),
                    Bias::Off => unreachable!(),
                }
            }).sum()
        };
        for order in [[0,1,2], [0,2,1], [1,0,2], [1,2,0], [2,0,1], [2,1,0]] {
            let mut grad = [[0.0; 3]; 7];
            let e = bias.accumulate(&order.map(|i| rows[i]), &f.ligand, &f.xyz, &mut grad);
            close(e, independent(&f.xyz), 2e-14);
            for (i, g) in grad.iter().enumerate() {
                for axis in 0..3 {
                    let shifted = |h: f64| {
                        let mut x = f.xyz.clone();
                        x[i][axis] += h;
                        independent(&x)
                    };
                    let h = 2e-6;
                    close(g[axis], (shifted(h) - shifted(-h)) / (2.0*h), 2e-9);
                }
            }
        }
    }
}

#[test]
fn ring_orientation_and_coincident_points() {
    use objective::{Bias, RING};
    let mut batch = gradient_fixture();
    let f = &mut batch.inputs[0];
    let ring = &mut f.rings[0];
    let mut g = [[0.0; 3]; 7];
    let mut h = g;
    let e = ring.add_gradient(&f.xyz, &mut g, RING, 0.3);
    ring.indices.reverse();
    close(e, ring.add_gradient(&f.xyz, &mut h, RING, 0.3), 1e-12);
    for i in 0..7 { close(length(sub(g[i], h[i])), 0.0, 1e-12); }
    assert_eq!(ring.add_gradient(&[[1.0; 3]; 7], &mut g, RING, 1.0), 0.0);
    f.anchors[0].target = f.xyz[0];
    let mut grad = [[0.0; 3]; 7];
    let e = Bias::Alignment(1.0).accumulate(&f.anchors[..1], &f.ligand, &f.xyz, &mut grad);
    assert!(e.is_finite() && e != 0.0 && grad[0] == [0.0; 3]);
}

mod projection_axis;

#[test]
fn nested_rotors_and_rigid_pose_jacobian() {
    use pose::{Pose, displacement, wrap};
    use topology::Torsion;
    use std::f64::consts::PI;
    let x = [[-0.36,0.9,-0.25], [0.0;3], [1.2,0.0,0.0], [1.35,0.65,0.9],
             [2.31,0.4,0.52], [2.77,1.7,-0.12], [3.68,2.31,0.5]];
    let make = |i: usize| {
        let q = [x[i],x[i+1],x[i+2],x[i+3]];
        Torsion { atoms: [i,i+1,i+2,i+3], start: torsion::dihedral(q).unwrap().0,
                  ranges: vec![(-2.9, -2.7), (1.3,1.45)], mobile: (i+2..7).collect() }
    };
    let rotations = [make(0), make(1), make(3)];
    let pose = Pose::initial(&x, &rotations);
    close(displacement(-PI+0.01, &[(1.5, PI-0.01)]), 0.02, 1e-12);
    close(displacement(PI-0.01, &[(-PI+0.01,-1.5)]), -0.02, 1e-12);
    for fixed in [true, false] {
        for omega in [[0.0; 3], [1e-7,-1e-9,1e-8], [1.25,-1.33,-0.14], [3.08,0.23,0.54]] {
            let mut u = Vec::new();
            if !fixed { u.extend([0.22, -1.17, 0.7]); u.extend(omega); }
            u.extend([0.42, 1.36, -1.81]);
            let eval = |p: &[f64]| {
                let mut trial = pose.clone();
                trial.trial(&pose, &rotations, fixed, p).unwrap();
                if fixed { assert_eq!(trial.xyz[..2], x[..2]); }
                for (i,t) in rotations.iter().enumerate() {
                    let angle = torsion::dihedral(t.atoms.map(|k| trial.xyz[k])).unwrap().0;
                    close(wrap(angle - trial.angles[i]), 0.0, 5e-13);
                }
                let mut g = vec![[0.0; 3]; 7];
                let mut e = 0.0;
                for (j,&v) in trial.xyz.iter().enumerate() {
                    let delta = sub(v, [j as f64 * 0.4, 0.12, -0.64]);
                    e += 0.5*dot(delta,delta);
                    g[j] = delta;
                }
                let mut out = vec![0.0; p.len()];
                e += trial.project(&rotations, fixed, p, &g, &mut out, 5.0).unwrap();
                (e, out)
            };
            let grad = eval(&u).1;
            for i in 0..u.len() {
                let mut v = u.clone();
                v[i] += 1e-6;
                let a = eval(&v).0;
                v[i] -= 2e-6;
                close(grad[i], (a-eval(&v).0)/2e-6, 5e-8);
            }
        }
    }
}

#[test]
fn rounded_descent_and_inverse_secant() {
    let prediction = -1e-20;
    assert_eq!(1.0 + 1e-4 * prediction, 1.0);
    assert!(!armijo(1.0,1.0,prediction));
    assert!(armijo(1.0,1.0_f64.next_down(),prediction));
    assert!(!armijo(1.0,0.99999,-1.0));
    assert!(armijo(1.0,0.9999,-1.0));
    assert!(!armijo(1.0,f64::NAN,-1.0));
    assert!(!armijo(1.0,-1.0,f64::NAN));
    let h = [[3.0, 0.5, -0.25],[0.5,2.0,0.75],[-0.25,0.75,1.125]];
    let s = [1.2, -0.3, 0.9];
    let y = [2.3, 0.2, -0.05];
    let hy = h.map(|v| dot(v,y));
    let rho = 1.0 / dot(s,y);
    let factor = rho * (1.0 + rho * dot(y,hy));
    let mut updated = [[0.0;3];3];
    for i in 0..3 {
        for j in 0..3 {
            updated[i][j] = bfgs_entry(h[i][j],factor,rho,s[i],s[j],hy[i],hy[j]);
        }
        close(dot(updated[i],y),s[i],3e-15);
    }
    for v in [[1.,0.,0.], [1.,2.,-3.], s, y] {
        let t = rho * dot(v,s);
        let w = sub(v,scale(t,y));
        let exact = dot(w,h.map(|u| dot(u,w))) + rho * dot(v,s).powi(2);
        close(dot(v,updated.map(|u| dot(u,v))),exact,1e-13);
        assert!(exact > 0.0);
    }
}

#[test]
fn quasi_newton_rosenbrock_and_rejected_trials() {
    use minimize::{Workspace,Stop};
    let mut work = Workspace::new(2);
    let mut x = [-1.2,1.0];
    let result = work.minimize(&mut x, 100, 1e-8, |x,g| {
        let r = x[1] - x[0]*x[0];
        g[0] = -400.0*x[0]*r + 2.0*(x[0]-1.0);
        g[1] = 200.0*r;
        Some(100.0*r*r + (1.0-x[0])*(1.0-x[0]))
    }).unwrap();
    assert_eq!(result.stop, Stop::Gradient);
    assert!(result.energy < 1e-15 && result.norm <= 1e-8);
    close(x[0], 1.0, 1e-7);
    close(x[1], 1.0, 1e-7);
    let original = x;
    let result = work.minimize(&mut x, 5, 1e-6, |p,g| {
        if p == original { g.fill(1.0); Some(12.0) } else { None }
    }).unwrap();
    assert_eq!(result.stop, Stop::LineSearch);
    assert_eq!(x, original);
    assert_eq!(result.energy, 12.0);
    assert!(work.minimize(&mut x, 5, 1e-6, |_,_| Some(f64::NAN)).is_none());
    let fixed = minimize::Workspace::new(0).minimize(&mut [], 20, 1e-6, |_,_| Some(-1.75)).unwrap();
    assert_eq!(fixed.stop, Stop::Gradient);
    assert_eq!(fixed.evaluations, 1);
}

#[test]
fn forcefield_floor_cutoff_and_switch() {
    use forcefield::{Pair, pair_terms, Fourier};
    let pair = Pair { a: 0.872, b: 0.45, q: -0.232 };
    for r in [0.1,0.49,0.67,1.34,9.8,10.0,10.95,11.9,12.0,12.25] {
        let (_,_,dr) = pair_terms(pair, r*r, true);
        let e = |x: f64| {
            let (lj,q,_) = pair_terms(pair, x*x, true);
            lj+q
        };
        close(dr*r, (e(r+1e-6)-e(r-1e-6))/2e-6, 1e-7 * (1.0+(dr*r).abs()));
    }
    assert_eq!(pair_terms(pair, 0.01, false).2, 0.0);
    assert_eq!(pair_terms(pair, 144.0, true),(0.0,0.0,0.0));
    assert_ne!(pair_terms(pair, 144.0, false).0, 0.0);
    let t = Fourier { atoms: [0,1,2,3], phase: 0.0, coefficients: [3.625,0.0,-3.625,0.0,0.0,0.0,0.0] };
    assert_eq!(t.value(0.0), (0.0,0.0,-3.625));
    close(t.value(std::f64::consts::FRAC_PI_2).0, 7.25, 1e-12);
}

#[test]
fn signed_fourier_series_against_complex_recurrence() {
    use forcefield::Fourier;
    let terms = [0.51, -0.43, 1.1, 0.07, -0.2, 0.71, -0.17];
    for phase in [0.0, 0.82, -1.3, std::f64::consts::PI] {
        let t = Fourier { atoms: [0,1,2,3], phase, coefficients: terms };
        for i in -128..=128 {
            let phi = std::f64::consts::PI * i as f64 / 128.0;
            let (s,c) = phi.sin_cos();
            let (mut y,mut x) = (-phase).sin_cos();
            let mut energy = terms[0];
            let mut slope = 0.0;
            for n in 1..=6 {
                (x,y) = (x*c - y*s, x*s + y*c);
                energy += terms[n]*x;
                slope -= n as f64 * terms[n]*y;
            }
            let result = t.value(phi);
            close(result.0, energy, 1e-14);
            close(result.1, slope, 5e-14);
            close(result.2, terms[1..].iter().sum(), 1e-14);
        }
    }
}

#[test]
fn forcefield_full_gradient_and_constrained_relaxation() {
    use forcefield::{Nonbonded, LigandField, Field, Harmonic, Bend, Fourier, Pair};
    let batch = gradient_fixture();
    let f = &batch.inputs[0];
    let nb = Nonbonded { charge: -0.25, sigma: 0.7, epsilon: 0.32 };
    let mut p = LigandField {
        atoms: vec![nb;7], frozen: vec![false;7],
        pairs: vec![(0,4,nb.mix(nb)),(1,6,Pair { a: 8.0, b: 1.0, q: -0.07 })],
        stretches: vec![Harmonic { i: 0, j: 1, rest: 1.05, k: 80.0 }],
        bends: vec![Bend { atoms: [1,0,2], rest: 1.9, k: 18.0 }],
        torsions: vec![Fourier { atoms: [1,0,2,3], phase: 0.27, coefficients: [2.1,0.3,0.27,-0.8,0.6,-1.1,0.21] }],
    };
    p.frozen[0] = true;
    let rec = [(nb, [10.7,-0.3,1.1]), (nb,[1.2,1.9,0.38])];
    for cartesian in [false, true] {
        let t = Field { ligand: &p, receptor: &rec, pocket: batch.receptor.pocket, cartesian };
        let mut g = [[0.0;3];7];
        let mut rows = [[0.0;8];7];
        let e = t.evaluate(&f.xyz, &mut g, &mut rows);
        let legacy: f64 = rows.iter().map(|a| a[..7].iter().sum::<f64>()).sum();
        close(e.inter+e.intra+e.offset, legacy, 1e-10);
        for i in 0..7 {
            for k in 0..3 {
                let value = |h: f64| {
                    let mut x = f.xyz.clone();
                    x[i][k] += h;
                    t.evaluate(&x,&mut [[0.0;3];7],&mut [[0.0;8];7]).objective()
                };
                close(g[i][k], (value(1e-6)-value(-1e-6))/2e-6, 3e-8);
            }
        }
        let relaxed = t.relax(f, &f.xyz, 20, false).unwrap();
        assert!(relaxed.energy.objective() < e.objective());
        if cartesian {
            assert_eq!(relaxed.xyz[0],f.xyz[0]);
            assert!((length(sub(relaxed.xyz[0],relaxed.xyz[1]))-1.05).abs() <= 0.21);
        } else {
            close(length(sub(relaxed.xyz[0],relaxed.xyz[1])), 1.0, 1e-12);
        }
    }
}
