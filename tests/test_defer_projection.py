"""Small, synthetic, single-threaded development comparisons only."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest

from bench import defer_projection as defer
from scripts.dev_dialect import render

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "physics/src"


def test_pinned_private_overlay(tmp_path):
    original = tmp_path / "source"
    shutil.copytree(SOURCE, original)
    dest = tmp_path / "generated"
    defer.instrument(original, dest, "defer")
    assert sorted(p.name for p in dest.iterdir()) == ["minimize.rs", "pose.rs", "search.rs"]
    assert (dest / "minimize.rs").read_bytes().startswith((SOURCE / "minimize.rs").read_bytes())
    code = (dest / "search.rs").read_text()
    assert "local.optimize(self, rot, &mut state.pose, cfg.fixed, cfg.refine)" in code
    assert code.count("local.search_trial(") == 2
    assert "eprintln!" not in code and "NAN" not in code
    # Check plan content just before omission. A passing energy already pays
    # for the same plan check in the ordinary projection.
    screen = (dest / "pose.rs").read_text().split("fn rejected(", 1)[1]
    assert screen.index("crate::armijo") < screen.index("self.plan.matches")
    with pytest.raises(FileExistsError):
        defer.instrument(original, dest, "defer")
    for name in ("minimize.rs", "pose.rs", "search.rs"):
        (original / name).write_text("// unrelated version")
        with pytest.raises(ValueError, match=name):
            defer.instrument(original, tmp_path / name, "defer")
        shutil.copy(SOURCE / name, original / name)
    with pytest.raises(ValueError):
        defer.instrument(original, tmp_path / "bad", "unknown")


def build(root, arm):
    root.mkdir()
    (root / "physics").mkdir()
    src = root / "physics/src"
    defer.instrument(SOURCE, src, arm, audit=True)
    for file in SOURCE.glob("*.rs"):
        if not (src / file.name).exists():
            shutil.copy(file, src)
    (root / "kernels.rs").write_text(render(ROOT))
    (root / "bench").mkdir()
    source = root / "bench/dev_search.rs"
    shutil.copy(ROOT / "bench/dev_search.rs", source)
    opts = ["rustc", "--edition=2024", "-C", "opt-level=1", "-C", "overflow-checks=yes"]
    env = dict(os.environ, UNIDOCK_DEV_DIALECT=str(root))
    binary = root / "solver"
    subprocess.run([*opts, str(source), "-o", binary], env=env, check=True, timeout=60)
    if arm == "defer":
        checks = root / "bench/checks.rs"
        checks.write_text(source.read_text() + (ROOT / "bench/defer_checks.rs").read_text())
        subprocess.run([*opts, "--test", str(checks), "-o", root / "checks"], env=env,
                       check=True, timeout=60)
        subprocess.run([root / "checks", "--test-threads=1"], check=True, timeout=60)
    return binary


def test_development_replay(tmp_path):
    tools = {arm: build(tmp_path / arm, arm) for arm in ("control", "defer", "poison")}
    deferred = coupled = 0
    for name, packet, count in defer.synthetic_packets():
        (tmp_path / name).write_bytes(packet)
        runs = {}
        for arm, binary in tools.items():
            p = subprocess.run([binary], input=packet, capture_output=True, timeout=60)
            (binary.parent / (name + ".log")).write_bytes(p.stderr)
            (binary.parent / (name + ".reply")).write_bytes(p.stdout)
            p.check_returncode()
            assert p.stdout.startswith(b"poses 0 2\n")
            runs[arm] = (p.stdout, p.stderr)
        stats = defer.compare(runs, count, 2)
        print(name, stats)
        if name.startswith("coupled"):
            assert stats["deferred"] == 0
            coupled += stats["fallback"]
        deferred += stats["deferred"]
        reply, log = runs["poison"]
        bad = log.replace(b"C ", b"C 1", 1)
        assert bad != log
        with pytest.raises(ValueError):
            defer.compare({**runs, "poison": (reply, bad)}, count, 2)
        with pytest.raises(ValueError):
            defer.compare({**runs, "defer": (reply + b"!", log)}, count, 2)
        if stats["extra_reductions"]:
            # Corrupt both candidate ledgers identically. Equality of word
            # tapes alone cannot notice a removed consumed projection.
            broken = log.replace(b"@screen\n@project", b"@screen\n@defer", 1)
            assert broken != log
            with pytest.raises(ValueError, match="deferral"):
                defer.compare(dict(control=runs["control"], defer=(reply, broken),
                                   poison=(reply, broken)), count, 2)
    assert deferred > 0 and coupled > 0
