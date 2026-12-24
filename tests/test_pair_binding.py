"""Keep the reviewed mathematical endpoint bound to the live Rattle source."""

from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCE = (ROOT / "physics/src/lib.rt").read_text()
PROOFS = ROOT / "roundoff/src"


def test_source_digests_match_the_reviewed_pair_receipt():
    from scripts.audit_pair_binding import variants

    receipt = json.loads((ROOT / "evidence/pair-binding.json").read_text())
    paths = ("physics/src/lib.rt", "roundoff/src/PairNative.antt",
             "roundoff/src/PairBinding.antt", "roundoff/antt-project.json")
    assert receipt["sources"] == {p: sha256((ROOT / p).read_bytes()).hexdigest() for p in paths}
    assert receipt["verdict"] == "accepted"
    assert receipt["cases"] == {
        name: "admitted" if name == "SharedWeight" else "rejected" for name in variants()
    }


def test_pair_source_reproduces_the_checked_module():
    root = (PROOFS / "Lib.antt").read_text().splitlines()
    assert "pub mod PairNative" in root
    assert "pub mod PairBinding" in root
    from scripts.pair_binding import generate

    assert generate(SOURCE) == (PROOFS / "PairNative.antt").read_text()


def test_isolated_extractor_uses_the_same_import_check(tmp_path):
    result = subprocess.run([sys.executable, "-ISB", ROOT / "scripts/pair_binding.py"],
                            cwd=tmp_path, capture_output=True, check=True)
    assert result.stdout == (PROOFS / "PairNative.antt").read_bytes()


def test_standalone_aliases_resolve_to_native_spec_directories():
    mounts = json.loads((PROOFS.parent / "antt-project.json").read_text())["mounts"]
    for alias, expected in {
        "PairGaussian": ROOT / "gaussian/specs",
        "Physics": ROOT / "physics/specs",
        "Rattle.core.specs": ROOT.parent / "toolchain/rattle/library/core/specs",
    }.items():
        project = PROOFS.parent / mounts[alias]
        target = json.loads((project / "antt-project.json").read_text())
        assert (project / target["src"]).resolve() == expected.resolve()


@pytest.mark.parametrize(("before", "after"), [
    ("grid_cell, negative_bins, raster", "grid_cell, raster"),
    ("negative_bins, raster", "negative_bins as specs, raster"),
    ("negative_bins, raster", "negative_bins, negative_bins, raster"),
    ("pub use contact::{", "pub use fallback::{"),
    ("pub mod cutoff;", "pub mod cutoff; use contact::negative_bins as Gauss;"),
    ("pub fn pair_base(d: f64, a: f64", "pub fn pair_base(a: f64, d: f64"),
    ("#[total]\npub fn pair_base", "pub fn pair_base"),
    ("Rattle.gaussian.specs as Gauss", "Rattle.physics.specs as Gauss"),
    ("Rattle.core.specs.Numbers.Elementary as Elementary", "Rattle.fake as Elementary"),
    ("Numbers.Int.Conversions as Conversion", "Numbers.Int.Conversions as Cast"),
    ("Numbers.Int.Conversions as Conversion", "Numbers.Float.Conversions as Conversion"),
    ("ensures gaussian_energy", "requires gaussian_energy"),
    ("ensures gaussian_radial", "ensures gaussian_energy"),
    ("let g = gaussian_pair", "let w = b; let g = gaussian_pair"),
    ("(g, base)\n}", "(base, g)\n}"),
    ("(g, base)\n}", "(g, (base.0, base.2, base.1))\n}"),
    ("pub fn pair_base(", "/* pub fn pair_base("),
])
def test_unsupported_native_changes_fail_closed(before, after):
    from scripts.pair_binding import generate

    assert SOURCE.count(before) == 1
    with pytest.raises(ValueError):
        generate(SOURCE.replace(before, after))


@pytest.mark.parametrize(("before", "after"), [
    ("rep_energy d w result.0.6", "rep_energy d w result.0.7"),
    ("Gauss.weighted a result.0.2", "Gauss.weighted b result.0.2"),
    ("Elementary.exp result.0.1) result.0.3", "Elementary.exp result.0.0) result.0.3"),
    ("gaussian_pair(d, a, b)", "gaussian_pair(d, b, a)"),
    ("add_repulsion(d, w, g.6, g.7)", "add_repulsion(d, w, g.7, g.6)"),
    ("add_repulsion(d, w, g.6, g.7)", "add_repulsion(d, a, g.6, g.7)"),
])
def test_changed_source_changes_the_generated_obligation(before, after):
    from scripts.pair_binding import generate

    assert SOURCE.count(before) == 1
    altered = generate(SOURCE.replace(before, after))
    assert altered != (PROOFS / "PairNative.antt").read_text()


def test_standalone_endpoint_keeps_all_assumptions_and_error_budgets():
    proof = (PROOFS / "PairBinding.antt").read_text()
    signature = proof.split("pub pair_base_error :", 1)[1].split("\npair_base_error ", 1)[0]
    assert " ".join(signature.split()) == (
        "(d a b w : Float) (result : Result) → Domain d a b w → Native d a b w result "
        "→ Guarantees d a b w result"
    )
    domain = proof.split("Domain d a b w =", 1)[1].split("\n\n", 1)[0]
    assert " ".join(domain.split()) == " × ".join(
        f"(Good {x} × Q.abs (val {x}) ≤ᵣ nat {limit})" for x, limit in zip("dabw", (6, 1, 1, 1))
    )
    guarantees = proof.split("Guarantees d a b w result =", 1)[1].split("\n\n", 1)[0]
    slots = (("g.6", "39"), ("g.7", "35"), ("r.0", "42"), ("r.1", "41"),
             ("r.2", "39"), ("r.1", "39 41"), ("r.2", "35 39"))
    assert [line.strip() for line in guarantees.splitlines() if "abs (real" in line] == [
        f"(abs (real {slot} - {reference}) ≤ "
        + " + ".join(f"rat (bit {n})" for n in budget.split()) + ") ×"
        for (slot, budget), reference in zip(
            slots, ("u", "v", "penalty", "(real g.6 + penalty)", "(real g.7 + radial)",
                    "(u + penalty)", "(v + radial)"), strict=True
        )
    ]


def test_coordinated_weight_error_also_exercises_the_independent_endpoint():
    from scripts.audit_pair_binding import variants

    cases = variants()
    expected, source = cases["SharedWeight"]
    assert expected is None
    assert "R.Contract d a g.6 g.7 base" in source
    assert "specs.rep_energy d a result.0.6" in source
    expected, linked = cases["IndependentWeight"]
    assert expected == "contracts"
    assert "from BindingChecks.SharedWeight use Native, Result" in linked
    assert "R.Contract d w result.0.6 result.0.7 result.1" in linked


def test_unrelated_checker_failures_do_not_count_as_counterexamples():
    from scripts.audit_pair_binding import check_mutant

    # Test the report validator separately from the actual AnTT runs.
    target = dict(name="contracts", status="rejected", errors=[{"kind": "TypeMismatch"}],
                  depends_on_unadmitted=[])
    counts = dict(rejected=1, undetermined=0, with_holes=0, admitted_by_signature=0,
                  axioms=0, errors_outside=0)
    module = dict(verdict="rejected:user", counts=counts, elaborated_this_run=True)
    for change in (dict(name="different"), dict(status="skipped"),
                   dict(errors=[{"kind": "ParseError"}]), dict(depends_on_unadmitted=["earlier"])):
        with pytest.raises(ValueError):
            check_mutant("IndependentWeight", "contracts",
                         dict(module, declaration_reports=[target | change]))
