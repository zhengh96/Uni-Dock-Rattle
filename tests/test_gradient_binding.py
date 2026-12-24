"""Compare the public Rattle interfaces against the checked obligations."""

from pathlib import Path
import re
import subprocess
import sys

import pytest


ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "physics/src/lib.rt").read_text()
NATIVE = ROOT / "roundoff/src/GradientNative.antt"
ENTRIES = {
    "dihedral_frame": 19,
    "dihedral_jacobian": 20,
    "cut_ramp": 4,
    "strain_ramp": 5,
    "recover_peak": 1,
    "ring_write": 3,
    "strain_write": 7,
    "strain_finish": 2,
    "search_gradient": 40,
    "gradient_update": 3,
    "internal_gradient": 32,
    "internal_step": 39,
    "centroid_step": 12,
    "displacement2": 4,
    "contact_surface": 3,
    "direction_ray": 9,
    "wall_axis": 2,
    "box_wall": 4,
    "explicit_direction": 3,
    "accumulate": 1,
    "shifted_tick": 2,
    "grid_index": 2,
    "pocket_axis": 1,
    "explicit_tangent": 11,
    "explicit_sample": 32,
    "contact_flags": 3,
    "angle_gate": 1,
    "rotor_split": 1,
    "forward_donor": 1,
    "reverse_donor": 1,
    "prefer_direction": 1,
    "cartesian_step": 49,
}


def changed(before, after):
    assert SOURCE.count(before) == 1
    return SOURCE.replace(before, after)


@pytest.mark.parametrize("name", ENTRIES)
def test_only_unique_public_total_functions(name):
    from scripts.gradient_binding import generate

    header = f"#[inline]\n#[total]\npub fn {name}"
    for replacement in (f"pub fn {name}", f"#[cfg(test)]\n{header}", header.replace("pub ", ""),
                        f"mod other {{ {header}", f"fn {name} () {{}}\n{header}"):
        with pytest.raises(ValueError):
            generate(changed(header, replacement))


