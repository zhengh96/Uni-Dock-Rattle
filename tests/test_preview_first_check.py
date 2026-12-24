"""A synthetic AnTT/Rattle layout with no upstream, compiler, package or data."""
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import sys

import pytest

from scripts import native_identity, preview_build_input as build, preview_first_check as first, stage


ROOT = Path(__file__).resolve().parents[1]
REV = "b" * 40


def pin(root, toolchain, monkeypatch):
    digest = native_identity._digest((root/".revision").read_text().strip(), toolchain,
                                     native_identity._inventory(root, toolchain, False))
    monkeypatch.setenv("RATTLE_SOURCE_SHA256" if toolchain else "UNIDOCK_SOURCE_SHA256", digest)


def put(path, raw):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(raw)
    path.chmod(0o700)


@pytest.fixture
def trees(tmp_path, monkeypatch):
    root, tc = tmp_path/"project", tmp_path/"toolchain"
    paths = set(stage._host_files()) | set(build._snapshot(ROOT, "release-programs")[0])
    paths.update(["scripts/bootstrap.sh", "examples/portable/run.py", "examples/portable/check.py",
                  "examples/tyk2/run.py"])
    for name in paths:
        (root/name).parent.mkdir(exist_ok=True, parents=True)
        shutil.copy(ROOT/name, root/name)
    (root/".revision").write_text(REV)
    put(tc/".revision", build.EXTERNAL["rattle"])
    put(tc/"antt/rust-toolchain.toml", '[toolchain]\nchannel = "nightly-2026-08-15"\n')
    put(tc/"rattle/.bazelversion", "9.3.1\n")
    for name in ("rattle/bootstrap.sh", "rattle/bootstrap/steps.sh", "rattle/bootstrap/for-musl.sh",
                 "antt/Cargo.lock", "x86-model/x86-user/input"):
        put(tc/name, "# inert\n")
    for name in first.PROGRAMS:
        put(tmp_path/"bin"/name, "#!/bin/sh\necho unexpected > "+str(tmp_path/"invoked")+"\nexit 97\n")
    monkeypatch.setenv("PATH", str(tmp_path/"bin"))
    for key in ("RATTLE_ROOT", "RUSTUP_TOOLCHAIN", "USE_BAZEL_VERSION"):
        monkeypatch.delenv(key, raising=False)
    monkeypatch.setattr(stage, "ROOT", root)
    pin(root, False, monkeypatch)
    pin(tc, True, monkeypatch)
    yield root, tc
    assert not (tmp_path/"invoked").exists()


def stages(tc):
    for name in ("stage4/rattle", "stage5/rattle", "rattle"):
        put(tc/"rattle/build"/name, "inert compiler")


def test_sequential_checks_and_replaced_pin(trees):
    root, tc = trees
    before = first.check(root, REV)
    assert before["phase"] == "before" and before["qualified"] is False
    assert before["native_manifest"] == sha256(build.manifest(root, "release-programs")).hexdigest()
    assert before["toolchain"]["revision"] == build.EXTERNAL["rattle"]
    assert before["programs"]["bazel"] == "9.3.1"
    assert not (root/"build").exists() and not (tc/"rattle/build").exists()
    digest = sha256(first.encode(before)).hexdigest()
    with pytest.raises(ValueError, match="bootstrap"):
        first.check(root, REV, digest)
    stages(tc)
    ready = first.check(root, REV, digest)
    assert ready["phase"] == "ready" and ready["qualified"] is False
    assert ready["compiler"] == sha256(b"inert compiler").hexdigest()
    with pytest.raises(ValueError, match="digest"):
        first.check(root, REV, "0"*64)
    (tc/"rattle/build/stage4/rattle").write_text("other")
    with pytest.raises(ValueError, match="differs"):
        first.check(root, REV, digest)


@pytest.mark.parametrize("key,value", [
    ("RATTLE_ROOT", "../another"), ("USE_BAZEL_VERSION", "latest"),
    ("RUSTUP_TOOLCHAIN", "stable"),
])
def test_conflicting_overrides(trees, monkeypatch, key, value):
    monkeypatch.setenv(key, value)
    with pytest.raises(ValueError, match=key):
        first.check(trees[0], REV)


