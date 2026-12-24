"""Synthetic differential for two pinned dihedral loops. Developer Rust only."""

import argparse
from dataclasses import asdict, dataclass, replace
from decimal import Decimal, localcontext
from fractions import Fraction as Q
import hashlib
import json
import math
from pathlib import Path
import subprocess
import sys

from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]
MAX = sys.float_info.max


@dataclass(frozen=True)
class Case:
    z: float
    a: float = 1.
    h: float = 1.
    length: float = 1.
    tau: float = 0.
    share: float = 1.
    weight: float = .5
    kind: int = 0


def cases():
    z = 2.**-26
    drop = Case(z, tau=math.nextafter(z, 0.))
    tau = 1.625*z
    rise = Case(math.nextafter(tau, math.inf), 1.25, tau=tau)
    short = replace(rise, h=.25, z=rise.z/4)
    rows = {}
    for sign in (-1, 1):
        for label, row in (("drop", drop), ("rise", rise)):
            rows[f"{label}-{sign}"] = replace(row, z=sign*row.z)
    rows.update({
        "short": short,
        "false-overflow": replace(short, share=MAX),
        "weight-overflow": Case(2.**-54, 2., 2., share=MAX, weight=2.),
        "underflow": Case(math.ulp(0.), 2., 2., share=MAX),
        "cosine": Case(math.ulp(0.), 2., 2., share=MAX, kind=2),
        "plane": replace(drop, a=.125),
        "adjacent": replace(drop, a=math.nextafter(.125, 0.)),
        "active-small-normal": replace(drop, a=2.**-26, h=2.**24, z=.25),
        "skip-small-normal": replace(drop, a=2.**-27, h=2.**25, z=.5),
        "atan-switch": Case(2.**-20),
        "atan-switch-next": Case(math.nextafter(2.**-20, math.inf)),
        "short-axis": replace(drop, length=math.nextafter(1., 0.)),
        "coplanar": Case(0.),
        "nonzero-side": Case(2.**-54),
        "kind1-drop": replace(drop, kind=1),
        "kind1-rise": replace(rise, kind=1),
        "ordinary-flat": replace(drop, tau=math.radians(1.)),
    })
    return rows


def atan_bounds(t, pairs):
    """Alternating bounds for rational 0 <= t < 1."""
    if not 0 <= t < 1:
        raise ValueError("outside the local reference")
    lo = sum((-1)**i*t**(2*i+1)/(2*i+1) for i in range(2*pairs))
    return lo, lo + t**(4*pairs+1)/(4*pairs+1)


def pi_bounds():
    a, b = atan_bounds(Q(1, 5), 16)
    c, d = atan_bounds(Q(1, 239), 16)
    return 16*a - 4*d, 16*b - 4*c


PI = pi_bounds()


def oracle(row):
    """Raw subtotal followed by the four weighted Cartesian triples."""
    a, h, z, length, tau, share, weight = map(Q, (
        row.a, row.h, row.z, row.length, row.tau, row.share, row.weight))
    if min(length**2, (a*length)**2, (h*h+z*z)*length**2) < Q(1.e-16):
        return (0.,)*13
    if row.kind == 2:
        with localcontext() as ctx:
            ctx.prec = 80
            hyp = (Decimal(row.h)**2 + Decimal(row.z)**2).sqrt()
            energy = Decimal(row.share) * (1 + Decimal(row.h)/hyp)/2
            slope = Decimal(row.share) * Decimal(row.z)/(2*hyp)
            return field(a, h, z, Q(energy), weight*Q(slope))
    low, high = atan_bounds(abs(z)/h, 3)
    if high <= tau:
        return (0.,)*13
    if low <= tau:
        raise ArithmeticError("unresolved tolerance")
    ends = []
    for angle, pi in zip((low, high), reversed(PI), strict=True):
        width = pi / (2+row.kind) - tau
        slope = (-1 if z > 0 else 1) * share/width
        ends.append(field(a, h, z, share*(angle-tau)/width, weight*slope))
    if ends[0] != ends[1]:
        raise ArithmeticError("reference interval straddles a rounding boundary")
    return ends[0]


def field(a, h, z, energy, factor):
    az = -factor/a
    dy, dz = -factor*z/(h*h+z*z), -factor*h/(h*h+z*z)
    return tuple(map(float, (energy, 0, 0, az, 0, 0, -az, 0, -dy, -dz, 0, dy, dz)))


DRIVER = r"""
fn main() {
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let data = line.split_whitespace().map(|s| s.parse::<f64>().unwrap()).collect::<Vec<_>>();
        let &[a,h,l,z,tau,share,weight,kind] = data.as_slice() else { panic!() };
        let q = [[0.,a,0.], [0.;3], [l,0.,0.], [l,-h,z]];
        macro_rules! probe {
            ($module:ident) => {{
                let p = $module::Penalty {atoms:[0,1,2,3], kind:kind as u8, tolerance:tau, share};
                let mut g = [[0.;3];4];
                let e = $module::strain(&[p], &q, Some(&mut g), weight);
                print!("{}",e);
                for x in g.iter().flatten() { print!(" {}",x); }
                println!();
            }}
        }
        probe!(old);
        probe!(new);
    }
}
"""


def driver(legacy, out):
    src = ROOT / "physics/src"
    modules = dict(old=legacy.resolve(), new=src/"torsion.rs",
                   cutoff=src/"cutoff.rs", geometry=src/"geometry.rs")
    code = render(ROOT)
    for module, path in modules.items():
        data = path.read_bytes()
        blob = hashlib.sha1(f"blob {len(data)}\0".encode()+data).hexdigest()
        if module == "old" and blob != "0d5fb7f5ad03cd6c988acc3e2bc800c0a4d5c650":
            raise ValueError("expected 9b2350f torsion loop")
        if module == "new" and blob != "b8ea87977fedaf21db7eea5fbf533c2a61312c14":
            raise ValueError("expected 1f5e75c torsion loop")
        code += f"#[path={json.dumps(str(path))}] mod {module};\n"
    (out/"driver.rs").write_text(code + DRIVER)
    subprocess.run(["rustc", "--edition=2024", "-A", "dead_code", "-C", "opt-level=1",
                    "-C", "codegen-units=1", "-C", "overflow-checks=yes", "driver.rs"],
                   cwd=out, check=True)


def inspect(legacy, out):
    out.mkdir(mode=0o700)
    driver(legacy, out)
    panel = cases()
    data = "".join(f"{r.a} {r.h} {r.length} {r.z} {r.tau} {r.share} {r.weight} {r.kind}\n"
                   for r in panel.values())
    (out/"input").write_text(data)
    result = subprocess.run(["./driver"], input=data, text=True, cwd=out, capture_output=True)
    (out/"stdout").write_text(result.stdout)
    (out/"stderr").write_text(result.stderr)
    result.check_returncode()
    rows = [tuple(map(float, line.split())) for line in result.stdout.splitlines()]
    if len(rows) != 2*len(panel) or any(len(row) != 13 for row in rows):
        raise ValueError("incomplete differential")
    report = {}
    for key, old, new in zip(panel, rows[::2], rows[1::2], strict=True):
        row = panel[key]
        ref = oracle(row)
        record = {"parameters": asdict(row), "reference": ref}
        for arm, actual in (("old", old), ("new", new)):
            record[arm] = [x if math.isfinite(x) else str(x) for x in actual]
        report[key] = record
    (out/"report.json").write_text(json.dumps(report, allow_nan=False, indent=2)+"\n")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("legacy", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    inspect(args.legacy, args.destination)
