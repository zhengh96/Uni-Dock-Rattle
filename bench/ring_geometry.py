"""RINGGEOM01. Direct ring callback and an uncentered rational directional derivative."""
import argparse
from dataclasses import dataclass, replace
from fractions import Fraction as Q
from hashlib import sha256
import json
import math
from pathlib import Path
import struct
import subprocess
import tempfile


PLAN = "009bcf255a2c229c4087a10675f28ce27e26edcbe750e1b3459ed207dad77a7c"
LIMIT = Q(1, 2**40)
DRIVER = """#![dialect(Rust)]

use physics::objective::{Ring, RingWeights};
use std::io::{self, Read};

fn run(line: &str) -> Option<()> {
    let mut words = line.split_whitespace();
    let m = words.next()?.parse::<usize>().ok()?;
    if m != 5 && m != 6 { return None; }
    let mut indices = Vec::new();
    for _ in 0..m {
        let i = words.next()?.parse::<usize>().ok()?;
        if i > m || indices.contains(&i) { return None; }
        indices.push(i);
    }
    let mut read = || {
        let x = f64::from_bits(words.next()?.parse::<u64>().ok()?);
        if x.is_finite() { Some(x) } else { None }
    };
    let target = [read()?, read()?, read()?];
    let midpoint = read()?;
    let mut x = Vec::new();
    let mut g = Vec::new();
    for _ in 0..=m {
        x.push([read()?, read()?, read()?]);
        g.push([read()?, read()?, read()?]);
    }
    if words.next().is_some() { return None; }
    let ring = Ring { indices, target, normal: [0.0, 0.0, 1.0], strength: 2.0 };
    let weights = RingWeights { k: 3.0, slope: 2.0, midpoint };
    let energy = ring.add_gradient(&x, &mut g, weights, 0.5);
    print!("{}", energy.to_bits());
    for v in g { print!(" {} {} {}", v[0].to_bits(), v[1].to_bits(), v[2].to_bits()); }
    println!();
    Some(())
}

fn main() -> u8 {
    let mut data = String::new();
    if io::stdin().read_to_string(&mut data).is_err() { return 1; }
    if data.is_empty() || !data.lines().all(|line| run(line).is_some()) { return 2; }
    0
}
"""


def export(target):
    with target.open("xb") as f:
        f.write(DRIVER.encode("ascii"))


@dataclass(frozen=True)
class Case:
    points: tuple
    ids: tuple
    target: tuple = (-1, -2, -2)
    midpoint: int = 3


def _polygon(points):
    ids = (3, 0, 4, 2, 5, 6)[:len(points)]
    sites = [(7, 8, 9)] * (len(points) + 1)
    for i, p in zip(ids, points, strict=True):
        sites[i] = p
    return Case(tuple(sites), ids)


def _shift(case, delta):
    def moved(point):
        p = tuple(a + b for a, b in zip(point, delta))
        if any(Q(float(v)) != v for v in p):
            raise ValueError("input changed in translation")
        return p
    return replace(case, points=tuple(map(moved, case.points)), target=moved(case.target))


def panel():
    five = _polygon([(2, 0, 1), (0, 2, 1), (-2, 1, -1), (-1, -1, 0), (1, -2, -1)])
    six = _polygon([(3, 0, 1), (1, 2, -1), (-1, 2, 1), (-3, 0, -1), (-1, -2, 0), (1, -2, 0)])
    cases = {}
    for name, case in (("five", five), ("six", six)):
        cases[name] = case
        cases[name + "-reverse"] = replace(case, ids=case.ids[::-1])
        cases[name + "-rotate"] = replace(case, ids=case.ids[1:] + case.ids[:1])
        cases[name + "-translate"] = _shift(case, (32, -64, 16))
        cases[name + "-center"] = replace(case, target=(0, 0, 0), midpoint=0)
    for name, h in (("below", math.nextafter(1e-6, 0.)), ("equal", 1e-6),
                    ("above", math.nextafter(1e-6, math.inf))):
        cases[name] = _polygon([(-.5, 0, 0), (0, h, 0), (-.5, -h, 0), (1, 0, 0), (0, 0, 0)])
    cases["coincident"] = _polygon([(1, 1, 1)] * 5)
    cases["stress"] = _shift(five, (2**52 + 1, 0, 0))
    return cases


def prior(case):
    return tuple((i/16 + 1/16, -(i+2)/8, (2*i-1)/4) if i != 1 else (-0., 1., -2.)
                 for i in range(len(case.points)))


def _area(p):
    """Projected signed double areas in the three coordinate planes."""
    edges = tuple(zip(p, p[1:] + p[:1]))
    return tuple(sum(a[i]*b[j] - a[j]*b[i] for a, b in edges) for i, j in ((1, 2), (2, 0), (0, 1)))


