"""Inert boundary controls. No build receipt, executable or molecular data."""
from hashlib import sha256
from pathlib import Path

import pytest


@pytest.fixture
def consumer():
    from scripts import preview_consumer_4dd4
    return preview_consumer_4dd4


def test_missing_build_stops_before_transfer(consumer, tmp_path):
    dest = tmp_path / "bundle"
    with pytest.raises((OSError, ValueError)):
        consumer.prepare(tmp_path / "export", tmp_path / "job", dest,
                         **{k: "0" * 64 for k in ("receipt", "compiler", "bazel", "dock", "worker")})
    assert not dest.exists()


@pytest.mark.parametrize("fault", ["extra", "directory", "symlink", "changed", "hardlink", "missing", "mode"])
def test_exact_transfer_checks(consumer, tmp_path, fault):
    root = tmp_path / "copy"
    root.mkdir()
    path = root / "test"
    path.write_bytes(b"inert")
    files = {"test": sha256(b"inert").hexdigest()}
    consumer.check_tree(root, files, set())
    if fault == "extra":
        (root / "extra").touch()
    elif fault == "directory":
        (root / "__pycache__").mkdir()
    elif fault == "symlink":
        orig = tmp_path / "original"
        path.rename(orig)
        path.symlink_to(orig)
    elif fault == "changed":
        path.write_bytes(b"other")
    elif fault == "hardlink":
        (tmp_path / "outside").hardlink_to(path)
    elif fault == "missing":
        path.unlink()
    elif fault == "mode":
        path.chmod(0o700)
    with pytest.raises((OSError, ValueError)):
        consumer.check_tree(root, files, set())


def test_untrusted_package_cannot_start_a_process(consumer, tmp_path, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("no child may start before checking trust")

    monkeypatch.setattr(consumer.subprocess, "run", forbidden)
    bundle = tmp_path / "bundle"
    bundle.mkdir()
    (bundle / "transfer.json").write_text("{}")
    with pytest.raises(ValueError, match="transfer"):
        consumer.run(bundle, tmp_path / "data", tmp_path / "result", "0" * 64)
    assert not (tmp_path / "result").exists()


def test_install_layout_and_mode_without_execution(consumer, tmp_path):
    files = {"engine/bin/ud2": b"inert", "engine/library.txt": b"data"}
    hashes = {k: sha256(v).hexdigest() for k, v in files.items()}
    dest = tmp_path / "private"
    consumer.write_tree(dest, files)
    consumer.check_tree(dest, hashes, consumer.EXEC)
    with pytest.raises(FileExistsError):
        consumer.write_tree(dest, files)
    (dest / "engine/bin/ud2").chmod(0o600)
    with pytest.raises(ValueError):
        consumer.check_tree(dest, hashes, consumer.EXEC)


@pytest.mark.parametrize("fault", ["export", "manifest", "revision", "worker", "dock", "programs",
                                   "artifacts", "qualified", "scope", "missing-tool"])
def test_mismatched_identities_before_any_copy(consumer, fault):
    # Field checks only. Deliberately not a readback, receipt or executable.
    worker, dock = "a" * 64, "b" * 64
    fields = dict(revision=consumer.REVISION, manifest=consumer.NATIVE, qualified=False,
                  worker=worker, dock=dock, artifacts=28, programs=8)
    package = {"engine/libexec/dock": dock, "engine/bin/ud2": "0" * 64}
    package.update({f"engine/{n}": "1" * 64 for n in range(16)})
    raw = consumer.package_manifest(package)
    package["engine/manifest.json"] = sha256(raw).hexdigest()
    package.update({name: "2" * 64 for name in consumer.TOOLS})
    export = consumer.EXPORT
    consumer.check_identity(fields, package, export, worker)
    if fault == "export":
        export = "0" * 64
    elif fault == "scope":
        package["engine/manifest.json"] = sha256(b"other").hexdigest()
    elif fault == "missing-tool":
        del package[consumer.TOOLS[1]]
    else:
        fields[fault] = {"artifacts": 27, "programs": 7, "qualified": True}.get(fault, "f" * 64)
    with pytest.raises(ValueError):
        consumer.check_identity(fields, package, export, worker)


def test_consumer_help_without_checkout(consumer, tmp_path):
    script = tmp_path / "standalone.py"
    script.write_bytes(Path(consumer.__file__).read_bytes())
    result = consumer.subprocess.run([consumer.sys.executable, "-I", "-S", "-B",
                                      script, "run", "--help"], cwd=tmp_path,
                                     capture_output=True, check=True)
    assert b"--transfer" in result.stdout


@pytest.mark.parametrize("fault", ["engine", "manifest", "inputs", "scores", "count", "sdf", "empty"])
def test_reader_disagreements(consumer, fault):
    files = {"engine/manifest.json": "1" * 64, "engine/libexec/dock": "2" * 64}
    row = dict(index=0, pose_score=-1.0, affinity_score=0.5, binding_free_energy=0.5,
               pose_intra=0.0, pose_inter=-1.0, pose_penalty=0.0)
    summary = dict(engine=files["engine/libexec/dock"], manifest=files["engine/manifest.json"],
                   inputs=dict(consumer.INPUTS), sdf="3" * 64, poses=[row], rdkit="test")
    view = dict(schema="preview-user-v1", count=1, num_pose=3, sdf_sha256=summary["sdf"],
                ligand_sha256=consumer.INPUTS[consumer.LIGAND], poses=[dict(row)], rdkit="test")
    consumer.compare(summary, view, files, "3" * 64)
    if fault in {"engine", "manifest", "inputs"}:
        summary[fault] = "4" * 64
    elif fault == "scores":
        view["poses"][0]["pose_score"] = 1.0
    elif fault == "count":
        view["count"] = 2
    elif fault == "sdf":
        view["sdf_sha256"] = "4" * 64
    elif fault == "empty":
        summary["poses"], view["poses"], view["count"] = [], [], 0
    with pytest.raises(ValueError):
        consumer.compare(summary, view, files, "3" * 64)
