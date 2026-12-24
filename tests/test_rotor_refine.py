"""The example in RotorRefine uses real topology calls in the Rust preview."""

from itertools import combinations
from pathlib import Path
import subprocess

from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]
DRIVER = """
use topology::{Atom, Environment, Torsion, internal_pairs, sites};

fn rotor_split(l: bool, r: bool, x: bool, y: bool) -> bool {
    let result = body(l, r, x, y);
    println!("{}{}{}{}{}", l as u8, r as u8, x as u8, y as u8, result as u8);
    result
}

fn main() {
    let c = Atom { element: 6, kind: 2, formal: 0, partial: 0., aromatic: false };
    let nb = vec![Vec::new(); 5];
    let mut p = sites(&[c; 5], &[[0.; 3]; 5], &nb, Environment::Ligand).unwrap();
    p[1].kind = 0;
    p[2].kind = 0;
    let a = Torsion { atoms: [2,0,1,3], mobile: vec![0,4], start: 0., ranges: vec![] };
    let b = Torsion { atoms: [0,1,2,3], mobile: vec![0], start: 0., ranges: vec![] };
    println!("{:?}", internal_pairs(&p, &[a, b.clone(), b], &nb, &[(3,0)]).unwrap());
}
"""


def test_skipped_then_late_and_early_hits(tmp_path):
    # Check expected output independently, using original-index membership.
    rows = [({0, 1}, {0, 4}), ({1, 2}, {0}), ({1, 2}, {0})]
    expected = [pair for pair in combinations((0, 3, 4), 2) if pair != (0, 3)
                and any(set(pair).isdisjoint(axis) and len(set(pair) & moving) == 1
                        for axis, moving in rows)]
    assert expected == [(0, 4), (3, 4)]
    parts = "".join(f'\n#[path="{ROOT}/physics/src/{name}.rs"] pub mod {name};'
                    for name in ("topology", "geometry", "vina"))
    src = tmp_path / "example.rs"
    src.write_text(render(ROOT).replace("pub fn rotor_split(", "pub fn body(") + parts + DRIVER)
    exe = tmp_path / "example"
    subprocess.run(["rustc", "--edition=2024", "-C", "codegen-units=1", src, "-o", exe],
                   check=True, timeout=90)
    lines = subprocess.check_output([exe], text=True, timeout=10).splitlines()
    # The overwritten mobile bit on the first axis must be false even though
    # retaining it, or skipping this call, would leave the accepted pairs intact.
    assert lines == ["01010", "11101", "11011", str(expected)]


def test_receipts_constrain_the_native_arguments_and_the_full_scan():
    src = (ROOT / "roundoff/src/RotorRefine.antt").read_text()
    for term in ("N.rotor_split", "V.different", "V.single", "V.correct", "P.keep",
                 "T.scan", "M.mask", "P.build", "pub sweep :", "pub prepared :",
                 "pub example :", "pub violations :"):
        assert term in src
    calls = src.split("abbrev pub Trace :", 1)[1].split("abbrev pub hit :", 1)[0]
    assert "V.state r i" in calls and "V.state r j" in calls
    assert all(name not in calls for name in ("V.different", "V.separated", "P.keep", "V.Exists"))
