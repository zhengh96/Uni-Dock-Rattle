"""Development replay of the isolated rate kernel, including both signed zeros."""
from fractions import Fraction
import math
from pathlib import Path
import struct
import subprocess

from scripts.proof_audit import MUTATIONS


ROOT = Path(__file__).resolve().parents[1]
WIDTH = math.pi / 3
TINY = 2.0**-1074
HEADER = """pub fn cis_rate(dist: f64, positive: bool, width: f64, share: f64) -> f64
    ensures rate { specs.same result (specs.cut_rate share positive width ((le dist specs.zero) || (le width dist))) }
"""


def bits(x):
    return struct.unpack(">Q", struct.pack(">d", x))[0]


def test_subtracting_first_loses_the_live_branch():
    for d in (TINY, 2.0**-60):
        assert 0 < d < WIDTH and WIDTH - d == WIDTH
        assert Fraction(WIDTH) - Fraction(d) < Fraction(WIDTH)
    assert WIDTH - 2.0**-53 < WIDTH


def test_positive_width_does_not_guarantee_finite_rate():
    assert 0.0 < TINY < 2 * TINY and (1.0 / (2 * TINY)) == math.inf
    # If width exceeds 2, the least positive share can round to zero.
    assert TINY / 3.0 == 0.0


def test_exact_half_period_cost_cannot_be_dropped():
    def atan_reciprocal(k):
        def series(n):
            return sum(Fraction((-1)**j, (2*j+1)*k**(2*j+1)) for j in range(n))
        return series(32), series(33)

    # Enclose the true half-period using the alternating Machin series.
    a, b = atan_reciprocal(5)
    c, d = atan_reciprocal(239)
    halves = (16*a/3 - 4*d/3, 16*b/3 - 4*c/3)
    assert WIDTH < halves[0] < halves[1]
    for tol in (0.0, 0.125, math.nextafter(WIDTH, 0.0)):
        width = Fraction(WIDTH - tol)
        q = 1 / width
        rounded = Fraction(float(q))
        numerical = q / 2**53 + Fraction(1, 2**1075)
        for h in halves:
            exact_width = h - Fraction(tol)
            physical = 1 / exact_width
            transfer = abs(q * (exact_width - width) / exact_width)
            assert abs(rounded - physical) <= numerical + transfer
            if tol > 1:
                assert abs(rounded - physical) > physical / 4


def test_isolated_body_against_exact_quotients(tmp_path):
    text = (ROOT / "bench/cis_rate.rt").read_text()
    assert text.count(HEADER) == 1
    body = text.split(HEADER)[1]
    assert body.startswith("{") and body.rstrip().endswith("}")
    source = tmp_path / "body.rs"
    program = tmp_path / "probe"
    source.write_text(HEADER.splitlines()[0] + "\n" + body + """
fn main() {
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let mut words = line.split_whitespace().map(|x| x.parse::<u64>().unwrap());
        let mut take = || f64::from_bits(words.next().unwrap());
        let result = cis_rate(take(), take() != 0.0, take(), take());
        println!("{}", result.to_bits());
    }
}
""")
    subprocess.run(["rustc", "--edition=2024", "-C", "opt-level=2", source, "-o", program],
                   check=True)
    cases = []
    expected = []
    for width in (WIDTH, WIDTH - 0.125, 1.75, 0.25, 2.0**-53, 0.0):
        for d in (0.0, -0.0, TINY, 2.0**-60, 2.0**-53, width/2,
                  math.nextafter(width, 0.0), width, math.nextafter(width, math.inf), WIDTH):
            for share in (0.0, -0.0, TINY, 1.0, 3.0, width * 2.0**1020):
                for positive in (False, True):
                    cases.append(" ".join(str(bits(x)) for x in (d, positive, width, share)))
                    if not 0 < d < width:
                        expected.append(bits(0.0))
                        continue
                    if share == 0.0:
                        expected.append(bits(-share if positive else share))
                        continue
                    sign = -1 if positive else 1
                    q = Fraction(share) / Fraction(width)
                    exact = sign*q
                    expected.append(bits(float(exact)))
                    assert sign * float(exact) > 0
                    assert abs(Fraction(float(exact)) - exact) <= q / 2**53 + Fraction(1, 2**1075)
    actual = subprocess.run([program], input="\n".join(cases) + "\n", capture_output=True,
                            text=True, check=True)
    assert list(map(int, actual.stdout.splitlines())) == expected


