
#[test]
fn quota_interrupts_before_an_unevaluated_trial_and_preserves_the_incumbent() {
    use minimize::Workspace;
    for (quota, expected, steps) in [(1, 0.0, 0), (2, 0.0, 0), (3, 1.0, 1)] {
        let mut w = Workspace::new(1);
        w.allowance = quota;
        let mut x = [0.0];
        let mut count = 0;
        let m = w.minimize(&mut x, 8, 1e-5, |p, g| {
            count += 1;
            g[0] = 2.0 * (p[0] - 1.0);
            Some((p[0] - 1.0).powi(2))
        }).unwrap();
        assert_eq!((count, m.evaluations, m.steps), (quota, quota, steps));
        assert_eq!(x, [expected]);
        assert_eq!(m.interrupt, if quota == 3 { 0 } else { 1 });
        assert_eq!(m.work[0], quota - 1);
    }
}

#[test]
fn checkpoint_rejects_only_strictly_poor_returns() {
    for (cut, expected) in [(-1.0, 0), (-1.001, 2)] {
        let mut w = minimize::Workspace::new(1);
        w.allowance = 10;
        w.check_at = 1;
        w.bound = cut;
        let mut x = [0.0];
        let m = w.minimize(&mut x, 3, 1e-5, |p, g| {
            g[0] = -1.0;
            Some(-p[0])
        }).unwrap();
        assert_eq!(m.checked, Some(-1.0));
        assert_eq!(m.interrupt, expected);
        assert_eq!(m.steps, if expected == 2 { 1 } else { 3 });
    }
}
