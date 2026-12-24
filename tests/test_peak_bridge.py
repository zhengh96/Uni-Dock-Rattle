"""Independent decision and bit replay for the two actual peak calls."""
from fractions import Fraction as Q
import math
from pathlib import Path
import struct
import subprocess

from scripts.proof_audit import MUTATIONS


ROOT = Path(__file__).resolve().parents[1]
TINY = 2.0**-1074
HALF = math.pi / 3


def word(x):
    return struct.unpack(">Q", struct.pack(">d", x))[0]


def selected(x, h, t, s):
    w = Q(float(Q(h) - Q(t)))
    d = Q(abs(x))
    return 0 < d < w and 0 < Q(s) <= 2**1020 * w and Q(float(w - d)) == w


def test_predicate_detects_ties_but_retains_exact_zero():
    # Even and odd endpoints of the same rounded subtraction tie.
    assert selected(2.0**-54, 1.0, 0.0, 1.0)
    assert not selected(2.0**-53, HALF, 0.0, 1.0)
    assert selected(-TINY, HALF, 0.0, TINY)
    assert not selected(-0.0, HALF, 0.0, 1.0)
    assert not selected(TINY, HALF, 0.0, -0.0)
    assert not selected(TINY, HALF, HALF, 1.0)
    assert not selected(0.25, 1.0, 0.0, 1.0)
    assert selected(2.0**-120, HALF, math.nextafter(HALF, 0.0), 2.0**968)
    assert not selected(2.0**-120, HALF, math.nextafter(HALF, 0.0), 2.0**1023)


def body(name):
    code = (ROOT / "physics/src/lib.rt").read_text()
    start = f"pub fn {name}("
    assert code.count(start) == 1
    signature, clauses = code[code.index(start):].split("\n", 1)
    return signature + "\n{" + clauses.split("\n{", 1)[1].split("\n}", 1)[0] + "\n}\n"


def test_real_calls_preserve_prior_or_recover_signed_rate(tmp_path):
    program = tmp_path / "probe"
    src = program.with_suffix(".rs")
    src.write_text(body("strain_ramp") + body("recover_peak") + """
fn main() {
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let mut words = line.split_whitespace().map(|w| w.parse::<u64>().unwrap());
        let mut value = || f64::from_bits(words.next().unwrap());
        let (x, h, t, s) = (value(), value(), value(), value());
        let d = x.abs();
        let neg = x < 0.;
        let r = strain_ramp(d, neg, h, t, s, false);
        let out = recover_peak(d, !neg, r.0, r.1, s, r.3);
        println!("{} {} {} {} {}", r.0.to_bits(), r.1.to_bits(), r.2.to_bits(),
                 r.3.to_bits(), out.to_bits());
    }
}
""")
    subprocess.run(["rustc", "--edition=2024", "-O", src, "-o", program], check=True)
    rows = [
        (x, h, t, s)
        for h, t in ((HALF, 0.0), (HALF, 0.125), (HALF, math.nextafter(HALF, 0.0)),
                     (1.0, 0.0), (1.75, 0.0), (HALF, HALF), (0.0, 0.0), (2*TINY, 0.0))
        for w in (h - t,)
        for x in (0.0, -0.0, TINY, -TINY, -2.0**-120, 2.0**-60, -2.0**-60,
                  2.0**-54, 2.0**-53, w/2, w, h, math.nextafter(h, math.inf), 1.0e308)
        for s in (0.0, -0.0, TINY, 1.0, 2.0**1020*w, math.nextafter(2.0**1020*w, math.inf),
                  2.0**1023)
    ]
    payload = "".join(" ".join(str(word(x)) for x in row) + "\n" for row in rows)
    proc = subprocess.run([program], input=payload, capture_output=True, text=True, check=True)
    saw = set()
    for row, line in zip(rows, proc.stdout.splitlines(), strict=True):
        x, h, t, s = row
        width, height, energy, old, out = map(int, line.split())
        w = Q(float(Q(h) - Q(t)))
        assert width == word(float(w)) and height == word(float(w - Q(abs(x))))
        if selected(*row):
            assert height == width and energy == word(s) and old == word(0.0)
            q = Q(s) / w
            assert out == word(-math.copysign(float(q), x))
            saw.add("left" if x < 0 else "right")
        else:
            assert out == old
            if old in (word(-0.0), word(-math.inf), word(math.inf)):
                saw.add(old)
    assert saw == {"left", "right", word(-0.0), word(-math.inf), word(math.inf)}


def test_two_generated_calls_and_coverage_of_controls():
    source = ROOT / "roundoff/src"
    text = (source / "PeakBridge.antt").read_text()
    assert "pub mod PeakBridge" in (source / "Lib.antt").read_text()
    assert "N.strain_ramp d negative h t s false r" in text
    assert "N.recover_peak d (not negative) r.0 r.1 s r.3 out" in text
    assert "C.guarded " in text and "C.transfer " in text
    cases = [(name.split(".")[-1], a, b) for _, name, a, b in MUTATIONS
             if name.startswith("DockRoundoff.PeakBridge.")]
    assert {"select", "fallback", "choose"} <= {name for name, _, _ in cases}
    assert all(a != b and text.count(a) == 1 for _, a, b in cases)
