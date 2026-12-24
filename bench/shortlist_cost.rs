// Development-only driver. The generator inserts this below the dev_search modules.
use crate::objective::{Bias, RING, Search};
use crate::pose::Pose;
use crate::score::{Ligand, Pocket, Receptor};
use crate::search::{Local, Schedule, State};
use crate::topology::Site;
use crate::vina::SEARCH;
use std::panic::{catch_unwind, resume_unwind, AssertUnwindSafe};
use std::sync::atomic::{AtomicUsize, Ordering};

static COUNTS: [AtomicUsize; 7] = [const { AtomicUsize::new(0) }; 7];

fn hit(index: usize) {
    COUNTS[index].fetch_add(1, Ordering::Relaxed);
}

fn run(name: &str, rows: &[(f64, f64)], mask: &[usize], radius: f64,
       pool: usize, write: usize, inner: bool, refine: usize) {
    // One-site, fixed ligand. Source order opposes chain-index order.
    let cfg = Schedule {
        seed: 0, chains: rows.len(), steps: 0, local_steps: 0, refine,
        randomize: false, fixed: name != "chains", rmsd: radius, energy_range: 512.0, pool, write,
    };
    let atom = Site {
        kind: 2, radius: 1.9, charge: 0.0, charged: false, polar: false, aromatic: false,
        hydrophobic: false, donor: false, acceptor: false, rotatable: false, antecedent: None,
        hydrogens: vec![],
    };
    let pocket = Pocket { low: [-1.0; 3], high: [1.0; 3] };
    let rec = Receptor { sites: vec![], xyz: vec![], heavy: vec![], pocket, grid: None };
    let lig = Ligand { sites: vec![atom], pairs: vec![], penalties: vec![], torsion_count: 0 };
    let obj = Search { rec: &rec, lig: &lig, weights: SEARCH, angular: false,
                       inner: inner.then_some(pocket), anchors: &[], rings: &[],
                       ring_weights: RING, bias: Bias::Off };
    let mut local = Local::new(&Pose::initial(&[[0.0; 3]], &[]), cfg.fixed);
    let mut states = Vec::new();
    for (chain, &(x, energy)) in rows.iter().enumerate().rev() {
        let mut pose = Pose::initial(&[[x, 0.0, 0.0]], &[]);
        if name == "short" && chain + 1 == rows.len() { pose.xyz.clear(); }
        if name == "chains" {
            let state = obj.chain(&pose, &[], &cfg, chain, 0, &mut local).unwrap();
            assert_eq!(state.energy.to_bits(), energy.to_bits());
            states.push(state);
        } else {
            states.push(State { pose, energy, chain });
        }
    }
    let result = catch_unwind(AssertUnwindSafe(|| {
        obj.shortlist(states, &cfg, &[], mask, &mut local)
    }));
    print!("{name}");
    for counter in &COUNTS { print!(" {}", counter.swap(0, Ordering::Relaxed)); }
    print!(" | ");
    match result {
        Err(payload) => {
            let msg = payload.downcast_ref::<String>().map(String::as_str)
                .or_else(|| payload.downcast_ref::<&str>().copied()).unwrap_or("");
            if !matches!(name, "invalid" | "short") || !msg.starts_with("index out of bounds:") {
                resume_unwind(payload);
            }
            println!("mask-panic");
        }
        Ok(None) => println!("none"),
        Ok(Some(out)) => {
            print!("ok {}", out.len());
            for s in out {
                assert_eq!(s.pose.xyz.len(), 1);
                assert!(s.pose.angles.is_empty());
                print!(" {} {}", s.chain, s.energy.to_bits());
                for x in s.pose.xyz[0].into_iter().chain(s.pose.center) {
                    print!(" {}", x.to_bits());
                }
            }
            println!();
        }
    }
}

fn main() {
    for (name, step) in [("apart", 2.), ("boundary", 1.), ("dense", 0.)] {
        let rows: Vec<_> = (0..64).map(|i| (i as f64 * step, i as f64)).collect();
        run(name, &rows, &[0], 1., 10, 1, false, 0);
    }
    let four = [(0., 0.), (2., 1.), (4., 2.), (6., 3.)];
    run("pool", &four, &[0], 1., 3, 1, false, 0);
    run("repeated", &four, &[0, 0], 1., 0, 2, false, 0);
    run("zero-radius", &four, &[0], -0., 2, 1, false, 0);
    run("zero-quota", &four, &[0], 1., 0, 0, false, 0);
    run("empty-mask", &four, &[], 1., 2, 1, false, 0);
    run("full", &four, &[0], 1., 4, 1, false, 0);
    run("invalid", &four, &[1], 1., 0, 1, false, 0);
    run("short", &four, &[0], 1., 0, 2, false, 0);
    run("empty", &[], &[0], 1., 1, 1, false, 0);
    run("refill", &[(0., 0.), (0.5, 1.), (1., 2.), (4., 3.)], &[0], 1., 0, 2, false, 0);
    run("outside", &[(0., 0.), (9., 1.), (20., 2.)], &[0], 9., 2, 1, false, 0);
    run("signed", &[(0., 0.), (2., -0.)], &[0], 1., 1, 1, false, 0);
    run("nan", &[(0., -f64::NAN), (3., 0.)], &[0], 1., 1, 1, false, 0);
    run("nonfinite", &[(0., 0.), (f64::INFINITY, 1.), (2., 2.)], &[0], 1., 2, 1, false, 0);
    let pair = [(3., 0.), (0., 1.)];
    run("inner", &pair, &[0], 1., 1, 1, true, 0);
    run("reverse", &pair, &[0], 1., 1, 1, false, 1);
    run("failure", &[(0., 0.), (f64::MAX, 1.)], &[0], 1., 1, 1, false, 1);
    run("chains", &[(8., 70.), (10., 90.)], &[0], 1., 1, 1, false, 1);
}
