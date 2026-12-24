"""Synthetic execution records for the paired redocking archive format."""
import json
from pathlib import Path

import pytest

from scripts import research as r


def update(path, **changes):
    path.write_text(json.dumps(dict(r.read(path), **changes)))


@pytest.fixture
def archive(tmp_path):
    root = tmp_path / "trial"
    for name in ("input", "output", "log"):
        (root / name).mkdir(parents=True)
    (root / "output/result.json").write_text('{"fixture":"synthetic output"}')
    (root / "log/stdout").write_text("synthetic log")
    (root / "input/manifest.json").write_text('{"fixture":"synthetic dataset"}')
    dataset = r.sha(root / "input/manifest.json")
    plan = r.read(Path(".agents/skills/scientific-research-design/assets/plan.json"))
    plan["dataset"] = dataset
    (root / "plan.json").write_text(json.dumps(plan))
    run = dict(arm="reference", binary="a"*64, compiler="b"*64, dataset=dataset,
               hardware="fixture", environment="synthetic", started_utc="2026-01-01T00:00:00Z",
               exit_code=0)
    job = dict(run, plan_sha256=r.sha(root / "plan.json"), systems=plan["systems"], seeds=plan["seeds"])
    (root / "input/execution.json").write_text(json.dumps(job))
    (root / "run.json").write_text(json.dumps(dict(run, revision="d"*40, dirty=False,
                                                   runner_manifest="input/execution.json")))
    return root


def seal(root):
    return r.seal(root, r.sha(root / "plan.json"), "synthetic-command", 0)


def test_copy_and_unlisted_files(archive):
    digest = seal(archive)
    r.verify(archive, digest)
    (archive / "output/extra.json").write_text("{}")
    with pytest.raises(ValueError):
        r.verify(archive, digest)


@pytest.mark.parametrize("path", ["output/result.json", "log/stdout"])
def test_plain_file_instead_of_directory(archive, path):
    entry = archive / path
    entry.unlink()
    entry.parent.rmdir()
    entry.parent.write_text("a file")
    with pytest.raises(ValueError):
        seal(archive)


@pytest.mark.parametrize("arm,start", [
    ("test", "2026-01-01T00:00:00Z"), ("reference", "not a timestamp"),
])
def test_invalid_declarations_even_if_repeated(archive, arm, start):
    for path in ("run.json", "input/execution.json"):
        update(archive / path, arm=arm, started_utc=start)
    with pytest.raises(ValueError):
        seal(archive)


@pytest.mark.parametrize("change", [
    {"arm": "candidate"}, {"binary": "f"*64}, {"compiler": "f"*64}, {"dataset": "f"*64},
    {"hardware": "other"}, {"environment": "other"}, {"started_utc": "2026-01-02T00:00:00Z"},
    {"exit_code": 1}, {"exit_code": False}, {"plan_sha256": "f"*64},
    {"systems": []}, {"seeds": []}, {"seeds": [1234567.0]},
])
def test_runner_disagreement(archive, change):
    update(archive / "input/execution.json", **change)
    with pytest.raises(ValueError):
        seal(archive)


def test_runner_not_json(archive):
    (archive / "input/execution.json").write_text("input/job.json")
    with pytest.raises(ValueError):
        seal(archive)


@pytest.mark.parametrize("amend_run", [False, True])
def test_changed_dataset_or_unplanned_dataset(archive, amend_run):
    dataset = archive / "input/manifest.json"
    dataset.write_text('{"fixture":"different dataset"}')
    if amend_run:
        for path in ("run.json", "input/execution.json"):
            update(archive / path, dataset=r.sha(dataset))
    with pytest.raises(ValueError):
        seal(archive)


def test_linked_root(archive):
    alias = archive.parent / "alias"
    alias.symlink_to(archive, target_is_directory=True)
    with pytest.raises(ValueError):
        seal(alias)


def test_empty_receipt_is_not_a_run(tmp_path):
    receipt = tmp_path / "receipt.json"
    receipt.write_text('{"files": {}, "exit_code": 0}')
    with pytest.raises(ValueError):
        r.verify(tmp_path, r.sha(receipt))


@pytest.mark.parametrize("change", [
    {"schema": True}, {"exit_code": False}, {"exit_code": 1},
    {"revision": "e"*40}, {"dirty": True}, {"command": ""},
])
def test_inconsistent_receipt_even_with_matching_digest(archive, change):
    seal(archive)
    receipt = archive / "receipt.json"
    update(receipt, **change)
    with pytest.raises(ValueError):
        r.verify(archive, r.sha(receipt))


def test_verify_rechecks_declarations(archive):
    seal(archive)
    receipt = archive / "receipt.json"
    update(archive / "input/execution.json", arm="candidate")
    update(receipt, files=r.inventory(archive))
    with pytest.raises(ValueError):
        r.verify(archive, r.sha(receipt))
