"""Build-path regression guards. Only an accepted Rattle verdict qualifies the ELF."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_contract_crates_register_automatic_proof_search():
    for crate in ("gaussian", "physics", "kernel"):
        proof = (ROOT / crate / "proofs/Lib.antt").read_text()
        assert "default_tactic" in proof
        if crate == "physics":
            assert "pub from Rattle.physics.crate.proofs.Operators use default_tactic" in proof
            proof = (ROOT / crate / "proofs/Operators.antt").read_text()
        assert "Rattle.core.specs.Lemmas.Auto" in proof


def test_one_native_pair_for_search_and_diagnostics():
    core = (ROOT / "gaussian/src/lib.rt").read_text()
    assert "pub fn gaussian_pair(" in core
    for source in ("physics/src/lib.rt", "numeric/src/driver.rs"):
        text = (ROOT / source).read_text()
        assert text.count("gaussian_pair(") == 1
        assert "crate::gaussian_mix(" not in text
    active = (ROOT / "physics/src/vina.rs").read_text()
    assert active.count("crate::pair_interaction(") == 1
    lib = (ROOT / "physics/src/lib.rt").read_text()
    assert lib.count("let base = pair_base(d, a, b, w);") == 1
    assert "gaussian_pair(" not in active and "gaussian_mix(" not in active
    assert "pub use gaussian::gaussian_pair;" in (ROOT / "physics/src/lib.rt").read_text()
    assert "pub use physics::gaussian_pair;" in (ROOT / "numeric/src/main.rt").read_text()
    assert "//gaussian:gaussian" in (ROOT / "physics/BUILD.bazel").read_text()
    for path in ("roundoff/src/Gaussians.antt", "roundoff/src/Exponential.antt"):
        assert "from PairGaussian use" in (ROOT / path).read_text()


def test_no_dev_dependencies_or_proof_exemptions():
    for crate in ("dock", "physics", "gaussian", "numeric", "pair_probe"):
        root = ROOT / crate
        build = (root / "BUILD.bazel").read_text()
        for option in ("proved = False", "fallback = True", "axioms =", "rust_deps", "cc_deps"):
            assert option not in build
        if "rattle_binary(" in build:
            assert "fallback = False" in build
        sources = list((root / "src").rglob("*.*"))
        assert sources
        for source in sources:
            for token in ("oracle::", "optimizer_model::", "bench/", "#[unproved]", "dev_search"):
                assert token not in source.read_text(), source