@pytest.mark.parametrize(("before", "after"), [
    ("Rattle.gaussian.specs as Gauss", "Rattle.other.specs as Gauss"),
    ("Numbers.Elementary as Elementary", "Numbers.Fake as Elementary"),
    ("chain_origin, fine_window", "chain_origin as specs, fine_window"),
    ("chain_origin, fine_window", "other, fine_window"),
    ("pub mod geometry;", "pub use gaussian::gaussian_pair; pub mod geometry;"),
    ("pub mod geometry;", "pub mod specs; pub mod geometry;"),
    ("pub mod geometry;", "ghost { use Other as specs }; pub mod geometry;"),
    ("pub mod geometry;", "pub use other as specs; pub mod geometry;"),
    ("explicit_direction(a: f64, b: f64", "explicit_direction(b: f64, a: f64"),
    ("fn accumulate(s: f64, term: f64)", "fn accumulate(term: f64, s: f64)"),
    ("dihedral_jacobian(v2: f64, a2: f64", "dihedral_jacobian(a2: f64, v2: f64"),
    ("dihedral_frame(ax: f64, ay: f64", "dihedral_frame(ay: f64, ax: f64"),
    ("specs.degenerate result.5.0 result.5.1 result.5.2", "specs.degenerate result.5.0 result.5.1"),
    ("cut_ramp(offset: f64, positive: bool", "cut_ramp(offset: f64, positive: f64"),
    ("strain_ramp(dist: f64, negative: bool", "strain_ramp(dist: f64, negative: f64"),
    ("recover_peak(dist: f64, positive: bool", "recover_peak(dist: f64, positive: f64"),
    ("specs.peak_rate dist positive width height share prior", "specs.peak_rate dist positive width height share"),
    ("strain_finish(prior: f64, weight: f64", "strain_finish(weight: f64, prior: f64"),
    ("ring_write(old: f64, shared: f64", "ring_write(shared: f64, old: f64"),
    ("strain_write(weight: f64, rate: f64", "strain_write(rate: f64, weight: f64"),
    ("specs.strain_slope dist negative half", "specs.strain_slope dist negative"),
    ("forward_donor(donor: bool", "forward_donor(donor: f64"),
    ("reverse_donor(donor: bool", "reverse_donor(donor: f64"),
    ("prefer_direction(best: f64", "prefer_direction(best: bool"),
    ("angle_gate(enabled: bool", "angle_gate(enabled: f64"),
    ("rotor_split(left_free: bool", "rotor_split(left_free: f64"),
    ("specs.angle_enabled enabled bond r radii", "specs.angle_enabled enabled bond r"),
    ("contact_flags(left_hydro: bool", "contact_flags(left_hydro: f64"),
    ("result.1 ≡ specs.both_marked left_aromatic right_aromatic",
     "result.2 ≡ specs.both_marked left_aromatic right_aromatic"),
    ("specs.complementary left_donor left_acceptor right_donor right_acceptor",
     "specs.complementary left_donor left_acceptor right_acceptor"),
    ("fn pocket_axis(low: f64, high: f64", "fn pocket_axis(high: f64, low: f64"),
    ("result ≡ specs.pocket_axis low high x", "result ≡ specs.pocket_axis low x"),
    ("ensures { specs.same result (specs.accumulate s term) }", "ensures { specs.same result (specs.accumulate s term) } ensures { specs.same result s }"),
    ("explicit_sample(dx: f64, dy: f64", "explicit_sample(dy: f64, dx: f64"),
    ("specs.tangent_gain result.1.1", "specs.tangent_gain result.1.1 specs.zero"),
    ("explicit_tangent(l: f64, r: f64", "explicit_tangent(r: f64, l: f64"),
    ("direction_ray(a: f64, b: f64", "direction_ray(b: f64, a: f64"),
    ("-> ((f64, f64, f64, f64), f64, (f64, f64, f64, f64))",
     "-> ((f64, f64, f64, f64), (f64,), (f64, f64, f64, f64))"),
    ("pub fn search_gradient(", "/*pub fn search_gradient("),
    ("pub fn internal_gradient(", 'const X: &str = "pub fn internal_gradient(";'),
    ("pub fn gradient_update(old: f64, radial: f64", "pub fn gradient_update(radial: f64, old: f64"),
    ("pub fn search_gradient(d: f64, a: f64", "pub fn search_gradient(a: f64, d: f64"),
    ("pub fn internal_gradient(d: f64", "pub fn internal_gradient(distance: f64"),
    ("has_radial: bool) -> (f64, f64, f64)", "has_radial: f64) -> (f64, f64, f64)"),
    ("has_radial: bool) -> (f64, f64, f64)", "has_radial: bool) -> ((f64, f64), f64)"),
    ("ensures search_site_raw", "requires finite { true }\n    ensures search_site_raw"),
    ("ensures scaled_rate", "ensures scaled_energy"),
    ("ensures axis_z", "requires axis_z"),
    ("ensures term { specs.same result.1", "ensures term { specs.same result.0"),
    ("ensures total { specs.same result.2", "ensures total { specs.same result.99"),
    ("step_sum angular result.0 result.1) }", "step_sum angular result.0 result.1) } requires x { true }"),
    ("step_sum angular result.0 result.1) }", "step_sum angular result.0 result.1) } ensures x { true }"),
    ("step_sum angular result.0 result.1) }", "step_sum angular result.0 result.1) } where P"),
    ("step_sum angular result.0 result.1) }", "step_sum angular result.0 result.1) && true }"),
    ("step_sum angular result.0 result.1) }", "step_sum angular result.0 result.1) requires other }"),
    ("step_sum angular result.0 result.1) }", "step_sum angular result.0 result.1 }"),
    ("step_direction angular derivative", "step_direction angular result.7"),
])
def test_reject_unreviewed_syntax_and_types(before, after):
    from scripts.gradient_binding import generate

    with pytest.raises(ValueError):
        generate(changed(before, after))


def test_neither_remove_nor_permute_postconditions():
    from scripts.gradient_binding import generate

    for name in ENTRIES:
        chunk = SOURCE.split(f"pub fn {name}(", 1)[1].split("\n{", 1)[0]
        head, rest = chunk.split("\n    ensures ", 1)
        clauses = rest.split("\n    ensures ")
        variants = [clauses[:-1], clauses + clauses[-1:]]
        if len(clauses) > 1:
            variants.append([clauses[1], clauses[0], *clauses[2:]])
        for mutated in variants:
            with pytest.raises(ValueError):
                generate(changed(chunk, head + "\n    ensures " + "\n    ensures ".join(mutated)))


