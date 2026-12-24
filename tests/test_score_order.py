"""Synthetic score priorities before and after representative refinement."""
from hashlib import sha256
from math import inf
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from scripts.dev_dialect import render

ROOT = Path(__file__).resolve().parents[1]


def test_order_changes_which_pose_survives():
    from bench.score_order import Case, RAW, FIXED, FREE, CHAINS, choose

    # Each pair is (starting abscissa, supplied score). Its index is the ID.
    zeros = ((0., 0.), (.5, -0.))
    assert choose(Case(RAW, zeros, (0, 1), 2, 1.)) == [(1, -0., .5)]
    tied = ((1., -3.), (2., -3.))
    assert choose(Case(RAW, tied, (1, 0), 1, 0.)) == [(0, -3., 1.)]
    assert choose(Case(FIXED, tied, (1, 0), 2, 0.)) == [(0, 0., 1.), (1, 10., 2.)]
    # Initial wall energies 70 and 90 become 10 and 0. Suppression happens first.
    data = ((8., 0.), (10., 0.))
    assert choose(Case(FREE, data, (1, 0), 2, 0.)) == [(1, 0., 0.), (0, 10., -2.)]
    assert choose(Case(FREE, data, (1, 0), 1, 3.)) == [(0, 10., -2.)]
    assert choose(Case(CHAINS, ((2., 0.),) * 2, (1, 0), 1, 0.)) == [(0, 10., 2.)]


def test_domain_and_api_controls():
    from bench.score_order import Case, RAW, FREE, choose

    assert choose(Case(RAW, ((0., inf),), (0,), 1, 0.)) == [(0, inf, 0.)]
    assert choose(Case(RAW, ((0., -float("nan")), (1., 0.)), (0, 1), 2, 0.)) == []
    with pytest.raises(ValueError):
        choose(Case(FREE, ((1., 0.),), (0,), 1, 0.))
    with pytest.raises(ValueError):
        choose(Case(RAW, ((0., 0.), (1., 0.)), (1, 1), 2, 0.))


def build(tmp, mutation=None):
    shutil.copytree(ROOT / "physics/src", tmp / "physics/src")
    if mutation:
        path = tmp / "physics/src/search.rs"
        source = path.read_text()
        old, new = mutation
        assert source.count(old) == 1
        path.write_text(source.replace(old, new))
    (tmp / "kernels.rs").write_text(render(ROOT))
    modules, sep, _ = (ROOT / "bench/dev_search.rs").read_text().partition("use std::io::")
    assert sep
    path = tmp / "bench/probe.rs"
    path.parent.mkdir()
    probe = (ROOT / "bench/score_order.rt").read_text()
    assert probe.count("obj.shortlist(") == probe.count("obj.chain(") == 1
    probe = probe.removeprefix("#![dialect(Rust)]").replace("use physics::", "use crate::")
    path.write_text(modules + probe.replace("fn main() -> u8", "fn entry() -> u8") +
                    "\nfn main() { std::process::exit(i32::from(entry())); }\n")
    binary = tmp / "probe"
    subprocess.run(["rustc", "--edition=2024", path, "-o", binary], check=True,
                   env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(tmp)))
    return binary, sha256(binary.read_bytes()).hexdigest()


ORDER = ".sort_by(|a,b| a.energy.total_cmp(&b.energy).then(a.chain.cmp(&b.chain)));"


@pytest.mark.parametrize("mutation", [
    ("states" + ORDER, "states" + ORDER.replace("a.chain.cmp(&b.chain)", "b.chain.cmp(&a.chain)")),
    ("selected" + ORDER, ""),
    ("selected" + ORDER, "selected" + ORDER.replace(".then(a.chain.cmp(&b.chain))", "")),
])
def test_wrong_priority_is_detected(tmp_path, mutation):
    from bench.score_order import replay

    prog, digest = build(tmp_path, mutation)
    with pytest.raises(ValueError, match="case"):
        replay(prog, digest, tmp_path / "bad")


def test_real_sorts(tmp_path):
    from bench.score_order import replay

    prog, digest = build(tmp_path)
    dest = tmp_path / "runs"
    summary = replay(prog, digest, dest)
    assert summary["cases"] == 202
    assert summary["request"] == "6dd441fbd1b31fa5a6fcc286d29a79da1c862b68d00bc9a79c68bc9d9ac60b9d"
    assert summary["response"] == "aed150d6798a38b3e77d618128a329bacd3b36f0a4dd8db846c660ae547f1644"
    assert (dest / "response").read_text().splitlines()[-2:] == ["shortlist-failed", "chain-failed"]


def test_score_order_audit_includes_the_composition_controls():
    from scripts.proof_audit import MUTATIONS

    modules = (ROOT / "roundoff/src/Lib.antt").read_text().splitlines()
    assert modules.count("pub mod ScoreOrder") == 1
    targets = [name for _, name, _, _ in MUTATIONS]
    assert targets.count("DockRoundoff.ScoreOrder.refined") >= 3
    assert "DockRoundoff.ScoreOrder.reversal" in targets
    assert "DockRoundoff.ScoreOrder.tied" in targets


def test_proof_surface():
    source = (ROOT / "roundoff/src/ScoreOrder.antt").read_text()
    for name in ("priority", "ranked", "refined", "signed_zero", "scheduling",
                 "unique", "unchanged", "reversal", "tied"):
        assert f"pub {name} :" in source
