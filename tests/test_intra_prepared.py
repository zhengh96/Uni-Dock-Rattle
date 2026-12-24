"""Joint topology regression with skipped sites, nonlocal exclusions and moving axes."""
from ast import literal_eval
from itertools import combinations, product
from pathlib import Path
import subprocess

from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]


def test_joint_original_indices(tmp_path):
    # Linear undirected graph, so the independent 1..3-hop test is j-i <= 3.
    # Axes may themselves be in the mobile list. The first row cannot
    # permanently disable an atom that moves relative to the other axis.
    program = tmp_path / "pairs.rs"
    modules = "".join(f'\n#[path="{ROOT}/physics/src/{name}.rs"] pub mod {name};'
                      for name in ("topology", "geometry", "vina"))
    program.write_text(render(ROOT) + modules + r"""
use topology::{Atom, Environment, Torsion, internal_pairs, sites};
fn main() {
    let c = Atom { element: 6, kind: 2, formal: 0, partial: 0., aromatic: false };
    let nb = vec![vec![1], vec![0,2], vec![1,3], vec![2,4], vec![3,5], vec![4]];
    let rotors = [
        Torsion { atoms: [0,1,2,3], start: 0., mobile: vec![2,3,4,5], ranges: vec![] },
        Torsion { atoms: [2,3,4,5], start: 0., mobile: vec![4,5], ranges: vec![] },
    ];
    for mask in 0..64 {
        let mut points = sites(&[c; 6], &[[0.; 3]; 6], &nb, Environment::Ligand).unwrap();
        for i in 0..6 { if mask & (1 << i) == 0 { points[i].kind = 0; } }
        for end in 0..=2 {
            for ex in [vec![], vec![(5,0)], vec![(5,1),(0,3),(0,3)]] {
                println!("{:?}", internal_pairs(&points, &rotors[..end], &nb, &ex).unwrap());
            }
        }
    }
}
""")
    exe = tmp_path / "pairs"
    subprocess.run(["rustc", "--edition=2024", "-C", "codegen-units=1",
                    program, "-o", exe], check=True, timeout=90)
    output = subprocess.check_output([exe], text=True, timeout=15).splitlines()
    assert len(output) == 64 * 3 * 3
    rows = iter(output)
    for mask, count, skip in product(range(64), range(3), [None, {(0, 5)}, {(1, 5), (0, 3)}]):
        alive = [i for i in range(6) if mask & (1 << i)]
        expected = [(i, j) for i, j in combinations(alive, 2)
                    if any(i < axis and j > axis + 1 for axis in (1, 3)[:count])
                    if (j - i > 3 if skip is None else (i, j) not in skip)]
        assert literal_eval(next(rows)) == expected, (mask, count, skip)


def test_prepared_statements():
    text = (ROOT / "roundoff/src/IntraPrepared.antt").read_text()
    for name in ("eligible", "exact", "checked", "chain"):
        assert f"pub {name} " in text
