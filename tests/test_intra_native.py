"""Exercise the actual topology loop and the scalar development renderer."""

from ast import literal_eval
from itertools import combinations, product
from pathlib import Path
import subprocess

from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]

# Rename just the preview's function so that a logging wrapper can intercept
# topology's calls without changing either the predicate or the caller.
DRIVER = """
use topology::{Atom, Environment, Torsion, internal_pairs, sites};

fn rotor_split(a: bool, b: bool, x: bool, y: bool) -> bool {
    let split = observed_split(a, b, x, y);
    println!("{} {} {} {} {}", a as u8, b as u8, x as u8, y as u8, split as u8);
    split
}

fn main() {
    for bits in 0..16 {
        rotor_split(bits & 8 != 0, bits & 4 != 0, bits & 2 != 0, bits & 1 != 0);
    }
    let c = Atom { element: 6, kind: 2, formal: 0, partial: 0., aromatic: false };
    let nb = vec![Vec::new(); 7];
    let mut points = sites(&[c; 7], &[[0.; 3]; 7], &nb, Environment::Ligand).unwrap();
    points[3].kind = 0;
    let row = |atoms, mobile| Torsion { atoms, start: 0., mobile, ranges: vec![] };
    let first = row([0, 1, 5, 2], vec![2, 4, 5]);
    let second = row([2, 0, 4, 1], vec![0, 1, 2]);
    let bad = row([2, 0, 4, 7], vec![0, 0]);
    assert_eq!(internal_pairs(&points, &[first.clone(), bad], &nb, &[]),
               Err("invalid mobile atom"));
    let pairs = internal_pairs(&points, &[first, second], &nb, &[(4, 0)]).unwrap();
    println!("{pairs:?}");
}
"""


def test_rotor_split_preview_and_actual_call_sequence(tmp_path):
    preview = render(ROOT)
    assert preview.count("pub fn rotor_split(") == 1
    modules = "".join(f'\n#[path="{ROOT}/physics/src/{name}.rs"] pub mod {name};'
                      for name in ("topology", "geometry", "vina"))
    src = tmp_path / "split.rs"
    src.write_text(preview.replace("pub fn rotor_split(", "pub fn observed_split(")
                   + modules + DRIVER)
    exe = tmp_path / "split"
    subprocess.run(["rustc", "--edition=2024", "-C", "overflow-checks=yes",
                    "-C", "codegen-units=1", src, "-o", exe], check=True, timeout=90)
    result = subprocess.run([exe], capture_output=True, text=True, check=True, timeout=10)
    assert not result.stderr
    lines = result.stdout.splitlines()
    records = [tuple(map(int, line.split())) for line in lines[:-1]]
    assert records[:16] == [
        (a, b, x, y, a and b and x != y) for a, b, x, y in product((0, 1), repeat=4)]

    calls, pairs = [], []
    for i, j in combinations((0, 1, 2, 4, 5, 6), 2):
        if (i, j) == (0, 4):
            continue
        for axis, moving in (({1, 5}, {2, 4, 5}), ({0, 4}, {0, 1, 2})):
            mobile = moving - axis
            split = {i, j}.isdisjoint(axis) and len({i, j} & moving) == 1
            calls.append((i not in axis, j not in axis, i in mobile, j in mobile, split))
            if split:
                pairs.append((i, j))
                break
    assert len({call[:4] for call in calls}) == 9
    assert records[16:] == calls
    assert literal_eval(lines[-1]) == pairs
