//! UDR-FARFLAGS01, compiled only by far_flags.py with the translated kernels.
use std::io::Read;
include!("kernels.rs");
pub mod geometry;
pub mod grid;
pub mod input;
pub mod topology;
pub mod torsion;
pub mod vina;
pub mod cutoff;
pub mod score;
pub mod objective;

fn bits(x: f64) -> u64 {
    assert!(x.is_finite());
    x.to_bits()
}

#[derive(Default)]
struct Audit {
    screened: bool,
    calls: usize,
    hydro: usize,
    angles: usize,
    steps: Vec<[u64; 5]>,
    attachments: Vec<(usize, [u64; 3])>,
}

fn omit(gap: f64, h: f64) -> bool {
    // Search forces the aromatic weight to +0. A finite negative
    // factor gives two -0 addends on the flat tail, even at the knot.
    gap >= 1.5 && h < 0. && h.is_finite()
}

impl Audit {
    fn flags(&mut self, a: &topology::Site, b: &topology::Site, gap: f64, h: f64)
        -> (bool, bool, bool)
    {
        if self.screened && omit(gap, h) { return (false, false, false); }
        self.calls += 1;
        let flags = a.contact_flags(b);
        self.hydro += usize::from(flags.0);
        flags
    }
}

fn controls() {
    let h = vina::SEARCH.hydrophobic;
    let tiny = f64::from_bits(1);
    let knot = 1.5_f64;
    for gap in [knot, knot.next_up(), 4.] {
        for weight in [h, -tiny, -f64::MAX] {
            assert!(omit(gap, weight));
            for prior in [0., -0., tiny, -tiny, f64::MAX, -f64::MAX, 1., -1.] {
                for aromatic in [true, false] {
                    let z = add_hydrophobic(gap, weight, 0., aromatic, prior, prior);
                    assert_eq!([bits(z.0), bits(z.1)], [0, 0]);
                    assert_eq!([bits(z.4), bits(z.5)], [bits(prior); 2]);
                    // The masked step's unused hydrophobic component is +0.
                    assert_eq!(bits(z.2), bits(-0.));
                }
            }
        }
    }
    // Two counterexamples to broadening the screen.
    for weight in [-0., 0., tiny, 1.] {
        assert!(!omit(knot, weight));
        let z = add_hydrophobic(knot, weight, 0., false, -0., -0.);
        assert_eq!([bits(z.4), bits(z.5)], [0; 2]);
    }
    assert!(!omit(knot, f64::NEG_INFINITY));
    assert!(!omit(knot.next_down(), h));
    let z = add_hydrophobic(knot.next_down(), h, 0., false, 0., 0.);
    assert!(z.4 < 0. && z.5 > 0.);
    for a in 0..16 {
        for b in 0..16 {
            let hydro = a & b & 1 != 0;
            let aromatic = a & b & 2 != 0;
            let bond = a & 4 != 0 && b & 8 != 0 || a & 8 != 0 && b & 4 != 0;
            let flags = contact_flags(a & 1 != 0, a & 2 != 0, a & 4 != 0, a & 8 != 0,
                                      b & 1 != 0, b & 2 != 0, b & 4 != 0, b & 8 != 0);
            assert_eq!(flags, (hydro, aromatic, bond));
            for r in [3., 4., 5.5, 6.] {
                let gap = r - 4.;
                let masked = if omit(gap, h) { (false, false, false) } else { flags };
                for on in [false, true] {
                    assert_eq!(angle_gate(on, masked.2, r, 4.), on && bond && r < 4.);
                }
                let score = |f: (bool, bool, bool)| {
                    let w = vina::SEARCH;
                    let z = pair_contacts(gap, w.gauss1, w.gauss2, w.repulsion, h, 0., w.hbond,
                                          0.75, f.0, f.1, f.2).2;
                    [z.2, z.4, z.5].map(bits)
                };
                assert_eq!(score(masked), score(flags));
            }
        }
    }
}

fn main() {
    let mut weights = vina::SEARCH;
    match std::env::args().nth(1).as_deref() {
        Some("controls") => return controls(),
        Some("charged") => weights.elec = 0.25,
        Some("search") => (),
        _ => panic!("expected controls, charged or search"),
    }
    let mut src = String::new();
    std::io::stdin().read_to_string(&mut src).unwrap();
    let b = input::parse(&src).unwrap();
    assert_eq!(b.inputs.len(), 1);
    let f = &b.inputs[0];
    let obj = objective::Search {
        rec: &b.receptor, lig: &f.ligand, weights, angular: b.angular, inner: None,
        anchors: &[], rings: &[], bias: objective::Bias::Off, ring_weights: objective::RING,
    };
    let x = &f.xyz;
    let mut direct_g = vec![[f64::NAN; 3]; x.len()];
    let direct = bits(obj.cartesian(x, &mut direct_g));
    let run = |screened| {
        let mut audit = Audit { screened, ..Audit::default() };
        let mut g = vec![[f64::NAN; 3]; x.len()];
        let mut events = Vec::new();
        let mut routes = Vec::new();
        let energy = obj.trial(&mut audit, x, &mut g, |k, i, j| events.push((k, i, j)),
            |i, indexed, e, v| routes.push((i, indexed, bits(e), v.map(bits))));
        assert_eq!(direct, bits(energy));
        for (a, b) in g.iter().zip(&direct_g) { assert_eq!(a.map(bits), b.map(bits)); }
        assert_eq!(audit.steps.len(), events.iter().filter(|e| !e.0).count());
        (audit, events, routes)
    };
    let (a, pairs, routes) = run(false);
    let (b, actual, rows) = run(true);
    assert!(a.calls > 0 && a.calls == a.steps.len() && !routes.is_empty());
    assert_eq!(pairs, actual);
    assert_eq!(routes, rows);
    assert_eq!(a.steps, b.steps);
    assert_eq!(a.attachments, b.attachments);
    assert_eq!(a.angles, b.angles);
    println!(r#"{{"hits":{},"skipped":{},"hydro_saved":{},"angles":{},"attachments":{}}}"#,
             a.calls, a.calls - b.calls, a.hydro - b.hydro, a.angles, a.attachments.len());
}
