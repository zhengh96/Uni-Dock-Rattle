//! RR-16. The two valid bridge cuts point towards the same central atom.
use super::{cartesian_batch, close, dot, pose::{direct_projection, Pose}, topology::Torsion, Point};
use std::f64::consts::FRAC_PI_2;

fn inward() -> (Vec<Point>, Vec<Torsion>) {
    let mut batch = cartesian_batch("1 0 0 0 0  0 0 0 6 0 2 0 0",
        "5 4 2 0 0
         -1  0 1 6 0 2 0 0
         -1  0 0 6 0 2 0 0
          0  0 0 6 0 2 0 0
          0 -1 0 6 0 2 0 0
          0 -1 1 6 0 2 0 0
          0 1  1 2  2 3  3 4
          0 1 2 3  1.5707963267948966 3 2 3 4 0
          4 3 2 1 -1.5707963267948966 3 2 1 0 0");
    let item = batch.inputs.pop().unwrap();
    assert_eq!(item.rotations.len(), 2);
    for t in &item.rotations {
        let q = t.atoms.map(|i| item.xyz[i]);
        close(super::torsion::dihedral(q).unwrap().0, t.start, 1e-14);
    }
    (item.xyz, item.rotations)
}

#[test]
fn first_twist_moves_the_second_axis() {
    let (xyz, rot) = inward();
    assert!(!direct_projection(&rot, xyz.len()));
    let base = Pose::initial(&xyz, &rot);
    let mut trial = base.clone();
    // y[1] = -sin(alpha) sin(beta), although atom 1 is not mobile in twist 0.
    let u = [0., FRAC_PI_2];
    trial.trial(&base, &rot, true, &u).unwrap();
    let mut g = [[0.; 3]; 5];
    g[1][1] = 1.;
    let mut out = [f64::NAN; 2];
    trial.project(&rot, true, &u, &g, &mut out, 0.).unwrap();
    close(out[0], -1., 1e-14);
    close(out[1], 0., 1e-14);
}

fn check(x: &[Point], rot: &[Torsion]) {
    let base = Pose::initial(x, rot);
    let g: Vec<_> = (0..x.len()).map(|i| [0.15*i as f64, 0.5, 0.7-i as f64*0.11]).collect();
    for fixed in [true, false] {
        let mut u = if fixed { vec![] } else { vec![0.2, -0.4, 1., 0.6, -0.7, 1.2] };
        u.extend([0.52, -0.83, 0.31].into_iter().take(rot.len()));
        let eval = |step: &[f64]| {
            let mut trial = base.clone();
            trial.trial(&base, rot, fixed, step).unwrap();
            let mut out = vec![f64::NAN; step.len()];
            let penalty = trial.project(rot, fixed, step, &g, &mut out, 5.).unwrap();
            let energy: f64 = trial.xyz.iter().zip(&g).map(|(&p, &v)| dot(p, v)).sum();
            (energy + penalty, out)
        };
        let grad = eval(&u).1;
        for j in 0..u.len() {
            let mut step = u.clone();
            step[j] += 1e-6;
            let plus = eval(&step).0;
            step[j] = u[j] - 1e-6;
            close(grad[j], (plus-eval(&step).0)/2e-6, 5e-8);
        }
    }
}

#[test]
fn inward_axes_order_sign_and_penalty() {
    let (x, mut rot) = inward();
    rot[0].ranges.push((-0.3, 0.8));
    check(&x, &rot);
    rot.reverse();
    check(&x, &rot);
    rot[0].atoms.reverse();
    check(&x, &rot);
}

#[test]
fn overlapping_writes_without_moving_axes() {
    let (mut x, mut rot) = inward();
    x.resize(65, [0.; 3]);
    x[64] = [0.4, -0.3, 0.7];
    // RD3 allows partial mobile lists. The common write lies beyond bit 63.
    for t in &mut rot { t.mobile = vec![2, 64]; }
    assert!(!direct_projection(&rot, x.len()));
    assert!(!direct_projection(&rot, 1025)); // Same indices in a heap-backed mask.
    check(&x, &rot);
}

#[test]
fn third_twist_uses_a_moving_pivot() {
    let (x, mut rot) = inward();
    rot.push(Torsion { atoms: [2, 0, 4, 3], mobile: vec![4, 3],
                        ranges: vec![], start: 0. });
    check(&x, &rot);
}

#[test]
fn nested_opposite_and_independent_axes() {
    let (mut x, mut rot) = inward();
    rot[1].atoms.reverse();
    rot[1].mobile = vec![3, 4];
    assert!(direct_projection(&rot, x.len()));
    rot.reverse();
    assert!(direct_projection(&rot, x.len()));
    rot.reverse();
    check(&x, &rot);
    rot[1].atoms = [3, 2, 1, 0];
    rot[1].mobile = vec![0, 1];
    assert!(direct_projection(&rot, x.len()));
    check(&x, &rot);
    x.extend_from_within(..);
    rot[1].atoms = rot[1].atoms.map(|i| i + 5);
    rot[1].mobile = vec![5, 6];
    assert!(direct_projection(&rot, x.len()));
    check(&x, &rot);
}

#[test]
fn all_nonaxis_subsets_on_the_five_atom_fixture() {
    let (x, mut rot) = inward();
    for mask in 0..64 {
        for (j, t) in rot.iter_mut().enumerate() {
            let sites = if j == 0 { [0, 3, 4] } else { [0, 1, 4] };
            t.mobile = (0..3).filter(|k| mask & (1 << (3*j+k)) != 0).map(|k| sites[k]).collect();
        }
        check(&x, &rot);
    }
}

#[test]
fn degenerate_axis_still_fails_at_zero_displacement() {
    let (mut x, rot) = inward();
    x[1] = x[2];
    let base = Pose::initial(&x, &rot);
    let mut trial = base.clone();
    assert!(trial.trial(&base, &rot, true, &[0.2, 0.]).is_none());
    trial.trial(&base, &rot, true, &[0., 0.]).unwrap();
    assert!(trial.project(&rot, true, &[0., 0.], &[[0.; 3]; 5], &mut [0.; 2], 0.).is_none());
}

#[test]
fn forward_axis_just_above_the_threshold_survives_projection() {
    let x = [[1.+1e-10, 1., 2.], [1.+1e-10, 1., 1.], [1., 1., 1.],
             [1., 0., 1.], [1., 0., 2.], [2., 0., 2.]];
    let rot = [Torsion { atoms: [0,1,2,3], start: 0., mobile: vec![2,3,4,5], ranges: vec![] },
               Torsion { atoms: [5,4,3,2], start: 0., mobile: vec![3,2,1,0], ranges: vec![] }];
    let base = Pose::initial(&x, &rot);
    let u = [0.5, 0.333];
    let mut trial = base.clone();
    trial.trial(&base, &rot, true, &u).unwrap();
    assert!(x[1][0] - x[2][0] > 1e-10);
    assert!(super::length(super::sub(trial.xyz[1], trial.xyz[2])) > 1e-10);
    let mut g = [[0.; 3]; 6];
    let mut out = [f64::NAN; 2];
    assert_eq!(trial.project(&rot, true, &u, &g, &mut out, 0.), Some(0.));
    assert_eq!(out, [0.; 2]);
    // Atom 5 rotates about -x only. z[5] = 1 + sin(alpha) + cos(alpha).
    g[5][2] = 1.;
    trial.project(&rot, true, &u, &g, &mut out, 0.).unwrap();
    close(out[0], u[0].cos() - u[0].sin(), 1e-14);
    assert_eq!(out[1], 0.);

    // The rigid step maps local z to world x. Translation can erase the
    // distinction between the two axis endpoints in the returned XYZ words.
    let step = [1e8, 1e8, 1e8, 0., FRAC_PI_2, 0., u[0], u[1]];
    trial.trial(&base, &rot, false, &step).unwrap();
    assert_eq!(trial.xyz[1], trial.xyz[2]);
    g[5] = [1., 0., 0.];
    let mut rigid = [f64::NAN; 8];
    trial.project(&rot, false, &step, &g, &mut rigid, 0.).unwrap();
    close(rigid[6], u[0].cos() - u[0].sin(), 1e-14);
    assert_eq!(rigid[7], 0.);
}

#[test]
fn only_the_matching_trial_can_supply_forward_geometry() {
    let (x, rot) = inward();
    let base = Pose::initial(&x, &rot);
    let u = [0.0, FRAC_PI_2];
    let mut trial = base.clone();
    trial.trial(&base, &rot, true, &u).unwrap();
    let mut g = [[0.; 3]; 5];
    g[1][1] = 1.;
    let project = |p: &Pose, t: &[Torsion], step: &[f64]| {
        let mut out = [f64::NAN; 2];
        p.project(t, true, step, &g, &mut out, 0.)?;
        Some(out[0])
    };
    let copy = trial.clone();
    close(project(&copy, &rot, &u).unwrap(), -1., 1e-14);
    assert!(project(&copy, &rot, &[-0.0, u[1]]).is_none());
    let mut other = rot.clone();
    other[0].mobile.reverse();
    assert!(project(&copy, &other, &u).is_none());
    other = rot.clone();
    other[0].ranges.push((-1., 1.));
    assert!(project(&copy, &other, &u).is_none());
    for change in 0..5 {
        let mut changed = copy.clone();
        match change {
            0 => changed.xyz[0][0] = changed.xyz[0][0].next_up(),
            1 => changed.angles[1] = changed.angles[1].next_up(),
            2 => changed.center[2] = changed.center[2].next_up(),
            3 => changed.twist(0, &rot[0], 0.2).unwrap(),
            _ => changed.rigid([0.; 3], [0.1, 0.2, 0.3]),
        }
        assert!(project(&changed, &rot, &u).is_none());
    }
    let next = [0., 0.4];
    trial.trial(&base, &rot, true, &next).unwrap();
    assert!(project(&trial, &rot, &u).is_none());
    close(project(&trial, &rot, &next).unwrap(), -next[1].sin(), 1e-14);
    close(project(&copy, &rot, &u).unwrap(), -1., 1e-14);
}

#[test]
fn changing_layout_or_failing_a_trial_drops_the_earlier_frames() {
    let (x, rot) = inward();
    let mut direct = rot.clone();
    direct[1].atoms.reverse();
    direct[1].mobile = vec![3, 4];
    let base = Pose::initial(&x, &rot);
    let mut trial = base.clone();
    let u = [0.5, FRAC_PI_2];
    let mut g = [[0.; 3]; 5];
    g[1][1] = 1.;
    let mut out = [f64::NAN; 2];
    for (layout, expected) in [(&rot, -u[0].cos()), (&direct, 0.), (&rot, -u[0].cos())] {
        trial.trial(&base, layout, true, &u).unwrap();
        trial.project(layout, true, &u, &g, &mut out, 0.).unwrap();
        close(out[0], expected, 1e-14);
    }
    let mut singular = base.clone();
    singular.xyz[1] = [1e-10, 0., 0.];
    assert!(trial.trial(&singular, &rot, true, &u).is_none());
    assert!(trial.project(&rot, true, &u, &g, &mut out, 0.).is_none());
    trial.trial(&base, &rot, true, &u).unwrap();
    trial.project(&rot, true, &u, &g, &mut out, 0.).unwrap();
    close(out[0], -u[0].cos(), 1e-14);
}

#[test]
fn single_coordinate_survives_cancelling_torques_and_renumbering() {
    // RE-008. In the original numbering the three x coordinates have
    // zero sum and zero first moment. A dense affine test force can hide the error.
    for (a, b) in [(0, 1), (1, 0)] {
        let mut x = [[0.; 3]; 6];
        x[a][0] = 2.;
        x[b][0] = -3.;
        x[3][0] = 1.;
        x[4][2] = 1.;
        x[5][1] = 1.;
        let turns = [
            Torsion { atoms: [5,2,4,a], mobile: vec![a,b,3,4], start: 0., ranges: vec![] },
            Torsion { atoms: [b,2,5,4], mobile: vec![4,5], start: 0., ranges: vec![] },
        ];
        let base = Pose::initial(&x, &turns);
        let mut trial = base.clone();
        let u = [0.52, -0.83];
        trial.trial(&base, &turns, true, &u).unwrap();
        let mut g = [[0.; 3]; 6];
        g[b][1] = 1.;
        let mut out = [f64::NAN; 2];
        trial.project(&turns, true, &u, &g, &mut out, 0.).unwrap();
        // Only the first turn writes b. The last turn tilts its former axis.
        close(trial.xyz[b][1], -3. * u[0].sin(), 1e-14);
        close(out[0], -3. * u[0].cos(), 1e-14);
        close(out[1], 0., 1e-14);
    }
}