def test_direct_controls_registered_and_contract_matches():
    src = ROOT / "roundoff/src"
    proof = (src / "CisRate.antt").read_text()
    assert "pub mod CisRate" in (src / "Lib.antt").read_text()
    clause = HEADER.split("ensures rate { ")[1].split(" }")[0].replace("specs.", "")
    assert f"Contract dist positive width share result =\n    {clause}" in proof
    for name in ("directed", "saturated", "inactive", "tiny_case", "transfer", "within", "guarded"):
        cases = [(before, after) for _, target, before, after in MUTATIONS
                 if target == "DockRoundoff.CisRate." + name]
        assert cases
        assert all(before != after and proof.count(before) == 1 for before, after in cases)


def test_after_threefold_preserves_every_fallback(tmp_path):
    # Parse the two concrete function bodies, omitting ghost clauses only.
    library = (ROOT / "physics/src/lib.rt").read_text()
    signature, clause = library[library.index("pub fn strain_ramp("):].split("\n", 1)
    ramp = signature + "\n{" + clause.split("\n{", 1)[1].split("\n}", 1)[0] + "\n}"
    text = (ROOT / "bench/cis_rate.rt").read_text()
    rate = HEADER.splitlines()[0] + "\n" + text.split(HEADER)[1]
    call = (ROOT / "bench/cis_rate_call.rs").read_text()
    source = tmp_path / "after.rs"
    program = tmp_path / "after"
    source.write_text(ramp + "\nmod original {\n" + rate + "\n}\n" + call + """
use std::sync::atomic::{AtomicUsize, Ordering};
static CALLS: AtomicUsize = AtomicUsize::new(0);
fn cis_rate(d: f64, positive: bool, width: f64, share: f64) -> f64 {
    CALLS.fetch_add(1, Ordering::Relaxed);
    original::cis_rate(d, positive, width, share)
}

fn main() {
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let mut words = line.split_whitespace().map(|x| x.parse::<u64>().unwrap());
        let mut take = || f64::from_bits(words.next().unwrap());
        let (x, h, t, s) = (take(), take(), take(), take());
        let row = strain_ramp(x.abs(), x < 0.0, h, t, s, false);
        let chosen = after_threefold(x.abs(), x < 0.0, s, row);
        println!("{} {} {} {}", row.3.to_bits(), chosen.to_bits(),
                 original::cis_rate(x.abs(), !(x < 0.0), row.0, s).to_bits(),
                 CALLS.swap(0, Ordering::Relaxed));
    }
}
""")
    subprocess.run(["rustc", "--edition=2024", "-C", "opt-level=2", source, "-o", program],
                   check=True)
    tau = math.nextafter(WIDTH, 0.0)
    width = WIDTH - tau
    assert width == 2.0**-52
    q = 2.0**-120
    assert width - q == width
    limit = width * 2.0**1020
    cases = [(x, WIDTH, tau, s) for x in (q, -q) for s in
             (1.0, TINY, limit, math.nextafter(limit, math.inf), 2.0**1023)]
    cases += [(x, WIDTH, t, s) for t in (0.0, 0.125, WIDTH) for x in
              (0.0, -0.0, TINY, 2.0**-60, -2.0**-60, 0.25, WIDTH - t, WIDTH)
              for s in (0.0, -0.0, TINY, 1.0)]
    payload = "".join(" ".join(str(bits(x)) for x in row) + "\n" for row in cases)
    stream = subprocess.run([program], text=True, input=payload, capture_output=True, check=True)
    for (x, h, t, s), line in zip(cases, stream.stdout.splitlines(), strict=True):
        old, observed, raw, calls = map(int, line.split())
        w = h - t
        if s == 2.0**1023:
            assert old == bits(0.0) and raw == bits(-math.copysign(math.inf, x))
        if 0 < abs(x) < w and w - abs(x) == w and 0 < s <= Fraction(w) * 2**1020:
            assert calls == 1
            magnitude = float(Fraction(s) / Fraction(w))
            assert observed == bits(-math.copysign(magnitude, x))
        else:
            assert calls == 0
            assert observed == old
