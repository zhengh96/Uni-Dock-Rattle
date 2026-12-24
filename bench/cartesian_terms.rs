fn cartesian_batch(rec: &str, lig: &str) -> input::Batch {
    input::parse(&format!("RD3 -4 -4 -4 4 4 4 1 {rec} 1 {lig} 0 0 0")).unwrap()
}

fn isolated_cartesian(batch: &input::Batch) -> objective::Search<'_> {
    objective::Search {
        rec: &batch.receptor, lig: &batch.inputs[0].ligand,
        weights: Weights {
            gauss1: 0., gauss2: 0., repulsion: 0., hydrophobic: 0., hbond: 0., elec: 0.,
            arom_contact: 0.5, polar_env: -0.5, ..SEARCH
        },
        angular: true, inner: None, bias: objective::Bias::Off,
        anchors: &[], rings: &[], ring_weights: objective::RING,
    }
}


#[test]
fn attachment_uses_the_bonded_site_even_if_two_hydrogens_coincide() {
    // Synthetic identity test. Changing only the edge moves the derivative.
    let rec = "1 0 0 0 0   1.75 1 0 8 0 10 0 0";
    let lig = "3 1 0 0 0   0 0 0 7 0 5 0 0   1 0 0 1 0 0 0 0   1 0 0 1 0 0 0 0";
    for (k, edge) in [(1, "0 1"), (1, "1 0"), (2, "0 2"), (2, "2 0")] {
        let batch = cartesian_batch(rec, &format!("{lig} {edge}"));
        let inp = &batch.inputs[0];
        let mut obj = isolated_cartesian(&batch);
        obj.weights.hbond = -0.76604444;
        let donor = &obj.lig.sites[0];
        assert_eq!(donor.hydrogens, [k]);
        let angle = score::angle(donor, inp.xyz[0], &inp.xyz, &obj.rec.sites[0],
                                  obj.rec.xyz[0], &obj.rec.xyz);
        assert_eq!(angle.attached.unwrap().0, k);
        let mut g = [[0.; 3]; 3];
        g[0] = [0., 0.8, 0.];
        g[k] = [0.512, -1.184, 0.];
        check_cartesian(&obj, &inp.xyz, -0.6, &g);
    }
    for edge in ["0 3", "3 0"] {
        let input = format!("RD3 -4 -4 -4 4 4 4 1 {rec} 1 {lig} {edge} 0 0 0");
        assert_eq!(input::parse(&input).err(), Some("atom index outside molecule"));
    }
    assert!(topology::neighbors(1, &[(0, 1)]).is_err());
    assert!(topology::neighbors(1, &[(1, 0)]).is_err());
}

#[test]
fn cartesian_recording_follows_strict_receptor_membership() {
    let rec = "3 0 0 0 0  0 0 0 6 0 2 0 0   1.1102230246251565e-16 0 0 6 0 2 0 0   3 0 0 6 0 2 0 0";
    let batch = cartesian_batch(rec, "1 0 0 0 0  8 0 0 6 0 2 0 0");
    let obj = isolated_cartesian(&batch);
    let mut visits = Vec::new();
    let mut g = [[f64::NAN; 3]];
    let mut routes = Vec::new();
    let e = obj.cartesian_observed(&batch.inputs[0].xyz, &mut g, |inside, i, j| {
        visits.push((inside, i, j));
    }, |i, indexed, wall, local| routes.push((i, indexed, wall, local)));
    assert_eq!(routes, [(0, true, 40., [10., 0., 0.])]);
    assert_eq!(visits, [(false,0,1), (false,0,2)]);
    assert_eq!(e, 40.);
    assert_eq!(g, [[10., 0., 0.]]);
}

#[test]
fn cartesian_empty_rows_preserve_original_site_numbers() {
    let batch = cartesian_batch("1 0 0 0 0  11 0 0 6 0 2 0 0",
        "3 0 0 0 0  -3 0 0 6 0 2 0 0  9 0 0 1 0 0 0 0  -2 0 0 6 0 2 0 0");
    let search = isolated_cartesian(&batch);
    let mut g = [[f64::NAN; 3]; 3];
    let mut rows = Vec::new();
    let e = search.cartesian_observed(&batch.inputs[0].xyz, &mut g,
        |_, _, _| panic!("expected no active pair"),
        |i, indexed, wall, local| rows.push((i, indexed, wall, local)));
    assert_eq!(rows, [(0, true, 0., [0.; 3]), (2, true, 0., [0.; 3])]);
    assert_eq!(e, 0.);
    assert_eq!(g, [[0.; 3]; 3]);
}

