
#[test]
fn direct_screen_preserves_axis_failure_even_at_zero_twist() {
    let t = topology::Torsion { atoms: [0,1,2,3], start: 0., ranges: vec![], mobile: vec![2,3] };
    let rot = [t];
    let p = pose::Pose::initial(&[[0.; 3]; 4], &rot);
    assert!(p.project(&rot, true, &[0.], &[[0.;3]; 4], &mut [0.], 5.).is_none());
    assert!(p.rejected(&rot, 2., 1., -1.).is_none());
    assert!(p.rejected(&[], 2., 1., -1.).is_none());
}

#[test]
fn a_valid_start_can_lose_its_axis_in_the_trial_pose() {
    let t = topology::Torsion { atoms: [0,1,2,3], start: 0., ranges: vec![], mobile: vec![2,3] };
    let rot = [t];
    let p = pose::Pose::initial(&[[0.,1.,0.], [0.;3], [1.,0.,0.], [1.,1.,0.]], &rot);
    assert!(p.rejected(&rot, 2., 1., -1.).is_some());
    let mut trial = p.clone();
    let u = [2.0_f64.powi(55), 0., 0., 0., 0., 0., 0.];
    trial.trial(&p, &rot, false, &u).unwrap();
    assert_eq!(trial.xyz[1], trial.xyz[2]);
    assert!(trial.project(&rot, false, &u, &[[0.;3]; 4], &mut [0.;7], 5.).is_none());
    assert!(trial.rejected(&rot, 2., 1., -1.).is_none());
}

#[test]
fn missing_forward_cannot_be_masked_by_a_rejection() {
    let rot = [
        topology::Torsion { atoms: [0,1,2,3], start: 0., ranges: vec![], mobile: vec![2,3,4] },
        topology::Torsion { atoms: [4,3,2,1], start: 0., ranges: vec![], mobile: vec![2,1,0] },
    ];
    let p = pose::Pose::initial(&[[-1.,0.,1.],[-1.,0.,0.],[0.;3],[0.,-1.,0.],[0.,-1.,1.]], &rot);
    assert!(!pose::direct_projection(&rot, 5));
    assert!(p.project(&rot, true, &[0.;2], &[[0.;3];5], &mut [0.;2], 5.).is_none());
    assert!(p.rejected(&rot, 2., 1., -1.).is_none());
}

#[test]
fn a_range_penalty_changes_the_energy_decision() {
    let t = topology::Torsion { atoms: [0,1,2,3], start: 1., ranges: vec![(0.,0.5)], mobile: vec![2,3] };
    let rot = [t];
    let p = pose::Pose::initial(&[[0.,1.,0.], [0.;3], [1.,0.,0.], [1.,1.,0.]], &rot);
    let penalty = p.project(&rot, true, &[0.], &[[0.;3]; 4], &mut [0.], 5.).unwrap();
    assert_eq!(penalty, 1.25);
    assert!(armijo(1., 0., -1.));
    assert_eq!(p.rejected(&rot, 0., 1., -1.), Some(penalty));
}

#[test]
fn the_predicted_decrease_and_signed_zero_are_observable() {
    let p = pose::Pose::initial(&[[0.; 3]], &[]);
    assert!(p.rejected(&[], 0.99995, 1., -1.).is_some());
    assert!(p.rejected(&[], 0.99995, 1., -0.1).is_none());
    assert!(p.rejected(&[], 1. - 0.0001, 1., -1.).is_none());
    assert_eq!(p.rejected(&[], -0., -1., -1.).unwrap().to_bits(), 0);
    assert!(p.rejected(&[], f64::INFINITY, 1., -1.).is_none());
}

#[test]
fn energy_pass_still_needs_a_finite_norm_and_the_last_scale_can_win() {
    let mut w = minimize::Workspace::new(1);
    let mut x = [0.];
    let mut attempts = 0;
    let result = w.search_step(&mut x, 1, 1e-5, f64::INFINITY, |p, grad, gate| {
        if gate.is_none() { grad[0] = -1.; return Some(0.); }
        attempts += 1;
        assert_eq!(p[0], 2.0_f64.powi(1 - attempts));
        grad[0] = if attempts == 16 { 0. } else { f64::MAX };
        Some(-1.)
    }, |_, _, _| true).unwrap();
    assert_eq!((attempts, result.steps, result.evaluations), (16, 1, 17));
    assert_eq!(x, [2.0_f64.powi(-15)]);
}

#[test]
fn exhaust_all_sixteen_rejections_without_consuming_the_trial_gradient() {
    let mut w = minimize::Workspace::new(1);
    let mut x = [-0.];
    let result = w.search_step(&mut x, 2, 1e-5, f64::INFINITY, |_, g, gate| {
        g[0] = if gate.is_some() { f64::NAN } else { -1. };
        Some(0.)
    }, |_, _, _| true).unwrap();
    assert_eq!((result.evaluations, result.steps, result.stop), (17, 0, minimize::Stop::LineSearch));
    assert_eq!(x[0].to_bits(), (-0.0_f64).to_bits());
    assert_eq!(result.norm, 1.);
}
