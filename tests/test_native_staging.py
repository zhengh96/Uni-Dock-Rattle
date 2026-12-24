"""Exercise the release boundary with untrusted fixture bytes, never native evidence."""
import json

import pytest

from scripts import stage


# Mirror the reviewed package independently of the staging implementation.
HOST = {
    "bin/ud2", "pipeline.py", "versions.env", "requirements.txt",
    "ud2/__init__.py", "ud2/batching.py", "ud2/cli.py", "ud2/config.py",
    "ud2/dms.py", "ud2/forcefield.py", "ud2/output.py", "ud2/protocol.py", "ud2/runner.py",
    "unidock_rattle/__init__.py", "unidock_rattle/api/__init__.py",
    "unidock_rattle/api/python/__init__.py", "unidock_rattle/api/python/pipeline.py",
    "unidock_engine/__init__.py", "unidock_engine/api/__init__.py",
    "unidock_engine/api/python/__init__.py", "unidock_engine/api/python/pipeline.py",
}
# Every package and image carries the license and attribution texts.
RIGHTS = {"LICENSE", "NOTICE", "THIRD_PARTY_NOTICES"}


def test_checkout_matches_the_reviewed_runtime_files():
    assert set(stage._host_files()) == HOST
    assert set(stage.RIGHTS) == RIGHTS
    assert all((stage.ROOT / name).is_file() for name in RIGHTS)


@pytest.fixture
def source(tmp_path, monkeypatch):
    monkeypatch.setattr(stage, "ROOT", tmp_path)
    for path in RIGHTS:
        (tmp_path / path).write_bytes(path.encode() + b" text\n")
    for path in HOST | {"bazel-bin/dock/dock"}:
        f = tmp_path / path
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(b"unverified")
        f.chmod(0o755)
    return tmp_path


def test_implicit_rattle_staging_refuses_a_stale_bazel_link(source):
    target = source / "release"
    with pytest.raises(ValueError, match="native_pair"):
        stage.stage(target)
    assert not target.exists()


def test_only_the_captured_binary_may_be_published(source):
    target = source / "release"
    copy = source / "captured"
    copy.write_bytes(b"captured")
    copy.chmod(0o755)
    stage.stage_verified(target, copy, stage.sha(copy))
    assert (target / "libexec/dock").read_bytes() == b"captured"
    meta = json.loads((target / "manifest.json").read_text())
    assert meta["build"] == "rattle"
    assert set(meta["sha256"]) == HOST | RIGHTS | {"libexec/dock"}
    assert meta["sha256"]["libexec/dock"] == stage.sha(copy)
    for name in RIGHTS:
        assert (target / name).read_bytes() == name.encode() + b" text\n"
        assert meta["sha256"][name] == stage.sha(source / name)


def test_changed_verdict_does_not_publish_a_partial_release(source):
    binary = source / "bazel-bin/dock/dock"
    target = source / "release"
    with pytest.raises(ValueError, match="verdict"):
        stage.stage_verified(target, binary, "0" * 64)
    assert not target.exists()


@pytest.mark.parametrize("fault", ["missing", "extra", "linked", "parent", "launcher"])
def test_host_inventory_is_checked_before_staging(source, fault, monkeypatch):
    runner = source / "ud2/runner.py"
    if fault == "missing":
        runner.unlink()
    elif fault == "extra":
        (source / "ud2/local_diagnostic.py").write_bytes(b"developer-only")
    elif fault == "launcher":
        (source / "bin/ud2").chmod(0o644)
    else:
        path = runner.parent if fault == "parent" else runner
        path.symlink_to(path.rename(source / "elsewhere"))

    def unexpected_copy(*args, **kwargs):
        pytest.fail("copied bytes before validating the host")

    monkeypatch.setattr(stage.shutil, "copy2", unexpected_copy)
    target = source / "release"
    binary = source / "bazel-bin/dock/dock"
    with pytest.raises(ValueError, match="host"):
        stage.stage_verified(target, binary, stage.sha(binary))
    assert not target.exists()


@pytest.mark.parametrize("name", sorted(RIGHTS))
@pytest.mark.parametrize("fault", ["missing", "linked"])
def test_rights_files_are_checked_before_staging(source, name, fault, monkeypatch):
    path = source / name
    if fault == "missing":
        path.unlink()
    else:
        path.symlink_to(path.rename(source / "elsewhere"))

    def unexpected_copy(*args, **kwargs):
        pytest.fail("copied bytes before validating the rights files")

    monkeypatch.setattr(stage.shutil, "copy2", unexpected_copy)
    target = source / "release"
    binary = source / "bazel-bin/dock/dock"
    with pytest.raises(ValueError, match="rights file"):
        stage.stage_verified(target, binary, stage.sha(binary))
    assert not target.exists()


def test_development_ignores_bytecode_and_non_python_files(source):
    (source / "ud2/notes.txt").write_bytes(b"out of scope")
    cache = source / "ud2/__pycache__"
    cache.mkdir()
    (cache / "runner.pyc").write_bytes(b"ignored")
    (source / "build").mkdir()
    (source / "build/dev_search").write_bytes(b"development")
    (source / "build/dev_search").chmod(0o755)
    target = source / "development"
    stage.stage(target, development=True)
    meta = json.loads((target / "manifest.json").read_text())
    assert meta["build"] == "rustc-development"
    assert set(meta["sha256"]) == HOST | RIGHTS | {"libexec/dock"}
