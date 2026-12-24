"""The development harness must test the same computational text as the .rt files."""
from pathlib import Path
import re

import pytest

ROOT = Path(__file__).resolve().parents[1]
SOURCES = ("kernel", "gaussian", "physics")


def test_all_top_level_kernel_bodies_are_preserved_verbatim():
    from scripts.dev_dialect import render

    rendered = render(ROOT)
    names = []
    for crate in SOURCES:
        source = (ROOT / crate / "src/lib.rt").read_text()
        for match in re.finditer(r"^pub fn (\w+)\(", source, re.MULTILINE):
            name = match[1]
            start = source.index("\n{\n", match.end())
            end = source.index("\n}", start) + 2
            assert rendered.count("pub fn " + name + "(") == 1
            assert rendered.split("pub fn " + name + "(", 1)[1].split("\n}", 1)[0].endswith(
                source[start:end-2])
            names.append(name)
    assert {"gaussian_pair", "pair_base", "curl", "add_repulsion", "fine_window",
            "cell_separation", "bfgs_entry", "armijo", "mc_step", "raster"} <= set(names)
    assert len(names) == rendered.count("pub fn ")


@pytest.mark.parametrize("name", ("dev_numeric", "dev_fixed", "dev_search", "derivatives"))
def test_harness_has_no_substitute_implementations(name):
    code = (ROOT / f"bench/{name}.rs").read_text()
    assert 'include!(concat!(env!("UNIDOCK_DEV_DIALECT"), "/kernels.rs"));' in code
    for old in ("oracle", "optimizer_model"):
        assert old not in code
        assert not (ROOT / f"bench/{old}.rs").exists()
    for target in ("dock", "physics", "gaussian", "kernel", "numeric", "fixed", "probe"):
        assert "UNIDOCK_DEV_DIALECT" not in (ROOT / target / "BUILD.bazel").read_text()


def test_changed_body_reaches_the_preview_and_bad_signatures_stop_it():
    from scripts.dev_dialect import functions

    text = (ROOT / "gaussian/src/lib.rt").read_text()
    assert "-4.1*d*d" in functions(text.replace("-4.0*d*d", "-4.1*d*d"))
    for broken in (text.replace("#[total]", ""), text.replace("ensures ", "bogus "),
                   text.replace("pub fn", "fn"), text.replace("\n}", "\n")):
        with pytest.raises(ValueError):
            functions(broken)


def test_caller_consumes_inlined_interaction_without_changing_contracts():
    from scripts.dev_dialect import functions
    from scripts.gradient_binding import generate

    source = (ROOT / "physics/src/lib.rt").read_text()
    pragma = "#[inline(always)]"
    assert source.count(pragma) == 1
    assert pragma + "\npub fn pair_interaction(" in functions(source)
    assert generate(source) == generate(source.replace(pragma, "#[inline]"))
    for wrong in ("#[inline(sometimes)]", "#[cfg(test)]", "#[inline(always)]\n#[cfg(test)]"):
        with pytest.raises(ValueError):
            generate(source.replace(pragma, wrong))
        with pytest.raises(ValueError):
            functions(source.replace(pragma, wrong))