#[test]
fn cartesian_mixed_receptor_roles_follow_original_indices() {
    let batch = cartesian_batch("2 0 0 0 0  2 0 0 6 0 2 0 0  -3 0 0 8 0 10 0 0",
        "2 0 0 0 0  0 0 0 7 0 5 0 0  7 0 0 6 0 2 0 0");
    let mut obj = isolated_cartesian(&batch);
    obj.angular = false;
    obj.weights.hbond = -0.7;
    obj.weights.hydrophobic = -1.;
    let mut g = [[f64::NAN; 3]; 2];
    let mut rows = Vec::new();
    let mut visits = Vec::new();
    let xyz = &batch.inputs[0].xyz;
    let e = obj.cartesian_observed(xyz, &mut g,
        |inside, i, j| visits.push((inside, i, j)),
        |i, indexed, wall, local| rows.push((i, indexed, wall, local)));
    assert_eq!(visits, [(false, 0, 0), (false, 0, 1), (false, 1, 0)]);
    assert_eq!(rows, [(0, true, 0., [0.; 3]), (1, true, 30., [10., 0., 0.])]);
    // N-C is inactive, N-O contributes -0.5 and C-C contributes -0.3.
    // Both ramps have unit slope. Only the carbon incurs the wall.
    let target = 30. - 0.5 - 0.3;
    close(e, target, 5e-14);
    let expected = [[1., 0., 0.], [11., 0., 0.]];
    check_cartesian(&obj, xyz, target, &expected);
    for (row, wanted) in g.iter().zip(expected) {
        for axis in 0..3 { close(row[axis], wanted[axis], 5e-14); }
    }
}

#[test]
fn cartesian_charge_scaling_uses_group_annotations() {
    let rec = "1 0 0 0 0  0 0 0 6 0 2 0 0";
    let group = cartesian_batch(rec,
        "3 2 0 0 0  3 0 0 8 -0.25 10 -1 0  2 0 0 6 0 2 0 0  1 0 0 8 -0.25 10 0 0  0 1 1 2");
    assert!(group.inputs[0].ligand.sites[2].charged);
    let neutral = cartesian_batch(rec,
        "2 1 0 0 0  3 0 0 8 -0.25 10 -1 0  2 0 0 7 0.25 5 1 0  0 1");
    assert!(neutral.inputs[0].ligand.sites.iter().all(|x| !x.charged));
}

fn check_cartesian(obj: &objective::Search<'_>, xyz: &[Point], expected: f64, grad: &[Point]) {
    assert_eq!(xyz.len(), grad.len());
    let mut g = vec![[f64::NAN; 3]; xyz.len()];
    close(obj.cartesian(xyz, &mut g), expected, 5e-14);
    for (actual, reference) in g.iter().zip(grad) {
        for axis in 0..3 { close(actual[axis], reference[axis], 5e-14); }
    }
}

#[test]
fn cartesian_explicit_ligand_and_receptor_roles_after_curl() {
    // D-H-A rays (-1,0) and (3/4,1) have cosine -3/5. The radial ramp is flat.
    let donor = "2 1 0 0 0   0 0 0 7 0 5 0 0   1 0 0 1 0 0 0 0   0 1";
    let acceptor = "1 0 0 0 0   1.75 1 0 8 0 10 0 0";
    for ligand_donor in [true, false] {
        let batch = if ligand_donor { cartesian_batch(acceptor, donor) }
                    else { cartesian_batch(donor, acceptor) };
        let mut obj = isolated_cartesian(&batch);
        for sign in [-1., 1.] {
            obj.weights.hbond = sign * 0.76604444;
            let t = if sign > 0. { 50. / 53. } else { 1. };
            let f = -sign * t * t;
            let g = if ligand_donor {
                vec![[0., 0.8*f, 0.], [0.512*f, -1.184*f, 0.]]
            } else {
                vec![[-0.512*f, 0.384*f, 0.]]
            };
            check_cartesian(&obj, &batch.inputs[0].xyz, sign*0.6*t, &g);
        }
    }
}

#[test]
fn cartesian_cone_antecedent_retains_wall_in_both_atom_orders() {
    let acceptor = "1 0 0 0 0  1.5 2 0 8 0 10 0 0";
    let d = "0 0 0 8 0 11 0 0";
    let x = "1.25 0 0 6 0 2 0 0";
    let h = "-0.33380686 0.94 0 1 0 0 0 0";
    let cb = -0.33380686_f64;
    let sb = (1.-cb*cb).sqrt();
    let c = cb*0.6 + sb*0.8;
    let s = cb*0.8 - sb*0.6;
    let r = 2.5;
    let dist = (1. + r*r - 2.*r*c).sqrt();
    // E=(1-r*c)/dist. Differentiate r and phi independently.
    let radial = -r*s*s / dist.powi(3);
    let angular = r*r*(r-c)*s / dist.powi(3);
    let ax = 0.6*radial - 0.8*angular/r;
    let ay = 0.8*radial + 0.6*angular/r;
    let xy = -angular / 1.25;
    let gd = [-ax, -ay-xy, 0.];
    let gx = [10., xy, 0.];
    for (sites, bonds, g) in [
        (format!("{d} {x} {h}"), "0 1 0 2", [gd, gx, [0.; 3]]),
        (format!("{x} {d} {h}"), "1 0 1 2", [gx, gd, [0.; 3]]),
    ] {
        let mut batch = cartesian_batch(acceptor, &format!("3 2 0 0 0 {sites} {bonds}"));
        batch.receptor.pocket.high[0] = 1.;
        let mut obj = isolated_cartesian(&batch);
        obj.weights.hbond = -0.76604444;
        check_cartesian(&obj, &batch.inputs[0].xyz, 2.5 + (1.-r*c)/dist, &g);
    }
}

