"""Offline inventory controls. The wheel index contains names only."""
from hashlib import sha256
import json
import pytest

from scripts import firstcold_rights as audit


def test_disjoint_groups_keep_matches_private():
    label = "canary-for-redaction"
    tree = {
        "kernel/src/lib.rt": b"text",
        "scripts/tool.py": ("/" + "home/" + label).encode(),
        "other/" + label + ".dms": b"\xff",
        "unknown": ("token = " + label).encode(),
    }
    counts = audit.triage(tree, {"kernel/src/lib.rt"}, {"scripts/tool.py"})
    assert counts == {
        "selected": {"files": 1},
        "supplement": {"files": 1, "machine_path": 1},
        "excluded": {"files": 2, "non_text": 1, "data_suffix": 1, "review_pattern": 1},
    }
    assert label not in json.dumps(counts)
    with pytest.raises(ValueError):
        audit.triage(tree, {"unknown"}, {"unknown"})
    with pytest.raises(ValueError):
        audit.triage(tree, {"missing"}, set())


def test_supplement_traces_static_local_imports():
    tree = {
        "scripts/run.py": b"from bench import core\n",
        "bench/core.py": b"from scripts.check import read\n",
        "scripts/check.py": b"import bench.core\n",
        "bench/unused.py": b"unrelated",
    }
    assert audit.follow(tree, {"scripts/run.py"}) == tree.keys() - {"bench/unused.py"}


def test_same_size_archive_changes_are_detected():
    files = {"a": b"source", "b": b"docs"}
    pin = audit.map_digest(files)
    assert pin == audit.map_digest({"b": b"docs", "a": b"source"})
    assert pin != audit.map_digest({"a": b"source", "b": b"Docs"})
    assert pin != audit.map_digest({"a": b"source", "c": b"docs"})


def test_wheel_names_do_not_establish_distribution_rights():
    installed = b"demo==1.0\nleaf==2\n"
    names = ["demo-1.0-py3-none-any.whl", "leaf-2-py3-none-any.whl"]
    assert audit.packages(installed, names, ["demo==1.0"]) == {"demo": "1.0", "leaf": "2"}
    for bad in [names[:-1], names * 2, names + ["note.txt"],
                [names[0], "leaf-1-py3-none-any.whl"]]:
        with pytest.raises(ValueError):
            audit.packages(installed, bad, ["demo==1.0"])
    with pytest.raises(ValueError):
        audit.packages(installed, names, ["demo==1.1"])
    with pytest.raises(ValueError):
        audit.packages(installed * 2, names, [])


def test_external_record_pin_and_symlink(tmp_path):
    path = tmp_path / "record"
    path.write_bytes(b"input")
    pin = sha256(b"input").hexdigest()
    assert audit.pinned(path, pin) == b"input"
    link = tmp_path / "redirect"
    link.symlink_to(path)
    with pytest.raises(ValueError):
        audit.pinned(link, pin)
    path.write_bytes(b"changed")
    with pytest.raises(ValueError):
        audit.pinned(path, pin)


def test_cli_hides_errors(monkeypatch, capsys):
    def fail(*args):
        raise ValueError("private-match-canary")

    monkeypatch.setattr(audit, "inventory", fail)
    assert audit.main(["source", "before", "installed", "wheelhouse"]) == 1
    capture = capsys.readouterr()
    assert not capture.out and capture.err and "canary" not in capture.err
