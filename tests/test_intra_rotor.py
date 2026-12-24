"""The rotor predicate in isolation, with the production topology routine."""

from ast import literal_eval
from itertools import combinations, permutations, product
from pathlib import Path
import subprocess

import pytest

from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]
N = 5


def expected(rows):
    # Independent set criterion. No per-site labels or simulated writes.
    return [(i, j) for i, j in combinations(range(N), 2)
            if any({i, j}.isdisjoint(quad[1:3]) and len({i, j}.intersection(mobile)) == 1
                   for quad, mobile in rows)]


DRIVER = """
use std::io::{self, BufRead};
use topology::{Atom, Environment, Torsion, internal_pairs, sites};

fn main() {
    let c = Atom { element: 6, kind: 2, formal: 0, partial: 0., aromatic: false };
    let nb = vec![Vec::new(); 5];
    let points = sites(&[c; 5], &[[0.; 3]; 5], &nb, Environment::Ligand).unwrap();
    for line in io::stdin().lock().lines() {
        let text = line.unwrap();
        let mut words = text.split_whitespace().map(|v| v.parse::<usize>().unwrap());
        let mut rotations = Vec::new();
        for _ in 0..words.next().unwrap() {
            let atoms = std::array::from_fn(|_| words.next().unwrap());
            let n = words.next().unwrap();
            let mobile: Vec<_> = words.by_ref().take(n).collect();
            assert_eq!(mobile.len(), n);
            rotations.push(Torsion { atoms, start: 0., mobile, ranges: vec![] });
        }
        assert!(words.next().is_none());
        match internal_pairs(&points, &rotations, &nb, &[]) {
            Ok(pairs) => println!("{:?}", pairs),
            Err(error) => println!("{:?}", error),
        }
    }
}
"""


@pytest.fixture(scope="module")
def host(tmp_path_factory):
    path = tmp_path_factory.mktemp("rotor")
    src = path / "rotor.rs"
    modules = "".join(f'\n#[path="{ROOT}/physics/src/{name}.rs"] pub mod {name};'
                      for name in ("topology", "geometry", "vina"))
    src.write_text(render(ROOT) + modules + DRIVER)
    exe = path / "rotor"
    subprocess.run(["rustc", "--edition=2024", "-C", "overflow-checks=yes",
                    "-C", "codegen-units=1", src, "-o", exe], check=True, timeout=90)

    def run(cases):
        lines = []
        for rows in cases:
            words = [len(rows)]
            for quad, mobile in rows:
                words.extend((*quad, len(mobile), *mobile))
            lines.append(" ".join(map(str, words)))
        proc = subprocess.run([exe], input="\n".join(lines) + "\n", text=True,
                              capture_output=True, check=True, timeout=20)
        assert not proc.stderr
        return [literal_eval(line) for line in proc.stdout.splitlines()]

    return run


def test_each_axis_masks_a_mobile_write_only_for_its_own_rotor(host):
    first = ((2, 0, 1, 3), (0, 3))
    later = ((0, 1, 2, 3), (0,))
    cases = [[], [first], [later], [first, later], [later, first], [first, first]]
    results = host(cases)
    assert results == [expected(case) for case in cases]
    assert results[0] == []
    assert results[1] == [(2, 3), (3, 4)]
    assert (0, 4) in results[3] and (3, 4) in results[3]
    assert results[3] == results[4] and results[1] == results[5]


def test_all_five_site_mobile_sets_and_overlapping_rotors(host):
    masks = [tuple(i for i in range(N) if bits & (1 << i)) for bits in range(1 << N)]
    cases = []
    for a, b in permutations(range(N), 2):
        c, d, _ = (k for k in range(N) if k not in (a, b))
        cases.extend([((c, a, b, d), mobile)] for mobile in masks)
    cases.extend([((0, 1, 2, 3), p), ((1, 2, 3, 4), q)] for p, q in product(masks, repeat=2))
    assert len(cases) == 1664
    assert host(cases) == [expected(case) for case in cases]


def test_invalid_indices_and_duplicate_mobile_writes_are_rejected(host):
    row = (0, 1, 2, 3)
    cases = [[(row, (2, 2))], [(row, (N,))], [(row, (3, 4)), (row, (0, 0))]]
    cases.extend([((*row[:i], N, *row[i+1:]), ())] for i in range(4))
    assert host(cases) == ["invalid mobile atom"] * 3 + ["invalid dihedral"] * 4


def test_late_invalid_outer_index_aborts_even_after_a_separator(host):
    first = ((0, 1, 2, 3), (2, 3))
    bad = ((0, 1, 2, N), ())
    assert (0, 3) in expected([first])
    assert host([[first, bad]]) == ["invalid dihedral"]
    src = (ROOT / "roundoff/src/IntraRotor.antt").read_text()
    for theorem in ("prepare", "host", "late_failure"):
        assert f"pub {theorem} :" in src


def test_membership_spec_is_independent_of_state_construction():
    src = (ROOT / "roundoff/src/IntraRotor.antt").read_text()
    split = src.split("abbrev pub Splits :", 1)[1].split("abbrev pub Exists :", 1)[0]
    assert "I.Has i r.2" in split and "I.Has j r.2" in split
    assert not any(name in split for name in ("state ", "separated ", "fill "))
    assert "pub correct : (rs : List Rotor) (i j : ℕ)" in src
    assert "(separated rs i j ≡ true) ↔ Exists rs i j" in src
