"""One disclosed synthetic Jacobian, with production recovery and write bodies."""
import math
from pathlib import Path
import struct
import subprocess


ROOT = Path(__file__).resolve().parents[1]
IDS = (2, 0, 4, 1)
RATE = 2.0**1020


def word(x):
    return struct.unpack(">Q", struct.pack(">d", x))[0]


def body(code, name):
    start = f"pub fn {name}("
    assert code.count(start) == 1
    pre, body = code[code.index(start):].split("\n{", 1)
    return pre.split("\n    ensures")[0] + "\n{" + body.split("\n}", 1)[0] + "\n}\n"


def source():
    lib = (ROOT / "physics/src/lib.rt").read_text()
    host = (ROOT / "physics/src/torsion.rs").read_text()
    # Supply a synthetic angle and Jacobian in place of the geometric stage.
    # The host's actual strain loop selects the gradient update strategy.
    return """
use std::f64::consts::PI;
type Point = [f64;3];
// Synthetic input angle and its matching side isolate the write transaction.
mod central {
    pub fn checked_side(_: [super::Point; 4], _: f64, _: [super::Point; 4]) -> Option<i8> { Some(-1) }
}
fn dihedral(q: [Point;4]) -> Option<(f64,[Point;4])> {
    Some((-2.0_f64.powi(-120), q))
}
""" + host[host.index("#[derive"):host.index("/// Return phi")] + """
mod native {
""" + body(lib, "strain_write") + """
}
fn strain_write(w:f64, r:f64, x:f64, y:f64, z:f64, a:f64, b:f64, c:f64)
    -> (f64,f64,f64,f64,f64,f64,f64) {
    println!("{} {} {} {} {} {} {}", r.to_bits(), x.to_bits(), y.to_bits(), z.to_bits(),
             a.to_bits(), b.to_bits(), c.to_bits());
    native::strain_write(w,r,x,y,z,a,b,c)
}
""" + "".join(body(lib, n) for n in ("strain_ramp", "recover_peak", "accumulate")) + \
        host[host.index("fn evaluate("):] + """
fn main() {
    let mut xyz = [[0.0;3];5];
    let mut gradient = [[0.0;3];5];
    let mut words = std::env::args().skip(1).map(|x| f64::from_bits(x.parse().unwrap()));
    for p in xyz.iter_mut().chain(gradient.iter_mut()) {
        for x in p.iter_mut() { *x = words.next().unwrap(); }
    }
    let p = Penalty { atoms: [2,0,4,1], kind: 1, tolerance: (PI/3.).next_down(),
                      share: 2.0_f64.powi(968) };
    let energy = strain(&[p], &xyz, Some(&mut gradient), 0.5);
    println!("{}", energy.to_bits());
    for p in gradient { println!("{} {} {}", p[0].to_bits(), p[1].to_bits(), p[2].to_bits()); }
}
"""


def test_ordered_attempt_and_complete_replay(tmp_path):
    src = tmp_path / "transaction.rs"
    exe = src.with_suffix("")
    src.write_text(source())
    subprocess.run(["rustc", "--edition=2024", "-O", src, "-o", exe], check=True)
    for fault in (None, *range(12), "late-add"):
        jac = [[float(j*3+i+1) for i in range(3)] for j in range(5)]
        old = [[-0.0, -2.0, 3.0] for _ in range(5)]
        jac[IDS[3]][2] = 16.0
        old[3] = [-0.0, 7.0, 8.0]
        if fault == "late-add":
            old[IDS[3]][2] = 2.0**1023
        elif fault is not None:
            jac[IDS[fault // 3]][fault % 3] = 32.0
        first_bad = next((j for j, k in enumerate(IDS)
                          if any(not math.isfinite(a + (0.5*RATE)*b)
                                 for a, b in zip(old[k], jac[k], strict=True))), None)
        assert first_bad == (None if fault is None else 3 if fault == "late-add" else fault // 3)
        args = [str(word(x)) for row in jac + old for x in row]
        output = subprocess.run([exe, *args], check=True, text=True, capture_output=True)
        lines = [tuple(map(int, line.split())) for line in output.stdout.splitlines()]
        attempted = IDS if first_bad is None else IDS[:first_bad+1]
        calls = [(RATE, k) for k in attempted]
        if first_bad is not None:
            calls.extend((0.0, k) for k in IDS)
        expected = [tuple(map(word, [r, *jac[k], *old[k]])) for r, k in calls]
        assert lines[:-6] == expected
        # strain returns the unweighted subtotal before strain_finish.
        assert lines[-6] == (word(2.0**968),)
        rate = RATE if first_bad is None else 0.0
        final = [list(row) for row in old]
        for k in IDS:
            final[k] = [a + (0.5*rate)*b for a, b in zip(old[k], jac[k], strict=True)]
        assert lines[-5:] == [tuple(map(word, row)) for row in final]
        if first_bad is not None:
            # Replaying +0 changes a previous -0. Skipping replay is observable.
            assert word(final[IDS[0]][0]) != word(old[IDS[0]][0])


def test_staging_is_not_valid_for_duplicate_sites():
    assert (1.0 + 2.0) + 4.0 != 1.0 + 4.0
    reader = (ROOT / "physics/src/input.rs").read_text()
    assert 'return Err("repeated dihedral atom")' in reader


def test_formal_entry_and_witnesses():
    code = (ROOT / "roundoff/src/PeakCommit.antt").read_text()
    for marker in ("N.strain_write ", "pub four :", "pub late_failure :", "pub neighbor :"):
        assert marker in code
