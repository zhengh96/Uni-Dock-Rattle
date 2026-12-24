"""A closed collector can be sealed even before release qualification."""
import json

import pytest

from bench.run import digest, save


@pytest.fixture
def closed(tmp_path):
    root = tmp_path / "run"
    root.mkdir()
    save({"cpus": [8, 10, 12]}, root / "collection.json")
    save(dict(collection=digest(root / "collection.json"), end=100, failures=1), root / "completed.json")
    for lane in range(3):
        (root / f"lane-{lane}.jsonl").write_text(json.dumps({"after": {"ru_utime": .75}}) + "\n")
    for repeat in range(4):
        for arm in ("candidate", "reference"):
            folder = (root / f"repeat-{repeat}" if repeat else root) / arm / "data"
            folder.mkdir(parents=True)
            save(dict(repeat=repeat, side=arm), folder / "job.json")
    return root, tmp_path / "receipt.json"


def test_seal_and_verify_before_qualification(closed, capsys):
    from bench.current_receipt import main

    root, receipt = closed
    main(["seal", str(root), str(receipt)])
    expected = capsys.readouterr().out.strip()
    assert expected == digest(receipt)
    with pytest.raises(FileExistsError):
        main(["seal", str(root), str(receipt)])
    with pytest.raises(ValueError):
        main(["seal", str(root), str(root / "local.json")])
    # Qualification is a separate, later check.
    save({}, root / "session.json")
    main(["verify", str(root), str(receipt), expected])
    with pytest.raises(ValueError):
        main(["verify", str(root), str(receipt), "0" * 64])


@pytest.mark.parametrize("path", [
    "lane-0.jsonl", "lane-1.jsonl", "lane-2.jsonl", "collection.json", "completed.json",
    "candidate/data/job.json", "repeat-3/reference/data/job.json",
])
def test_exact_bytes_of_each_collector_artifact(closed, path):
    from bench.current_receipt import seal, verify
    root, receipt = closed
    expected = seal(root, receipt)
    (root / path).write_bytes((root / path).read_bytes() + b"\n")
    with pytest.raises(ValueError):
        verify(root, receipt, expected)


def test_resealing_rewritten_logs_does_not_replace_independent_digest(closed):
    from bench.current_receipt import seal, verify
    root, receipt = closed
    original = seal(root, receipt)
    (root / "lane-0.jsonl").write_text('{"after": {"ru_utime": 0.5}}\n')
    replacement = receipt.with_name("replacement.json")
    assert seal(root, replacement) != original
    with pytest.raises(ValueError):
        verify(root, replacement, original)


@pytest.mark.parametrize("case", ["early", "stale", "extra", "missing", "symlink", "truncated"])
def test_no_partial_or_linked_snapshot(closed, case):
    from bench.current_receipt import seal
    root, receipt = closed
    lane = root / "lane-0.jsonl"
    if case == "early":
        (root / "completed.json").unlink()
    elif case == "stale":
        (root / "collection.json").write_text("{}")
    elif case == "extra":
        (root / "lane-3.jsonl").touch()
    elif case == "missing":
        lane.unlink()
    elif case == "truncated":
        lane.write_text("{")
    else:
        lane.unlink()
        lane.symlink_to(root / "lane-1.jsonl")
    with pytest.raises((ValueError, FileNotFoundError)):
        seal(root, receipt)
    assert not receipt.exists()
