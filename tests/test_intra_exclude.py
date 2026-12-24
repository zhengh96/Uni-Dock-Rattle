"""Independent finite walks versus the unedited internal_pairs function."""
from itertools import combinations
from pathlib import Path
import subprocess

from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]
EDGES = tuple(combinations(range(5), 2))


def excluded(nb, explicit, i):
    if explicit:
        return {b for a, b in explicit if a == i} | {a for a, b in explicit if b == i}
    seen = set()
    frontier = {i}
    for _ in range(3):
        frontier = set().union(*(nb[a] for a in frontier))
        seen.update(frontier)
    return seen


def test_three_hops_revisit_and_global_override():
    nb = [[1], [0, 2], [1, 3], [2, 4], [3]]
    assert excluded(nb, [], 0) == {0, 1, 2, 3}
    assert excluded(nb, [(4, 0)], 0) == {4}
    assert excluded(nb, [(4, 0)], 4) == {0}
    assert excluded(nb, [(4, 0)], 1) == set()
    assert excluded([[]], [], 0) == set()


def test_previous_bits_must_not_leak_into_next_row():
    nb = [[2], [], [0]]
    assert 2 in excluded(nb, [], 0)
    assert 2 not in excluded(nb, [], 1)
    assert 2 in excluded(nb, [(2, 0)], 0)
    assert 2 not in excluded(nb, [(2, 0)], 1)


# The minimal record projections preserve all fields read by the host function.
# Each live pair is separated by a singleton mobile set and two dummy axes.
DRIVER = """
pub struct Site { kind: usize }
pub struct Torsion { atoms: [usize; 4], mobile: Vec<usize> }
fn main() {
    let sites: Vec<_> = (0..7).map(|i| Site { kind: usize::from(i < 5) }).collect();
    let torsions: Vec<_> = (0..5).map(|i| Torsion {
        atoms: [(i + 1) % 5, 5, 6, i], mobile: vec![i],
    }).collect();
    for graph in 0..1024 {
        let mut nb = vec![vec![]; 7];
        let mut bit = 1;
        for i in 0..5 {
            for j in i + 1..5 {
                if graph & bit != 0 { nb[i].push(j); nb[j].push(i); }
                bit *= 2;
            }
        }
        for explicit in [vec![], vec![(4,0)], vec![(1,4),(0,2),(2,0),(0,2),(3,3)]] {
            let pairs = internal_pairs(&sites, &torsions, &nb, &explicit).unwrap();
            println!("{pairs:?}");
        }
    }
    let nb = vec![vec![5,5],vec![],vec![],vec![],vec![],vec![6],vec![4]];
    println!("{:?}", internal_pairs(&sites, &torsions, &nb, &[]).unwrap());
}
"""


def expected(nb, explicit):
    return [(i, j) for i, j in EDGES if j not in excluded(nb, explicit, i)]


def test_host_rows_against_set_frontiers(tmp_path):
    import ast

    source = (ROOT / "physics/src/topology.rs").read_text()
    function = source[source.index("pub fn internal_pairs("):].split("\n}", 1)[0] + "\n}"
    program = tmp_path / "rows"
    rust = tmp_path / "rows.rs"
    rust.write_text(render(ROOT) + DRIVER + function + "\n")
    subprocess.run(["rustc", "--edition=2024", "-C", "codegen-units=1", rust, "-o", program],
                   check=True, timeout=60)
    rows = subprocess.check_output([program], text=True, timeout=15).splitlines()
    assert len(rows) == 3 * 1024 + 1
    answers = iter(rows)
    for graph in range(1024):
        nb = [set() for _ in range(5)]
        for bit, (i, j) in enumerate(EDGES):
            if graph & (1 << bit):
                nb[i].add(j)
                nb[j].add(i)
        for explicit in ([], [(4, 0)], [(1, 4), (0, 2), (2, 0), (0, 2), (3, 3)]):
            assert ast.literal_eval(next(answers)) == expected(nb, explicit), (graph, explicit)
    # A directed three-hop path through two kind-zero sites, with duplicate edges.
    directed = expected([[5, 5], [], [], [], [], [6], [4]], [])
    assert ast.literal_eval(next(answers)) == directed, "directed path through kind-zero sites"


def test_exclusion_proof_interface():
    source = (ROOT / "roundoff/src/IntraExclude.antt").read_text()
    assert "abbrev pub skipped : Nb → List I.Key → ℕ → ℕ → Bool" in source
    for name in ("correct", "kept", "reset", "examples"):
        assert f"pub {name} :" in source