#[test]
fn cartesian_charge_scale_belongs_to_ligand_only() {
    for formal in [0, 1] {
        let batch = cartesian_batch("1 0 0 0 0  0 0 0 6 -0.5 2 -1 1",
            &format!("1 0 0 0 0  2 0 0 6 0.5 2 {formal} 1"));
        let mut obj = isolated_cartesian(&batch);
        obj.weights.elec = 0.5;
        obj.weights.elec_charged_scale = 0.5;
        let value = if formal == 1 { 83./64. } else { 83./32. };
        check_cartesian(&obj, &batch.inputs[0].xyz, -value, &[[value, 0., 0.]]);
    }
}

#[test]
fn cartesian_internal_pair_scales_before_cap_and_both_walls_skip_hydrogen() {
    let mut batch = cartesian_batch("1 0 0 0 0  20 0 0 6 0 2 0 0",
        "3 0 0 0 0  -1 0 0 9 0.5 12 0 1  0 0 0 9 -0.5 12 0 1  8 0 0 1 0 0 0 0");
    // Isolate an already selected internal pair from torsion eligibility.
    batch.inputs[0].ligand.pairs = vec![(0, 1)];
    batch.receptor.pocket.low[0] = -0.5;
    let mut obj = isolated_cartesian(&batch);
    obj.inner = Some(score::Pocket { low: [0., -1., -1.], high: [1.; 3] });
    obj.weights.repulsion = 0.5;
    obj.weights.elec = 0.5;
    // gap=-2, raw=2, intra=1/2. The cap input and absolute slope are both 1.
    let gx = 100. / 121.;
    check_cartesian(&obj, &batch.inputs[0].xyz, 10. + 10./11.,
        &[[-15.+gx, 0., 0.], [-5.-gx, 0., 0.], [0.; 3]]);
}

#[test]
fn cartesian_alignment_adds_anchor_translation_and_polygon_tilt() {
    use objective::{Anchor, Bias, Ring, RingWeights};
    let batch = cartesian_batch("1 0 0 0 0  20 0 0 6 0 2 0 0",
        "5 0 0 0 0  1 0 0 6 0 2 0 1  0 1 0 6 0 2 0 1  -1 1 0 6 0 2 0 1
                      -1 -1 0 6 0 2 0 1  1 -1 0 6 0 2 0 1");
    let anchors = [Anchor { atom: 0, target: [0.; 3], strength: 0.5, width_squared: 1. }];
    let rings = [Ring { indices: vec![0,1,2,3,4], target: [-1.,0.,0.],
                       normal: [0.6,0.,0.8], strength: 2. }];
    let mut obj = isolated_cartesian(&batch);
    obj.anchors = &anchors;
    obj.rings = &rings;
    obj.ring_weights = RingWeights { k: 1., slope: 3., midpoint: 1. };
    obj.bias = Bias::Alignment(0.5);
    // Double area=7, cosine=4/5. At the midpoint the radial share is 0.48/5.
    let tilt = 0.48 / 7.;
    let mut g = [2., 1., -2., -2., 1.].map(|z| [0.096, 0., z*tilt]);
    g[0][0] += 5.625;
    check_cartesian(&obj, &batch.inputs[0].xyz, 3.75 - 0.32, &g);
    obj.bias = Bias::Off;
    check_cartesian(&obj, &batch.inputs[0].xyz, 0., &[[0.; 3]; 5]);
    obj.bias = Bias::Gaussian(0.5);
    let e = 0.25 * (-1.0_f64).exp();
    let mut g = [[0.; 3]; 5];
    g[0][0] = -2.*e;
    check_cartesian(&obj, &batch.inputs[0].xyz, e, &g);
}

#[test]
fn cartesian_torsion_share_and_search_weight_are_each_applied_once() {
    let batch = cartesian_batch("1 0 0 0 0  20 0 0 6 0 2 0 0",
        "4 3 0 0 1  0 1 0 6 0 2 0 0  0 0 0 6 0 2 0 0
                     1 0 0 6 0 2 0 0  1 0 1 6 0 2 0 0
                     0 1 1 2 2 3  0 1 2 3 2 0 0.5");
    let mut obj = isolated_cartesian(&batch);
    // phi=pi/2 and share=1/2, giving energy and slope 1/4 before weighting.
    for weight in [0., 0.5, 1.] {
        obj.weights.torsion_strain = weight;
        let f = weight * 0.25;
        check_cartesian(&obj, &batch.inputs[0].xyz, f,
            &[[0., 0., -f], [0., 0., f], [0., f, 0.], [0., -f, 0.]]);
    }
}
