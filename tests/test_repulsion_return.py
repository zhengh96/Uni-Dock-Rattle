"""Check the interface between the Gaussian and overlap return theorems."""

from pathlib import Path
import re

ROOT = Path(__file__).resolve().parents[1]


def test_repulsion_matches_all_three_postconditions():
    source = (ROOT / "physics/src/lib.rt").read_text()
    signature = source.split("pub fn add_repulsion(", 1)[1].split("\n{", 1)[0]
    clauses = re.findall(r"ensures\s+\w+\s*\{([^{}]+)\}", signature)
    assert len(clauses) == 3
    expected = " × ".join(c.strip().replace("specs.", "") for c in clauses)
    assert "pub mod Repulsion" in (ROOT / "roundoff/src/Lib.antt").read_text()
    proof = (ROOT / "roundoff/src/Repulsion.antt").read_text()
    contract = proof.split("Contract d w e s result =", 1)[1].split("\n\n", 1)[0]
    assert " ".join(contract.split()) == expected


def test_pair_uses_the_returned_gaussian_energy_and_slope():
    active = (ROOT / "physics/src/vina.rs").read_text().split("pub fn active(", 1)[1]
    assert re.search(
        r"let\s*\(\(\(\((?:\s*_\s*,){4}\s*g1,\s*g2,\s*_,\s*_\),\s*"
        r"\(rep,\s*_,\s*_\)\),\s*\(_, _, hydro, aromatic, _, _\),\s*"
        r"\(_, _, angular, hbond, _, _\)\),\s*"
        r"\(_, _, _, _, _, electrostatic, energy, radial\)\)\s*=\s*"
        r"crate::pair_interaction\(\s*d,\s*weights\.gauss1,\s*weights\.gauss2,\s*weights\.repulsion,",
        active,
    )
    assert "[g1, g2, rep, hydro, hbond, electrostatic, aromatic]" in active
    pair = (ROOT / "physics/src/lib.rt").read_text().split("pub fn pair_base(", 1)[1]
    assert re.search(
        r"let g = gaussian_pair\(d, a, b\);\s*"
        r"let base = add_repulsion\(d, w, g.6, g.7\);\s*\(g, base\)", pair)
