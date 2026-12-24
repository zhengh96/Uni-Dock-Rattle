"""Synthetic controls for the production rank_poses function and stable ordering."""
from hashlib import sha256
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from scripts.dev_dialect import render


ROOT = Path(__file__).resolve().parents[1]


def test_tie_is_rescore_input_order_not_chain_or_ring():
    from bench.final_order import Panel, Pose, winners

    a = Pose(7, 0., (3., 1., 0., -4.))
    b = Pose(1, .75)
    c = Pose(4, 1.)
    assert winners(Panel((a, b, c), 2, 1.)) == [0, 2]
    assert winners(Panel((b, a, c), 2, 1.)) == [0]
    assert winners(Panel((b, a, c), 2, 1., external=True)) == [0, 1]
    assert winners(Panel((a, b, c), 2, 1., mask=False)) == [0]


def test_exact_order_of_the_rounded_key():
    from bench.final_order import Panel, Pose, key, winners
    from bench.shortlist_tail import bits

    a = Pose(6, 3., (2.**60, -2.**60, 1., 0.))
    b = Pose(5, 3., (0., 0., .5, 0.))
    zero = Pose(4, 2.)
    negative = Pose(3, 2., (-0.,) * 4)
    tiny = Pose(2, 1., (0., 0., 0., -2.**-1074))
    assert bits(key(negative)) == 1 << 63 and bits(key(zero)) == 0
    assert key(a) == 1.
    assert winners(Panel((a, b, zero, negative, tiny), 5, 0.)) == [4, 3, 2, 1, 0]


def test_no_implicit_acceptance_outside_domain():
    from bench.final_order import Panel, Pose, winners

    bad = Pose(1, 0., (2.**1023, 2.**1023, 0., -2.**1023))
    for rows in [(bad,), (Pose(1, 0.), Pose(1, 1.)), (Pose(0, float("nan")),)]:
        with pytest.raises(ValueError):
            winners(Panel(rows, 2, 1.))


def build(tmp, mutation=None):
    shutil.copytree(ROOT / "physics/src", tmp / "physics/src")
    if mutation:
        unit, old, new = mutation
        path = tmp / "physics/src" / unit
        source = path.read_text()
        assert source.count(old) == 1
        path.write_text(source.replace(old, new))
    adapter = (ROOT / "bench/final_order.rs").read_text()
    assert adapter.count("rank_poses(") == 1
    with (tmp / "physics/src/pipeline.rs").open("a") as f:
        f.write("\n" + adapter)
    (tmp / "kernels.rs").write_text(render(ROOT))
    modules, sep, _ = (ROOT / "bench/dev_search.rs").read_text().partition("use std::io::")
    assert sep
    path = tmp / "bench/probe.rs"
    path.parent.mkdir()
    driver = (ROOT / "bench/final_order.rt").read_text()
    driver = driver.removeprefix("#![dialect(Rust)]").replace("use physics::", "use crate::")
    path.write_text(modules + driver.replace("fn main() -> u8", "fn entry() -> u8") +
                    "\nfn main() { std::process::exit(i32::from(entry())); }\n")
    binary = tmp / "probe"
    subprocess.run(["rustc", "--edition=2024", path, "-o", binary], check=True,
                   env=dict(os.environ, UNIDOCK_DEV_DIALECT=str(tmp)))
    return binary, sha256(binary.read_bytes()).hexdigest()


ORDER = "output.sort_by(|a,b| (a.pose.score() + a.bias).total_cmp(&(b.pose.score() + b.bias)));"
VARIANTS = (
    ("pipeline.rs", ORDER, ORDER[:-2] + ".then(a.ring.total_cmp(&b.ring)));"),
    ("pipeline.rs", ORDER, "output.sort_by(|a,b| a.pose.score().total_cmp(&b.pose.score()));"),
    ("score.rs", "self.intra + self.inter + self.penalty", "self.intra + (self.inter + self.penalty)"),
    ("pipeline.rs", ORDER, ORDER + "\n        output.truncate(limit);"),
    ("pipeline.rs", "if !external {", "if true {"),
)


@pytest.mark.parametrize("mutation", VARIANTS)
def test_wrong_function_rejected(tmp_path, mutation):
    from bench.final_order import replay

    program, digest = build(tmp_path, mutation)
    with pytest.raises(ValueError, match="case"):
        replay(program, digest, tmp_path / "bad")


def test_rank_poses_and_word_binding(tmp_path):
    from bench.final_order import replay

    program, digest = build(tmp_path)
    out = tmp_path / "out"
    report = replay(program, digest, out)
    assert report["cases"] == 182
    assert report["request"] == "84df7386faa933ce1155f39a83497ef0bf35ca35138699388e82a629cb16fd1d"
    assert report["response"] == "5e264366e03eca98b784a2c48e6d965b730aa12e4cf4922be4270b0d4d1d722f"
    assert (out / "expected").read_bytes() == (out / "response").read_bytes()
    with pytest.raises(ValueError, match="digest"):
        replay(program, "0" * 64, tmp_path / "wrong")
    with pytest.raises(FileExistsError):
        replay(program, digest, out)


MUTATIONS = (
    ("guarded", "IsFinite (accumulate (f i).bias (score (f i))) → Good (value f i)",
     "IsFinite (score (f i)) → Good (value f i)"),
    ("identity_tie", "value f i = accumulate (score (f i)) (f i).bias", "value f i = score (f i)"),
    ("identity_tie", "O.sort (value signed) (ordinals 0 2) ≡ [ 1, 0 ]",
     "O.sort (value signed) (ordinals 0 2) ≡ [ 0, 1 ]"),
    ("cancellation", "score p = accumulate (accumulate p.intra p.inter) p.penalty",
     "score p = accumulate p.intra (accumulate p.inter p.penalty)"),
    ("internal", "shortlist d T enabled limit (O.sort (value f) (ordinals 0 count))",
     "shortlist d T enabled limit (ordinals 0 count)"),
    ("external", "f count limit = R.take limit (ordinals 0 count)",
     "f count limit = R.take limit (O.sort (value f) (ordinals 0 count))"),
    ("shortcuts", "cond enabled (R.emit ys (full d T ys)) ys",
     "cond enabled (R.emit ys (full d T (R.take (suc (suc n)) ys))) ys"),
    ("refill", "(i, payload i) ∷ tagged payload xs", "(i, payload 0) ∷ tagged payload xs"),
)


def test_proof_obligations():
    source = (ROOT / "roundoff/src/FinalOrder.antt").read_text()
    for name in ("guarded", "stable", "internal", "external", "identity_tie", "refill"):
        assert f"pub {name} :" in source
    for name, before, after in MUTATIONS:
        assert f"pub {name} :" in source
        assert source.count(before) == 1 and before != after


def test_final_order_integration():
    from scripts.proof_audit import MUTATIONS as registered

    modules = (ROOT / "roundoff/src/Lib.antt").read_text().splitlines()
    assert modules.count("pub mod FinalOrder") == 1
    targets = [entry for entry in registered if entry[1].startswith("DockRoundoff.FinalOrder.")]
    assert targets == [("roundoff", f"DockRoundoff.FinalOrder.{name}", old, new)
                       for name, old, new in MUTATIONS]
