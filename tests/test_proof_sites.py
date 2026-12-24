"""Catch ambiguous and stale negative tests before running the kernel."""

import pytest

from scripts.proof_audit import MODULES, MUTATIONS, ROOT


def test_each_mutation_changes_one_source_expression():
    files = {name: [p.read_text() for p in (ROOT/name/src).rglob("*.antt")]
             for name, src in MODULES.items()}
    assert MUTATIONS and len(set(MUTATIONS)) == len(MUTATIONS)
    for module, theorem, before, after in MUTATIONS:
        assert before and before != after, (module, theorem)
        hits = sum(text.count(before) for text in files[module])
        assert hits == 1, (module, theorem, before, hits)


def test_branch_and_weight_transfer_have_distinct_diagnostic_identities():
    for name, count in (("RayBranch", 8), ("RayWeight", 6)):
        source = (ROOT / "roundoff/src" / f"{name}.antt").read_text()
        targets = [target for module, target, before, _ in MUTATIONS
                   if module == "roundoff" and before in source
                   and target.split(".")[-1] == "transfer"]
        assert targets == [f"DockRoundoff.{name}.transfer"] * count


def test_energy_sweep_controls_cannot_be_satisfied_by_downstream_sweeps():
    source = (ROOT / "roundoff/src/CartesianEnergy.antt").read_text()
    controls = [t for module, t, before, _ in MUTATIONS
                if module == "roundoff" and before in source and t.split(".")[-1] == "sweep"]
    assert controls == ["DockRoundoff.CartesianEnergy.sweep"] * 4


def test_both_consumers_must_reject_the_impossible_ligand_bound():
    from scripts.research import rejections

    before = "(i < U.count xs) × Source m 0 xs i"
    after = "(i < 0) × Source m 0 xs i"
    controls = [m for m in MUTATIONS if m[0] == "roundoff" and m[2] == before]
    assert sorted(controls) == [
        ("roundoff", f"DockRoundoff.{owner}.covered", before, after)
        for owner in ("CartesianLigandRows", "InnerDispatch")
    ]
    rows = [dict(module=m, rejected=t, before=a, after=b, kind="TacticRefused",
                 finding="synthetic") for m, t, a, b in controls]
    rejections(rows, controls)
    for single in rows:
        for partial in ([single], [single, single]):
            with pytest.raises(ValueError, match="mutation identities mismatch"):
                rejections(partial, controls)


@pytest.mark.parametrize("declaration,first,second,prefix", [
    ("transfer", "RayBranch", "RayWeight", "(rat threshold + rat (bit 32) < t"),
    ("covered", "CartesianLigandRows", "InnerDispatch", "(i < U.count xs) × Source m 0 xs i"),
])
def test_a_namesake_cannot_replace_a_direct_diagnostic(monkeypatch, declaration, first, second, prefix):
    # Isolate dispatch from compilation. The fresh audit uses real AnTT reports.
    from scripts import proof_audit as audit

    def row(name, blocked=False):
        proof = dict(name=declaration, status="rejected", depends_on_unadmitted=blocked,
                     errors=[dict(kind="TypeMismatch", summary=name)])
        return dict(name=name, declaration_reports=[proof])

    _, _, before, after = next(m for m in MUTATIONS if m[2].startswith(prefix))
    owners = [f"DockRoundoff.{name}" for name in (first, second)]
    modules = [row(name) for name in owners]
    monkeypatch.setattr(audit, "report", lambda *_: dict(verdict="rejected:user", modules=modules))

    def read(target):
        return audit.mutation("roundoff", target, before, after)

    with pytest.raises(ValueError):
        read(declaration)
    for owner, other in (owners, owners[::-1]):
        target = f"{owner}.{declaration}"
        modules[:] = [row(owner), row(other)]
        assert read(target)["finding"] == owner
        for broken in ([row(other)], [row(owner, True), row(other)], [row(owner), row(owner)]):
            modules[:] = broken
            with pytest.raises(ValueError):
                read(target)
