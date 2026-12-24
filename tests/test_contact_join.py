"""Roll the real pair through both gated switches, retaining the intermediate slots."""
import math
from pathlib import Path
import re

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def test_hot_loop_and_diagnostics_use_the_composed_contract():
    lib = (ROOT / "physics/src/lib.rt").read_text()
    assert lib.count("pub fn pair_contacts(") == 1
    before, rest = lib.split("pub fn pair_contacts(")
    assert before.rstrip().endswith("#[total]")
    contract, body = rest.split("\n{", 1)
    assert contract.count("ensures ") == 23
    core = " ".join(body.split("\n}", 1)[0].split())
    assert core.count("pair_base(d, a, b, w)") == 1
    assert "if hydro {" in core
    assert core.count("add_hydrophobic(d, h, t, aromatic, base.1.1, base.1.2)") == 1
    assert "if bond && d < 0.0 {" in core
    assert core.count("add_hbond(d, k, direction, contacts.4, contacts.5)") == 1
    assert core.endswith("(base, contacts, bonds)")
    vina = " ".join((ROOT / "physics/src/vina.rs").read_text().split())
    assert vina.count("crate::pair_interaction(") == 1
    assert re.search(r"crate::pair_interaction\(\s*d, weights.gauss1, weights.gauss2, weights.repulsion,"
                     r" weights.hydrophobic, weights.arom_contact, weights.hbond, direction,"
                     r" pair.hydrophobic, pair.aromatic, pair.hbond, r, weights.elec, pair.charges\)", vina)
    assert "pair_contacts(d, a, b, w, h, t, k, direction, hydro, aromatic, bond)" in lib
    for callee in ("pair_contacts", "pair_base", "add_hydrophobic", "add_hbond"):
        assert "crate::" + callee + "(" not in vina
    assert "pub use physics::pair_contacts;" in (ROOT / "numeric/src/main.rt").read_text()
    assert (ROOT / "numeric/src/driver.rs").read_text().count("crate::pair_contacts(") == 1


@pytest.mark.parametrize("hydro,aromatic,bond", [(False, True, True), (True, False, False),
                                                (True, True, False), (True, True, True)])
def test_actual_previous_slots_and_disabled_terms(hydro, aromatic, bond):
    from bench.check_contact_join import check
    x = math.exp(-4.)
    p, q = -.5*x, .25*x
    e, s = p+q+.75, 8*p+2*q-1.5
    h = -.125 if hydro else 0.
    t = .5 if hydro and aromatic else 0.
    k = -.5 if bond else 0.
    row = (-1., -.5, .25, .75, -.125, .5, -.5, .25, hydro, aromatic, bond)
    words = list(map(word, (-4., -4., x, x, p, q, p+q, 8*p+2*q, .75, e, s,
                            float(hydro), 0., h, t, e+(h+t), s,
                            float(bond), 0., k, k*.25, (e+(h+t))+k*.25, s)))
    check(row, words)
    # Exponentials have an approximation interval. Perturb exact operations and
    # each downstream slot without presuming a unique exponential word.
    for i in (0, 1, *range(4, 23)):
        bad = words.copy()
        bad[i] ^= 1
        with pytest.raises(ValueError):
            check(row, bad)
    with pytest.raises(ValueError):
        check(row, words[:-1])


def test_real_endpoint_uses_every_return_clause_in_the_same_order():
    lib = (ROOT / "physics/src/lib.rt").read_text()
    root = ROOT / "roundoff/src"
    assert "pub mod ContactJoin" in (root / "Lib.antt").read_text()
    join = (root / "ContactJoin.antt").read_text()

    def clauses(name):
        signature = lib.split(f"pub fn {name}(", 1)[1].split("\n{", 1)[0]
        return re.findall(r"ensures\s+\w+\s+\{\s*([^{}]+?)\s*\}", signature)

    all_fields = clauses("pair_contacts")
    base = clauses("pair_base")
    assert len(all_fields) == 23 and len(base) == 11
    assert all_fields[:11] == [c.replace("result.", "result.0.") for c in base]
    contacts = " × ".join(c.replace("specs.", "") for c in all_fields[11:17])
    bonds = " × ".join(c.replace("specs.", "") for c in all_fields[17:])
    args = "d a b w h t k direction hydro aromatic bond result"
    contract = join.split(f"Contract {args} =", 1)[1].split("\n\n", 1)[0]
    assert " ".join(contract.split()) == (
        f"PairNative.Native d a b w result.0 × ({contacts}) × ({bonds})"
    )
    theorem = join.split("pub pair_contacts_error :", 1)[1].split("\npair_contacts_error ", 1)[0]
    assert " ".join(theorem.split()) == (
        "(d a b w h t k direction : Float) (hydro aromatic bond : Bool) (result : Result) "
        f"→ Domain d a b w h t k direction → Contract {args} → Guarantees {args}"
    )
