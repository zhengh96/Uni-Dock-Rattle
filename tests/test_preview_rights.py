"""Private rights inventory on synthetic installed metadata."""
from base64 import urlsafe_b64encode
from hashlib import sha256

import pytest


@pytest.fixture
def rights():
    from scripts import preview_rights
    return preview_rights


def test_review_groups_separate_adaptation_and_external_fixture(rights):
    assert rights.group("native/source/MODULE.bazel") == "rattle-config"
    assert rights.group("native/source/physics/src/vina.rs") == "model"
    assert rights.group("native/source/physics/proofs/Operators.antt") == "contracts"
    assert rights.group("host/examples/tyk2/run.py") == "example"
    assert rights.group("host/tests/test_config.py") == "synthetic-tests"
    assert rights.group("host/ud2/config.py") == "compatibility"
    with pytest.raises(ValueError):
        rights.group("host/examples/tyk2/receptor_enriched.dms")


def installed(site):
    info = site / "example-1.0.dist-info"
    files = {"example-1.0.dist-info/METADATA": "Name: example\nVersion: 1.0\nLicense: BSD-3-Clause\n",
             "example-1.0.dist-info/licenses/LICENSE": "MIT",
             "example/license.txt": "BSD",
             "example/Data/font_license.txt": "font",
             "example/Data/OFL.txt": "different font",
             "example/Data/sample.ttf": "synthetic"}
    rows = []
    for rel, text in files.items():
        path = site / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        digest = urlsafe_b64encode(sha256(text.encode()).digest()).decode().rstrip("=")
        rows.append(f"{rel},sha256={digest},{len(text)}\n")
    record = info / "RECORD"
    record.write_text("".join(rows) + "example.libs/libfoo.so.1,,\n")
    return record


def test_package_data_and_packaging_license_remain_distinct(rights, tmp_path):
    installed(tmp_path)
    out = rights.package(tmp_path, "example", "1.0")
    assert out["label"] == "BSD-3-Clause"
    assert len(out["texts"]) == 4
    assert out["fonts"] == {"example/Data/sample.ttf": sha256(b"synthetic").hexdigest()}
    assert out["texts"]["example/license.txt"] == sha256(b"BSD").hexdigest()
    assert out["bundled_names"] == ["example.libs/libfoo.so.1"]


@pytest.mark.parametrize("fault", ["missing", "edit", "duplicate", "link", "escape", "metadata", "empty"])
def test_incomplete_or_changed_record(rights, tmp_path, fault):
    record = installed(tmp_path)
    path = tmp_path / "example/license.txt"
    if fault == "missing":
        path.unlink()
    elif fault == "edit":
        path.write_text("GPL")
    elif fault == "duplicate":
        record.write_text(record.read_text() * 2)
    elif fault == "link":
        other = tmp_path / "other"
        path.rename(other)
        path.symlink_to(other)
    elif fault == "escape":
        record.write_text(record.read_text().replace("example/license.txt", "example/../example/license.txt"))
    elif fault == "metadata":
        (record.parent / "METADATA").write_text("Name: changed")
    elif fault == "empty":
        record.write_text(record.read_text().splitlines()[0] + "\n")
    with pytest.raises((OSError, ValueError)):
        rights.package(tmp_path, "example", "1.0")


def test_reference_text_drift_stops_review(rights, tmp_path):
    (tmp_path / "LICENSE").write_text("changed")
    with pytest.raises(ValueError):
        rights.pinned(tmp_path, {"LICENSE": "0" * 64})
