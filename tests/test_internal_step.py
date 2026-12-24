"""Fused intraligand scoring must preserve the full projected pair and both writers."""
from pathlib import Path
import re

import pytest


ROOT = Path(__file__).resolve().parents[1]


def clauses(name):
    source = (ROOT / "physics/src/lib.rt").read_text()
    before, after = source.split("pub fn " + name + "(")
    assert before.rstrip().endswith("#[inline]\n#[total]")
    return re.findall(r"ensures (\w+) \{ ([^{}]+) \}", after.split("\n{", 1)[0])


def test_fused_internal_signed_operands_and_sequential_writes():
    step = clauses("internal_step")
    expected = []
    for label, expr in clauses("internal_gradient"):
        lifted = expr.replace("result.", "result.0.")
        for axis in "xyz":
            lifted = re.sub(r"\bd" + axis + r"\b", f"(specs.diff l{axis} r{axis})", lifted)
        expected.append(("pair_" + label, lifted))
    assert len(expected) == 32
    expected.append(("score", "specs.same result.1 (specs.accumulate prior result.0.2.0)"))
    for j, axis in enumerate("xyz"):
        expected.append(("left_" + axis,
                         f"specs.same result.2.{j} (specs.accumulate i{axis} result.0.3.{j+1})"))
    for j, axis in enumerate("xyz"):
        expected.append(("right_" + axis,
                         f"specs.same result.3.{j} (specs.diff (specs.choose same_site result.2.{j} j{axis}) result.0.3.{j+1})"))
    assert step == expected


def test_objective_passes_original_endpoints_and_uses_both_returned_vectors():
    source = (ROOT / "physics/src/objective.rs").read_text()
    check_internal_operands(source)


def check_internal_operands(source):
    start = "for &(i,j) in &lig.pairs {"
    assert source.count(start) == 1
    loop = source.split(start)[1].split("energy = accumulate(energy, self.bias", 1)[0]
    assert " ".join(loop.split()) == (
        "let (_, d2) = separation(x[i], x[j]); "
        "if !crate::cutoff::inside(x[i], x[j], d2) { continue; } "
        "let a = &lig.sites[i]; let b = &lig.sites[j]; "
        "let (r, _, gap) = crate::contact_surface(d2, a.radius, b.radius); "
        "let (hydro, aromatic, bond) = a.contact_flags(b); "
        "let (_, score, left, right) = crate::internal_step( "
        "gap, w.gauss1, w.gauss2, w.repulsion, w.hydrophobic, "
        "w.hbond, hydro, aromatic, bond, w.intra, r, "
        "x[i][0], x[i][1], x[i][2], x[j][0], x[j][1], x[j][2], "
        "energy, g[i][0], g[i][1], g[i][2], g[j][0], g[j][1], g[j][2], i == j); "
        "energy = score; observe(true, i, j); g[i] = [left.0, left.1, left.2]; "
        "g[j] = [right.0, right.1, right.2]; }"
    )


@pytest.mark.parametrize("insert", [
    "let gap = r;",
    "let (hydro, aromatic, bond) = (bond, aromatic, hydro);",
    "let j = i;",
    "energy = 0.;",
])
def test_caller_check_rejects_operand_overrides(insert):
    source = (ROOT / "physics/src/objective.rs").read_text()
    call = "let (_, score, left, right) = crate::internal_step("
    assert source.count(call) == 1
    with pytest.raises(AssertionError):
        check_internal_operands(source.replace(call, insert + " " + call))
