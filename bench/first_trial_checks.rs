
#[test]
fn only_the_first_line_is_rescaled() {
    for half in [false, true] {
        let mut w = minimize::Workspace::new(1);
        w.half = half;
        let mut xs = Vec::new();
        let mut x = [0.0];
        let m = w.minimize(&mut x, 2, 1e-5, |p, g| {
            xs.push(p[0]);
            g[0] = -1.0;
            Some(-p[0])
        }).unwrap();
        assert_eq!(xs, if half { vec![0.0, 0.5, 1.5] } else { vec![0.0, 1.0, 2.0] });
        assert_eq!((m.first_attempts, m.first_calls), (1, 1));
    }
}

#[test]
fn first_line_can_be_cut_short_without_an_acceptance() {
    for (quota, calls, steps) in [(1, 0, 0), (2, 1, 0), (3, 2, 1)] {
        let mut w = minimize::Workspace::new(1);
        w.half = true;
        w.allowance = quota;
        let mut x = [0.0];
        let m = w.minimize(&mut x, 8, 1e-5, |p, g| {
            g[0] = 4.0 * (p[0] - 1.0);
            Some(2.0 * (p[0] - 1.0).powi(2))
        }).unwrap();
        assert_eq!((m.evaluations, m.steps), (quota, steps));
        assert_eq!((m.first_attempts, m.first_calls), (calls, calls));
        assert_eq!(x[0], steps as f64);
        assert_eq!(m.interrupt, if steps == 0 { 1 } else { 0 });
    }
}
