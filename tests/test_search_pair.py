"""The intermolecular objective and the probe must call the same total function."""
from decimal import Decimal as D, localcontext
from pathlib import Path
import re

import pytest

from bench.check_alignment import word

ROOT = Path(__file__).resolve().parents[1]


def contract(name):
    src = (ROOT / "physics/src/lib.rt").read_text()
    head, body = src.split("pub fn " + name + "(")
    assert head.rstrip().endswith("#[total]")
    header, impl = body.split("\n{", 1)
    return re.findall(r"ensures \w+ \{ ([^{}]+) \}", header), " ".join(impl.split("\n}", 1)[0].split())


def test_explicit_sample_binds_both_rays_and_their_separate_lengths():
    clauses, _ = contract("explicit_sample")
    assert len(clauses) == 32
    for i, site in enumerate(("dx dy dz", "ax ay az")):
        assert clauses[i * 9 + 3] == (
            f"specs.same result.{i}.0.3 (specs.distance2 {site} hx hy hz)")
        assert clauses[21+i] == (
            f"specs.same result.3.{i} (specs.choose (specs.angle_flat result.2.2) "
            f"specs.zero (specs.tangent_gain result.{i}.1))")
    source = (ROOT / "physics/src/geometry.rs").read_text()
    live = " ".join(source.split("pub fn explicit(", 1)[1].split("\n}", 1)[0].split())
    assert ("crate::explicit_sample( donor[0], donor[1], donor[2], hydrogen[0], hydrogen[1], "
            "hydrogen[2], acceptor[0], acceptor[1], acceptor[2])") in live
    assert "crate::explicit_tangent(" not in live
    assert "gradient: [[d.0, d.1, d.2], [h.0, h.1, h.2], [a.0, a.1, a.2]]" in live


def test_36_outputs_reference_the_actual_handoffs():
    clauses, body = contract("search_pair")
    charge, _ = contract("charge_product")
    interaction, _ = contract("pair_interaction")
    assert len(clauses) == 36
    assert clauses[:2] == [s.replace("result.", "result.0.") for s in charge]
    assert clauses[2:33] == [re.sub(r"\bq\b", "result.0.1", s.replace("result.", "result.1."))
                              for s in interaction]
    assert clauses[33:36] == [
        "specs.same result.2.0 (specs.energy result.1.1.6)",
        "specs.same result.2.1 (specs.partial result.1.1.6 result.1.1.7)",
        "specs.same result.2.2 (specs.partial result.1.1.6 result.1.0.2.2)",
    ]
    assert body == (
        "let p = charge_product(x, y, scale, charged); "
        "let z = pair_interaction(d, a, b, w, h, t, k, direction, hydro, aromatic, bond, r, f, p.1); "
        "let out = curl(z.1.6, z.1.7, z.0.2.2); (p, z, out)"
    )


def test_only_gradient_requests_evaluate_the_projection():
    clauses, body = contract("search_gradient")
    base, _ = contract("search_pair")
    assert len(clauses) == 40
    assert clauses[:36] == [s.replace("result.", "result.0.") for s in base]
    assert clauses[36:] == [
        "specs.same result.1.0 (specs.radial_factor r result.0.2.1)",
        *(f"specs.same result.1.{i} (specs.radial_axis r result.1.0 d{axis})"
          for i, axis in enumerate("xyz", 1)),
    ]
    assert body == (
        "let search = search_pair(d, a, b, w, h, t, k, direction, hydro, aromatic, bond, "
        "r, f, x, y, scale, charged); "
        "let axes = radial_projection(r, search.2.1, dx, dy, dz); (search, axes)"
    )
    assert "pub use physics::search_gradient;" in (ROOT / "numeric/src/main.rt").read_text()
    assert (ROOT / "numeric/src/driver.rs").read_text().count("crate::search_gradient(") == 1


def test_cartesian_step_uses_the_same_contact_for_the_whole_update():
    clauses, _ = contract("cartesian_step")
    hit, _ = contract("search_gradient")
    assert len(clauses) == 49
    expected = [text.replace("result.", "result.0.") for text in hit]
    for axis in "xyz":
        expected = [re.sub(rf"\bd{axis}\b", f"(specs.diff l{axis} r{axis})", text) for text in expected]
    assert clauses[:40] == expected
    for i, axis in enumerate("xyz", 1):
        offset = 40 + (i - 1) * 3
        assert clauses[offset:offset+3] == [
            f"specs.same result.{i}.0 (specs.accumulate old_{axis} result.0.1.{i})",
            f"specs.same result.{i}.1 (specs.step_direction result.0.0.2.2 tangent_{axis})",
            f"specs.same result.{i}.2 (specs.step_sum result.0.0.2.2 result.{i}.0 result.{i}.1)",
        ]


