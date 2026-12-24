"""External-row receipt controls with independent exact distance and rounding."""
from fractions import Fraction
import math
import struct

import pytest


def inside(p, q):
    return sum((Fraction(x) - Fraction(y))**2 for x, y in zip(p, q, strict=True)) < 64


def planes(p):
    return tuple((float(Fraction(x) - 8), float(Fraction(x) + 8)) for x in p)


def decisions(bounds, r):
    return tuple((x < lo, hi < x) for (lo, hi), x in zip(bounds, r, strict=True))


def test_rounded_tie_and_wrong_direction():
    p = (math.ulp(0.), 0., 0.)
    q = (8., 0., 0.)
    assert planes(p) == ((-8., 8.),)*3
    assert inside(p, q) and not inside((0., 0., 0.), q)
    assert decisions(planes(p), q) == ((False, False),)*3
    # The lower comparison reversed at the tie would discard the real hit.
    assert planes(p)[0][0] < q[0]
    assert not (q[0] < planes(p)[0][0])


def test_operand_identity_survives_same_boolean_and_zero_sign():
    q = (0., 8., -8.)
    bounds = planes(q)
    assert decisions(bounds, q) == ((False, False),)*3
    assert q[2] < bounds[1][0]
    assert (q[0] < bounds[0][0]) == (-0. < bounds[0][0])
    assert struct.pack(">d", q[0]) != struct.pack(">d", -0.)


def test_last_reservation_fails_before_unvisited_suffix():
    p = (0., 0., 0.)
    q = [p, (9., 0., 0.), p]
    row = [2, 1, 0, 2]
    flag = [any(a or b for a, b in decisions(planes(p), q[j])) for j in row[:3]]
    assert flag == [False, True, False]
    scratch = [2]
    # One successful append, one skip and one failed reserve. Entry 4 has no comparisons.
    assert [j for j in row if inside(p, q[j])] == [2, 0, 2] != scratch
    assert q[0] == q[2] and row[0] != 0


def test_binding_and_direct_controls():
    from scripts import closed_filter_join as join

    text = join.SOURCE.read_text()
    proof = join.PROOF.read_text()
    join.verify(text, proof)
    for name in ("predicates", "ordered", "replayed", "short", "mixed", "wrong_site"):
        assert proof.count(f"pub {name} :") == 1
    assert {target.rpartition(".")[2] for _, target, _, _ in join.MUTATIONS} == {
        "built", "home", "mixed", "wrong_site", "wrong_word", "extra", "missing"}
    for module, target, old, new in join.MUTATIONS:
        assert module == "roundoff" and target.startswith("DockRoundoff.ClosedFilterJoin.")
        assert proof.count(old) == 1 and old != new
        assert f"pub {target.rpartition('.')[2]} :" in proof


def test_extractor_detects_operand_swap_through_either_source():
    from scripts import closed_filter_join as join

    text = join.SOURCE.read_text()
    proof = join.PROOF.read_text()
    old, new = "specs.below sum threshold", "specs.below threshold sum"
    assert text.count(old) == proof.count(old) == 1
    with pytest.raises(ValueError):
        join.verify(text.replace(old, new), proof)
    with pytest.raises(ValueError):
        join.verify(text, proof.replace(old, new))
    with pytest.raises(ValueError):
        join.verify(text.replace("specs.accumulate s term", "specs.accumulate term s"), proof)


def test_missing_or_ambiguous_native_contract_is_rejected():
    from scripts import closed_filter_join as join

    text = join.SOURCE.read_text()
    proof = join.PROOF.read_text()
    for bad in (text.replace("pub fn below(", "pub fn without("),
                text + "\n#[inline]\n#[total]\npub fn below() {}\n",
                text.replace("fn below(sum: f64,", "fn below(sum: bool,")):
        with pytest.raises(ValueError):
            join.verify(bad, proof)


def test_standard_audit_covers_the_same_seven_controls():
    from scripts import closed_filter_join as join
    from scripts import proof_audit

    registered = [row for row in proof_audit.MUTATIONS if row[1].startswith(join.MODULE + ".")]
    assert len(registered) == 7
    assert tuple(registered) == join.MUTATIONS


def test_focused_audit_requires_the_registered_source():
    from scripts import closed_filter_join as join

    source = "pub mod ClosedFilterOrder\npub mod Other\n"
    registered = (join.PROOF.parent / "Lib.antt").read_text()
    assert registered.splitlines().count(join.REGISTER) == 1
    join.registration(registered)
    for bad in ("", source, registered + registered, registered.replace(join.REGISTER, "")):
        with pytest.raises(ValueError):
            join.registration(bad)


def test_a_diagnostic_on_a_dependent_or_unrelated_declaration_is_insufficient():
    from scripts import closed_filter_join as join

    # Synthetic report shapes exercise the diagnostic reader only.
    fixture = dict(module=join.MODULE, elaborated_this_run=True, caught=[], stopped=False,
                   reused_declarations=False, holes={"goals": 0}, verdict="rejected:user",
                   modules=[dict(verdict="accepted", elaborated_this_run=True,
                                 kernel_checked=True, reused_declarations=False)],
                   trust=dict(assumed=[], on_trust=[], on_trust_elsewhere=0,
                              cached_with_natives=[], native_extensions=["nat"]))
    entry = dict(name="wrong_site", status="rejected", errors=[{"kind": "TypeMismatch"}],
                 depends_on_unadmitted=False)
    for bad in [dict(entry, depends_on_unadmitted=True), dict(entry, name="ordered"),
                dict(entry, errors=[{"kind": "Scope"}])]:
        with pytest.raises(ValueError, match="direct semantic rejection"):
            join.verdict(dict(fixture, declarations=[bad]), 1, "wrong_site")