@pytest.mark.parametrize("name", ["build/release", "build/native-release.log", "MODULE.bazel.lock",
                                  "../toolchain/rattle/build/stage1/old", "../toolchain/rattle/build/rattle"])
def test_fresh_only_preserves_previous_results(trees, name):
    target = trees[0]/name
    put(target, "prior")
    with pytest.raises(ValueError, match="fresh"):
        first.check(trees[0], REV)
    assert target.read_text() == "prior"


def test_missing_bazel_before_any_compile(trees):
    root, _ = trees
    (root.parent/"bin/bazel").unlink()
    with pytest.raises(ValueError, match="bazel"):
        first.check(root, REV)


def test_wrong_engine_or_toolchain(trees, monkeypatch):
    root, tc = trees
    with pytest.raises(ValueError, match="revision"):
        first.check(root, "a"*40)
    (tc/".revision").write_text("1"*40)
    pin(tc, True, monkeypatch)
    with pytest.raises(ValueError, match="revision"):
        first.check(root, REV)


def test_same_revision_with_recalculated_source_pin(trees, monkeypatch):
    root, tc = trees
    before = sha256(first.encode(first.check(root, REV))).hexdigest()
    stages(tc)
    (root/"ud2/cli.py").write_text("# changed")
    pin(root, False, monkeypatch)
    with pytest.raises(ValueError, match="digest"):
        first.check(root, REV, before)


@pytest.mark.parametrize("path,changed,reason", [
    ("requirements.txt", "pyyaml==0.0.1\n", "pinned runtime dependency"),
    ("../toolchain/rattle/.bazelversion", "9.0.0\n", "Bazel pins"),
    ("../toolchain/antt/rust-toolchain.toml", '[toolchain]\nchannel = "stable"\n', "Rust pins"),
])
def test_version_drift_after_bootstrap(trees, monkeypatch, path, changed, reason):
    root, tc = trees
    before = sha256(first.encode(first.check(root, REV))).hexdigest()
    stages(tc)
    (root/path).write_text(changed)
    pin(root, False, monkeypatch)
    pin(tc, True, monkeypatch)
    with pytest.raises(ValueError, match=reason):
        first.check(root, REV, before)


def test_installed_compiler_outside_sibling_cannot_supply_ready(trees, monkeypatch):
    root, tc = trees
    before = sha256(first.encode(first.check(root, REV))).hexdigest()
    stages(tc)
    stages(root.parent/"other")
    monkeypatch.setenv("RATTLE_ROOT", "../other")
    with pytest.raises(ValueError, match="RATTLE_ROOT"):
        first.check(root, REV, before)


@pytest.mark.parametrize("path", ["examples/portable/check.py", "examples/tyk2/run.py",
                                 "scripts/bootstrap.sh", "../toolchain/antt/Cargo.lock"])
def test_critical_path_missing_even_if_repinned(trees, monkeypatch, path):
    root, tc = trees
    (root/path).unlink()
    pin(root, False, monkeypatch)
    pin(tc, True, monkeypatch)
    with pytest.raises((ValueError, FileNotFoundError)):
        first.check(root, REV)


def test_cli_offline_both_phases(trees, monkeypatch):
    root, tc = trees
    for folder in ("bench", "scripts"):
        for file in (ROOT/folder).glob("*.py"):
            (root/folder).mkdir(exist_ok=True)
            shutil.copyfile(file, root/folder/file.name)
    pin(root, False, monkeypatch)
    cmd = [sys.executable, "-IB", root/"scripts/preview_first_check.py"]
    raw = subprocess.check_output([*cmd, "before", "--revision", REV], cwd=root.parent)
    stages(tc)
    args = ["--revision", REV, "--before-sha256", sha256(raw).hexdigest()]
    ready = subprocess.check_output([*cmd, "ready", *args], cwd=root.parent)
    assert json.loads(ready)["before_sha256"] == sha256(raw).hexdigest()
    fail = subprocess.run([*cmd, "before", "--revision", REV], capture_output=True)
    assert fail.returncode != 0 and not fail.stdout and b"fresh" in fail.stderr