def check_external_operands(source):
    loop = ("let (wall, mut local) = rec.pocket.wall(x[i], 10.0); "
            "energy = accumulate(energy, wall); "
            "let (row, indexed) = rec.candidate_row(x[i]); "
            "route(i, indexed, wall, local); for &j in row {")
    normalized = " ".join(source.split())
    assert normalized.count(loop) == 1
    live = normalized.split(loop, 1)[1].split("// An earlier donor", 1)[0]
    assert "energy = accumulate(energy, e); observe(false, i, j);" in live
    call = ("let (((_, _, (e, _, angular)), _), sx, sy, sz) = crate::cartesian_step( "
            "gap, w.gauss1, w.gauss2, w.repulsion, w.hydrophobic, w.arom_contact, w.hbond, "
            "d.weight, hydro, aromatic, bond, r, w.elec, a.charge, b.charge, w.elec_charged_scale, a.charged, x[i][0], x[i][1], x[i][2], q[0], q[1], q[2], "
            "local[0], local[1], local[2], d.ligand_gradient[0], d.ligand_gradient[1], d.ligand_gradient[2]);")
    assert live.count(call) == live.count("crate::cartesian_step(") == 1
    # Check the entire data path between the read and the native call.
    prefix = ("let q = rec.xyz[j]; let (_, d2) = separation(x[i], q); "
              "if !crate::cutoff::inside(x[i], q, d2) { continue; } "
              "let b = &rec.sites[j]; let (r, radii, gap) = crate::contact_surface(d2, a.radius, b.radius); "
              "let (hydro, aromatic, bond) = a.contact_flags(b); "
              "let d = if crate::angle_gate(self.angular, bond, r, radii) { "
              "angle(a, x[i], x, b, q, &rec.xyz) } else { "
              "ContactAngle { weight: 1.0, ligand_gradient: [0.0; 3], attached: None } }; ")
    assert live.lstrip().startswith(prefix + call)
    assert "delta" not in live
    assert "curl(" not in live and "active(" not in live
    assert "accumulate(energy, e)" in live and "local = [sx.2, sy.2, sz.2];" in live
    assert "g[k] = update_attachment(g[k], angular, derivative);" in live


def test_objective_uses_the_capped_tuple_without_a_second_cap():
    source = (ROOT / "physics/src/objective.rs").read_text()
    check_external_operands(source)
    assert "crate::internal_step(" in source and "curl(" not in source
    assert "pub use physics::search_pair;" in (ROOT / "numeric/src/main.rt").read_text()
    assert (ROOT / "numeric/src/driver.rs").read_text().count("crate::search_pair(") == 1


@pytest.mark.parametrize("raw", [(1328., -2656., -1.), (-1328., 2656., 1.), (0., -0., -0.),
                                 (-0., 2., -1.), (5e-324, 0., .5)])
def test_cap_requires_squared_response_and_all_signs(raw):
    from bench.check_search_pair import check_cap
    e, s, g = raw
    t = 10. / (10. + max(0., e))
    words = list(map(word, (e*t, s*(t*t), g*(t*t))))
    check_cap(raw, words)
    for i in range(3):
        for mask in (1, 1 << 63):
            bad = words.copy()
            bad[i] ^= mask
            with pytest.raises(ValueError):
                check_cap(raw, bad)
    with pytest.raises(ValueError):
        check_cap(raw, words[1:])


@pytest.mark.parametrize("x,y,scale,cause", [
    (5e-324, 5e-324, 1., "raw_underflow"),
    (5e-324, -.75, -.5, "scaled_underflow"),
])
def test_positive_term_can_disappear_at_either_multiplication(x, y, scale, cause):
    from bench.check_search_pair import analytic, difference_kind
    row = (0.,)*8 + (False,)*3 + (1., 1., x, y, scale, True)
    p = x*y
    assert p*scale == 0. and analytic(row)[0] > 0
    assert difference_kind(row, p, p*scale, 0.) == cause


def test_positive_charge_can_cancel_exactly_in_binary64():
    from bench.check_search_pair import analytic, cancellations, difference_kind
    with localcontext() as ctx:
        ctx.prec = 110
        _, row = cancellations()
        assert row[1] + 83*row[12] == 0.
        e = D(19)/2**59
        assert analytic(row)[0] == 10*e/(10+e)
        assert difference_kind(row, 1., 1., 0.) == "cancellation"
        assert difference_kind(row, 1., 1., -1.) == "other"


@pytest.mark.parametrize("fault", [
    "let q = [q[0], q[1], x[i][2]];", "let r = gap;", "let i = j;",
])
def test_intervening_endpoint_replacement_is_detected(fault):
    source = (ROOT / "physics/src/objective.rs").read_text()
    start = "let (((_, _, (e, _, angular)), _), sx, sy, sz) = crate::cartesian_step("
    assert source.count(start) == 1
    check_external_operands(source)
    with pytest.raises(AssertionError):
        check_external_operands(source.replace(start, fault + "\n                " + start))
