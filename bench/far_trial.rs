//! Diagnostic executable only. The generated modules include the pristine Cartesian host.
include!("front.rs");
use std::hint::black_box;
use std::time::Instant;
type Point = [f64; 3];

fn checked(expected: u64, field: &[Point], energy: f64, actual: &[Point]) {
    assert_eq!(expected, bits(energy));
    assert_eq!(field.len(), actual.len());
    for (x, y) in field.iter().zip(actual) {
        assert_eq!(x.map(bits), y.map(bits));
    }
}

fn trace<const SCREEN: bool>(obj: &objective::Search, x: &[Point],
                             expected: u64, field: &[Point]) {
    let mut a = Audit::default();
    let mut pairs = Vec::new();
    let mut routes = Vec::new();
    let mut g = vec![[f64::NAN; 3]; x.len()];
    let energy = obj.far::<SCREEN, true, _, _>(&mut a, x, &mut g,
        |inner, i, j| pairs.push([inner as usize, i, j]),
        |i, indexed, e, v| routes.push([i as u64, indexed as u64, bits(e), bits(v[0]), bits(v[1]), bits(v[2])]));
    checked(expected, field, energy, &g);
    let writes: Vec<_> = a.attachments.iter().map(|&(k, p)| [k as u64, p[0], p[1], p[2]]).collect();
    let gradient: Vec<_> = g.iter().map(|v| v.map(bits)).collect();
    println!(r#"{{"energy":{},"gradient":{:?},"pairs":{:?},"routes":{:?},"steps":{:?},"writes":{:?},"angles":{},"calls":{},"hydro":{}}}"#,
        expected, gradient, pairs, routes, a.steps, writes, a.angles, a.calls, a.hydro);
}

// Linux x86-64 CLOCK_PROCESS_CPUTIME_ID.
fn cpu() -> u64 {
    #[repr(C)]
    struct Timespec { sec: i64, nsec: i64 }
    unsafe extern "C" {
        fn clock_gettime(clock: i32, ts: *mut Timespec) -> i32;
    }
    assert!(cfg!(all(target_os="linux", target_arch="x86_64")));
    let mut ts = Timespec { sec: 0, nsec: 0 };
    // SAFETY: the buffer is a writable Linux timespec on this target.
    assert_eq!(unsafe { clock_gettime(2, &mut ts) }, 0);
    ts.sec as u64 * 1_000_000_000 + ts.nsec as u64
}

#[inline(never)]
fn measure<const SCREEN: bool>(obj: &objective::Search, x: &[Point],
                               expected: u64, field: &[Point], n: usize) -> [u64; 2] {
    let mut results = vec![f64::NAN; n];
    let mut g = vec![[f64::NAN; 3]; x.len() * n];
    let mut audit = Audit::default();
    let t = cpu();
    let start = Instant::now();
    for (e, grad) in results.iter_mut().zip(g.chunks_exact_mut(x.len())) {
        *e = black_box(obj).far::<SCREEN, false, _, _>(&mut audit, black_box(x),
            black_box(grad), |_,_,_| {}, |_,_,_,_| {});
    }
    let wall = start.elapsed().as_nanos() as u64;
    let elapsed = cpu() - t;
    assert!(audit.steps.is_empty() && audit.attachments.is_empty());
    assert_eq!(audit.calls + audit.hydro + audit.angles, 0);
    for (e, grad) in results.iter().zip(g.chunks_exact(x.len())) {
        checked(expected, field, *e, grad);
    }
    [elapsed, wall]
}

fn main() {
    let command = std::env::args().nth(1).unwrap();
    if command == "controls" { return controls(); }
    let mut weights = vina::SEARCH;
    if command == "charged" { weights.elec = 0.25; }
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
    assert!(!x.is_empty());
    let mut g = vec![[f64::NAN; 3]; x.len()];
    let expected = bits(obj.cartesian(x, &mut g));
    if command == "charged" || command == "audit" {
        trace::<false>(&obj, x, expected, &g);
        trace::<true>(&obj, x, expected, &g);
        return;
    }
    assert!(command == "AB" || command == "BA");
    let run = |arm, n| if arm == b'A' {
        measure::<false>(&obj, x, expected, &g, n)
    } else {
        measure::<true>(&obj, x, expected, &g, n)
    };
    for arm in command.bytes() { run(arm, 32); }
    let n = 1024;
    let mut times = [[0u64; 2]; 2];
    for arm in command.bytes() { times[(arm - b'A') as usize] = run(arm, n); }
    println!(r#"{{"calls":{},"A":{:?},"B":{:?},"energy":{},"gradient":{:?}}}"#,
        n, times[0], times[1], expected, g.iter().map(|v| v.map(bits)).collect::<Vec<_>>());
}