@pytest.mark.parametrize(("before", "after"), [
    ("specs.wall_step x lo hi prior", "specs.wall_step x hi lo prior"),
    ("specs.wall_derivative y lo_y hi_y slope", "specs.wall_derivative x lo_y hi_y slope"),
    ("specs.charge_scaled charged result.0.0.0 scale", "specs.charge_scaled charged result.0.0.0 x"),
    ("Gauss.weighted b result.0.1.0.0.0.3", "Gauss.weighted a result.0.1.0.0.0.3"),
    ("Elementary.exp result.0.1.0.0.0.1", "Elementary.exp result.0.1.0.0.0.0"),
    ("result.1.0 (specs.radial_factor r result.0.2.1)", "result.1.0 (specs.radial_factor r result.0.2.2)"),
    ("result.0.3.0 (specs.radial_factor r result.0.2.1)", "result.0.3.0 (specs.radial_factor r result.0.2.2)"),
    ("specs.choose same_site result.2.1 jy", "specs.choose same_site result.2.1 jz"),
    ("specs.accumulate prior result.0.2.0", "specs.accumulate prior result.0.1.0"),
    ("result.3 (specs.distance2 a b c u v w)", "result.3 (specs.distance2 a b c u w v)"),
    ("result.0.3 (specs.distance2 a b c u v w)", "result.0.3 (specs.distance2 a b c u w v)"),
    ("specs.radial_axis result.1 result.2.0 result.0.2", "specs.radial_axis result.1 result.2.0 result.0.1"),
    ("result.0 (specs.dot3 a b c x y z)", "result.0 (specs.dot3 a b c z y x)"),
    ("specs.slope result.0 specs.explicit_lo specs.zero", "specs.response result.0 specs.explicit_lo specs.zero"),
    ("specs.tangent_gain l", "specs.tangent_gain r"),
    ("specs.tangent result.0 c a x", "specs.tangent result.0 c x a"),
    ("specs.balanced result.2.1 result.4.1", "specs.balanced result.2.1 result.4.0"),
    ("specs.diff result.0 result.1", "specs.diff result.1 result.0"),
    ("specs.accumulate p q", "specs.accumulate q q"),
    ("specs.angle_enabled enabled bond r radii", "specs.angle_enabled enabled bond radii r"),
    ("specs.rotor_split left_free right_free left_mobile right_mobile",
     "specs.rotor_split left_free left_mobile right_free right_mobile"),
    ("specs.below best candidate", "specs.below candidate best"),
    ("specs.reverse_enabled donor acceptor best", "specs.reverse_enabled donor donor best"),
    ("specs.both_marked donor acceptor", "specs.both_marked donor donor"),
    ("specs.both_marked left_hydro right_hydro", "specs.both_marked left_hydro left_hydro"),
    ("specs.complementary left_donor left_acceptor right_donor right_acceptor",
     "specs.complementary left_donor right_acceptor right_donor left_acceptor"),
    ("specs.pocket_axis low high x", "specs.pocket_axis high low x"),
    ("specs.step_direction angular derivative", "specs.step_direction derivative angular"),
    ("specs.intra_product intra result.0.2.5", "specs.intra_product intra result.0.2.4"),
    ("specs.radial_axis r result.3.0 dz", "specs.radial_axis r result.3.0 dx"),
])
def test_preserve_changed_expression(before, after):
    from scripts.gradient_binding import generate

    original = generate(SOURCE)
    assert original.count(before) == 1
    assert generate(changed(before, after)) == original.replace(before, after)


