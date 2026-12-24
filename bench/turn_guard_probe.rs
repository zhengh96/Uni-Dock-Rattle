//! Synthetic solver checks and projection replay. The latter never scores.
#[path = "dev_search.rs"]
#[expect(dead_code, reason = "The ordinary development main reads docking requests.")]
mod preview;
pub use preview::*;

#[path = "turn_guard.rs"]
mod guard;

use geometry::Point;
use guard::{Reading, inspect};
use minimize::{Stop, Workspace};
use objective::{Bias, RING, Search};
use pose::Pose;
use std::f64::consts::{E, TAU};

fn packet(index: usize, line: &str) {
    let mut fields = line.split_ascii_whitespace();
    let n: usize = fields.next().unwrap().parse().unwrap();
    let mut point = || -> Point {
        std::array::from_fn(|_| f64::from_bits(fields.next().unwrap().parse().unwrap()))
    };
    let center = point();
    let rotation = point();
    let (xyz, g): (Vec<_>, Vec<_>) = (0..n).map(|_| (point(), point())).unzip();
    assert!(fields.next().is_none());
    let Reading::Free { reset, torque_above, rigid_above } =
        inspect(Stop::Gradient, false, center, &xyz, &g) else { panic!("invalid field") };

    // Independent API comparison on the same rigid sites. No objective call.
    let mut pose = Pose::initial(&xyz, &[]);
    pose.center = center;
    let project = |v: Point| {
        let mut out = [f64::NAN; 6];
        pose.project(&[], false, &[0., 0., 0., v[0], v[1], v[2]], &g, &mut out, 5.).unwrap();
        out.map(f64::to_bits)
    };
    assert_eq!(reset.map(f64::to_bits), project([0.; 3]));
    println!("[{index},{n},{:?},{:?},{torque_above},{rigid_above}]",
             project(rotation), reset.map(f64::to_bits));
}

fn fixture(name: &str) -> String {
    let prefix = "RD3 -4 -4 -4 4 4 4 1  1 0 0 0 0  20 0 0 6 0 2 0 0  1";
    if name == "hidden" || name == "radial" {
        let (x, y, k) = if name == "hidden" { (1., 1., 1.) } else { (1.5, 0., -1.) };
        format!("{prefix} 4 3 0 0 0
            1 0 0 6 0 2 0 0  -1 0 0 6 0 2 0 0  0 1 0 6 0 2 0 0  0 -1 0 6 0 2 0 0
            0 2  2 1  1 3
            2 0  0 {x} {y} 0 {k} 1  1 {} {} 0 {k} 1  0", -x, -y)
    } else {
        // E(x)=-e exp(-(x-1)^2). The first trial overshoots and the
        // half-step reaches the stationary center within roundoff.
        format!("{prefix} 1 0 0 0 0  0 0 0 6 0 2 0 0  1 0  0 1 0 0 {} 1  0", -E)
    }
}

fn words(points: &[Point], dst: &mut Vec<u64>) {
    for p in points { dst.extend(p.map(f64::to_bits)); }
}

fn solve(name: &str, enabled: bool) -> Vec<u64> {
    let batch = input::parse(&fixture(name)).expect("synthetic RD3");
    let inp = &batch.inputs[0];
    let obj = Search {
        rec: &batch.receptor, lig: &inp.ligand, weights: vina::SEARCH, angular: batch.angular,
        inner: None, anchors: &inp.anchors, rings: &inp.rings, ring_weights: RING,
        bias: Bias::Gaussian(1.),
    };
    let fixed = name == "fixed";
    let base = Pose::initial(&inp.xyz, &[]);
    let mut trial = base.clone();
    let mut g = vec![[0.; 3]; inp.xyz.len()];
    let mut u = vec![0.; if fixed { 0 } else { 6 }];
    if name == "hidden" || name == "radial" { u[3] = TAU; }
    let limit = if name == "iterations" { 0 } else { 24 };
    let mut calls = 0;
    let mut history = Vec::new();
    let mut last = u.clone();
    let mut solver = Workspace::new(u.len());
    let m = solver.minimize(&mut u, limit, 1e-5, |step, projected| {
        trial.trial(&base, &[], fixed, step)?;
        calls += 1;
        let e = obj.cartesian(&trial.xyz, &mut g);
        let penalty = trial.project(&[], fixed, step, &g, projected, 5.)?;
        last.copy_from_slice(step);
        history.extend(step.iter().map(|a| a.to_bits()));
        words(&trial.xyz, &mut history);
        words(&g, &mut history);
        history.extend(projected.iter().map(|a| a.to_bits()));
        history.push(e.to_bits());
        // Negative control forces all Armijo trials to be rejected.
        Some(if name == "rejected" { 0. } else { e + penalty })
    }).expect("minimum");
    if m.stop == Stop::Gradient {
        assert!(last.iter().zip(&u).all(|(a,b)| a.to_bits() == b.to_bits()));
    }
    if name == "rejected" { assert_ne!(last, u); }
    if enabled {
        let reading = inspect(m.stop, fixed, trial.center, &trial.xyz, &g);
        let (visits, alert) = match reading {
            Reading::Free { torque_above, .. } => {
                assert!(!fixed && m.stop == Stop::Gradient);
                (g.len(), torque_above)
            },
            Reading::NotGradient => { assert!(m.stop != Stop::Gradient); (0, false) },
            Reading::Fixed => { assert!(fixed && m.stop == Stop::Gradient); (0, false) },
            Reading::Invalid => panic!("invalid synthetic field"),
        };
        println!("[\"{name}\",\"{:?}\",{calls},{},{visits},{alert}]", m.stop, m.steps);
    }
    assert_eq!(calls, m.evaluations);
    // Reconstruct Workspace's accepted coordinates, including the manually
    // supplied nonzero initial vector. This check does not call cartesian.
    trial.trial(&base, &[], fixed, &u).unwrap();
    words(&trial.xyz, &mut history);
    words(&[trial.center], &mut history);
    history.extend(u.iter().map(|x| x.to_bits()));
    history.extend([m.energy.to_bits(), m.norm.to_bits(), m.steps as u64, calls as u64, m.stop as u64]);
    history
}

fn main() {
    if std::env::args().nth(1).as_deref() == Some("--exercise") {
        for name in ["hidden", "radial", "fixed", "backtrack", "iterations", "rejected"] {
            assert_eq!(solve(name, false), solve(name, true), "diagnostic changed trajectory");
        }
        let bad = [[f64::NAN; 3]];
        assert!(matches!(inspect(Stop::Gradient, false, [0.; 3], &bad, &bad), Reading::Invalid));
        assert!(matches!(inspect(Stop::Gradient, false, [0.; 3], &bad, &[]), Reading::Invalid));
        assert!(matches!(inspect(Stop::Gradient, true, [0.; 3], &bad, &bad), Reading::Fixed));
        assert!(matches!(inspect(Stop::LineSearch, false, [0.; 3], &bad, &bad), Reading::NotGradient));
        return;
    }
    for (i, line) in std::io::stdin().lines().enumerate() { packet(i, &line.unwrap()); }
}