def reference(case):
    p = [tuple(map(Q, case.points[i])) for i in case.ids]
    a = _area(p)
    norm2 = sum(x*x for x in a)
    field = [(Q(0),)*3] * len(case.points)
    if norm2 < Q(1e-6)**2:
        return Q(0), field
    ratio = a[2]**2 / norm2
    offset = [sum(axis)/len(p) - target for axis, target in zip(zip(*p), case.target)]
    if sum(x*x for x in offset) != case.midpoint**2:
        raise ValueError("exact reference requires a logistic midpoint")
    for j, site in enumerate(case.ids):
        derivative = []
        for axis in range(3):
            # A is affine in this one coordinate. A(p+e)-A(p) is the exact
            # coefficient of t in A(p+t e), with no differencing error.
            moved = p.copy()
            moved[j] = tuple(x + (k == axis) for k, x in enumerate(p[j]))
            da = tuple(x-y for x, y in zip(_area(moved), a))
            dn = 2*sum(x*y for x, y in zip(a, da))
            dr = (2*a[2]*da[2] - ratio*dn) / norm2
            dd = offset[axis] / (len(p) * case.midpoint) if case.midpoint else Q(0)
            derivative.append(Q(3, 2) * (ratio*dd - dr))
        field[site] = tuple(derivative)
    return -Q(3, 2)*ratio, field


def bits(x):
    return int.from_bytes(struct.pack(">d", x), "big")


def _flat(field):
    return [v for point in field for v in point]


def request():
    lines = []
    for case in panel().values():
        prefix = [len(case.ids), *case.ids, *map(bits, case.target), bits(case.midpoint)]
        for field in ([(0.,)*3] * len(case.points), prior(case)):
            words = [bits(x) for p, g in zip(case.points, field) for x in (*p, *g)]
            lines.append(" ".join(map(str, prefix + words)))
    return ("\n".join(lines) + "\n").encode("ascii")


def _decode(line, n):
    words = [int(s) for s in line.split()]
    if (len(words) != n or any(w < 0 or w >= 2**64 for w in words)
            or line != " ".join(map(str, words)).encode("ascii")):
        raise ValueError("bad response words")
    row = [struct.unpack(">d", w.to_bytes(8, "big"))[0] for w in words]
    if not all(map(math.isfinite, row)):
        raise ValueError("nonfinite response")
    return row


def check(output):
    cases = panel()
    rows = output.split(b"\n")
    if len(rows) != 2*len(cases)+1 or rows[-1]:
        raise ValueError("response count")
    report = {}
    for j, (name, case) in enumerate(cases.items()):
        energy, field = reference(case)
        old = _flat(prior(case))
        e, *change = _decode(rows[2*j], 1+len(old))
        total, *after = _decode(rows[2*j+1], 1+len(old))
        if bits(e) != bits(total):
            raise ValueError(f"{name}: energy depends on incoming field")
        skipped = name in ("below", "coincident")
        if skipped and bits(e) != 0:
            raise ValueError(f"{name}: skipped energy")
        delta_error = field_error = Q(0)
        for k, (d, v, g, exact) in enumerate(zip(change, after, old, _flat(field), strict=True)):
            if skipped or k//3 not in case.ids:
                if bits(d) or bits(v) != bits(g):
                    raise ValueError(f"{name}: changed untouched field {k}")
            elif bits(g+d) != bits(v):
                raise ValueError(f"{name}: write order {k}")
            delta_error = max(delta_error, abs(Q(d) - exact))
            field_error = max(field_error, abs(Q(v) - Q(g) - exact))
        energy_error = abs(Q(e) - energy)
        within = max(energy_error, delta_error, field_error) <= LIMIT
        report[name] = dict(within=within, energy_error=str(energy_error),
                            increment_max=str(delta_error), field_max=str(field_error))
        if not within and name != "stress":
            raise ValueError(f"{name}: absolute error exceeds {LIMIT}")
    return report


def replay(program, pin, out, verdict=None):
    image = program.read_bytes()
    if sha256(image).hexdigest() != pin:
        raise ValueError("program digest mismatch")
    if verdict is not None and verdict.read_bytes() != image:
        raise ValueError("different verdict image")
    out.mkdir(mode=0o700)
    raw = request()
    (out / "request").write_bytes(raw)
    with tempfile.TemporaryDirectory(dir=out) as tmp:
        exe = Path(tmp).resolve() / "probe"
        exe.write_bytes(image)
        exe.chmod(0o500)
        try:
            result = subprocess.run([exe], input=raw, capture_output=True, timeout=15)
        except subprocess.TimeoutExpired as error:
            (out / "stdout").write_bytes(error.stdout or b"")
            (out / "stderr").write_bytes(error.stderr or b"")
            (out / "exit").write_text("timeout\n")
            raise
    (out / "stdout").write_bytes(result.stdout)
    (out / "stderr").write_bytes(result.stderr)
    (out / "exit").write_text(f"{result.returncode}\n")
    if result.returncode or result.stderr:
        raise ValueError("unexpected status or diagnostics")
    summary = dict(study="RINGGEOM01", plan=PLAN, program=pin, verdict_compared=verdict is not None,
                   driver=sha256(DRIVER.encode("ascii")).hexdigest(), request=sha256(raw).hexdigest(),
                   response=sha256(result.stdout).hexdigest(), rows=check(result.stdout))
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="mode", required=True)
    emit = commands.add_parser("export")
    emit.add_argument("target", type=Path)
    run = commands.add_parser("replay")
    run.add_argument("program", type=Path)
    run.add_argument("pin")
    run.add_argument("out", type=Path)
    run.add_argument("--verdict", type=Path)
    args = parser.parse_args()
    if args.mode == "export":
        export(args.target)
    else:
        replay(args.program, args.pin, args.out, args.verdict)
