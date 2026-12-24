"""Exhaustive final-mask oracle and development-only rank_poses differential."""
from dataclasses import dataclass
from fractions import Fraction
from itertools import combinations, product
from math import copysign, isfinite
import os
from pathlib import Path
import shutil
import subprocess

from scripts.dev_dialect import render

ROOT = Path(__file__).resolve().parents[1]


@dataclass(frozen=True)
class Row:
    # Synthetic atoms on the x axis. The final term is the already combined bias.
    xyz: tuple[float, ...]
    terms: tuple[float, float, float, float] = (0., 0., 0., 0.)


def choose(rows, limit, radius=1., mask=(0,), external=False):
    """Return input ordinals using lexicographically descending feasible masks."""
    if not 0 <= limit or not isfinite(radius) or len(rows) > 8:
        raise ValueError("outside the small finite oracle")
    keys = []
    for row in rows:
        a, b, c, bias = map(float, row.terms)
        key = a + b + c + bias
        if any(i < 0 or i >= len(row.xyz) for i in mask) or not isfinite(key):
            raise ValueError("invalid mask or nonfinite rank")
        keys.append((key, copysign(1., key)))
    if external:
        return list(range(len(rows)))[:limit]
    ordered = sorted(range(len(rows)), key=keys.__getitem__)
    xyz = [tuple(Fraction(float(x)) for x in row.xyz) for row in rows]
    threshold = Fraction(float(radius)) ** 2 * len(mask)

    def compatible(i, j):
        if radius <= 0:
            return True
        return bool(mask) and sum((xyz[i][k] - xyz[j][k]) ** 2 for k in mask) >= threshold

    for bits in product((True, False), repeat=len(rows)):
        selected = [i for i, keep in zip(ordered, bits) if keep]
        if len(selected) <= limit and all(compatible(i, j) for i, j in combinations(selected, 2)):
            return selected
    raise AssertionError("the empty mask is always feasible")


# Append a caller inside a temporary copy to reach the private function. The
# ring field is a tag here. rank_poses reads pose.score() and bias only.
CALLER = r"""
pub fn probe() {
    for line in std::io::stdin().lines() {
        let line = line.unwrap();
        let mut it = line.split_whitespace();
        let mut word = || it.next().unwrap().parse::<usize>().unwrap();
        let limit = word();
        let radius = f64::from_bits(word() as u64);
        let external = word() != 0;
        let mask: Vec<_> = (0..word()).map(|_| word()).collect();
        let candidates = (0..word()).map(|i| {
            let xyz = (0..word()).map(|_| [f64::from_bits(word() as u64), 0., 0.]).collect();
            let mut real = || f64::from_bits(word() as u64);
            let pose = PoseEnergy { intra: real(), inter: real(), penalty: real() };
            Ranked { xyz, pose, bias: real(), ring: i as f64 }
        }).collect();
        assert!(it.next().is_none());
        let result = rank_poses(candidates, external, limit, radius, &mask);
        println!("{:?}", result.iter().map(|p| p.ring as usize).collect::<Vec<_>>());
    }
}
"""


def _words(rows, limit, radius, mask, external):
    import struct

    def bits(x):
        return int.from_bytes(struct.pack(">d", x), "big")

    yield from (limit, bits(radius), int(external), len(mask), *mask, len(rows))
    for row in rows:
        yield len(row.xyz)
        yield from map(bits, (*row.xyz, *row.terms))


def probe(tmp, cases):
    """Compile the repository's Rust preview and return one ordinal list per case."""
    import json

    shutil.copytree(ROOT / "physics/src", tmp / "physics/src")
    with (tmp / "physics/src/pipeline.rs").open("a") as f:
        f.write(CALLER)
    (tmp / "kernels.rs").write_text(render(ROOT))
    (tmp / "bench").mkdir()
    modules, separator, _ = (ROOT / "bench/dev_search.rs").read_text().partition("use std::io::")
    if not separator:
        raise ValueError("development module layout changed")
    source = tmp / "bench/probe.rs"
    source.write_text(modules + "fn main() { pipeline::probe() }\n")
    binary = tmp / "probe"
    subprocess.run(["rustc", "--edition=2024", str(source), "-o", str(binary)], check=True,
                   env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(tmp)))
    data = "".join(" ".join(map(str, _words(*case))) + "\n" for case in cases)
    result = subprocess.run([binary], input=data, text=True, capture_output=True, check=True)
    return [json.loads(line) for line in result.stdout.splitlines()]
