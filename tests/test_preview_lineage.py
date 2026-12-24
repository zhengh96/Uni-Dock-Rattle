"""Check provenance joins with small synthetic inputs and no repository."""
from hashlib import sha256
import json
import subprocess
import sys

import pytest


@pytest.fixture
def tool():
    from scripts import preview_lineage
    return preview_lineage


@pytest.fixture
def sample(tmp_path):
    for path in ("host/bin/ud2", "native/source/MODULE.bazel"):
        dest = tmp_path / path
        dest.parent.mkdir(parents=True)
        dest.write_bytes(b"hello\n")
        dest.chmod(0o700 if dest.name == "ud2" else 0o600)
    token = sha256(b"hello\n").hexdigest()
    return tmp_path, {"host/bin/ud2": token, "native/source/MODULE.bazel": token}


def test_equal_blobs_do_not_collapse_distinct_paths(tool, sample):
    root, files = sample
    rows = tool.rows(root, files)
    blob = "ce013625030ba8dba906f756967f9e9ca394464a"  # git hash-object of hello and LF
    assert rows["host/bin/ud2"] == dict(path="bin/ud2", mode="100755", blob=blob,
                                       group="compatibility", sha256=files["host/bin/ud2"])
    assert rows["native/source/MODULE.bazel"]["group"] == "rattle-config"
    listing = tool.objects("a"*40, "b"*40, rows)
    assert listing == (f"{'a'*40}\n{'b'*40}\n100644 blob {blob}\tMODULE.bazel\0"
                       f"100755 blob {blob}\tbin/ud2\0").encode()


def test_two_names_cannot_claim_the_same_original(tool, sample):
    root, files = sample
    path = root / "native/source/bin/ud2"
    path.parent.mkdir()
    path.write_bytes(b"hello\n")
    files["native/source/bin/ud2"] = files["host/bin/ud2"]
    with pytest.raises(ValueError, match="ambiguous original path"):
        tool.rows(root, files)


def test_rights_and_object_checks_have_distinct_inputs(tool, sample):
    root, files = sample
    host = dict(source={"revision": "a"*40}, rights={"project": "pending"})
    rows = tool.rows(root, files)
    original = tool.projection(host, rows)
    objects = tool.objects("a"*40, "b"*40, rows)
    (root / "host/bin/ud2").chmod(0o600)
    changed = tool.rows(root, files)
    assert tool.projection(host, changed) == original
    assert tool.objects("a"*40, "b"*40, changed) != objects
    assert tool.objects("c"*40, "b"*40, rows) != objects
    assert tool.objects("a"*40, "d"*40, rows) != objects
    rows["native/source/MODULE.bazel"]["group"] = "build"
    assert tool.objects("a"*40, "b"*40, rows) == objects
    assert tool.projection(host, rows) != original


@pytest.mark.parametrize("fault", ["source", "tree", "mode", "path", "blob", "group", "missing",
                                     "extra", "history", "duplicate", "noncanonical"])
def test_refuse_altered_index_even_with_consistent_json(tool, sample, fault):
    root, files = sample
    data = dict(source="a"*40, tree="b"*40, files=tool.rows(root, files))
    raw = tool.canonical(data)
    tool.compare(raw, raw)
    if fault in ("source", "tree"):
        data[fault] = "c"*40
    elif fault in ("mode", "path", "blob", "group"):
        data["files"]["host/bin/ud2"][fault] = dict(
            mode="100644", path="wrong/ud2", blob="f"*40, group="model")[fault]
    elif fault == "missing":
        del data["files"]["host/bin/ud2"]
    elif fault == "extra":
        data["files"]["host/extra"] = data["files"]["host/bin/ud2"]
    elif fault == "history":
        data["history"] = ["private"]
    changed = tool.canonical(data)
    if fault == "duplicate":
        changed = b'{"tree":"other",' + raw[1:]
    if fault == "noncanonical":
        changed = json.dumps(data).encode()
    with pytest.raises(ValueError):
        tool.compare(changed, raw)


def test_mislabeled_or_changed_bytes_fail(tool, sample):
    root, files = sample
    (root / "host/bin/ud2").write_bytes(b"hello\n# history")
    with pytest.raises(ValueError):
        tool.rows(root, files)


def test_missing_export_fails_outside_checkout(tool, tmp_path):
    proc = subprocess.run([sys.executable, "-I", "-B", "-S", tool.__file__, tmp_path],
                          env={"PATH": ""}, cwd=tmp_path, capture_output=True)
    assert proc.returncode != 0 and b"manifest.json" in proc.stderr and not proc.stdout
