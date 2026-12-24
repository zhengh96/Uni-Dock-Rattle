"""Composition must preserve the contact tuple and both zero-charge accumulators."""
from pathlib import Path
import math
import re

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def declarations(src, name):
    before, rest = src.split(f"pub fn {name}(", 1)
    assert before.rstrip().endswith("#[total]")
    header, body = rest.split("\n{", 1)
    return re.findall(r"ensures\s+\w+\s+\{\s*([^{}]+?)\s*\}", header), body.split("\n}", 1)[0]


def test_joined_result_forwards_the_two_contracts():
    src = (ROOT / "physics/src/lib.rt").read_text()
    complete, body = declarations(src, "pair_interaction")
    base, _ = declarations(src, "pair_contacts")
    charge, _ = declarations(src, "add_electrostatic")
    assert (len(base), len(charge), len(complete)) == (23, 8, 31)
    assert complete[:23] == [c.replace("result.", "result.0.") for c in base]
    for i, c in enumerate(charge):
        lhs, rhs = c.replace("result.", "result.1.").split(" (", 1)
        expr = re.sub(r"\b[wes]\b", lambda m: {"w": "f", "e": "result.0.2.4", "s": "result.0.2.5"}[m[0]], "(" + rhs)
        fallback = {6: "result.0.2.4", 7: "result.0.2.5"}.get(i, "specs.zero")
        assert complete[23+i] == f"{lhs} (specs.choose (specs.charge_on f q) {expr} {fallback})"
    assert body.count("pair_contacts(") == body.count("add_electrostatic(") == 1
    assert "if f != 0.0 && q != 0.0" in body
    assert "add_electrostatic(r, f, q, contacts.2.4, contacts.2.5)" in body
    assert "charge_on f q = ne f zero && ne q zero" in (ROOT / "physics/specs/Lib.antt").read_text()
    for path in ("physics/src/vina.rs", "numeric/src/driver.rs"):
        assert (ROOT / path).read_text().count("crate::pair_interaction(") == 1
    vina = (ROOT / "physics/src/vina.rs").read_text()
    assert "crate::add_electrostatic(" not in vina and "crate::pair_contacts(" not in vina
    assert "pub use physics::pair_interaction;" in (ROOT / "numeric/src/main.rt").read_text()


@pytest.mark.parametrize("f,q", [(1., -1.), (-0., 1.), (1., -0.), (5e-324, -5e-324)])
def test_wrapped_charge_cannot_drop_the_incoming_sum(f, q):
    from bench.check_interaction import check
    x = math.exp(-4.)
    p, y = -.5*x, .25*x
    e, s = p+y+.75, 8*p+2*y-1.5
    row = (-1., -.5, .25, .75, -.125, .5, -.5, .25, True, True, True, 1., f, q)
    u, v = e+.375, (e+.375)-.125
    before = (-4., -4., x, x, p, y, p+y, 8*p+2*y, .75, e, s,
              1., 0., -.125, .5, u, s, 1., 0., -.5, -.125, v, s)
    a = 83*f*q
    tail = (1., 0., 1., a, 2., a, v+a, s-2*a) if f and q else (0.,)*6 + (v, s)
    words = list(map(word, before+tail))
    check(row, words)
    for i in (0, 1, *range(4, 31)):
        bad = words.copy()
        bad[i] ^= 1
        with pytest.raises(ValueError):
            check(row, bad)
    with pytest.raises(ValueError):
        check(row, words[:-1])


def test_mathematical_slots_reference_the_returned_accumulators():
    src = (ROOT / "physics/src/lib.rt").read_text()
    complete, _ = declarations(src, "pair_interaction")
    root = ROOT / "roundoff/src"
    assert "pub mod PairInteraction\n" in (root / "Lib.antt").read_text()
    proof = " ".join((root / "PairInteraction.antt").read_text().split())
    args = "d a b w h t k direction hydro aromatic bond"
    assert (f"Contract {args} r f q result = C.Contract {args} result.0 × "
            "Charges r f q result.0.2.4 result.0.2.5 result.1") in proof
    assert "Charges r f q e s z = Slots (charge_on f q) r f q e s z" in proof
    slots = " × ".join(complete[23:]).replace("specs.", "").replace("(charge_on f q)", "on")
    slots = slots.replace("result.0.2.4", "e").replace("result.0.2.5", "s").replace("result.1.", "z.")
    assert f"Slots on r f q e s z = {slots} abbrev" in proof
    assert f"→ Contract {args} r f q result → Guarantees {args} r f q result" in proof
