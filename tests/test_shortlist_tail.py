"""Synthetic, non-blind controls for the pre-ranking shortlist."""
from hashlib import sha256
from math import inf, nextafter
from pathlib import Path
import os
import shutil
import subprocess

import pytest

from scripts.dev_dialect import render

ROOT = Path(__file__).resolve().parents[1]


def test_eligible_rank_and_rounding():
    from bench.shortlist_tail import Case, Pose, choose

    data = (Pose(0, -9., 2., 2.), Pose(1, -5., 1., 1.), Pose(2, -4., -1., -1.))
    assert choose(Case(data, True, 0, 2, 1.)) == [1, 2]
    assert choose(Case(data, True, 2, 1, 1.)) == [1, 2]
    assert choose(Case(data, True, 1, 1, 1.)) == [1]
    assert choose(Case(data, False, 1, 2, 1.)) == [0]
    assert choose(Case(data[:1], True, 1, 2, 1.)) == [0]
    assert choose(Case((), True, 1, 1, 0.)) is None
    assert choose(Case(data, True, 0, 0, 1.)) == []
    odd = nextafter(1., inf)
    even = nextafter(odd, inf)
    tied = (Pose(0, odd, 0., 0.), Pose(1, even, 0., 0.))
    assert choose(Case(tied, True, 0, 2, 2.**-53)) == [0, 1]
    assert choose(Case(tied, True, 0, 2, nextafter(2.**-53, 0.))) == [0]


def test_independent_decisions():
    from bench.shortlist_tail import Case, Pose, choose

    # The better-scoring pose suppresses an inside neighbor before box filtering.
    data = (Pose(0, 0., 1.25, 1.25), Pose(1, 1., 1., 1.), Pose(2, 2., -1., -1.))
    assert choose(Case(data, True, 2, 1, 2., radius=1.)) == [2]
    # Two heavy sites have centroid zero, the third (kind 0) must be ignored.
    data = (Pose(0, 0., 2., 2.), Pose(1, -0., 2., -2.))
    assert choose(Case(data, True, 2, 1, 0.)) == [1]
    assert choose(Case(data, False, 2, 1, 0.)) == [1, 0]
    with pytest.raises(ValueError):
        choose(Case(data * 2, True, 2, 1, 1.))


def development(tmp, replacement=None):
    """Compile the same Rust-dialect probe in an isolated development copy."""
    shutil.copytree(ROOT / "physics/src", tmp / "physics/src")
    if replacement:
        search = tmp / "physics/src/search.rs"
        old, new = replacement
        source = search.read_text()
        assert source.count(old) == 1
        search.write_text(source.replace(old, new))
    (tmp / "kernels.rs").write_text(render(ROOT))
    modules, sep, _ = (ROOT / "bench/dev_search.rs").read_text().partition("use std::io::")
    assert sep
    src = tmp / "bench/probe.rs"
    src.parent.mkdir()
    caller = (ROOT / "bench/shortlist_tail.rt").read_text()
    dialect = "#![dialect(Rust)]"
    assert caller.startswith(dialect) and caller.count("obj.shortlist(") == 1
    caller = caller.removeprefix(dialect).replace("use physics::", "use crate::")
    src.write_text(modules + caller.replace("fn main() -> u8", "fn entry() -> u8") +
                   "\nfn main() { std::process::exit(i32::from(entry())); }\n")
    program = tmp / "probe"
    subprocess.run(["rustc", "--edition=2024", str(src), "-o", str(program)], check=True,
                   env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(tmp)))
    return program, sha256(program.read_bytes()).hexdigest()


def test_real_shortlist(tmp_path):
    from bench.shortlist_tail import Pose, bits, line, replay

    program, pin = development(tmp_path)
    result = replay(program, pin, tmp_path / "green")
    assert result["cases"] == 271
    assert result["request"] == "4e8b24835711da5bc741504ebeffbfd1c527e9831729a300f7ef08c034362b49"
    assert result["output"] == "8be384bb9c812656d5cf54143fa287a31c9dfd5c6e38592f88654df7877b0766"
    # Separate proof witness, outside the fixed 271-case native comparison.
    a = Pose(0, 0., 0., 2.5)
    b = Pose(1, 1., 0., 0.)
    request = line([1, 1, 1, bits(1.), bits(1.), 2, *a.fields(), *b.fields()])
    witness = subprocess.run([program], input=request, capture_output=True, check=True)
    assert not witness.stderr and witness.stdout == line([1, *a.fields()])
    with pytest.raises(ValueError, match="digest"):
        replay(program, "0" * 64, tmp_path / "wrong")
    for invalid in [b"1 1 1 0 0 1\n", b"1 1 1 0 0 0 99\n", b"2 1 1 0 0 0\n"]:
        result = subprocess.run([program], input=invalid, capture_output=True)
        assert result.returncode == 2 and not result.stdout


def test_reject_exclusive_boundary(tmp_path):
    from bench.shortlist_tail import replay

    program, pin = development(tmp_path, ("s.energy <= bound", "s.energy < bound"))
    with pytest.raises(ValueError, match="case"):
        replay(program, pin, tmp_path / "strict")


def test_proof_surface():
    source = (ROOT / "roundoff/src/ShortlistTail.antt").read_text()
    for name in ("policy", "window", "ranks", "selection", "survives", "clustered",
                 "boundary", "fallback", "midpoint", "suppressed"):
        assert f"pub {name} :" in source