def test_all_clauses_in_source_order_and_result_tree():
    from scripts.gradient_binding import generate

    from scripts.gradient_binding import ENTRIES as extracted

    assert ENTRIES.keys() == extracted.keys()
    text = generate(SOURCE)
    assert text.encode() == NATIVE.read_bytes()
    for name, count in ENTRIES.items():
        header = SOURCE.split(f"pub fn {name}(", 1)[1].split("\n{", 1)[0]
        args, rest = header.split(") ", 1) if ") -> " in header else header.split(")\n", 1)
        params = [pair.split(": ") for pair in args.split(", ")]
        result, clauses = rest.split("ensures ", 1)
        shape = result.strip().removeprefix("-> ").replace("f64", "Float").replace(", ", " × ")
        shape = shape.replace("bool", "Bool").replace("u32", "ℕ")
        assert f"{name}_result = {shape}" in text
        types = ["Float" if t == "f64" else "Bool" for _, t in params]
        assert f"{name} : " + " → ".join([*types, f"{name}_result", "Type 0"]) in text
        native = text.split(f"\n{name} " + " ".join(arg for arg, _ in params) + " result =\n", 1)[1]
        pairs = re.findall(r"ensures (?:(\w+) )?\{ ([^{}\n]+) \}", "ensures " + clauses)
        assert len(pairs) == count
        assert native.split("\n\n")[0].strip() == " ×\n    ".join(
            f"-- ensures{' ' + key if key else ''}\n    {expr}" for key, expr in pairs
        )


def test_cli_refuses_stale_or_missing_module(tmp_path):
    script = tmp_path / "scripts/gradient_binding.py"
    script.parent.mkdir()
    script.write_bytes((ROOT / "scripts/gradient_binding.py").read_bytes())
    src = tmp_path / "physics/src/lib.rt"
    src.parent.mkdir(parents=True)
    src.write_text(SOURCE)
    native = tmp_path / "roundoff/src/GradientNative.antt"
    native.parent.mkdir(parents=True)

    def check():
        return subprocess.run([sys.executable, "-B", "-m", "scripts.gradient_binding", "--check"],
                              cwd=tmp_path, text=True, capture_output=True)

    assert check().returncode != 0
    native.write_bytes(NATIVE.read_bytes())
    assert check().returncode == 0
    src.write_text(changed("specs.step_direction angular derivative", "specs.step_direction derivative angular"))
    assert check().returncode != 0
    src.write_text(SOURCE)
    native.write_bytes(native.read_bytes() + b"\n")
    assert check().returncode != 0


@pytest.mark.parametrize(("theorem", "name", "target", "count"), [
    ("displacement_contract", "displacement2",
     "G.DisplacementContract a b c u v w result", 4),
    ("surface_contract", "contact_surface",
     "G.SurfaceContract s p q result", 3),
    ("search_contract", "search_gradient",
     "S.Contract d a b w h t k direction hydro aromatic bond r f x y scale charged dx dy dz result.0 result.1", 40),
    ("step_contract", "cartesian_step",
     "N.search_gradient d a b w h t k direction hydro aromatic bond r f x y scale charged (diff lx rx) (diff ly ry) (diff lz rz) result.0 × "
     "N.gradient_update old_x result.0.1.1 result.0.0.2.2 tangent_x true result.1 × "
     "N.gradient_update old_y result.0.1.2 result.0.0.2.2 tangent_y true result.2 × "
     "N.gradient_update old_z result.0.1.3 result.0.0.2.2 tangent_z true result.3", 49),
    ("update_contract", "gradient_update",
     "U.Contract has_radial old radial angular derivative result", 3),
    ("internal_step_contract", "internal_step",
     "N.internal_gradient d a b w h k hydro aromatic bond intra r (diff lx rx) (diff ly ry) (diff lz rz) result.0 × "
     "N.accumulate prior result.0.2.0 result.1 × "
     "N.accumulate ix result.0.3.1 result.2.0 × "
     "N.accumulate iy result.0.3.2 result.2.1 × "
     "N.accumulate iz result.0.3.3 result.2.2 × "
     "same result.3.0 (diff (choose same_site result.2.0 jx) result.0.3.1) × "
     "same result.3.1 (diff (choose same_site result.2.1 jy) result.0.3.2) × "
     "same result.3.2 (diff (choose same_site result.2.2 jz) result.0.3.3)", 39),
    ("internal_contract", "internal_gradient",
     "I.Contract d a b w h k hydro aromatic bond intra r dx dy dz result", 32),
])
def test_bridge_has_one_premise_and_consumes_every_clause(theorem, name, target, count):
    source = (NATIVE.parent / "GradientNativeBinding.antt").read_text()
    header = SOURCE.split(f"pub fn {name}(", 1)[1].split(")", 1)[0]
    arguments = " ".join(p.split(":")[0] for p in header.split(", "))
    block = source.split(f"pub {theorem} : ", 1)[1].split("\n\n", 1)[0]
    signature, body = block.split(f"\n{theorem} {arguments} result post =", 1)
    _, premise, conclusion = " ".join(signature.split()).split(" → ")
    assert premise == f"N.{name} {arguments} result"
    assert conclusion == target
    assert re.findall(r"\bpost\.(\d+)", body) == list(map(str, range(count)))


