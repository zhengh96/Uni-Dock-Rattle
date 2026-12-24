//! Synthetic development diagnostic. The full turn is supplied to Workspace
//! explicitly. Local::optimize itself always starts from a zero displacement.
#[path = "dev_search.rs"]
#[expect(dead_code, reason = "The shared module's stdin driver is unused in this probe.")]
mod preview;
pub use preview::*;

use geometry::Point;
use minimize::Workspace;
use objective::{Bias, Search, RING};
use pose::Pose;
use search::Local;
use std::f64::consts::TAU;

fn evaluate(obj: &Search, base: &Pose, p: &mut Pose, u: &[f64],
            field: &mut [Point], out: &mut [f64]) -> Option<f64> {
    p.trial(base, &[], false, u)?;
    let score = obj.cartesian(&p.xyz, field);
    Some(score + p.project(&[], false, u, field, out, 5.)?)
}

fn same_pose(a: &Pose, b: &Pose) {
    assert_eq!(a.center.map(f64::to_bits), b.center.map(f64::to_bits));
    assert!(a.angles.is_empty() && b.angles.is_empty());
    assert_eq!(a.xyz.len(), b.xyz.len());
    for (p, q) in a.xyz.iter().zip(&b.xyz) {
        assert_eq!(p.map(f64::to_bits), q.map(f64::to_bits));
    }
}

fn probe(side: i32) {
    let (x, k) = if side == 0 { (1.5, -1.) } else { (1., 1.) };
    let batch = input::parse(&format!(
        "RD3 -4 -4 -4 4 4 4 1   1 0 0 0 0  20 0 0 6 0 2 0 0
         1   4 3 0 0 0
         1 0 0 6 0 2 0 0   -1 0 0 6 0 2 0 0
         0 1 0 6 0 2 0 0    0 -1 0 6 0 2 0 0
         0 2  2 1  1 3
         2 0   0 {x} {side} 0 {k} 1   1 {} {} 0 {k} 1   0", -x, -side
    )).expect("four-site RD3 input");
    let inp = &batch.inputs[0];
    let obj = Search {
        rec: &batch.receptor, lig: &inp.ligand, weights: vina::SEARCH, angular: batch.angular,
        inner: None, anchors: &inp.anchors, rings: &inp.rings, ring_weights: RING,
        bias: Bias::Gaussian(1.),
    };
    assert!(obj.rec.heavy.is_empty() && obj.lig.pairs.is_empty() && obj.lig.penalties.is_empty());
    assert!(inp.rotations.is_empty() && inp.anchors.len() == 2);
    let base = Pose::initial(&inp.xyz, &[]);
    let mut returned = base.clone();
    let mut field = [[f64::NAN; 3]; 4];
    let mut projected = [f64::NAN; 6];
    let mut u = [0., 0., 0., TAU, 0., 0.];
    let mut calls = 0;
    let old = Workspace::new(6).minimize(&mut u, 24, 1e-5, |step, grad| {
        calls += 1;
        let energy = evaluate(&obj, &base, &mut returned, step, &mut field, grad)?;
        projected.copy_from_slice(grad);
        Some(energy)
    }).expect("full-turn minimization");
    // Only a first-call stop lets us reuse the last trial as the returned pose.
    assert_eq!((calls, old.evaluations, old.steps), (1, 1, 0));
    assert_eq!(u, [0., 0., 0., TAU, 0., 0.]);

    let mut trial = returned.clone();
    let mut fresh_field = [[f64::NAN; 3]; 4];
    let mut reset = [f64::NAN; 6];
    let same = evaluate(&obj, &returned, &mut trial, &[0.; 6], &mut fresh_field, &mut reset)
        .expect("zero trial on returned pose");
    same_pose(&returned, &trial);
    assert_eq!(same.to_bits(), old.energy.to_bits());
    assert_eq!(field.map(|v| v.map(f64::to_bits)), fresh_field.map(|v| v.map(f64::to_bits)));
    let [minus, plus] = [-0.125, 0.125].map(|angle| {
        evaluate(&obj, &returned, &mut trial, &[0., 0., 0., 0., 0., angle],
                 &mut fresh_field, &mut [0.; 6]).expect("signed z trial")
    });

    let mut accepted = returned.clone();
    let new = Local::new(&accepted, false).optimize(&obj, &[], &mut accepted, false, 1)
        .expect("one ordinary local step");
    if side == 0 {
        same_pose(&returned, &accepted);
    } else {
        assert!(accepted.xyz[0][1] * (side as f64) < 0.);
    }
    assert_eq!(obj.cartesian(&accepted.xyz, &mut fresh_field).to_bits(), new.energy.to_bits());
    let values = [old.energy, old.norm, minus, plus, new.energy, new.norm];
    println!("[{side},{:?},{:?},{field:?},{projected:?},{reset:?},{values:?},\
              [\"{:?}\",{},{}],[\"{:?}\",{},{}]]",
             returned.xyz, returned.center, old.stop, old.evaluations, old.steps,
             new.stop, new.evaluations, new.steps);
}

fn main() {
    for side in [1, -1, 0] { probe(side); }
}
