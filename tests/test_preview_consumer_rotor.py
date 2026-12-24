"""Inert transfer controls. No programs, source release or real build receipts."""
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

import pytest

from scripts import preview_consumer_4dd4 as old, preview_consumer_rotor as rotor, preview_readback


def digest(data):
    return sha256(data).hexdigest()


@pytest.fixture
def trial(tmp_path, monkeypatch):
    # Exercise the file handoff with synthetic substitutes for two separately
    # tested prerequisites, export verification and full native graph readback.
    selection = tmp_path / "selection"
    build = tmp_path / "build"
    bundle = tmp_path / "transfer"
    (build / "records").mkdir(parents=True)
    dock = b"inert data"
    for binary in ("dock", "dock.verdict"):
        (build / "records" / binary).write_bytes(dock)
    host = {"engine/bin/ud2": b"inert launcher", rotor.READER: b"inert reader"}
    host.update({f"engine/file{i}": bytes([i]) for i in range(16)})
    pins = {name: digest(data) for name, data in host.items()}
    monkeypatch.setattr(rotor, "HOST", digest(old.encode(pins)))
    monkeypatch.setattr(rotor, "selected", lambda root: dict(host))
    kwargs = {key: digest(key.encode()) for key in ("compiler", "bazel", "worker", "receipt")}
    kwargs["dock"] = digest(dock)
    info = dict(schema="preview-readback-v1", revision=rotor.REVISION, manifest=rotor.NATIVE,
                qualified=False, programs=8, artifacts=28, actions=digest(b"actions"), **kwargs)
    monkeypatch.setattr(preview_readback, "readback", lambda *args, **kwargs: dict(info))
    kwargs["readback"] = tmp_path / "report"
    data = (json.dumps(info, sort_keys=True) + "\n").encode()
    kwargs["readback"].write_bytes(data)
    kwargs["readback_sha256"] = digest(data)
    return (selection, build, bundle), kwargs, info


def test_no_checkout_runtime_or_child_process_needed(trial, monkeypatch):
    paths, kwargs, expected = trial
    def forbidden(*args, **kwargs):
        pytest.fail("unexpected child process")
    monkeypatch.setattr(subprocess, "run", forbidden)
    pin = rotor.prepare(*paths, **kwargs)
    record = rotor.verify(paths[2], pin)
    assert record["readback"] == expected and record["readback_sha256"] == kwargs["readback_sha256"]
    assert len(record["files"]) == 20 and rotor.READER in record["files"]
    assert not any("tyk2" in name or "real_reader" in name for name in record["files"])
    assert json.loads((paths[2] / "engine/manifest.json").read_bytes())["qualified"] is False
    with pytest.raises(ValueError):
        old.transfer(paths[2], pin)
    with pytest.raises(FileExistsError):
        rotor.prepare(*paths, **kwargs)


@pytest.mark.parametrize("fault", ["readback", "pin", "worker", "compiler", "bazel", "receipt",
                                    "dock", "verdict", "artifact", "old_revision", "old_native"])
def test_wrong_evidence_stops_before_writing(trial, fault):
    paths, kwargs, info = trial
    if fault == "readback":
        kwargs["readback"].write_bytes(b"{}\n")
        kwargs["readback_sha256"] = digest(b"{}\n")
    elif fault == "pin":
        kwargs["readback_sha256"] = "0" * 64
    elif fault == "verdict":
        (paths[1] / "records/dock.verdict").write_bytes(b"wrong")
    elif fault == "artifact":
        (paths[1] / "records/dock").write_bytes(b"wrong")
    elif fault in ("old_revision", "old_native"):
        if fault == "old_revision":
            info["revision"] = old.REVISION
        else:
            info["manifest"] = old.NATIVE
        raw = (json.dumps(info, sort_keys=True) + "\n").encode()
        kwargs["readback"].write_bytes(raw)
        kwargs["readback_sha256"] = digest(raw)
    else:
        kwargs[fault] = "0" * 64
    with pytest.raises(ValueError):
        rotor.prepare(*paths, **kwargs)
    assert not paths[2].exists()


@pytest.mark.parametrize("fault", ["scope", "reader", "runtime", "export", "issued", "extra"])
def test_resealed_mixed_copy_rejected(trial, fault):
    paths, kwargs, _ = trial
    root = paths[2]
    rotor.prepare(*paths, **kwargs)
    record = json.loads((root / "transfer.json").read_bytes())
    files = record["files"]
    if fault in ("reader", "runtime"):
        name = rotor.READER if fault == "reader" else "engine/file0"
        (root / name).write_bytes(b"substitution")
        files[name] = digest(b"substitution")
    if fault in ("scope", "runtime"):
        name = "engine/manifest.json"
        raw = old.package_manifest(files) if fault == "scope" else rotor.package_manifest(files)
        (root / name).write_bytes(raw)
        files[name] = digest(raw)
    if fault == "export":
        record["export"] = old.EXPORT
    if fault == "issued":
        record["readback"]["qualified"] = True
    if fault == "extra":
        (root / "unselected").write_text("unexpected")
    raw = old.encode(record)
    (root / "transfer.json").write_bytes(raw)
    with pytest.raises(ValueError):
        rotor.verify(root, digest(raw))


def test_help_in_isolated_interpreter():
    result = subprocess.run([sys.executable, "-ISB", Path(rotor.__file__), "prepare", "--help"],
                            capture_output=True)
    assert result.returncode == 0
    assert b"--readback-sha256" in result.stdout


def test_legacy_record_does_not_select_another_reader(tmp_path):
    legacy = old.encode(dict(export=old.EXPORT, files={}, readback={}))
    (tmp_path / "transfer.json").write_bytes(legacy)
    with pytest.raises(ValueError, match="transfer"):
        rotor.verify(tmp_path, digest(legacy))