@pytest.mark.parametrize("gate", ["proofs", "development"])
def test_gate_rejects_drift_before_starting_work(tmp_path, gate):
    import shutil

    # Deliberately omit the toolchain and the build directory. Header drift
    # should stop both gates before any attempt to compile or run a proof.
    for path in ("scripts/ci.sh", "scripts/gradient_binding.py", "versions.env",
                 "physics/src/lib.rt", "roundoff/src/GradientNative.antt"):
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(ROOT / path, tmp_path / path)
    (tmp_path / "physics/src/lib.rt").write_text(
        changed("specs.diff result.0 result.1", "specs.diff result.1 result.0"))
    run = subprocess.run([tmp_path / "scripts/ci.sh", gate], cwd=tmp_path, timeout=15,
                         capture_output=True, text=True)
    assert run.returncode != 0 and "stale GradientNative.antt" in run.stderr
    assert not (tmp_path / "build").exists()


def test_both_paths_start_at_the_generated_contracts():
    from scripts.proof_audit import MUTATIONS

    source = (NATIVE.parent / "GradientPipeline.antt").read_text()
    assert "pub mod GradientPipeline" in (NATIVE.parent / "Lib.antt").read_text()
    for target, functions in [
        ("internal_from_source", ("displacement2", "contact_surface", "internal_gradient")),
        ("update_from_source", ("displacement2", "contact_surface", "search_gradient", "gradient_update")),
    ]:
        title = source.split(f"pub {target} :", 1)[1].split(f"\n{target} ", 1)[0]
        assert re.findall(r"→ N\.(\w+) ", title) == list(functions)
        assert "→ G.Inputs" not in title and "→ S.Geometry" not in title
        assert "→ E.Radius" not in title and ".Contract " not in title
        assert any(theorem == target for _, theorem, _, _ in MUTATIONS)


def test_wall_contracts_and_independent_bounds_are_in_the_checked_root():
    entry = (NATIVE.parent / "Lib.antt").read_text().splitlines()
    for suffix in ("Math", "Arithmetic", "Axis", "Box", "Examples"):
        assert "pub mod CartesianWall" + suffix in entry
    proof = (NATIVE.parent / "CartesianWallBox.antt").read_text()
    assert "N.box_wall x y z lx ly lz hx hy hz B.slope out" in proof
    assert "N.wall_axis x lo hi B.slope prior out" in proof
    assert "target x y z lx ly lz hx hy hz) ≤ rat (bit 31)" in proof


def test_accumulation_obligation_uses_both_actual_arguments():
    from scripts.gradient_binding import generate
    expr = "specs.same result (specs.accumulate s term)"
    assert expr in generate(SOURCE)
    wrong = "specs.same result (specs.accumulate term term)"
    assert generate(changed(expr, wrong)) == generate(SOURCE).replace(expr, wrong)


@pytest.mark.parametrize("original,changed_text", [
    ("result.0 ≡ specs.permitted scaled", "result.0 ≡ specs.permitted shifted"),
    ("Conversion.float_as_unsigned 32 shifted", "Conversion.float_as_unsigned 32 scaled"),
    ("specs.shifted a origin", "specs.shifted origin a"),
])
def test_tick_source_changes_the_checked_statement(original, changed_text):
    from scripts.gradient_binding import generate
    assert generate(changed(original, changed_text)) == generate(SOURCE).replace(original, changed_text)


def test_tick_statement_uses_the_actual_bit_width():
    from scripts.gradient_binding import generate
    with pytest.raises(ValueError):
        generate(changed("Conversion.float_as_unsigned 32 shifted", "Conversion.float_as_unsigned 16 shifted"))


def test_marking_meaning_uses_the_generated_result():
    text = (NATIVE.parent / "CartesianContactFlags.antt").read_text()
    formula = " ".join(text.split("Contract x y f =", 1)[1].split("either :", 1)[0].split())
    assert formula == ("N.contact_flags x.hydro x.aromatic x.donor x.acceptor "
                       "y.hydro y.aromatic y.donor y.acceptor f")
